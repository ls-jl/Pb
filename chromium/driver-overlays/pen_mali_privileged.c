// SPDX-License-Identifier: GPL-2.0-only
#include <mali_kbase.h>
#include "pen_mali_privileged.h"

void pen_mali_privileged_wake_failed(struct kbase_device *kbdev)
{
	struct kbase_context *kctx;

	if (atomic_read(&kbdev->hwaccess.backend.reset_gpu) != KBASE_RESET_GPU_FAILED)
		return;
	mutex_lock(&kbdev->kctx_list_lock);
	list_for_each_entry(kctx, &kbdev->pen_contexts, pen_context_link) {
		/* Unpublished contexts have no scheduler waiter yet; closing ones
		 * may have destroyed their waitqueue. List lock owns this lifetime.
		 */
		if (kctx->pen_fatal_ready && !kctx->pen_fatal_closing)
			wake_up_all(&kctx->jctx.sched_info.ctx.is_scheduled_wait);
	}
	mutex_unlock(&kbdev->kctx_list_lock);
}

int pen_mali_privileged_retire(struct kbase_context *kctx)
{
	struct kbase_device *kbdev = kctx->kbdev;
	unsigned long flags;
	bool stopped;

	spin_lock_irqsave(&kbdev->hwaccess_lock, flags);
	stopped = atomic_read(&kbdev->hwaccess.backend.reset_gpu) == KBASE_RESET_GPU_FAILED &&
		kbdev->hwaccess.backend.pen_reset_quiesced &&
		kbdev->hwaccess.backend.pen_reset_ring_retired &&
		!kbdev->hwaccess.backend.pen_counter_pending &&
		!kbdev->hwaccess.backend.pen_counter_disabled && !kbdev->pm.backend.gpu_powered;
	spin_unlock_irqrestore(&kbdev->hwaccess_lock, flags);
	if (!stopped)
		return -EINVAL;
	mutex_lock(&kctx->jctx.sched_info.ctx.jsctx_mutex);
	kctx->pen_privileged_revoked = true;
	mutex_unlock(&kctx->jctx.sched_info.ctx.jsctx_mutex);
	/* The ordinary owner consumes only its real retained reference. Later
	 * backend/dummy teardown sees that it was returned, not a second put.
	 */
	kbasep_js_release_privileged_ctx(kbdev, kctx);
	wake_up_all(&kctx->jctx.sched_info.ctx.is_scheduled_wait);
	return 0;
}
