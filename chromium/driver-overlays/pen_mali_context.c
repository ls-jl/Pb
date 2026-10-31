// SPDX-License-Identifier: GPL-2.0-only
/* Context references bridge fatal cancellation and normal constructor/close. */
#include <mali_kbase.h>
#include "pen_mali_context.h"
#ifdef PEN_GPU_STOCK_CONTEXT_DRAIN
#include "pen_mali_context_drain.h"
#endif

void pen_mali_context_init(struct kbase_context *kctx)
{
	atomic_set(&kctx->pen_fatal_refs, 0);
	init_waitqueue_head(&kctx->pen_fatal_wait);
	mutex_init(&kctx->pen_cancel_lock);
	kctx->pen_fatal_ready = false;
	kctx->pen_fatal_closing = false;
	kctx->pen_fatal_seen = false;
	kctx->pen_cancel_issued = false;
}

void pen_mali_context_publish(struct kbase_context *kctx)
{
	mutex_lock(&kctx->kbdev->kctx_list_lock);
	kctx->pen_fatal_ready = true;
	mutex_unlock(&kctx->kbdev->kctx_list_lock);
}

void pen_mali_context_begin_destroy(struct kbase_context *kctx)
{
	struct kbase_device *kbdev = kctx->kbdev;

	mutex_lock(&kbdev->kctx_list_lock);
#ifdef PEN_GPU_STOCK_CONTEXT_DRAIN
	pen_mali_context_close_begin_locked(kctx);
#endif
	kctx->pen_fatal_closing = true;
	kctx->pen_fatal_ready = false;
	mutex_unlock(&kbdev->kctx_list_lock);
	wait_event(kctx->pen_fatal_wait, !atomic_read(&kctx->pen_fatal_refs));
	/* A zero count may be observed before its final wake_up. Join that
	 * signaller before any context/waitqueue memory can disappear.
	 */
	mutex_lock(&kbdev->kctx_list_lock);
	mutex_unlock(&kbdev->kctx_list_lock);
}

void pen_mali_context_term(struct kbase_context *kctx)
{
	WARN_ON(atomic_read(&kctx->pen_fatal_refs));
#ifdef PEN_GPU_STOCK_CONTEXT_DRAIN
	pen_mali_context_track_end(kctx);
#endif
	mutex_destroy(&kctx->pen_cancel_lock);
}

int pen_mali_context_cancel_all(struct kbase_device *kbdev)
{
	struct kbase_context *kctx, *held;
	unsigned long flags;
	bool stopped;

	spin_lock_irqsave(&kbdev->hwaccess_lock, flags);
	stopped = atomic_read(&kbdev->hwaccess.backend.reset_gpu) == KBASE_RESET_GPU_FAILED &&
		kbdev->hwaccess.backend.pen_reset_quiesced && !kbdev->pm.backend.gpu_powered;
	spin_unlock_irqrestore(&kbdev->hwaccess_lock, flags);
	if (!stopped)
		return -EINVAL;
	for (;;) {
		held = NULL;
		mutex_lock(&kbdev->kctx_list_lock);
		list_for_each_entry(kctx, &kbdev->kctx_list, kctx_list_link) {
			if (!kctx->pen_fatal_ready || kctx->pen_fatal_closing || kctx->pen_fatal_seen)
				continue;
			kctx->pen_fatal_seen = true;
			atomic_inc(&kctx->pen_fatal_refs);
			held = kctx;
			break;
		}
		mutex_unlock(&kbdev->kctx_list_lock);
		if (!held)
			break;
		/* No device-list/GPU/PM lock across per-context cancellation. */
		kbase_jd_cancel_context(held);
		mutex_lock(&kbdev->kctx_list_lock);
		if (atomic_dec_and_test(&held->pen_fatal_refs))
			wake_up(&held->pen_fatal_wait);
		mutex_unlock(&kbdev->kctx_list_lock);
		/* held may be freed now; do not dereference it after unlock. */
	}
	return 0;
}
