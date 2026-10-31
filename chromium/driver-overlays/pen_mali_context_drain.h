/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_MALI_CONTEXT_DRAIN_H
#define PEN_MALI_CONTEXT_DRAIN_H
struct kbase_device;
struct kbase_context;
void pen_mali_context_device_init(struct kbase_device *kbdev);
int pen_mali_context_track_begin(struct kbase_context *kctx);
int pen_mali_context_publish_checked(struct kbase_context *kctx);
/* Caller holds kctx_list_lock; no sleeping job/PM operation here. */
void pen_mali_context_close_begin_locked(struct kbase_context *kctx);
void pen_mali_context_track_end(struct kbase_context *kctx);
/* After kbase_destroy_context has returned its own PM lease, using only kbdev. */
void pen_mali_context_close_end(struct kbase_device *kbdev);
/* Reset worker, only after physical/counter/IRQ/MMU and ring retirement. */
int pen_mali_context_drain_all(struct kbase_device *kbdev);
#endif
