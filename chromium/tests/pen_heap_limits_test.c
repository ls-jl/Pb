/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <limits.h>
#include <stdint.h>
#define current kernel_current_macro_must_not_be_a_parameter()
#include "../kernel-experiments/dma-heap/pen_heap_limits.h"
#undef current

int main(void)
{
	unsigned long current = 0;
	const unsigned long page = 4096;

	assert(!pen_heap_aligned_size(0, page));
	assert(pen_heap_aligned_size(1, page) == page);
	assert(pen_heap_aligned_size(page, page) == page);
	assert(pen_heap_aligned_size(page + 1, page) == 2 * page);
	assert(pen_heap_aligned_size(PEN_HEAP_BUFFER_LIMIT, page) == PEN_HEAP_BUFFER_LIMIT);
	assert(!pen_heap_aligned_size(PEN_HEAP_BUFFER_LIMIT + 1, page));
	assert(!pen_heap_aligned_size(UINT64_MAX, page));
	assert(!pen_heap_aligned_size(UINT64_MAX - page, page));
	assert(!pen_heap_aligned_size(1, 0));
	assert(!pen_heap_aligned_size(1, 3));
	assert(!pen_heap_aligned_size(1, 1UL << (sizeof(unsigned long) * CHAR_BIT - 1)));
	assert(!pen_heap_can_charge(ULONG_MAX, page));
	assert(!pen_heap_can_charge(0, 0));
	assert(!pen_heap_can_charge(0, PEN_HEAP_BUFFER_LIMIT + 1));
	assert(!pen_heap_can_charge(PEN_HEAP_TOTAL_LIMIT + 1, page));
	assert(pen_heap_can_charge(PEN_HEAP_TOTAL_LIMIT - page, page));
	assert(!pen_heap_can_charge(PEN_HEAP_TOTAL_LIMIT - page, page + 1));
	for (unsigned long i = 0; i < PEN_HEAP_TOTAL_LIMIT / page; ++i) {
		assert(pen_heap_can_charge(current, page));
		current += page;
	}
	assert(current == PEN_HEAP_TOTAL_LIMIT && !pen_heap_can_charge(current, page));
	while (current) {
		current -= page;
		assert(pen_heap_can_charge(current, page));
	}
	return 0;
}
