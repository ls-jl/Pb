/* SPDX-License-Identifier: GPL-2.0-only */
static void wake_up_all(int *queue);
static unsigned close_wakes;
#include "g17_context_worker_test.c"

static void wake_up_all(int *queue)
{
	struct kbase_device *d=container_of(queue,struct kbase_device,pm.resume_wait);
	assert(phase==6 && !dma_live && !d->pm.lock.held && !d->hwaccess_lock);
	assert(d->hwaccess.backend.pen_reset_quiesced && !d->pm.backend.gpu_powered);
	++close_wakes;
}
