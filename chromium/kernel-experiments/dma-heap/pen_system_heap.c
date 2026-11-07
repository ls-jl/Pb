// SPDX-License-Identifier: GPL-2.0-only
/*
 * Experimental removable cached system DMA heap for matching 5.10 kernels.
 * DMA mapping/CPU-access design follows drivers/dma-buf/heaps/system_heap.c:
 * Copyright (C) 2011 Google, Inc.
 * Copyright (C) 2019, 2020 Linaro Ltd.
 * Portions based on Andrew Davis' SRAM heap, Copyright (C) 2019 Texas
 * Instruments Incorporated - http://www.ti.com/, Andrew F. Davis <afd@ti.com>.
 * No page pool, deferred worker, uncached alias or physical-address API.
 */
#include <linux/dma-buf.h>
#include <linux/dma-mapping.h>
#include <linux/device.h>
#include <linux/file.h>
#include <linux/highmem.h>
#include <linux/miscdevice.h>
#include <linux/mm.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/sched/signal.h>
#include <linux/scatterlist.h>
#include <linux/slab.h>
#include <linux/uaccess.h>
#include <linux/vmalloc.h>
#include <uapi/linux/dma-heap.h>

#include "pen_heap_limits.h"

#if IS_ENABLED(CONFIG_DMABUF_HEAPS)
#error This experiment must not replace an enabled kernel DMA-heap core
#endif

struct pen_heap_buffer {
	struct page **pages;
	unsigned long count, len;
	struct mutex lock;
	struct list_head attachments;
	void *vaddr;
	unsigned int vmaps;
};

struct pen_heap_attachment {
	struct list_head link;
	struct sg_table table;
	struct device *dev;
	enum dma_data_direction direction;
	unsigned long attrs;
	bool mapped;
};

static atomic_long_t charged_bytes = ATOMIC_LONG_INIT(0);

static int charged_show(char *text, const struct kernel_param *parameter)
{
	return scnprintf(text, PAGE_SIZE, "%ld\n", atomic_long_read(&charged_bytes));
}

static const struct kernel_param_ops charged_ops = { .get = charged_show };
module_param_cb(allocated_bytes, &charged_ops, NULL, 0444);
MODULE_PARM_DESC(allocated_bytes, "Live/quarantined buffer bytes; zero is required before unload");

static bool charge(unsigned long len)
{
	long old = atomic_long_read(&charged_bytes), observed;

	for (;;) {
		if (old < 0 || !pen_heap_can_charge(old, len))
			return false;
		observed = atomic_long_cmpxchg(&charged_bytes, old, old + len);
		if (observed == old)
			return true;
		old = observed;
	}
}

static int pen_attach(struct dma_buf *dmabuf, struct dma_buf_attachment *at)
{
	struct pen_heap_buffer *buffer = dmabuf->priv;
	struct pen_heap_attachment *a;
	int ret;

	a = kzalloc(sizeof(*a), GFP_KERNEL);
	if (!a)
		return -ENOMEM;
	ret = sg_alloc_table_from_pages(&a->table, buffer->pages, buffer->count,
					0, buffer->len, GFP_KERNEL);
	if (ret) {
		kfree(a);
		return ret;
	}
	a->dev = get_device(at->dev);
	if (!a->dev) {
		sg_free_table(&a->table);
		kfree(a);
		return -ENODEV;
	}
	mutex_lock(&buffer->lock);
	list_add_tail(&a->link, &buffer->attachments);
	mutex_unlock(&buffer->lock);
	at->priv = a;
	return 0;
}

static struct sg_table *pen_map(struct dma_buf_attachment *at,
				     enum dma_data_direction direction)
{
	struct pen_heap_buffer *buffer = at->dmabuf->priv;
	struct pen_heap_attachment *a = at->priv;
	int ret;

	if (direction == DMA_NONE)
		return ERR_PTR(-EINVAL);
	mutex_lock(&buffer->lock);
	if (WARN_ON(a->mapped)) {
		mutex_unlock(&buffer->lock);
		return ERR_PTR(-EBUSY);
	}
	/* Cached zeroed pages must be flushed even if an importer asks to skip. */
	a->attrs = at->dma_map_attrs & ~DMA_ATTR_SKIP_CPU_SYNC;
	ret = dma_map_sgtable(at->dev, &a->table, direction, a->attrs);
	if (!ret) {
		a->mapped = true;
		a->direction = direction;
	}
	mutex_unlock(&buffer->lock);
	return ret ? ERR_PTR(ret) : &a->table;
}

