/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <errno.h>
#include <limits.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

#define ERR_PTR(code) ((void *)(intptr_t)(code))
#define DMA_ATTR_SKIP_CPU_SYNC 1UL
#define WARN_ON(value) ((value) ? (++warnings, 1) : 0)
enum dma_data_direction { DMA_BIDIRECTIONAL, DMA_TO_DEVICE, DMA_FROM_DEVICE, DMA_NONE };
struct mutex { int locked; };
struct page { int id; };
struct device { int id; };
struct sg_table { void *sgl; unsigned int nents, orig_nents; };
struct pen_heap_buffer { struct page **pages; unsigned long count; struct mutex lock; };
struct dma_buf { struct pen_heap_buffer *priv; };
struct pen_heap_attachment {
    struct sg_table table;
    struct device *dev;
    enum dma_data_direction direction;
    unsigned long attrs;
    unsigned int maps;
};
struct dma_buf_attachment { struct dma_buf *dmabuf; struct pen_heap_attachment *priv;
                            struct device *dev; unsigned long dma_map_attrs; };
static int warnings, maps, unmaps, map_result = 2, kmaps, kunmaps;
static void mutex_lock(struct mutex *m) { assert(!m->locked); m->locked = 1; }
static void mutex_unlock(struct mutex *m) { assert(m->locked); m->locked = 0; }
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
#include "pen_heap_mapping_actual.inc"

int main(void)
{
    struct page page = {1}, *pages[] = {&page};
    struct pen_heap_buffer buffer = {.pages = pages, .count = 1};
    struct dma_buf dmabuf = {.priv = &buffer};
    struct device dev = {1};
    struct pen_heap_attachment owned = {.table = {&page, 4, 4}, .dev = &dev};
    struct dma_buf_attachment at = {&dmabuf, &owned, &dev, DMA_ATTR_SKIP_CPU_SYNC};
    assert(pen_map(&at, DMA_NONE) == ERR_PTR(-EINVAL) && !maps);
    assert(pen_map(&at, DMA_TO_DEVICE) == &owned.table);
    assert(maps == 1 && owned.maps == 1 && owned.table.nents == 2);
    assert(pen_map(&at, DMA_TO_DEVICE) == &owned.table && owned.maps == 2 && maps == 1);
    assert(pen_map(&at, DMA_FROM_DEVICE) == ERR_PTR(-EBUSY) && owned.maps == 2);
    pen_unmap(&at, &owned.table, DMA_FROM_DEVICE);
    assert(warnings == 1 && owned.maps == 2 && !unmaps);
    struct sg_table wrong = {0};
    pen_unmap(&at, &wrong, DMA_TO_DEVICE);
    assert(warnings == 2 && owned.maps == 2 && !unmaps);
    pen_unmap(&at, &owned.table, DMA_TO_DEVICE);
    assert(owned.maps == 1 && !unmaps);
    pen_unmap(&at, &owned.table, DMA_TO_DEVICE);
    assert(!owned.maps && unmaps == 1 && owned.table.nents == 4);
    pen_unmap(&at, &owned.table, DMA_TO_DEVICE);
    assert(warnings == 3 && !owned.maps && unmaps == 1);
    map_result = 0;
    assert(pen_map(&at, DMA_FROM_DEVICE) == ERR_PTR(-ENOMEM) && !owned.maps);
    map_result = 1;
    assert(pen_map(&at, DMA_FROM_DEVICE) == &owned.table && owned.maps == 1);
    owned.maps = UINT_MAX;
    assert(pen_map(&at, DMA_FROM_DEVICE) == ERR_PTR(-EBUSY) && owned.maps == UINT_MAX);
    owned.maps = 1;
    pen_unmap(&at, &owned.table, DMA_FROM_DEVICE);
    assert(unmaps == 2 && !owned.maps && !buffer.lock.locked);
    assert(pen_kmap(&dmabuf, 0) == &page && kmaps == 1);
    assert(pen_kmap(&dmabuf, 1) == NULL && kmaps == 1);
    pen_kunmap(&dmabuf, 0, &page);
    assert(kunmaps == 1);
    pen_kunmap(&dmabuf, 1, NULL);
    assert(kunmaps == 1 && warnings == 4);
    puts("legacy SG references, cache-sync attributes and page bounds passed");
    return 0;
}
