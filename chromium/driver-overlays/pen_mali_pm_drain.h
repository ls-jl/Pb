/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_MALI_PM_DRAIN_H
#define PEN_MALI_PM_DRAIN_H
struct kbase_device;
/* Report permanent failure to logical waiters, never pretend reset completion. */
void pen_mali_pm_wake_failed(struct kbase_device *kbdev);
/* Serialized failed-reset worker, after physical/IRQ/MMU/counter/adaptor/context
 * retirement, without GPU/PM locks. Does not return global reset references.
 */
int pen_mali_pm_drain(struct kbase_device *kbdev);
bool pen_mali_pm_is_drained(struct kbase_device *kbdev);
#endif
