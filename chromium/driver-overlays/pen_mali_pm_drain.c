// SPDX-License-Identifier: GPL-2.0-only
#include <mali_kbase.h>
#include "hwcnt/mali_kbase_hwcnt_context.h"
#include "pen_mali_pm_drain.h"

static bool pen_mali_pm_drain_ready_locked(struct kbase_device *kbdev)
{
	lockdep_assert_held(&kbdev->hwaccess_lock);
	return atomic_read(&kbdev->hwaccess.backend.reset_gpu) == KBASE_RESET_GPU_FAILED &&
		kbdev->hwaccess.backend.pen_reset_quiesced && !kbdev->pm.backend.gpu_powered &&
		kbdev->hwaccess.backend.pen_reset_ring_retired &&
		kbdev->hwaccess.backend.pen_instrumentation_stopped &&
		!kbdev->hwaccess.backend.pen_counter_pending && !kbdev->hwaccess.backend.pen_counter_disabled;
}

bool pen_mali_pm_is_drained(struct kbase_device *kbdev)
{
	unsigned long flags;
	bool drained;

	spin_lock_irqsave(&kbdev->hwaccess_lock, flags);
	drained = pen_mali_pm_drain_ready_locked(kbdev) && kbdev->hwaccess.backend.pen_pm_workers_drained;
	spin_unlock_irqrestore(&kbdev->hwaccess_lock, flags);
	return drained;
}

void pen_mali_pm_wake_failed(struct kbase_device *kbdev)
{
	if (atomic_read(&kbdev->hwaccess.backend.reset_gpu) != KBASE_RESET_GPU_FAILED)
		return;
	wake_up_all(&kbdev->pm.backend.gpu_in_desired_state_wait);
	wake_up_all(&kbdev->pm.backend.reset_done_wait);
}

int pen_mali_pm_drain(struct kbase_device *kbdev)
{
	unsigned long flags;
	bool allowed;
	int error = 0;

	spin_lock_irqsave(&kbdev->hwaccess_lock, flags);
	allowed = pen_mali_pm_drain_ready_locked(kbdev);
	spin_unlock_irqrestore(&kbdev->hwaccess_lock, flags);
	if (!allowed)
		return -EINVAL;
	if (pen_mali_pm_is_drained(kbdev))
		return 0;
	spin_lock_irqsave(&kbdev->hwaccess_lock, flags);
	kbdev->pm.backend.shader_tick_timer.needed = false;
	kbdev->pm.backend.hwcnt_desired = false;
	kbdev->protected_mode_hwcnt_desired = false;
	spin_unlock_irqrestore(&kbdev->hwaccess_lock, flags);
	/* Error gates prevent new policy work; join without the locks it needs. */
	hrtimer_cancel(&kbdev->hwaccess.backend.reset_timer);
	hrtimer_cancel(&kbdev->pm.backend.shader_tick_timer.timer);
	cancel_work_sync(&kbdev->pm.backend.shader_tick_timer.work);
	cancel_work_sync(&kbdev->protected_mode_hwcnt_disable_work);
	cancel_work_sync(&kbdev->pm.backend.hwcnt_disable_work);
	if (kbdev->pm.backend.gpu_clock_slow_down_wa)
		cancel_work_sync(&kbdev->pm.backend.gpu_clock_control_work);
	cancel_work_sync(&kbdev->pm.backend.gpu_poweroff_wait_work);
	mutex_lock(&kbdev->pm.lock);
	spin_lock_irqsave(&kbdev->hwaccess_lock, flags);
	if (!pen_mali_pm_drain_ready_locked(kbdev)) {
		error = -EIO;
	} else {
		kbdev->pm.backend.poweroff_wait_in_progress = false;
		kbdev->pm.backend.poweron_required = false;
		/* The backend is terminal. Return only protected-mode's real
		 * disable, not the normal PM disable (owned by PM term) or users.
		 */
		if (kbdev->protected_mode_hwcnt_disabled) {
			kbase_hwcnt_context_enable(kbdev->hwcnt_gpu_ctx);
			kbdev->protected_mode_hwcnt_disabled = false;
		}
		kbdev->hwaccess.backend.pen_pm_workers_drained = true;
	}
	spin_unlock_irqrestore(&kbdev->hwaccess_lock, flags);
	mutex_unlock(&kbdev->pm.lock);
	if (!error)
		wake_up_all(&kbdev->pm.backend.poweroff_wait);
	return error;
}
