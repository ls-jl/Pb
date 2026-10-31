/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_GPU_DOMAIN_H
#define PEN_GPU_DOMAIN_H

struct device;
struct pen_gpu_domain;

#define PEN_GPU_DOMAIN_MAX_OPPS 32
#define PEN_GPU_DOMAIN_CLOCKS 4
/* The existing RK3562 platform's SCMI standby request, not a rendering cap. */
#define PEN_GPU_DOMAIN_STANDBY_HZ 200000000UL

struct pen_gpu_domain_opp {
	unsigned long hz;
	unsigned int microvolt, max_microvolt;
};

enum pen_gpu_domain_state {
	PEN_GPU_DOMAIN_OFF,
	PEN_GPU_DOMAIN_PREPARED,
	PEN_GPU_DOMAIN_ACTIVE,
	PEN_GPU_DOMAIN_UNKNOWN,
};

struct pen_gpu_domain_status {
	enum pen_gpu_domain_state state;
	unsigned long pending_hz, applied_hz;
	unsigned int active_clocks, voltage_floor;
	int error;
};

/* Helper-internal error provenance, captured under the domain lock by the
 * operation that returned the error. REGULAR does not imply success. A stopped
 * client performed no provider IO and does not make known handles unknown.
 */
enum pen_gpu_policy_result {
	PEN_GPU_POLICY_REGULAR,
	PEN_GPU_POLICY_CLIENT_STOPPED,
};

/*
 * One unbound RK3562 GPU/rail, four named clocks; caller supplies calibrated
 * OPPs, holds the admitted device and excludes competing driver attachment.
 */
struct pen_gpu_domain *pen_gpu_domain_get(struct device *dev,
	const struct pen_gpu_domain_opp *opps, unsigned int count,
	unsigned long initial_hz, unsigned int voltage_floor);
/* Prepare before PM-domain attach/resume; this does not set a clock rate. */
int pen_gpu_domain_prepare(struct pen_gpu_domain *domain);
/* Caller has completed PM-domain resume/attach before activate or active DVFS. */
int pen_gpu_domain_activate(struct pen_gpu_domain *domain);
/* Drain jobs first; enter standby before PM suspend, disabling active DVFS. */
int pen_gpu_domain_deactivate(struct pen_gpu_domain *domain);
int pen_gpu_domain_set_target(struct pen_gpu_domain *domain, unsigned long hz);
int pen_gpu_domain_set_floor(struct pen_gpu_domain *domain, unsigned int microvolt);
/* Atomic floor/ceiling update. Nonzero ceiling must be a catalogue frequency.
 * Clamp pending/active targets under the same domain lock as every setter;
 * stale devfreq selections cannot override a thermal limit. Zero removes it.
 */
int pen_gpu_domain_set_constraints(struct pen_gpu_domain *domain,
	unsigned int microvolt, unsigned long maximum_hz);
/* Caller drains GPU jobs and excludes resume after PM suspend/detach.
 * EAGAIN preserves prepared resources if physical off/idle is unconfirmed.
 */
int pen_gpu_domain_power_off(struct pen_gpu_domain *domain);
int pen_gpu_domain_get_status(struct pen_gpu_domain *domain,
			      struct pen_gpu_domain_status *status);
/* IRQ-safe first-error observation. Caller retains the domain until IRQ/work drain. */
int pen_gpu_domain_error(struct pen_gpu_domain *domain);
/* Report an indeterminate external PM/drain operation; no further IO is tried. */
int pen_gpu_domain_abort(struct pen_gpu_domain *domain, int error);
/* Pure GPU/client failure: no external PM or provider operation is reported
 * indeterminate. Seal future transitions while retaining known handle state.
 * Does not forgive an existing UNKNOWN/provider error. After excluding resume,
 * power_off still requires physical off/idle before returning our resources.
 */
int pen_gpu_domain_fail_client(struct pen_gpu_domain *domain, int error);
/* Fatal path only: caller has disabled runtime PM and excluded resume.
 * Confirm physical off/ACK/idle while the first-error latch seals transitions.
 * Does not drain IRQ/work, retire jobs or return clock/supply ownership.
 */
int pen_gpu_domain_confirm_off(struct pen_gpu_domain *domain);
/*
 * Stop/drain callers and finish PM-domain suspend/detach + power_off first.
 * Prepared/active close returns EBUSY without consuming the pointer. Unknown
 * state consumes it into independent retention without retrying IO.
 */
int pen_gpu_domain_put(struct pen_gpu_domain **domain);
/* Helper-internal identity guard; not exported to driver modules. */
int pen_gpu_domain_check_policy(struct pen_gpu_domain *domain, struct device *dev,
	const struct pen_gpu_domain_opp *opps, unsigned int count);
int pen_gpu_domain_check_policy_result(struct pen_gpu_domain *domain, struct device *dev,
	const struct pen_gpu_domain_opp *opps, unsigned int count,
	enum pen_gpu_policy_result *result);
int pen_gpu_domain_set_constraints_result(struct pen_gpu_domain *domain,
	unsigned int microvolt, unsigned long maximum_hz,
	enum pen_gpu_policy_result *result);
#endif
