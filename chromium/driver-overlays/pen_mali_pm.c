// SPDX-License-Identifier: GPL-2.0-only
/* Stock Mali PM/DVFS client of the independent calibrated domain, 2026-10-26. */
#include <linux/clk.h>
#include <linux/devfreq.h>
#include <linux/kernel.h>
#include <linux/pm_opp.h>
#include <linux/pm_runtime.h>
#include <mali_kbase.h>
#include "platform/rk/mali_kbase_rk.h"
#include "pen_gpu_opps.h"
#include "pen_mali_pm.h"

static int pen_mali_pm_latch(struct rk_context *platform, int error)
{
	if (error >= 0)
		error = -EIO;
	cmpxchg(&platform->pen_error, 0, error);
	return READ_ONCE(platform->pen_error);
}

#ifdef PEN_GPU_STOCK_MMIO_GUARD
int pen_mali_pm_io_error(struct kbase_device *kbdev)
{
	struct rk_context *platform;
	int error;

	if (!kbdev || !READ_ONCE(kbdev->pm.backend.gpu_powered))
		return -EHOSTDOWN;
	platform = get_rk_context(kbdev);
	if (!platform || !READ_ONCE(platform->pen_bound))
		return -ENODEV;
	if (READ_ONCE(platform->pen_closing))
		return -ESHUTDOWN;
	error = READ_ONCE(platform->pen_error);
	if (!error)
		error = pen_gpu_domain_error(platform->pen_domain);
	return error ? pen_mali_pm_latch(platform, error) : 0;
}
#endif

#ifdef PEN_GPU_STOCK_CONTEXT_CANCEL
int pen_mali_pm_job_error(struct kbase_device *kbdev)
{
	struct rk_context *platform = kbdev ? get_rk_context(kbdev) : NULL;
	int error;

	if (!platform || !READ_ONCE(platform->pen_bound))
		return -ENODEV;
	if (READ_ONCE(platform->pen_closing))
		return -ESHUTDOWN;
	error = READ_ONCE(platform->pen_error);
	if (!error)
		error = pen_gpu_domain_error(platform->pen_domain);
	return error ? pen_mali_pm_latch(platform, error) : 0;
}
#endif

int pen_mali_pm_error(struct kbase_device *kbdev)
{
	struct rk_context *platform = kbdev ? get_rk_context(kbdev) : NULL;
	struct pen_gpu_domain_status status;
	int error;

	if (!platform || !platform->pen_bound)
		return -ENODEV;
	if (READ_ONCE(platform->pen_closing))
		return -ESHUTDOWN;
	error = READ_ONCE(platform->pen_error);
	if (!error) {
		error = pen_gpu_domain_get_status(platform->pen_domain, &status);
		if (!error && (status.error < 0 || status.state == PEN_GPU_DOMAIN_UNKNOWN))
			error = status.error ? status.error : -EIO;
		if (error)
			return pen_mali_pm_latch(platform, error);
	}
	return error;
}

int pen_mali_pm_abort(struct kbase_device *kbdev, int error)
{
	struct rk_context *platform = kbdev ? get_rk_context(kbdev) : NULL;

	if (!platform || !platform->pen_bound)
		return -ENODEV;
	error = pen_mali_pm_latch(platform, error);
#ifdef PEN_GPU_STOCK_CLIENT_FAILURE
	pen_gpu_domain_fail_client(platform->pen_domain, error);
#else
	pen_gpu_domain_abort(platform->pen_domain, error);
#endif
	return error;
}

