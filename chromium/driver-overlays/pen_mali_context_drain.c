// SPDX-License-Identifier: GPL-2.0-only
/* Independent lifetime tracking: legacy kctx_list removal precedes job drain. */
#include <mali_kbase.h>
#include <linux/jiffies.h>
#include "pen_mali_context.h"
#include "pen_mali_context_drain.h"
#ifdef PEN_GPU_STOCK_PRIVILEGED_RETIRE
#include "pen_mali_privileged.h"
#endif

void pen_mali_context_device_init(struct kbase_device *kbdev)
{
	INIT_LIST_HEAD(&kbdev->pen_contexts);
	init_waitqueue_head(&kbdev->pen_context_wait);
	atomic_set(&kbdev->pen_context_pending, 0);
	atomic_set(&kbdev->pen_context_closing, 0);
	kbdev->pen_context_gate_closed = false;
}

int pen_mali_context_track_begin(struct kbase_context *kctx)
{
	struct kbase_device *kbdev = kctx->kbdev;
	int error = 0;

	INIT_LIST_HEAD(&kctx->pen_context_link);
	mutex_lock(&kbdev->kctx_list_lock);
	if (kbdev->pen_context_gate_closed ||
	    atomic_read(&kbdev->hwaccess.backend.reset_gpu) == KBASE_RESET_GPU_FAILED)
		error = -EIO;
	else {
		kctx->pen_context_tracked = true;
		list_add_tail(&kctx->pen_context_link, &kbdev->pen_contexts);
		atomic_inc(&kbdev->pen_context_pending);
	}
	mutex_unlock(&kbdev->kctx_list_lock);
	return error;
}

int pen_mali_context_publish_checked(struct kbase_context *kctx)
{
	struct kbase_device *kbdev = kctx->kbdev;
	int error = 0;

	mutex_lock(&kbdev->kctx_list_lock);
	if (!kctx->pen_context_tracked || kbdev->pen_context_gate_closed ||
	    atomic_read(&kbdev->hwaccess.backend.reset_gpu) == KBASE_RESET_GPU_FAILED)
		error = -EIO;
	else
		kctx->pen_fatal_ready = true;
	mutex_unlock(&kbdev->kctx_list_lock);
	return error;
}

void pen_mali_context_close_begin_locked(struct kbase_context *kctx)
{
	lockdep_assert_held(&kctx->kbdev->kctx_list_lock);
	if (kctx->pen_context_tracked && !kctx->pen_context_close_counted) {
		kctx->pen_context_close_counted = true;
		atomic_inc(&kctx->kbdev->pen_context_closing);
	}
}

void pen_mali_context_track_end(struct kbase_context *kctx)
{
	struct kbase_device *kbdev = kctx->kbdev;

	mutex_lock(&kbdev->kctx_list_lock);
	if (kctx->pen_context_tracked) {
		WARN_ON(atomic_read(&kctx->pen_fatal_refs));
		list_del_init(&kctx->pen_context_link);
		kctx->pen_context_tracked = false;
		if (!kctx->pen_context_drained)
			atomic_dec(&kbdev->pen_context_pending);
		wake_up_all(&kbdev->pen_context_wait);
	}
	mutex_unlock(&kbdev->kctx_list_lock);
}

void pen_mali_context_close_end(struct kbase_device *kbdev)
{
	mutex_lock(&kbdev->kctx_list_lock);
	if (!WARN_ON(atomic_read(&kbdev->pen_context_closing) <= 0)) {
		atomic_dec(&kbdev->pen_context_closing);
		wake_up_all(&kbdev->pen_context_wait);
	}
	mutex_unlock(&kbdev->kctx_list_lock);
}

static unsigned long pen_mali_context_remaining(unsigned long deadline)
{
	unsigned long now = jiffies;

	return time_before(now, deadline) ? deadline - now : 0;
}

