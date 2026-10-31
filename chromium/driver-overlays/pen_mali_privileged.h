/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_MALI_PRIVILEGED_H
#define PEN_MALI_PRIVILEGED_H
struct kbase_device;
struct kbase_context;
/* Notification only; does not retire references or make DMA safe. */
void pen_mali_privileged_wake_failed(struct kbase_device *kbdev);
/* Caller holds a fatal-context reference, after physical/counter/ring drain. */
int pen_mali_privileged_retire(struct kbase_context *kctx);
#endif