#ifdef PEN_GPU_STOCK_FATAL_QUIESCE
int pen_mali_pm_quiesce(struct kbase_device *kbdev)
{
	struct rk_context *platform = kbdev ? get_rk_context(kbdev) : NULL;
	int error = 0;

	if (!platform || !READ_ONCE(platform->pen_bound))
		return -ENODEV;
	if (READ_ONCE(platform->pen_error) >= 0)
		return -EINVAL;
	/* Both waits run outside platform/target/GPU locks. */
	cancel_delayed_work_sync(&platform->work);
	pm_runtime_barrier(kbdev->dev);
	mutex_lock(&platform->lock);
	if (READ_ONCE(platform->pen_closing)) {
		error = -ESHUTDOWN;
		goto out;
	}
	if (!platform->pen_runtime_disabled) {
		/* Do not borrow another owner's PM-disable nesting level. */
		if (!pm_runtime_enabled(kbdev->dev)) {
			error = -EBUSY;
			goto out;
		}
		if (platform->pm_ref_held) {
			error = pm_runtime_put_sync_suspend(kbdev->dev);
			/* put_sync consumed exactly our one reference, including failure. */
			platform->pm_ref_held = false;
		} else {
			error = pm_runtime_suspend(kbdev->dev);
		}
		pm_runtime_disable(kbdev->dev);
		platform->pen_runtime_disabled = true;
		if (error < 0) {
			/* Unlike the original GPU error, a failed provider suspend
			 * leaves power ownership indeterminate even if PMU later reads off.
			 */
			pen_gpu_domain_abort(platform->pen_domain, error);
			goto out;
		}
	}
	if (!pm_runtime_status_suspended(kbdev->dev)) {
		error = -EBUSY;
		goto out;
	}
	/* RPM_SUSPENDED alone is not evidence that genpd removed power. */
	error = pen_gpu_domain_confirm_off(platform->pen_domain);
	if (!error) {
		platform->is_powered = false;
		if (platform->pen_wake_held) {
			wake_unlock(&platform->wake_lock);
			platform->pen_wake_held = false;
		}
	}
out:
	mutex_unlock(&platform->lock);
	return error;
}
#endif

int pen_mali_pm_bind(struct kbase_device *kbdev)
{
	struct rk_context *platform = kbdev ? get_rk_context(kbdev) : NULL;
	struct pen_gpu_domain *domain;
	struct pen_gpu_opps *policy;
	struct pen_gpu_domain_status status;
	int error;

	if (!platform || platform->pen_bound)
		return -EINVAL;
	error = kbase_pen_power_context(kbdev, &domain, &policy);
	if (error)
		return error;
	error = pen_gpu_domain_get_status(domain, &status);
	if (error)
		return error;
	if (status.state != PEN_GPU_DOMAIN_PREPARED || status.active_clocks != PEN_GPU_DOMAIN_CLOCKS)
		return -EINVAL;
	mutex_init(&platform->pen_target_lock);
	platform->pen_domain = domain;
	platform->pen_policy = policy;
	platform->pen_bound = true;
	return 0;
}

/* All cache writers hold target_lock; no runtime PM operation holds that lock. */
static int pen_mali_pm_publish(struct kbase_device *kbdev, struct rk_context *platform)
{
	struct pen_gpu_domain_status status;
	struct pen_gpu_opp_snapshot snapshot;
	unsigned int i, voltage;
	int error;

	lockdep_assert_held(&platform->pen_target_lock);
	error = pen_gpu_domain_get_status(platform->pen_domain, &status);
	if (!error)
		error = pen_gpu_opps_snapshot(platform->pen_policy, &snapshot);
	if (error)
		return error;
	if (status.state == PEN_GPU_DOMAIN_UNKNOWN)
		return status.error ? status.error : -EIO;
	for (i = 0; i < snapshot.count; ++i)
		if (snapshot.opps[i].hz == status.pending_hz)
			break;
	if (i == snapshot.count)
		return -EINVAL;
	voltage = max(snapshot.opps[i].microvolt, snapshot.voltage_floor);
	/* Requested OPP voltage, not a claim about another shared-rail consumer. */
	kbdev->current_voltages[0] = voltage;
	kbdev->current_nominal_freq = status.pending_hz;
	kbdev->current_freqs[0] = status.applied_hz;
	return 0;
}

