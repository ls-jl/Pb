/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_MALI_COUNTER_H
#define PEN_MALI_COUNTER_H

struct kbase_device;

/* Reset owner serializes start/wait/enable. Its module/device lease must outlive
 * the work; wait joins the final completion signaller before returning ownership.
 */
void pen_mali_counter_init(struct kbase_device *kbdev);
int pen_mali_counter_start(struct kbase_device *kbdev);
int pen_mali_counter_wait(struct kbase_device *kbdev);
void pen_mali_counter_enable(struct kbase_device *kbdev);
void pen_mali_counter_term(struct kbase_device *kbdev);
#ifdef PEN_GPU_STOCK_COUNTER_TERMINAL
/* After physical quiescence and wait() joined the worker: permanently latch
 * counter failure and return only this reset's disable, never restart hardware.
 * Caller is the serialized reset owner, without GPU/PM locks.
 */
int pen_mali_counter_release_failed(struct kbase_device *kbdev);
#endif

#endif
