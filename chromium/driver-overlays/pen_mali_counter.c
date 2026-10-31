// SPDX-License-Identifier: GPL-2.0-only
/* Bounded reset-owner wait; a timeout never completes or cancels DMA by itself. */
#include <linux/completion.h>
#include <linux/jiffies.h>
#include <mali_kbase.h>
#include "hwcnt/mali_kbase_hwcnt_context.h"
#include "pen_mali_counter.h"

#define PEN_MALI_COUNTER_TIMEOUT_MS 2000

static void pen_mali_counter_work(struct work_struct *work)
{
	struct kbase_device *kbdev = container_of(work, struct kbase_device,
		hwaccess.backend.pen_counter_work);

	kbase_hwcnt_context_disable(kbdev->hwcnt_gpu_ctx);
	complete(&kbdev->hwaccess.backend.pen_counter_done);
}

void pen_mali_counter_init(struct kbase_device *kbdev)
{
	INIT_WORK(&kbdev->hwaccess.backend.pen_counter_work, pen_mali_counter_work);
	init_completion(&kbdev->hwaccess.backend.pen_counter_done);
	kbdev->hwaccess.backend.pen_counter_pending = false;
	kbdev->hwaccess.backend.pen_counter_disabled = false;
}

int pen_mali_counter_start(struct kbase_device *kbdev)
{
	if (kbdev->hwaccess.backend.pen_counter_pending ||
		kbdev->hwaccess.backend.pen_counter_disabled)
		return -EBUSY;
	reinit_completion(&kbdev->hwaccess.backend.pen_counter_done);
	kbdev->hwaccess.backend.pen_counter_pending = true;
	/* Never queue behind this reset worker, which must wait or stop hardware. */
	if (!queue_work(system_unbound_wq, &kbdev->hwaccess.backend.pen_counter_work))
		return -EBUSY;
	return 0;
}

int pen_mali_counter_wait(struct kbase_device *kbdev)
{
	if (kbdev->hwaccess.backend.pen_counter_disabled)
		return 0;
	if (!kbdev->hwaccess.backend.pen_counter_pending)
		return -EINVAL;
	if (!wait_for_completion_timeout(&kbdev->hwaccess.backend.pen_counter_done,
		msecs_to_jiffies(PEN_MALI_COUNTER_TIMEOUT_MS)))
		return -ETIMEDOUT;
	/* complete() can wake us while its signaller still executes module code. */
	flush_work(&kbdev->hwaccess.backend.pen_counter_work);
	kbdev->hwaccess.backend.pen_counter_pending = false;
	kbdev->hwaccess.backend.pen_counter_disabled = true;
	return 0;
}

void pen_mali_counter_enable(struct kbase_device *kbdev)
{
	/* Existing reset callers hold hwaccess_lock; only return our own disable. */
	lockdep_assert_held(&kbdev->hwaccess_lock);
	if (WARN_ON(!kbdev->hwaccess.backend.pen_counter_disabled ||
		kbdev->hwaccess.backend.pen_counter_pending ||
		atomic_read(&kbdev->hwaccess.backend.reset_gpu) == KBASE_RESET_GPU_FAILED))
		return;
	kbase_hwcnt_context_enable(kbdev->hwcnt_gpu_ctx);
	kbdev->hwaccess.backend.pen_counter_disabled = false;
}

#ifdef PEN_GPU_STOCK_COUNTER_TERMINAL
int pen_mali_counter_release_failed(struct kbase_device *kbdev)
{
	unsigned long flags;
	bool allowed;
	int error;

	/* Only the serialized reset worker calls this, outside GPU/PM locks.
	 * Its failed state cannot restart; its module lease keeps kbdev alive.
	 */
	spin_lock_irqsave(&kbdev->hwaccess_lock, flags);
	allowed = atomic_read(&kbdev->hwaccess.backend.reset_gpu) == KBASE_RESET_GPU_FAILED &&
		kbdev->hwaccess.backend.pen_reset_quiesced && !kbdev->pm.backend.gpu_powered &&
		!kbdev->hwaccess.backend.pen_counter_pending && kbdev->hwaccess.backend.pen_counter_disabled;
	spin_unlock_irqrestore(&kbdev->hwaccess_lock, flags);
	if (!allowed)
		return -EINVAL;
	error = kbase_hwcnt_context_release_failed_disable(kbdev->hwcnt_gpu_ctx);
	if (error)
		return error;
	spin_lock_irqsave(&kbdev->hwaccess_lock, flags);
	kbdev->hwaccess.backend.pen_counter_disabled = false;
	spin_unlock_irqrestore(&kbdev->hwaccess_lock, flags);
	return 0;
}
#endif

void pen_mali_counter_term(struct kbase_device *kbdev)
{
	/* Reset queue is joined first. Unknown DMA retains its reset module pin;
	 * no forced unload is allowed to bypass that owner or this final join.
	 */
	cancel_work_sync(&kbdev->hwaccess.backend.pen_counter_work);
	WARN_ON(kbdev->hwaccess.backend.pen_counter_pending ||
		kbdev->hwaccess.backend.pen_counter_disabled);
}
