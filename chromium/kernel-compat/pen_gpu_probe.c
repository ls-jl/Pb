// SPDX-License-Identifier: GPL-2.0-only
/* Opt-in, non-packaged read-only admission probe; never enables or sets a rail. */
#include <linux/device.h>
#include <linux/err.h>
#include <linux/errno.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/regulator/consumer.h>
#include <linux/string.h>

#include "pen_gpu_proxy.h"
#include "pen_gpu_platform.h"

static bool readonly_probe;
module_param(readonly_probe, bool, 0000);
static bool owner_only = true;
module_param(owner_only, bool, 0000);
static char trial[17];
module_param_string(trial, trial, sizeof(trial), 0400);
static int voltage, voltage_count, voltage_step, identity, probe_status = -EINPROGRESS;
module_param(voltage, int, 0444);
module_param(voltage_count, int, 0444);
module_param(voltage_step, int, 0444);
module_param(identity, int, 0444);
module_param(probe_status, int, 0444);

static struct platform_device *target;
static struct pen_gpu_proxy *proxy;
static struct regulator *consumer;
static struct pen_gpu_supply *owner;
static typeof(&pen_gpu_platform_get_device) platform_get;

static int pen_gpu_probe_owner(void)
{
	struct pen_gpu_supply_status backing;
	int error;

	owner = pen_gpu_supply_get(&target->dev, "mali");
	if (IS_ERR(owner)) {
		error = PTR_ERR(owner);
		owner = NULL;
		return error;
	}
	voltage = pen_gpu_supply_get_voltage(owner);
	error = pen_gpu_supply_get_status(owner, &backing);
	if (error)
		return error;
	if (voltage < 0)
		return voltage;
	if (backing.error)
		return backing.error;
	if (!voltage || backing.state != PEN_GPU_SUPPLY_IDLE)
		return -EINVAL;
	/* Owner readiness, not a proxy alias identity assertion. */
	identity = 1;
	probe_status = 0;
	pr_info("pen_gpu_probe trial=%s ready=1 owner_only=1 voltage=%d platform_owned=%d\n",
		trial, voltage, platform_get != NULL);
	return 0;
}

static int pen_gpu_probe_release(void)
{
	int error;

	if (consumer) {
		regulator_put(consumer);
		consumer = NULL;
	}
	error = pen_gpu_proxy_detach(&proxy);
	if (owner) {
		int owner_error = pen_gpu_supply_put(&owner);

		if (!error)
			error = owner_error;
	}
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

static int __init pen_gpu_probe_init(void)
{
	struct device_node *node;
	struct pen_gpu_proxy_status status;
	int error, cleanup;

	if (!readonly_probe || strlen(trial) != 16 || strspn(trial, "0123456789abcdef") != 16)
		return -EPERM;
	node = of_find_compatible_node(NULL, NULL, "arm,mali-bifrost");
	if (!node)
		return -ENODEV;
	if (of_device_is_available(node)) {
		target = of_find_device_by_node(node);
	} else {
		/* A disabled node is admitted only through our pinned, nonce-bound factory. */
		if (!owner_only) {
			of_node_put(node);
			return -ENODEV;
		}
		platform_get = symbol_get(pen_gpu_platform_get_device);
		if (!platform_get) {
			of_node_put(node);
			return -ENODEV;
		}
		target = platform_get(trial);
		if (IS_ERR(target)) {
			error = PTR_ERR(target);
			target = NULL;
			of_node_put(node);
			goto failed;
		}
	}
	if (!target) {
		of_node_put(node);
		error = -ENODEV;
		goto failed;
	}
	/* A foreign/stock driver is not an experimental target. */
	if (target->dev.of_node != node || target->dev.driver ||
	    strcmp(dev_name(&target->dev), "ff320000.gpu")) {
		of_node_put(node);
		error = -EBUSY;
		goto failed;
	}
	of_node_put(node);
	if (owner_only) {
		error = pen_gpu_probe_owner();
		if (error)
			goto failed;
		return 0;
	}
	proxy = pen_gpu_proxy_attach(&target->dev, "mali");
	if (IS_ERR(proxy)) {
		error = PTR_ERR(proxy);
		proxy = NULL;
		goto failed;
	}
	consumer = regulator_get_optional(&target->dev, "mali");
	if (IS_ERR(consumer)) {
		error = PTR_ERR(consumer);
		consumer = NULL;
		goto failed;
	}
	identity = regulator_get_drvdata(consumer) == proxy;
	voltage = regulator_get_voltage(consumer);
	voltage_count = regulator_count_voltages(consumer);
	voltage_step = regulator_get_linear_step(consumer);
	error = pen_gpu_proxy_get_status(proxy, &status);
	if (error || !identity || voltage <= 0 || voltage_count <= 0 || voltage_step < 0 ||
	    status.error || status.logical_enabled || status.closing ||
	    status.backing.state != PEN_GPU_SUPPLY_IDLE) {
		error = error ? error : -EINVAL;
		goto failed;
	}
	probe_status = 0;
	pr_info("pen_gpu_probe trial=%s ready=1 identity=%d count=%d step=%d voltage=%d\n",
		trial, identity, voltage_count, voltage_step, voltage);
	return 0;
failed:
	cleanup = pen_gpu_probe_release();
	pr_err("pen_gpu_probe trial=%s init_error=%d cleanup_error=%d\n", trial, error, cleanup);
	return error;
}

static void __exit pen_gpu_probe_exit(void)
{
	int error = pen_gpu_probe_release();

	pr_info("pen_gpu_probe trial=%s exit_status=%d\n", trial, error);
}

module_init(pen_gpu_probe_init);
module_exit(pen_gpu_probe_exit);
MODULE_DESCRIPTION("Opt-in read-only GPU supply admission probe, not a GPU driver");
MODULE_LICENSE("GPL v2");
MODULE_VERSION("readonly-3");