static void pen_unmap(struct dma_buf_attachment *at, struct sg_table *table,
			 enum dma_data_direction direction)
{
	struct pen_heap_buffer *buffer = at->dmabuf->priv;
	struct pen_heap_attachment *a = at->priv;

	mutex_lock(&buffer->lock);
	if (!WARN_ON(table != &a->table || !a->mapped || direction != a->direction)) {
		dma_unmap_sgtable(at->dev, table, direction, a->attrs);
		a->mapped = false;
	}
	mutex_unlock(&buffer->lock);
}

static void pen_detach(struct dma_buf *dmabuf, struct dma_buf_attachment *at)
{
	struct pen_heap_buffer *buffer = dmabuf->priv;
	struct pen_heap_attachment *a = at->priv;

	mutex_lock(&buffer->lock);
	/* The DMA-BUF core retires its cached mapping before calling detach. */
	if (WARN_ON(a->mapped)) {
		mutex_unlock(&buffer->lock);
		return;
	}
	list_del(&a->link);
	mutex_unlock(&buffer->lock);
	sg_free_table(&a->table);
	put_device(a->dev);
	kfree(a);
	at->priv = NULL;
}

static int pen_begin_cpu(struct dma_buf *dmabuf, enum dma_data_direction direction)
{
	struct pen_heap_buffer *buffer = dmabuf->priv;
	struct pen_heap_attachment *a;

	mutex_lock(&buffer->lock);
	if (buffer->vaddr)
		invalidate_kernel_vmap_range(buffer->vaddr, buffer->len);
	list_for_each_entry(a, &buffer->attachments, link)
		if (a->mapped)
			dma_sync_sg_for_cpu(a->dev, a->table.sgl,
					    a->table.orig_nents, a->direction);
	mutex_unlock(&buffer->lock);
	return 0;
}

static int pen_end_cpu(struct dma_buf *dmabuf, enum dma_data_direction direction)
{
	struct pen_heap_buffer *buffer = dmabuf->priv;
	struct pen_heap_attachment *a;

	mutex_lock(&buffer->lock);
	if (buffer->vaddr)
		flush_kernel_vmap_range(buffer->vaddr, buffer->len);
	list_for_each_entry(a, &buffer->attachments, link)
		if (a->mapped)
			dma_sync_sg_for_device(a->dev, a->table.sgl,
					       a->table.orig_nents, a->direction);
	mutex_unlock(&buffer->lock);
	return 0;
}

static int pen_begin_partial(struct dma_buf *dmabuf, enum dma_data_direction direction,
			     unsigned int offset, unsigned int len)
{
	if (offset > dmabuf->size || len > dmabuf->size - offset)
		return -EINVAL;
	return len ? pen_begin_cpu(dmabuf, direction) : 0;
}

static int pen_end_partial(struct dma_buf *dmabuf, enum dma_data_direction direction,
			   unsigned int offset, unsigned int len)
{
	if (offset > dmabuf->size || len > dmabuf->size - offset)
		return -EINVAL;
	return len ? pen_end_cpu(dmabuf, direction) : 0;
}

static int pen_mmap(struct dma_buf *dmabuf, struct vm_area_struct *vma)
{
	struct pen_heap_buffer *buffer = dmabuf->priv;
	unsigned long index = vma->vm_pgoff, address = vma->vm_start;
	int ret;

	if (!(vma->vm_flags & VM_SHARED) || index >= buffer->count ||
	    (vma->vm_end - address) >> PAGE_SHIFT > buffer->count - index)
		return -EINVAL;
	vma->vm_flags |= VM_DONTEXPAND | VM_DONTDUMP;
	for (; address < vma->vm_end; address += PAGE_SIZE, ++index) {
		ret = remap_pfn_range(vma, address, page_to_pfn(buffer->pages[index]),
				      PAGE_SIZE, vma->vm_page_prot);
		if (ret)
			return ret;
	}
	return 0;
}

static void *pen_vmap(struct dma_buf *dmabuf)
{
	struct pen_heap_buffer *buffer = dmabuf->priv;
	void *address;

	mutex_lock(&buffer->lock);
	if (buffer->vmaps == UINT_MAX) {
		address = ERR_PTR(-EOVERFLOW);
		goto out;
	}
	if (!buffer->vaddr)
		buffer->vaddr = vmap(buffer->pages, buffer->count, VM_MAP, PAGE_KERNEL);
	address = buffer->vaddr;
	if (address)
		++buffer->vmaps;
	else
		address = ERR_PTR(-ENOMEM);
out:
	mutex_unlock(&buffer->lock);
	return address;
}