static int pen_mali_context_drain_live(struct kbase_context *kctx,
		unsigned long deadline)
{
	unsigned long remaining;
	int error = 0;

	kbase_jd_cancel_context(kctx);
#ifdef PEN_GPU_STOCK_PRIVILEGED_RETIRE
	error = pen_mali_privileged_retire(kctx);
	if (error)
		return error;
#endif
	remaining = pen_mali_context_remaining(deadline);
	remaining = wait_event_timeout(kctx->jctx.zero_jobs_wait,
		READ_ONCE(kctx->jctx.job_nr) == 0, remaining);
	if (!remaining)
		return -ETIMEDOUT;
	remaining = wait_event_timeout(kctx->jctx.sched_info.ctx.is_scheduled_wait,
		!kbase_ctx_flag(kctx, KCTX_SCHEDULED), remaining);
	if (!remaining)
		return -ETIMEDOUT;
	/* Join final waitqueue signallers and the whole completion worker,
	 * including its trailing PM idle, not merely job_nr/work_count changes.
	 */
	mutex_lock(&kctx->jctx.lock);
	mutex_lock(&kctx->jctx.sched_info.ctx.jsctx_mutex);
	mutex_unlock(&kctx->jctx.sched_info.ctx.jsctx_mutex);
	mutex_unlock(&kctx->jctx.lock);
	flush_workqueue(kctx->jctx.job_done_wq);
	mutex_lock(&kctx->jctx.lock);
	mutex_lock(&kctx->jctx.sched_info.ctx.jsctx_mutex);
	if (READ_ONCE(kctx->jctx.job_nr) || kbase_ctx_flag(kctx, KCTX_SCHEDULED) ||
	    atomic_read(&kctx->work_count))
		error = -EBUSY;
	mutex_unlock(&kctx->jctx.sched_info.ctx.jsctx_mutex);
	mutex_unlock(&kctx->jctx.lock);
	return error;
}

int pen_mali_context_drain_all(struct kbase_device *kbdev)
{
	struct kbase_context *kctx, *held;
	unsigned long flags, remaining, deadline = jiffies + msecs_to_jiffies(2000);
	bool stopped;
	int error;

	spin_lock_irqsave(&kbdev->hwaccess_lock, flags);
	stopped = atomic_read(&kbdev->hwaccess.backend.reset_gpu) == KBASE_RESET_GPU_FAILED &&
		kbdev->hwaccess.backend.pen_reset_quiesced &&
		kbdev->hwaccess.backend.pen_reset_ring_retired && !kbdev->pm.backend.gpu_powered;
	spin_unlock_irqrestore(&kbdev->hwaccess_lock, flags);
	if (!stopped)
		return -EINVAL;
	mutex_lock(&kbdev->kctx_list_lock);
	kbdev->pen_context_gate_closed = true;
	mutex_unlock(&kbdev->kctx_list_lock);
	for (;;) {
		held = NULL;
		mutex_lock(&kbdev->kctx_list_lock);
		list_for_each_entry(kctx, &kbdev->pen_contexts, pen_context_link) {
			if (!kctx->pen_fatal_ready || kctx->pen_fatal_closing || kctx->pen_context_drained)
				continue;
			atomic_inc(&kctx->pen_fatal_refs);
			held = kctx;
			break;
		}
		mutex_unlock(&kbdev->kctx_list_lock);
		if (!held)
			break;
		error = pen_mali_context_drain_live(held, deadline);
		mutex_lock(&kbdev->kctx_list_lock);
		if (!error) {
			held->pen_context_drained = true;
			atomic_dec(&kbdev->pen_context_pending);
		}
		if (atomic_dec_and_test(&held->pen_fatal_refs))
			wake_up_all(&held->pen_fatal_wait);
		mutex_unlock(&kbdev->kctx_list_lock);
		/* Closing may free held now. Never inspect it after unlock. */
		if (error)
			return error;
	}
	remaining = pen_mali_context_remaining(deadline);
	if (!wait_event_timeout(kbdev->pen_context_wait,
		!atomic_read(&kbdev->pen_context_pending) &&
		!atomic_read(&kbdev->pen_context_closing), remaining))
		return -ETIMEDOUT;
	/* Counts can reach zero before their final wake; join that signaller. */
	mutex_lock(&kbdev->kctx_list_lock);
	mutex_unlock(&kbdev->kctx_list_lock);
	return 0;
}
