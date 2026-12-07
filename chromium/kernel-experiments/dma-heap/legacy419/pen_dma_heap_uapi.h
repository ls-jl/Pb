/* SPDX-License-Identifier: GPL-2.0 WITH Linux-syscall-note */
/* Linux DMA heap allocation ABI, absent from this 4.19 header set. */
#ifndef PEN_LEGACY_DMA_HEAP_UAPI_H
#define PEN_LEGACY_DMA_HEAP_UAPI_H
#include <linux/ioctl.h>
#include <linux/types.h>

struct dma_heap_allocation_data {
	__u64 len;
	__u32 fd;
	__u32 fd_flags;
	__u64 heap_flags;
};

#define DMA_HEAP_VALID_FD_FLAGS (O_CLOEXEC | O_ACCMODE)
#define DMA_HEAP_VALID_HEAP_FLAGS 0
#define DMA_HEAP_IOCTL_ALLOC _IOWR('H', 0x0, struct dma_heap_allocation_data)
#endif
