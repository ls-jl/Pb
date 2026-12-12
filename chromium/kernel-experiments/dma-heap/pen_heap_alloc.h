// SPDX-License-Identifier: GPL-2.0-only
/*
 * Allocation transaction. Each exporter supplies its own UAPI and pen_ops.
 * DMA mapping/CPU-access design follows drivers/dma-buf/heaps/system_heap.c:
 * Copyright (C) 2011 Google, Inc.
 * Copyright (C) 2019, 2020 Linaro Ltd.
 * Portions based on Andrew Davis' SRAM heap, Copyright (C) 2019 Texas
 * Instruments Incorporated - http://www.ti.com/, Andrew F. Davis <afd@ti.com>.
 * No page pool, deferred worker, uncached alias or physical-address API.
 */
#ifndef PEN_HEAP_ALLOC_H
#define PEN_HEAP_ALLOC_H

static int allocate_pages(struct pen_heap_buffer *buffer)
{
	const unsigned long count = buffer->len >> PAGE_SHIFT;
	u64 started = 0, deadline = 0, now;
	unsigned int retries = 0;
	unsigned long progress = 0, wait_ms;
	const char *reason = "retry-limit";
	bool recovering = false;
	int ret = -ENOMEM;

again:
	while (buffer->count < count) {
		if (fatal_signal_pending(current)) {
			ret = -EINTR;
			reason = "cancelled";
			goto out;
		}
		if (recovering && ktime_get_ns() >= deadline) {
			reason = "deadline";
			goto out;
		}
		/* Retain the VM's limited direct reclaim: kswapd alone may consider
		 * a zone balanced while its free CMA pages cannot serve this buffer.
		 * NORETRY avoids OOM escalation. Only speculative stack dumps are
		 * suppressed; recovered and final failed outcomes remain observable. */
		buffer->pages[buffer->count] = alloc_page(GFP_HIGHUSER | __GFP_ZERO |
			__GFP_NORETRY | __GFP_NOWARN);
		if (!buffer->pages[buffer->count])
			goto recover;
		++buffer->count;
		if (recovering && ktime_get_ns() >= deadline) {
			reason = "deadline";
			goto out;
		}
	}
	if (fatal_signal_pending(current)) {
		ret = -EINTR;
		reason = "cancelled";
		goto out;
	}
	ret = 0;
	goto out;
recover:
	progress = buffer->count;
	/* Return only this unexported transaction's pages. Never reclaim a live
	 * DMA-BUF, scanout, attachment or somebody else's allocation. */
	free_pages_owned(buffer);
	if (!recovering) {
		atomic_long_inc(&recovery_requests);
		started = ktime_get_ns();
		deadline = started + PEN_HEAP_RECOVERY_BUDGET_MS * NSEC_PER_MSEC;
		if (!mutex_trylock(&recovery_lock)) {
			atomic_long_inc(&recovery_busy);
			reason = "recovery-busy";
			goto out;
		}
		recovering = true;
	}
	now = ktime_get_ns();
	if (now >= deadline) {
		reason = "deadline";
		goto out;
	}
	if (retries >= PEN_HEAP_RECOVERY_RETRIES)
		goto out;
	wait_ms = PEN_HEAP_RECOVERY_WAIT_MS << retries;
	if (wait_ms * NSEC_PER_MSEC >= deadline - now) {
		reason = "deadline";
		goto out;
	}
	++retries;
	atomic_long_inc(&recovery_retries);
	/* One owner, bounded killable waits, and a monotonic deadline shared by
	 * the whole buffer rather than renewed for each missing page. */
	schedule_timeout_killable(msecs_to_jiffies(wait_ms));
	goto again;
out:
	if (recovering)
		mutex_unlock(&recovery_lock);
	if (started) {
		unsigned long elapsed_us = (ktime_get_ns() - started) / 1000;

		if (!ret) {
			atomic_long_inc(&recovery_successes);
			pr_info_ratelimited("pen-system-heap page-recovery recovered bytes=%lu retries=%u elapsed_us=%lu\n",
				buffer->len, retries, elapsed_us);
		} else if (ret == -EINTR) {
			atomic_long_inc(&recovery_cancelled);
		} else {
			atomic_long_inc(&recovery_failures);
			if (!strcmp(reason, "deadline"))
				atomic_long_inc(&recovery_deadlines);
			pr_warn_ratelimited("pen-system-heap page-recovery failed bytes=%lu pages=%lu retries=%u elapsed_us=%lu reason=%s\n",
				buffer->len, progress, retries, elapsed_us, reason);
		}
	}
	return ret;
}

static struct dma_buf *allocate(unsigned long len, unsigned int flags)
{
	DEFINE_DMA_BUF_EXPORT_INFO(info);
	struct pen_heap_buffer *buffer;
	struct dma_buf *dmabuf;
	unsigned long count = len >> PAGE_SHIFT;
	int ret = -ENOMEM;

	if (!charge(len))
		return ERR_PTR(-ENOMEM);
	buffer = kzalloc(sizeof(*buffer), GFP_KERNEL);
	if (!buffer) {
		atomic_long_sub(len, &charged_bytes);
		return ERR_PTR(-ENOMEM);
	}
	buffer->len = len;
	mutex_init(&buffer->lock);
	INIT_LIST_HEAD(&buffer->attachments);
	buffer->pages = kvmalloc_array(count, sizeof(*buffer->pages), GFP_KERNEL);
	if (!buffer->pages)
		goto fail;
	ret = allocate_pages(buffer);
	if (ret)
		goto fail;
	info.exp_name = "pen-system-heap";
	info.ops = &pen_ops;
	info.size = len;
	info.flags = flags;
	info.priv = buffer;
	dmabuf = dma_buf_export(&info);
	if (IS_ERR(dmabuf)) {
		ret = PTR_ERR(dmabuf);
		goto fail;
	}
	return dmabuf;
fail:
	free_buffer(buffer);
	return ERR_PTR(ret);
}

static long pen_ioctl(struct file *file, unsigned int command, unsigned long arg)
{
	struct dma_heap_allocation_data request;
	struct dma_buf *dmabuf;
	unsigned long len;
	int fd;

	if (command != DMA_HEAP_IOCTL_ALLOC)
		return -ENOTTY;
	if (copy_from_user(&request, (void __user *)arg, sizeof(request)))
		return -EFAULT;
	len = pen_heap_aligned_size(request.len, PAGE_SIZE);
	if (!len || request.fd || request.heap_flags ||
	    request.fd_flags & ~(O_CLOEXEC | O_ACCMODE) ||
	    (request.fd_flags & O_ACCMODE) == O_ACCMODE)
		return -EINVAL;
	fd = get_unused_fd_flags(request.fd_flags);
	if (fd < 0)
		return fd;
	dmabuf = allocate(len, request.fd_flags);
	if (IS_ERR(dmabuf)) {
		put_unused_fd(fd);
		return PTR_ERR(dmabuf);
	}
	request.fd = fd;
	/* Publish only after a successful copy; EFAULT cannot leak an installed fd. */
	if (copy_to_user((void __user *)arg, &request, sizeof(request))) {
		dma_buf_put(dmabuf);
		put_unused_fd(fd);
		return -EFAULT;
	}
	fd_install(fd, dmabuf->file);
	return 0;
}

#endif
