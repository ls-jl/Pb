// SPDX-License-Identifier: GPL-2.0-only
/* Explicit read-only observer. Does not attach Mali or change power state. */
#include <linux/errno.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/string.h>
#include "pen_gpu_pmu.h"

static bool readonly_probe;
static char trial[17];
static struct pen_gpu_pmu_status snapshot;
module_param(readonly_probe, bool, 0000);
module_param_string(trial, trial, sizeof(trial), 0400);
module_param_named(power_status, snapshot.power_status, uint, 0444);
module_param_named(request, snapshot.request, uint, 0444);
module_param_named(ack, snapshot.ack, uint, 0444);
module_param_named(idle, snapshot.idle, uint, 0444);
module_param_named(off_and_idle, snapshot.off_and_idle, uint, 0444);

static int __init pen_gpu_pmu_probe_init(void)
{
	struct device_node *gpu;
	int error;

	if (!readonly_probe || strlen(trial) != 16 || strspn(trial, "0123456789abcdef") != 16)
		return -EPERM;
	gpu = of_find_node_opts_by_path("/gpu@ff320000", NULL);
	if (!gpu)
		return -ENODEV;
	error = pen_gpu_pmu_read(gpu, &snapshot);
	of_node_put(gpu);
	if (!error)
		pr_info("pen_gpu_pmu trial=%s off_idle=%u power=%x request=%x ack=%x idle=%x\n",
			trial, snapshot.off_and_idle, snapshot.power_status, snapshot.request,
			snapshot.ack, snapshot.idle);
	return error;
}

static void __exit pen_gpu_pmu_probe_exit(void)
{
	pr_info("pen_gpu_pmu trial=%s observer closed\n", trial);
}
module_init(pen_gpu_pmu_probe_init);
module_exit(pen_gpu_pmu_probe_exit);
MODULE_LICENSE("GPL v2");
MODULE_VERSION("pmu-readonly-1");
MODULE_DESCRIPTION("Read-only RK3562 GPU PMU snapshot; not DMA quiescence proof");
