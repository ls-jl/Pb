/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_GPU_PMU_H
#define PEN_GPU_PMU_H
struct device_node;

struct pen_gpu_pmu_status {
	unsigned int power_status, request, ack, idle;
	unsigned int off_and_idle;
};

/* Read-only RK3562 snapshot, not an ownership lease or DMA-drain proof.
 * Caller excludes resume/reattach before using it to release power resources.
 * EAGAIN means a transition; all errors leave the output invalid/zero.
 */
int pen_gpu_pmu_read(struct device_node *gpu, struct pen_gpu_pmu_status *status);
#endif
