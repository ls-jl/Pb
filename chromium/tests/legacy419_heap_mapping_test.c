/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <errno.h>
#include <limits.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#define ERR_PTR(code) ((void *)(intptr_t)(code))
#define DMA_ATTR_SKIP_CPU_SYNC 1UL
#define WARN_ON(value) ((value) ? (++warnings, 1) : 0)
enum dma_data_direction { DMA_BIDIRECTIONAL, DMA_TO_DEVICE, DMA_FROM_DEVICE, DMA_NONE };
struct mutex { int locked; };
struct page { int id; };
struct device { int id; };
struct sg_table { void *sgl; unsigned int nents, orig_nents; };
struct list_head { struct list_head *next; };
struct dma_buf { struct pen_heap_buffer *priv; };
struct dma_buf_attachment { struct dma_buf *dmabuf; struct pen_heap_attachment *priv;
                            struct device *dev; unsigned long dma_map_attrs; };
static int warnings, maps, unmaps, tables, refs, allocations, alloc_fail, sg_error;
static void mutex_lock(struct mutex *m) { assert(!m->locked); m->locked = 1; }
static void mutex_unlock(struct mutex *m) { assert(m->locked); m->locked = 0; }
#define GFP_KERNEL 0
static void *kzalloc(size_t size, int flags)
{
    if (alloc_fail) return NULL;
    ++allocations;
    return calloc(1, size);
}
static void kfree(void *p) { assert(p && allocations == 1); --allocations; free(p); }
static int sg_alloc_table_from_pages(struct sg_table *table, struct page **pages,
                                    unsigned long count, unsigned long offset,
                                    unsigned long len, int flags)
{
    assert(pages && count == 4 && !offset && len == 4 * 4096);
    if (sg_error) return sg_error;
    *table = (struct sg_table){pages[0], 4, 4};
    ++tables;
    return 0;
}
static void sg_free_table(struct sg_table *table) { assert(table->sgl && tables == 1); --tables; }
static struct device *get_device(struct device *dev) { if (dev) ++refs; return dev; }
static void put_device(struct device *dev) { assert(dev && refs == 1); --refs; }
static void list_add_tail(struct list_head *link, struct list_head *head)
{
    assert(!head->next);
    head->next = link;
    link->next = head;
}
static void list_del(struct list_head *link)
{
    assert(link->next->next == link);
    link->next->next = NULL;
}
#ifdef PEN_LEGACY_HEAP419
static int map_result = 2, kmaps, kunmaps;
static int dma_map_sg_attrs(struct device *dev, void *sgl, unsigned int nents,
                          enum dma_data_direction direction, unsigned long attrs)
{
    assert(dev && sgl && nents == 4 && direction != DMA_NONE);
    assert(!(attrs & DMA_ATTR_SKIP_CPU_SYNC));
    ++maps;
    return map_result;
}
static void dma_unmap_sg_attrs(struct device *dev, void *sgl, unsigned int nents,
                             enum dma_data_direction direction, unsigned long attrs)
{
    assert(dev && sgl && nents == 4 && direction != DMA_NONE);
    assert(!(attrs & DMA_ATTR_SKIP_CPU_SYNC));
    ++unmaps;
}
static void *kmap(struct page *page) { ++kmaps; return page; }
static void kunmap(struct page *page) { assert(page); ++kunmaps; }
#else
static int map_result;
static int dma_map_sgtable(struct device *dev, struct sg_table *table,
                           enum dma_data_direction direction, unsigned long attrs)
{
    assert(dev && table->sgl && direction != DMA_NONE && !(attrs & DMA_ATTR_SKIP_CPU_SYNC));
    ++maps;
    return map_result;
}
static void dma_unmap_sgtable(struct device *dev, struct sg_table *table,
                             enum dma_data_direction direction, unsigned long attrs)
{
    assert(dev && table->sgl && direction == DMA_TO_DEVICE && !(attrs & DMA_ATTR_SKIP_CPU_SYNC));
    ++unmaps;
}
#endif
#include "pen_heap_mapping_actual.inc"

