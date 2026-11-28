/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_HEAP_LIMITS_H
#define PEN_HEAP_LIMITS_H

#define PEN_HEAP_BUFFER_LIMIT (64UL * 1024 * 1024)
#define PEN_HEAP_TOTAL_LIMIT (128UL * 1024 * 1024)
#define PEN_HEAP_RECOVERY_RETRIES 3
#define PEN_HEAP_RECOVERY_WAIT_MS 4
#define PEN_HEAP_RECOVERY_BUDGET_MS 64

static inline unsigned long pen_heap_aligned_size(unsigned long long bytes,
						 unsigned long page_size)
{
	if (!page_size || page_size > PEN_HEAP_BUFFER_LIMIT ||
	    (page_size & (page_size - 1)) || !bytes ||
	    bytes > PEN_HEAP_BUFFER_LIMIT)
		return 0;
	return ((unsigned long)bytes + page_size - 1) & ~(page_size - 1);
}

static inline int pen_heap_can_charge(unsigned long used, unsigned long bytes)
{
	return bytes && bytes <= PEN_HEAP_BUFFER_LIMIT &&
		used <= PEN_HEAP_TOTAL_LIMIT &&
		bytes <= PEN_HEAP_TOTAL_LIMIT - used;
}

#endif