static void pen_vunmap(struct dma_buf *dmabuf, void *address)
{
	struct pen_heap_buffer *buffer = dmabuf->priv;

	mutex_lock(&buffer->lock);
	if (!WARN_ON(!buffer->vmaps || address != buffer->vaddr) && !--buffer->vmaps) {
		vunmap(buffer->vaddr);
		buffer->vaddr = NULL;
	}
	mutex_unlock(&buffer->lock);
}

static void free_buffer(struct pen_heap_buffer *buffer)
{
	unsigned long i;

	for (i = 0; i < buffer->count; ++i)
		__free_page(buffer->pages[i]);
	kvfree(buffer->pages);
	atomic_long_sub(buffer->len, &charged_bytes);
	kfree(buffer);
}

static void pen_release(struct dma_buf *dmabuf)
{
	struct pen_heap_buffer *buffer = dmabuf->priv;

	/* Unknown consumers must not turn a bad lifetime into a DMA use-after-free. */
	if (WARN_ON(!list_empty(&buffer->attachments) || buffer->vmaps)) {
		__module_get(THIS_MODULE);
		return;
	}
	free_buffer(buffer);
}

static const struct dma_buf_ops pen_ops = {
	.cache_sgt_mapping = true,
	.attach = pen_attach,
	.detach = pen_detach,
	.map_dma_buf = pen_map,
	.unmap_dma_buf = pen_unmap,
	.begin_cpu_access = pen_begin_cpu,
	.begin_cpu_access_partial = pen_begin_partial,
	.end_cpu_access = pen_end_cpu,
	.end_cpu_access_partial = pen_end_partial,
	.mmap = pen_mmap,
	.vmap = pen_vmap,
	.vunmap = pen_vunmap,
	.release = pen_release,
};

static struct dma_buf *allocate(unsigned long len, unsigned int flags)
{
	DEFINE_DMA_BUF_EXPORT_INFO(info);
	struct pen_heap_buffer *buffer;
	struct dma_buf *dmabuf;
	unsigned long count = len >> PAGE_SHIFT, i;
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
	for (i = 0; i < count; ++i) {
		if (fatal_signal_pending(current)) {
			ret = -EINTR;
			goto fail;
		}
		buffer->pages[i] = alloc_page(GFP_HIGHUSER | __GFP_ZERO | __GFP_NORETRY);
		if (!buffer->pages[i])
			goto fail;
		++buffer->count;
	}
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

static const struct file_operations pen_fops = {
	.owner = THIS_MODULE,
	.unlocked_ioctl = pen_ioctl,
#ifdef CONFIG_COMPAT
	.compat_ioctl = pen_ioctl,
#endif
	.llseek = no_llseek,
};

static struct miscdevice pen_device = {
	.minor = MISC_DYNAMIC_MINOR,
	.name = "pen-system-heap",
	.nodename = "dma_heap/system",
	.fops = &pen_fops,
	.mode = 0600,
};

static int __init pen_init(void)
{
	BUILD_BUG_ON(offsetof(struct dma_buf_ops, begin_cpu_access) != 64);
	BUILD_BUG_ON(offsetof(struct dma_buf_ops, begin_cpu_access_partial) != 72);
	BUILD_BUG_ON(offsetof(struct dma_buf_ops, end_cpu_access) != 80);
	BUILD_BUG_ON(offsetof(struct dma_buf_ops, end_cpu_access_partial) != 88);
	BUILD_BUG_ON(offsetof(struct dma_buf_ops, mmap) != 96);
	BUILD_BUG_ON(offsetof(struct dma_buf_ops, vmap) != 104);
	BUILD_BUG_ON(offsetof(struct dma_buf_ops, vunmap) != 112);
	BUILD_BUG_ON(offsetof(struct dma_buf, priv) != 136);
	BUILD_BUG_ON(offsetof(struct dma_buf, resv) != 144);
	return misc_register(&pen_device);
}

static void __exit pen_exit(void)
{
	/* fops.owner and every exported DMA-BUF pin this module until final release. */
	WARN_ON(atomic_long_read(&charged_bytes));
	misc_deregister(&pen_device);
}

module_init(pen_init);
module_exit(pen_exit);
MODULE_LICENSE("GPL v2");
MODULE_DESCRIPTION("Experimental removable cached system DMA heap; not production approved");
