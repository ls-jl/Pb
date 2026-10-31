// SPDX-License-Identifier: GPL-2.0-only
/* Output fences outlive their device/stream FD and may retire on another CPU. */
#include <linux/module.h>
#include <linux/slab.h>
#include <linux/build_bug.h>
#include "pen_mali_fence.h"

struct dma_fence *pen_mali_fence_alloc(void)
{
	struct pen_mali_owned_fence *owned;
	struct module *owner = THIS_MODULE;

	BUILD_BUG_ON(sizeof(struct rcu_head) != 16);
	BUILD_BUG_ON(offsetof(struct pen_mali_owned_fence, fence) != 16);
	if ((owner && READ_ONCE(owner->state) != MODULE_STATE_LIVE) ||
	    !try_module_get(owner))
		return NULL;
	owned = kzalloc(sizeof(*owned), GFP_KERNEL);
	if (!owned) {
		/* The allocating ioctl still owns its ordinary file/module reference. */
		module_put(THIS_MODULE);
		return NULL;
	}
	return &owned->fence;
}

void pen_mali_fence_free_rcu(struct rcu_head *head)
{
	struct pen_mali_owned_fence *owned = container_of(head, struct pen_mali_owned_fence, retire);

	kfree(owned);
	/* Module exit must join this callback before unmapping the driver text. */
	module_put(THIS_MODULE);
}
