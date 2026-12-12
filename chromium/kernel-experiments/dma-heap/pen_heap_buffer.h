// SPDX-License-Identifier: GPL-2.0-only
/*
 * Shared buffer ownership and accounting. The exporter defines its attachment first.
 * DMA mapping/CPU-access design follows drivers/dma-buf/heaps/system_heap.c:
 * Copyright (C) 2011 Google, Inc.
 * Copyright (C) 2019, 2020 Linaro Ltd.
 * Portions based on Andrew Davis' SRAM heap, Copyright (C) 2019 Texas
 * Instruments Incorporated - http://www.ti.com/, Andrew F. Davis <afd@ti.com>.
 * No page pool, deferred worker, uncached alias or physical-address API.
 */
#ifndef PEN_HEAP_BUFFER_H
#define PEN_HEAP_BUFFER_H

struct pen_heap_buffer {
	struct page **pages;
	unsigned long count, len;
	struct mutex lock;
	struct list_head attachments;
	void *vaddr;
	unsigned int vmaps;
};

static atomic_long_t charged_bytes = ATOMIC_LONG_INIT(0);
static DEFINE_MUTEX(recovery_lock);
static atomic_long_t recovery_requests = ATOMIC_LONG_INIT(0);
static atomic_long_t recovery_retries = ATOMIC_LONG_INIT(0);
static atomic_long_t recovery_successes = ATOMIC_LONG_INIT(0);
static atomic_long_t recovery_failures = ATOMIC_LONG_INIT(0);
static atomic_long_t recovery_cancelled = ATOMIC_LONG_INIT(0);
static atomic_long_t recovery_deadlines = ATOMIC_LONG_INIT(0);
static atomic_long_t recovery_busy = ATOMIC_LONG_INIT(0);

static int recovery_show(char *text, const struct kernel_param *parameter)
{
	return scnprintf(text, PAGE_SIZE,
		"requests=%ld retries=%ld recovered=%ld failed=%ld cancelled=%ld deadline=%ld busy=%ld\n",
		atomic_long_read(&recovery_requests), atomic_long_read(&recovery_retries),
		atomic_long_read(&recovery_successes), atomic_long_read(&recovery_failures),
		atomic_long_read(&recovery_cancelled), atomic_long_read(&recovery_deadlines),
		atomic_long_read(&recovery_busy));
}

static const struct kernel_param_ops recovery_ops = { .get = recovery_show };
module_param_cb(recovery_stats, &recovery_ops, NULL, 0444);
MODULE_PARM_DESC(recovery_stats, "Bounded page-recovery counters; snapshots may race with active requests");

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

static void free_pages_owned(struct pen_heap_buffer *buffer)
{
	unsigned long i;

	for (i = 0; i < buffer->count; ++i)
		__free_page(buffer->pages[i]);
	buffer->count = 0;
}

static void free_buffer(struct pen_heap_buffer *buffer)
{
	free_pages_owned(buffer);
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

#endif