int main(void)
{
    struct page storage[4] = {0};
    struct page *pages[] = {&storage[0], &storage[1], &storage[2], &storage[3]};
    struct pen_heap_buffer buffer = {.pages = pages, .count = 4, .len = 4 * 4096};
    struct dma_buf dmabuf = {.priv = &buffer};
    struct device dev = {1};
    struct dma_buf_attachment at = {&dmabuf, NULL, NULL, DMA_ATTR_SKIP_CPU_SYNC};
    alloc_fail = 1;
    assert(pen_attach(&dmabuf, &at) == -ENOMEM && !at.priv);
    alloc_fail = 0;
    sg_error = -EIO;
    assert(pen_attach(&dmabuf, &at) == -EIO && !at.priv && !allocations);
    sg_error = 0;
    assert(pen_attach(&dmabuf, &at) == -ENODEV && !at.priv);
    assert(!allocations && !tables && !refs && !buffer.attachments.next);
    at.dev = &dev;
    assert(!pen_attach(&dmabuf, &at) && at.priv && at.priv->dev == &dev);
    assert(buffer.attachments.next == &at.priv->link && !buffer.lock.locked);
    struct pen_heap_attachment *owned = at.priv;
    assert(pen_map(&at, DMA_NONE) == ERR_PTR(-EINVAL) && !maps);
    assert(pen_map(&at, DMA_TO_DEVICE) == &owned->table);
    pen_detach(&dmabuf, &at);
    assert(warnings == 1 && at.priv == owned && buffer.attachments.next == &owned->link);
    assert(allocations == 1 && refs == 1 && tables == 1 && !buffer.lock.locked);
    warnings = 0;
#ifdef PEN_LEGACY_HEAP419
    assert(maps == 1 && owned->maps == 1 && owned->table.nents == 2);
    assert(pen_map(&at, DMA_TO_DEVICE) == &owned->table && owned->maps == 2 && maps == 1);
    assert(pen_map(&at, DMA_FROM_DEVICE) == ERR_PTR(-EBUSY) && owned->maps == 2);
    pen_unmap(&at, &owned->table, DMA_FROM_DEVICE);
    assert(warnings == 1 && owned->maps == 2 && !unmaps);
    struct sg_table wrong = {0};
    pen_unmap(&at, &wrong, DMA_TO_DEVICE);
    assert(warnings == 2 && owned->maps == 2 && !unmaps);
    pen_unmap(&at, &owned->table, DMA_TO_DEVICE);
    assert(owned->maps == 1 && !unmaps);
    pen_unmap(&at, &owned->table, DMA_TO_DEVICE);
    assert(!owned->maps && unmaps == 1 && owned->table.nents == 4);
    pen_unmap(&at, &owned->table, DMA_TO_DEVICE);
    assert(warnings == 3 && !owned->maps && unmaps == 1);
    map_result = 0;
    assert(pen_map(&at, DMA_FROM_DEVICE) == ERR_PTR(-ENOMEM) && !owned->maps);
    map_result = 1;
    assert(pen_map(&at, DMA_FROM_DEVICE) == &owned->table && owned->maps == 1);
    owned->maps = UINT_MAX;
    assert(pen_map(&at, DMA_FROM_DEVICE) == ERR_PTR(-EBUSY) && owned->maps == UINT_MAX);
    owned->maps = 1;
    pen_unmap(&at, &owned->table, DMA_FROM_DEVICE);
    assert(unmaps == 2 && !owned->maps && !buffer.lock.locked);
    assert(pen_kmap(&dmabuf, 3) == pages[3] && kmaps == 1);
    assert(pen_kmap(&dmabuf, 4) == NULL && kmaps == 1);
    pen_kunmap(&dmabuf, 3, pages[3]);
    assert(kunmaps == 1);
    pen_kunmap(&dmabuf, 4, NULL);
    assert(kunmaps == 1 && warnings == 4);
    puts("legacy SG references, cache-sync attributes and page bounds passed");
#else
    assert(maps == 1 && owned->mapped);
    assert(pen_map(&at, DMA_TO_DEVICE) == ERR_PTR(-EBUSY) && maps == 1);
    struct sg_table wrong = {0};
    pen_unmap(&at, &wrong, DMA_TO_DEVICE);
    pen_unmap(&at, &owned->table, DMA_FROM_DEVICE);
    assert(warnings == 3 && owned->mapped && !unmaps);
    pen_unmap(&at, &owned->table, DMA_TO_DEVICE);
    assert(!owned->mapped && unmaps == 1);
    pen_unmap(&at, &owned->table, DMA_TO_DEVICE);
    assert(warnings == 4 && unmaps == 1);
    map_result = -EIO;
    assert(pen_map(&at, DMA_FROM_DEVICE) == ERR_PTR(-EIO) && !owned->mapped);
#endif
    pen_detach(&dmabuf, &at);
    assert(!at.priv && !buffer.attachments.next && !buffer.lock.locked);
    assert(!allocations && !tables && !refs && warnings == 4);
    return 0;
}