int pen_mali_pm_power_on_locked(struct kbase_device *kbdev)
{
	struct rk_context *platform = get_rk_context(kbdev);
	int error, resumed = 0;

	lockdep_assert_held(&platform->lock);
	error = pen_mali_pm_error(kbdev);
	if (error)
		return error;
	if (platform->is_powered)
		return 0;
	if (platform->pm_ref_held)
		return pen_mali_pm_latch(platform, -EUCLEAN);
	/* Disabled does not imply active: only the real system-resume phase qualifies. */
	if (!pm_runtime_enabled(kbdev->dev) && !platform->pen_system_resume)
		return pen_mali_pm_latch(platform, -EHOSTDOWN);
	mutex_lock(&platform->pen_target_lock);
	error = pen_gpu_domain_prepare(platform->pen_domain);
	mutex_unlock(&platform->pen_target_lock);
	if (error)
		return pen_mali_pm_latch(platform, error);
	if (pm_runtime_enabled(kbdev->dev)) {
		resumed = pm_runtime_get_sync(kbdev->dev);
		if (resumed < 0) {
			/* get_sync acquired a usage reference even when resume failed. */
			pm_runtime_put_noidle(kbdev->dev);
			pen_gpu_domain_abort(platform->pen_domain, resumed);
			return pen_mali_pm_latch(platform, resumed);
		}
	} else {
		/* genpd has resumed the device before invoking its system-resume callback. */
		pm_runtime_get_noresume(kbdev->dev);
	}
	platform->pm_ref_held = true;
	mutex_lock(&platform->pen_target_lock);
	/* A return1 from get_sync still needs the pending SCMI target restored. */
	error = pen_gpu_domain_activate(platform->pen_domain);
	if (!error)
		error = pen_mali_pm_publish(kbdev, platform);
	mutex_unlock(&platform->pen_target_lock);
	if (error) {
		pen_gpu_domain_abort(platform->pen_domain, error);
		/* Keep the PM reference until disable/drain, not an unsafe suspend here. */
		return pen_mali_pm_latch(platform, error);
	}
	platform->is_powered = true;
	wake_lock(&platform->wake_lock);
	platform->pen_wake_held = true;
	return resumed == 1 ? 0 : 1;
}

int pen_mali_pm_power_off_locked(struct kbase_device *kbdev)
{
	struct rk_context *platform = get_rk_context(kbdev);
	int error;

	lockdep_assert_held(&platform->lock);
	if (!platform->pen_bound)
		return -ENODEV;
	error = READ_ONCE(platform->pen_error);
	if (error) {
#ifdef PEN_GPU_STOCK_RESET_REFS
		/* Retirement permits cleanup only; the failed client stays sealed. */
		if (error < 0 && smp_load_acquire(&kbdev->pen_reset_retired) &&
		    atomic_read(&kbdev->hwaccess.backend.reset_gpu) == KBASE_RESET_GPU_FAILED &&
		    !READ_ONCE(kbdev->pm.backend.gpu_powered) &&
		    platform->pen_runtime_disabled && !pm_runtime_enabled(kbdev->dev) &&
		    pm_runtime_status_suspended(kbdev->dev) && !platform->pm_ref_held &&
		    !platform->pen_wake_held && !platform->is_powered) {
			mutex_lock(&platform->pen_target_lock);
			error = pen_gpu_domain_power_off(platform->pen_domain);
			if (!error)
				kbdev->current_freqs[0] = 0;
			mutex_unlock(&platform->pen_target_lock);
			return error;
		}
#endif
		return error;
	}
	if (!platform->is_powered && !platform->pm_ref_held)
		return 0;
	if (!platform->pm_ref_held) {
		pen_gpu_domain_abort(platform->pen_domain, -EUCLEAN);
		return pen_mali_pm_latch(platform, -EUCLEAN);
	}
	mutex_lock(&platform->pen_target_lock);
	error = pen_gpu_domain_deactivate(platform->pen_domain);
	if (!error)
		kbdev->current_freqs[0] = PEN_GPU_DOMAIN_STANDBY_HZ;
	mutex_unlock(&platform->pen_target_lock);
	if (error)
		return pen_mali_pm_latch(platform, error);
	if (pm_runtime_enabled(kbdev->dev)) {
		error = pm_runtime_put_sync_suspend(kbdev->dev);
		/* put_sync consumed our usage reference, including the error case. */
		platform->pm_ref_held = false;
		if (error < 0) {
			pen_gpu_domain_abort(platform->pen_domain, error);
			return pen_mali_pm_latch(platform, error);
		}
		if (pm_runtime_status_suspended(kbdev->dev)) {
			mutex_lock(&platform->pen_target_lock);
			error = pen_gpu_domain_power_off(platform->pen_domain);
			if (!error)
				kbdev->current_freqs[0] = 0;
			mutex_unlock(&platform->pen_target_lock);
			if (error && error != -EAGAIN)
				return pen_mali_pm_latch(platform, error);
		}
	} else {
		/* System sleep retains prepared headroom until resume or final detach. */
		pm_runtime_put_noidle(kbdev->dev);
		platform->pm_ref_held = false;
	}
	platform->is_powered = false;
	if (platform->pen_wake_held) {
		wake_unlock(&platform->wake_lock);
		platform->pen_wake_held = false;
	}
	return 0;
}

