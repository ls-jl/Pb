// SPDX-License-Identifier: GPL-2.0-only
/*
 * Experimental removable cached system DMA heap for measured 4.19 kernels.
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
#include <linux/ktime.h>
#include <linux/miscdevice.h>
#include <linux/mm.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/sched/signal.h>
#include <linux/sched.h>
#include <linux/scatterlist.h>
#include <linux/slab.h>
#include <linux/uaccess.h>
#include <linux/vmalloc.h>
#include <linux/version.h>
#include "pen_dma_heap_uapi.h"

#include "../pen_heap_limits.h"

#if LINUX_VERSION_CODE != KERNEL_VERSION(4, 19, 161)
#error This isolated allocator requires separately measured 4.19.161 ABI evidence
#endif

#if IS_ENABLED(CONFIG_DMABUF_HEAPS)
#error This experiment must not replace an enabled kernel DMA-heap core
#endif

struct pen_heap_attachment {
	struct list_head link;
	struct sg_table table;
	struct device *dev;
	enum dma_data_direction direction;
	unsigned long attrs;
	unsigned int maps;
};

#include "../pen_heap_buffer.h"

static struct sg_table *pen_map(struct dma_buf_attachment *at,
				     enum dma_data_direction direction)
{
	struct pen_heap_buffer *buffer = at->dmabuf->priv;
	struct pen_heap_attachment *a = at->priv;
	int ret;

	if (direction == DMA_NONE)
		return ERR_PTR(-EINVAL);
	mutex_lock(&buffer->lock);
	if (a->maps) {
		if (a->direction != direction || a->maps == UINT_MAX) {
			mutex_unlock(&buffer->lock);
			return ERR_PTR(-EBUSY);
		}
		++a->maps;
		mutex_unlock(&buffer->lock);
		return &a->table;
	}
	/* Cached zeroed pages must be flushed even if an importer asks to skip. */
	a->attrs = at->dma_map_attrs & ~DMA_ATTR_SKIP_CPU_SYNC;
	ret = dma_map_sg_attrs(at->dev, a->table.sgl, a->table.orig_nents,
			       direction, a->attrs);
	if (ret > 0) {
		a->table.nents = ret;
		a->maps = 1;
		a->direction = direction;
	}
	mutex_unlock(&buffer->lock);
	return ret > 0 ? &a->table : ERR_PTR(-ENOMEM);
}

static void pen_unmap(struct dma_buf_attachment *at, struct sg_table *table,
			 enum dma_data_direction direction)
{
	struct pen_heap_buffer *buffer = at->dmabuf->priv;
	struct pen_heap_attachment *a = at->priv;

	mutex_lock(&buffer->lock);
	if (!WARN_ON(table != &a->table || !a->maps || direction != a->direction) &&
	    !--a->maps) {
		dma_unmap_sg_attrs(at->dev, table->sgl, table->orig_nents,
				 direction, a->attrs);
		table->nents = table->orig_nents;
	}
	mutex_unlock(&buffer->lock);
}

static void pen_detach(struct dma_buf *dmabuf, struct dma_buf_attachment *at)
{
	struct pen_heap_buffer *buffer = dmabuf->priv;
	struct pen_heap_attachment *a = at->priv;

	mutex_lock(&buffer->lock);
	/* Unlike 5.10, this core does not cache exporter mappings for us. */
	if (WARN_ON(a->maps)) {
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
		if (a->maps)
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
		if (a->maps)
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
		address = NULL;
		goto out;
	}
	if (!buffer->vaddr)
		buffer->vaddr = vmap(buffer->pages, buffer->count, VM_MAP, PAGE_KERNEL);
	address = buffer->vaddr;
	if (address)
		++buffer->vmaps;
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

static void *pen_kmap(struct dma_buf *dmabuf, unsigned long index)
{
	struct pen_heap_buffer *buffer = dmabuf->priv;

	return index < buffer->count ? kmap(buffer->pages[index]) : NULL;
}

static void pen_kunmap(struct dma_buf *dmabuf, unsigned long index, void *address)
{
	struct pen_heap_buffer *buffer = dmabuf->priv;

	if (!WARN_ON(index >= buffer->count))
		kunmap(buffer->pages[index]);
}

static const struct dma_buf_ops pen_ops = {
	.attach = pen_attach,
	.detach = pen_detach,
	.map_dma_buf = pen_map,
	.unmap_dma_buf = pen_unmap,
	.begin_cpu_access = pen_begin_cpu,
	.begin_cpu_access_partial = pen_begin_partial,
	.end_cpu_access = pen_end_cpu,
	.end_cpu_access_partial = pen_end_partial,
	.map = pen_kmap,
	.unmap = pen_kunmap,
	.mmap = pen_mmap,
	.vmap = pen_vmap,
	.vunmap = pen_vunmap,
	.release = pen_release,
};

#include "../pen_heap_alloc.h"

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
	.name = "pen-system-heap419",
	.nodename = "dma_heap/system",
	.fops = &pen_fops,
	.mode = 0600,
};

static int __init pen_init(void)
{
	BUILD_BUG_ON(offsetof(struct dma_buf_ops, begin_cpu_access) != 40);
	BUILD_BUG_ON(offsetof(struct dma_buf_ops, begin_cpu_access_partial) != 56);
	BUILD_BUG_ON(offsetof(struct dma_buf_ops, end_cpu_access) != 64);
	BUILD_BUG_ON(offsetof(struct dma_buf_ops, end_cpu_access_partial) != 80);
	BUILD_BUG_ON(offsetof(struct dma_buf_ops, map) != 88);
	BUILD_BUG_ON(offsetof(struct dma_buf_ops, mmap) != 104);
	BUILD_BUG_ON(offsetof(struct dma_buf_ops, vmap) != 112);
	BUILD_BUG_ON(offsetof(struct dma_buf_ops, vunmap) != 120);
	BUILD_BUG_ON(offsetof(struct dma_buf, priv) != 184);
	BUILD_BUG_ON(offsetof(struct dma_buf, resv) != 192);
	BUILD_BUG_ON(sizeof(struct mutex) != 56);
	BUILD_BUG_ON(sizeof(struct module) != 896);
	BUILD_BUG_ON(sizeof(struct file_operations) != 288);
	BUILD_BUG_ON(sizeof(struct device) != 1040);
	BUILD_BUG_ON(sizeof(struct page) != 64);
	BUILD_BUG_ON(sizeof(struct scatterlist) != 32);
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
