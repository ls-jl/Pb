/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_GPU_OPPS_H
#define PEN_GPU_OPPS_H
#include "pen_gpu_domain.h"

struct pen_gpu_opps;

struct pen_gpu_opp_snapshot {
	/* Calibrated nominal values; temperature floor is separate, not baked in. */
	struct pen_gpu_domain_opp opps[PEN_GPU_DOMAIN_MAX_OPPS];
	unsigned int count, voltage_floor;
	unsigned long maximum_hz; /* zero means no additional temperature limit */
	int voltage_selector, error;
};

/* Caller holds/exclusively admits an unbound device with no existing OPP table. */
struct pen_gpu_opps *pen_gpu_opps_get(struct device *dev);
int pen_gpu_opps_snapshot(struct pen_gpu_opps *opps, struct pen_gpu_opp_snapshot *snapshot);
/*
 * Sleepable context. The domain remains caller-owned throughout this call.
 * Raise/lower the physical floor before publishing metadata, without storing
 * callbacks or a borrowed domain/kbdev pointer in the policy object.
 */
int pen_gpu_opps_temperature(struct pen_gpu_opps *opps, struct pen_gpu_domain *domain,
			     int millicelsius, struct pen_gpu_opp_snapshot *snapshot);
/* Helper-internal cancellation classification; not exported to Mali. */
int pen_gpu_opps_temperature_result(struct pen_gpu_opps *opps, struct pen_gpu_domain *domain,
	int millicelsius, struct pen_gpu_opp_snapshot *snapshot,
	enum pen_gpu_policy_result *result);
/* Drain devfreq/cooling/notifiers and all OPP borrowers before returning this. */
int pen_gpu_opps_put(struct pen_gpu_opps **opps);
/* Unknown binding/drain: consume into bounded helper retention, without OPP IO. */
int pen_gpu_opps_abort(struct pen_gpu_opps **opps, int error);
#endif
