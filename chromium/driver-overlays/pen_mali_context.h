/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_MALI_CONTEXT_H
#define PEN_MALI_CONTEXT_H
struct kbase_device;
struct kbase_context;

/* Init before any constructor unwind; publish only after full initialization. */
void pen_mali_context_init(struct kbase_context *kctx);
void pen_mali_context_publish(struct kbase_context *kctx);
/* Before any context teardown/PM callback. No context/GPU locks held. */
void pen_mali_context_begin_destroy(struct kbase_context *kctx);
void pen_mali_context_term(struct kbase_context *kctx);
/* Reset-worker only, after physical off and IRQ/MMU drain, before ring return.
 * Queues cancellation; never waits for jobs/fences or destroys a context.
 */
int pen_mali_context_cancel_all(struct kbase_device *kbdev);
#endif
