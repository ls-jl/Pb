/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_MALI_INSTRUMENTATION_H
#define PEN_MALI_INSTRUMENTATION_H
struct kbase_device;
/* Serialized reset worker only, after physical/IRQ/MMU/counter stop. */
int pen_mali_instrumentation_stop(struct kbase_device *kbdev);
#endif
