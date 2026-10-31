/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_GPU_SUPPLY_H
#define PEN_GPU_SUPPLY_H

struct device;
struct pen_gpu_supply;

enum pen_gpu_supply_state {
	PEN_GPU_SUPPLY_IDLE,
	PEN_GPU_SUPPLY_ENABLED,
	PEN_GPU_SUPPLY_QUARANTINED,
};

struct pen_gpu_supply_status {
	enum pen_gpu_supply_state state;
	int error;
};

/* Call before publishing supply aliases. The consumer must hold the device. */
struct pen_gpu_supply *pen_gpu_supply_get(struct device *dev, const char *id);
int pen_gpu_supply_enable(struct pen_gpu_supply *supply);
int pen_gpu_supply_disable(struct pen_gpu_supply *supply);
int pen_gpu_supply_set_voltage(struct pen_gpu_supply *supply, int min_uv, int max_uv);
int pen_gpu_supply_get_voltage(struct pen_gpu_supply *supply);
int pen_gpu_supply_count_voltages(struct pen_gpu_supply *supply);
int pen_gpu_supply_list_voltage(struct pen_gpu_supply *supply, unsigned int selector);
int pen_gpu_supply_get_linear_step(struct pen_gpu_supply *supply);
int pen_gpu_supply_get_status(struct pen_gpu_supply *supply,
			      struct pen_gpu_supply_status *status);

/*
 * First stop new calls and drain all borrowers/provider callbacks. This consumes
 * the caller's pointer even on quarantine. A failure retains the backing handle,
 * device and pre-acquired helper-module guard until reboot; it never retries IO.
 */
int pen_gpu_supply_put(struct pen_gpu_supply **supply);

/* Helper-internal failure notification, deliberately not a kernel export. */
int pen_gpu_supply_mark_unknown(struct pen_gpu_supply *supply, int error);

#endif
