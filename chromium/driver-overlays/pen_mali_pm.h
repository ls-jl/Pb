/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_MALI_PM_H
#define PEN_MALI_PM_H
#include <linux/types.h>

struct kbase_device;
struct pen_gpu_domain;
struct pen_gpu_opps;

/* Root owner survives until driver unregister/drain; no additional get/put. */
int kbase_pen_power_context(struct kbase_device *kbdev,
	struct pen_gpu_domain **domain, struct pen_gpu_opps **policy);
/* Owned thermal variant's real system-resume hook, before acquiring PM locks. */
int kbase_pen_thermal_refresh(struct kbase_device *kbdev);
int pen_mali_pm_bind(struct kbase_device *kbdev);
/* Power callbacks hold rk_context.lock; caller has quiesced jobs before off. */
int pen_mali_pm_power_on_locked(struct kbase_device *kbdev);
int pen_mali_pm_power_off_locked(struct kbase_device *kbdev);
/* Only after PM disable/barrier and work drain; does not free root owners. */
int pen_mali_pm_after_disable_locked(struct kbase_device *kbdev);
int pen_mali_pm_prepare_system_suspend_locked(struct kbase_device *kbdev);
int pen_mali_pm_target(struct kbase_device *kbdev, unsigned long *hz, u32 flags);
/* Internal genpd system-resume phase, never a user option. */
int pen_mali_pm_system_resume(struct kbase_device *kbdev, bool entering);
int pen_mali_pm_error(struct kbase_device *kbdev);
/* Worker-context fatal error; seals transitions without claiming DMA stopped. */
int pen_mali_pm_abort(struct kbase_device *kbdev, int error);
#ifdef PEN_GPU_STOCK_FATAL_QUIESCE
/* No GPU/PM/IRQ locks held. Freeze owned runtime PM and confirm physical off;
 * IRQ/work draining and resource retirement remain the caller's responsibility.
 */
int pen_mali_pm_quiesce(struct kbase_device *kbdev);
#endif
/* Non-sleeping register gate; not proof that hardware stopped DMA. */
int pen_mali_pm_io_error(struct kbase_device *kbdev);
#ifdef PEN_GPU_STOCK_CONTEXT_CANCEL
/* IRQ-safe admission error only: a healthy idle GPU is allowed to accept work. */
int pen_mali_pm_job_error(struct kbase_device *kbdev);
#endif
#endif
