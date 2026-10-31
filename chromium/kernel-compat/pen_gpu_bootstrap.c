// SPDX-License-Identifier: GPL-2.0-only
/* Explicit, non-packaged calibration + prepare/return trial; no GPU jobs. */
#include <linux/device.h>
#include <linux/err.h>
#include <linux/errno.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/string.h>

#include "pen_gpu_opps.h"
#include "pen_gpu_platform.h"

static bool prepare_probe;
module_param(prepare_probe, bool, 0000);
static char trial[17];
module_param_string(trial, trial, sizeof(trial), 0400);
static int probe_status = -EINPROGRESS, selector, opp_count, active_clocks, frequency_mhz, floor_uv;
module_param(probe_status, int, 0444);
module_param(selector, int, 0444);
module_param(opp_count, int, 0444);
module_param(active_clocks, int, 0444);
module_param(frequency_mhz, int, 0444);
module_param(floor_uv, int, 0444);

static struct platform_device *target;
static struct pen_gpu_opps *policy;
static struct pen_gpu_domain *domain;
static typeof(&pen_gpu_platform_get_device) platform_get;

static int pen_gpu_bootstrap_release(void)
{
	int error = 0, returned;

	if (domain) {
		error = pen_gpu_domain_power_off(domain);
		if (error == -EBUSY)
			pen_gpu_domain_abort(domain, error);
		returned = pen_gpu_domain_put(&domain);
		if (!error)
			error = returned;
	}
	returned = pen_gpu_opps_put(&policy);
	if (!error)
		error = returned;
	if (target) {
		put_device(&target->dev);
		target = NULL;
	}
	if (platform_get) {
		symbol_put(pen_gpu_platform_get_device);
		platform_get = NULL;
	}
	return error;
}

static int __init pen_gpu_bootstrap_init(void)
{
	struct device_node *node;
	struct pen_gpu_opp_snapshot snapshot;
	struct pen_gpu_domain_status status;
	int error, returned;

	if (!prepare_probe || strlen(trial) != 16 || strspn(trial, "0123456789abcdef") != 16)
		return -EPERM;
	node = of_find_node_by_path("/gpu@ff320000");
	if (!node)
		return -ENODEV;
	if (!of_device_is_compatible(node, "arm,mali-bifrost")) {
		of_node_put(node);
		return -ENODEV;
	}
	if (of_device_is_available(node)) {
		target = of_find_device_by_node(node);
	} else {
		platform_get = symbol_get(pen_gpu_platform_get_device);
		if (platform_get)
			target = platform_get(trial);
	}
	if (IS_ERR_OR_NULL(target)) {
		error = target ? PTR_ERR(target) : -ENODEV;
		target = NULL;
		of_node_put(node);
		goto failed;
	}
	device_lock(&target->dev);
	error = target->dev.of_node != node || target->dev.driver ||
		strcmp(dev_name(&target->dev), "ff320000.gpu") ? -EBUSY : 0;
	device_unlock(&target->dev);
	of_node_put(node);
	if (error)
		goto failed;
	policy = pen_gpu_opps_get(&target->dev);
	if (IS_ERR(policy)) {
		error = PTR_ERR(policy);
		policy = NULL;
		goto failed;
	}
	error = pen_gpu_opps_snapshot(policy, &snapshot);
	if (error)
		goto failed;
	domain = pen_gpu_domain_get(&target->dev, snapshot.opps, snapshot.count,
				    snapshot.opps[0].hz, snapshot.voltage_floor);
	if (IS_ERR(domain)) {
		error = PTR_ERR(domain);
		domain = NULL;
		goto failed;
	}
	error = pen_gpu_domain_prepare(domain);
	if (error)
		goto failed;
	error = pen_gpu_domain_get_status(domain, &status);
	if (error)
		goto failed;
	if (status.state != PEN_GPU_DOMAIN_PREPARED || status.active_clocks != PEN_GPU_DOMAIN_CLOCKS) {
		error = -EINVAL;
		goto failed;
	}
	selector = snapshot.voltage_selector;
	opp_count = snapshot.count;
	active_clocks = status.active_clocks;
	frequency_mhz = status.applied_hz / 1000000;
	floor_uv = snapshot.voltage_floor;
	probe_status = 0;
	pr_info("pen_gpu_bootstrap trial=%s ready=1 selector=%d opps=%d clocks=%d rate_mhz=%d floor_uv=%d platform_owned=%d\n",
		trial, selector, opp_count, active_clocks, frequency_mhz, floor_uv, platform_get != NULL);
	return 0;
failed:
	returned = pen_gpu_bootstrap_release();
	pr_err("pen_gpu_bootstrap trial=%s init_error=%d cleanup_error=%d\n", trial, error, returned);
	return error;
}

static void __exit pen_gpu_bootstrap_exit(void)
{
	int error = pen_gpu_bootstrap_release();

	pr_info("pen_gpu_bootstrap trial=%s exit_status=%d\n", trial, error);
}

module_init(pen_gpu_bootstrap_init);
module_exit(pen_gpu_bootstrap_exit);
MODULE_DESCRIPTION("Explicit stock GPU bootstrap trial, no Mali bind or GPU jobs");
MODULE_LICENSE("GPL v2");
MODULE_VERSION("bootstrap-1");
