/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_MALI_FENCE_H
#define PEN_MALI_FENCE_H
#include <linux/dma-fence.h>
#include <linux/rcupdate.h>

/* The ARM64 release trampoline subtracts exactly16. alloc() asserts both sizes
 * against the actual configured headers; no inferred stock offset is used.
 */
struct pen_mali_owned_fence {
	struct rcu_head retire;
	struct dma_fence fence;
};
struct dma_fence *pen_mali_fence_alloc(void);
void pen_mali_fence_free_rcu(struct rcu_head *head);
void pen_mali_fence_release(struct dma_fence *fence);
#endif
