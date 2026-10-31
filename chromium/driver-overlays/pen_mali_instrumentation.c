// SPDX-License-Identifier: GPL-2.0-only
#include <mali_kbase.h>
#include "mali_kbase_vinstr.h"
#include "mali_kbase_kinstr_prfcnt.h"
#include "pen_mali_instrumentation.h"

int pen_mali_instrumentation_stop(struct kbase_device *kbdev)
{
	unsigned long flags;
	bool stopped;
	int error;

	spin_lock_irqsave(&kbdev->hwaccess_lock, flags);
	stopped = atomic_read(&kbdev->hwaccess.backend.reset_gpu) == KBASE_RESET_GPU_FAILED &&
		kbdev->hwaccess.backend.pen_reset_quiesced && !kbdev->pm.backend.gpu_powered &&
		!kbdev->hwaccess.backend.pen_counter_pending && !kbdev->hwaccess.backend.pen_counter_disabled;
	spin_unlock_irqrestore(&kbdev->hwaccess_lock, flags);
	if (!stopped || !kbdev->vinstr_ctx || !kbdev->kinstr_prfcnt_ctx)
		return -EINVAL;
	error = kbase_vinstr_fail(kbdev->vinstr_ctx);
	if (!error)
		error = kbase_kinstr_prfcnt_fail(kbdev->kinstr_prfcnt_ctx);
	if (!error)
		kbdev->hwaccess.backend.pen_instrumentation_stopped = true;
	return error;
}
