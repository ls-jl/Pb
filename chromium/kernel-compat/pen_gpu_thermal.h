/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_GPU_THERMAL_H
#define PEN_GPU_THERMAL_H
struct device;
struct pen_gpu_domain;
struct pen_gpu_opps;
struct pen_gpu_thermal;
/* Root retains domain/policy until stop + driver drain + put/abort complete. */
struct pen_gpu_thermal *pen_gpu_thermal_get(struct device *dev,
	struct pen_gpu_domain *domain, struct pen_gpu_opps *policy);
/* No platform, target or device lock held: joins notifier/work before return. */
void pen_gpu_thermal_stop(struct pen_gpu_thermal *thermal);
/* Resume before admitting jobs, outside platform/target/devfreq locks. */
int pen_gpu_thermal_refresh(struct pen_gpu_thermal *thermal);
int pen_gpu_thermal_error(struct pen_gpu_thermal *thermal);
/* After driver/devfreq/job drain. Consumes into independent retention on error. */
int pen_gpu_thermal_put(struct pen_gpu_thermal **thermal);
/* Unknown binding: stop callbacks and retain QoS without any further GPU IO. */
int pen_gpu_thermal_abort(struct pen_gpu_thermal **thermal, int error);
#endif