int pen_mali_pm_after_disable_locked(struct kbase_device *kbdev)
{
	struct rk_context *platform = get_rk_context(kbdev);

	lockdep_assert_held(&platform->lock);
	if (!platform->pen_bound || pm_runtime_enabled(kbdev->dev))
		return -EBUSY;
	WRITE_ONCE(platform->pen_closing, true);
	/* PM disable/barrier drained driver callbacks; noidle cannot call into them. */
	if (platform->pm_ref_held) {
		pm_runtime_put_noidle(kbdev->dev);
		platform->pm_ref_held = false;
	}
	if (platform->pen_wake_held) {
		wake_unlock(&platform->wake_lock);
		platform->pen_wake_held = false;
	}
	platform->is_powered = false;
	mutex_lock(&platform->pen_target_lock);
	mutex_unlock(&platform->pen_target_lock);
	return READ_ONCE(platform->pen_error);
}

int pen_mali_pm_prepare_system_suspend_locked(struct kbase_device *kbdev)
{
	struct rk_context *platform = get_rk_context(kbdev);
	int error;

	lockdep_assert_held(&platform->lock);
	error = pen_mali_pm_error(kbdev);
	if (error)
		return error;
	error = pen_mali_pm_power_off_locked(kbdev);
	if (error)
		return error;
	/* Keep calibrated headroom before genpd's later system power transitions. */
	mutex_lock(&platform->pen_target_lock);
	error = pen_gpu_domain_prepare(platform->pen_domain);
	mutex_unlock(&platform->pen_target_lock);
	return error ? pen_mali_pm_latch(platform, error) : 0;
}

int pen_mali_pm_system_resume(struct kbase_device *kbdev, bool entering)
{
	struct rk_context *platform = kbdev ? get_rk_context(kbdev) : NULL;
	int error;

	if (!platform || !platform->pen_bound)
		return -ENODEV;
	mutex_lock(&platform->lock);
	error = pen_mali_pm_error(kbdev);
	if (!error || !entering)
		platform->pen_system_resume = entering;
	mutex_unlock(&platform->lock);
	return error;
}

int pen_mali_pm_target(struct kbase_device *kbdev, unsigned long *hz, u32 flags)
{
	struct rk_context *platform = kbdev ? get_rk_context(kbdev) : NULL;
	struct pen_gpu_opp_snapshot snapshot;
	struct dev_pm_opp *opp;
	unsigned long selected;
	int error;

	if (!hz || !platform || !platform->pen_bound)
		return -EINVAL;
	/* No platform lock: synchronous RPM can wait for devfreq work to finish. */
	mutex_lock(&platform->pen_target_lock);
	error = pen_mali_pm_error(kbdev);
	if (error)
		goto out;
	error = pen_gpu_opps_snapshot(platform->pen_policy, &snapshot);
	if (error)
		goto out;
	selected = snapshot.maximum_hz ? min(*hz, snapshot.maximum_hz) : *hz;
	opp = devfreq_recommended_opp(kbdev->dev, &selected, flags);
	if (IS_ERR(opp)) {
		error = PTR_ERR(opp);
		goto out;
	}
	dev_pm_opp_put(opp);
	if (snapshot.maximum_hz && selected > snapshot.maximum_hz) {
		selected = snapshot.maximum_hz;
		opp = dev_pm_opp_find_freq_floor(kbdev->dev, &selected);
		if (IS_ERR(opp)) {
			error = PTR_ERR(opp);
			goto out;
		}
		dev_pm_opp_put(opp);
	}
	error = pen_gpu_domain_set_target(platform->pen_domain, selected);
	if (!error)
		error = pen_mali_pm_publish(kbdev, platform);
	if (error)
		error = pen_mali_pm_latch(platform, error);
	else
		/* The domain may clamp a selection made before a temperature update. */
		*hz = kbdev->current_nominal_freq;
out:
	mutex_unlock(&platform->pen_target_lock);
	return error;
}
