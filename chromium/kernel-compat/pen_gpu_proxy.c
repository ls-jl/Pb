// SPDX-License-Identifier: GPL-2.0-only
/* GPU-local regulator leases over independently retained backing resources. */
#include <linux/device.h>
#include <linux/delay.h>
#include <linux/err.h>
#include <linux/errno.h>
#include <linux/kernel.h>
#include <linux/kref.h>
#include <linux/ktime.h>
#include <linux/list.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/regulator/driver.h>
#include <linux/regulator/machine.h>
#include <linux/slab.h>
#include <linux/string.h>

#include "pen_gpu_proxy.h"

#define PEN_PROXY_MAX_VOLTAGES 4096

struct pen_gpu_proxy {
	struct list_head retained_node;
	struct mutex lock;
	struct device *consumer;
	struct device *root;
	struct regulator_dev *rdev;
	struct pen_gpu_supply *backing;
	struct regulator_desc desc;
	struct regulator_init_data init_data;
	const char *id;
	char name[80];
	bool alias;
	bool enabled;
	bool closing;
	int error;
};

/* The stock alias API does not serialize publication; serialize our writers. */
static DEFINE_MUTEX(pen_gpu_proxy_lifecycle_lock);
static LIST_HEAD(pen_gpu_proxy_retained);

static int pen_gpu_proxy_fault(struct pen_gpu_proxy *proxy, int error)
{
	if (!proxy->error)
		proxy->error = pen_gpu_supply_mark_unknown(proxy->backing, error);
	return proxy->error;
}

static int pen_gpu_proxy_enable(struct regulator_dev *rdev)
{
	struct pen_gpu_proxy *proxy = rdev_get_drvdata(rdev);
	int error = 0;

	mutex_lock(&proxy->lock);
	if (proxy->closing)
		error = -ENODEV;
	else if (proxy->error)
		error = proxy->error;
	else if (!proxy->enabled) {
		error = pen_gpu_supply_enable(proxy->backing);
		if (error)
			error = pen_gpu_proxy_fault(proxy, error);
		else
			proxy->enabled = true;
	}
	mutex_unlock(&proxy->lock);
	return error;
}

static int pen_gpu_proxy_disable(struct regulator_dev *rdev)
{
	struct pen_gpu_proxy *proxy = rdev_get_drvdata(rdev);
	int error;

	mutex_lock(&proxy->lock);
	if (proxy->enabled && !proxy->closing && !proxy->error) {
		error = pen_gpu_supply_disable(proxy->backing);
		if (error)
			pen_gpu_proxy_fault(proxy, error);
	}
	/*
	 * Relinquish the virtual lease, not an assertion of physical power-off.
	 * A failed backing return has already transferred to the pinned owner.
	 * The driver MUST inspect status/detach's error before reporting cleanup.
	 */
	proxy->enabled = false;
	mutex_unlock(&proxy->lock);
	return 0;
}

static int pen_gpu_proxy_is_enabled(struct regulator_dev *rdev)
{
	struct pen_gpu_proxy *proxy = rdev_get_drvdata(rdev);
	int enabled;

	mutex_lock(&proxy->lock);
	enabled = proxy->enabled;
	mutex_unlock(&proxy->lock);
	return enabled;
}

static int pen_gpu_proxy_status(struct regulator_dev *rdev)
{
	struct pen_gpu_proxy *proxy = rdev_get_drvdata(rdev);
	int status;

	mutex_lock(&proxy->lock);
	status = proxy->closing || proxy->error ? REGULATOR_STATUS_ERROR :
		proxy->enabled ? REGULATOR_STATUS_ON : REGULATOR_STATUS_OFF;
	mutex_unlock(&proxy->lock);
	return status;
}

static int pen_gpu_proxy_voltage(struct regulator_dev *rdev)
{
	struct pen_gpu_proxy *proxy = rdev_get_drvdata(rdev);
	int voltage;

	mutex_lock(&proxy->lock);
	voltage = proxy->closing ? -ENODEV : proxy->error ? proxy->error :
		pen_gpu_supply_get_voltage(proxy->backing);
	mutex_unlock(&proxy->lock);
	return voltage;
}

static int pen_gpu_proxy_list_voltage(struct regulator_dev *rdev, unsigned int selector)
{
	struct pen_gpu_proxy *proxy = rdev_get_drvdata(rdev);
	int voltage;

	mutex_lock(&proxy->lock);
	voltage = proxy->closing ? -ENODEV : proxy->error ? proxy->error :
		pen_gpu_supply_list_voltage(proxy->backing, selector);
	mutex_unlock(&proxy->lock);
	return voltage;
}

static int pen_gpu_proxy_set_voltage(struct regulator_dev *rdev, int min_uv,
				     int max_uv, unsigned int *selector)
{
	struct pen_gpu_proxy *proxy = rdev_get_drvdata(rdev);
	unsigned int index;
	int error = 0, observed;

	mutex_lock(&proxy->lock);
	if (proxy->closing) {
		error = -ENODEV;
		goto out;
	}
	if (proxy->error) {
		error = proxy->error;
		goto out;
	}
	error = pen_gpu_supply_set_voltage(proxy->backing, min_uv, max_uv);
	if (error)
		goto failed;
	observed = pen_gpu_supply_get_voltage(proxy->backing);
	if (observed <= 0 || observed < min_uv || observed > max_uv) {
		error = observed < 0 ? observed : -EIO;
		goto failed;
	}
	for (index = 0; index < proxy->desc.n_voltages; ++index) {
		int voltage = pen_gpu_supply_list_voltage(proxy->backing, index);

		if (voltage < 0) {
			error = voltage;
			goto failed;
		}
		if (voltage == observed) {
			if (selector)
				*selector = index;
			goto out;
		}
	}
	error = -EIO;
failed:
	error = pen_gpu_proxy_fault(proxy, error);
out:
	mutex_unlock(&proxy->lock);
	return error;
}

static const struct regulator_ops pen_gpu_proxy_ops = {
	.enable = pen_gpu_proxy_enable,
	.disable = pen_gpu_proxy_disable,
	.is_enabled = pen_gpu_proxy_is_enabled,
	.get_status = pen_gpu_proxy_status,
	.get_voltage = pen_gpu_proxy_voltage,
	.list_voltage = pen_gpu_proxy_list_voltage,
	.set_voltage = pen_gpu_proxy_set_voltage,
};

/* Lifecycle lock held. All lookups/callbacks must be drained by the consumer. */
static int pen_gpu_proxy_destroy(struct pen_gpu_proxy *proxy)
{
	struct device *rdev_device;
	u64 deadline;
	unsigned int references;
	int error, backing_error;

	mutex_lock(&proxy->lock);
	proxy->closing = true;
	mutex_unlock(&proxy->lock);
	if (proxy->alias) {
		regulator_unregister_supply_alias(proxy->consumer, proxy->id);
		proxy->alias = false;
	}
	if (proxy->rdev) {
		/* Keep the public device alive while checking for surviving clients. */
		rdev_device = get_device(rdev_get_dev(proxy->rdev));
		pr_info("pen supply %s: closing refs=%u enabled=%d\n", proxy->id,
			kref_read(&rdev_device->kobj.kref), proxy->enabled);
		/* Stateless device-link supplier refs retire on system_long_wq. */
		/*
		 * Conservative diagnostic guard, not a stock admission guarantee.
		 * Native class/parent refs and the vendor debug consumer can exceed
		 * this registration+sentinel model. Retain; never guess extra puts.
		 */
		deadline = ktime_get_ns() + 1000000000ULL;
		while (kref_read(&rdev_device->kobj.kref) != 2 && ktime_get_ns() < deadline)
			usleep_range(2000, 4000);
		mutex_lock(&proxy->lock);
		if (kref_read(&rdev_device->kobj.kref) != 2 || proxy->enabled) {
			references = kref_read(&rdev_device->kobj.kref);
			if (!proxy->error)
				proxy->error = -EBUSY;
			error = proxy->error;
			mutex_unlock(&proxy->lock);
			put_device(rdev_device);
			list_add_tail(&proxy->retained_node, &pen_gpu_proxy_retained);
			dev_err(proxy->consumer, "pen supply %s: provider not drained; refs=%u retained=%d\n",
				proxy->id, references, error);
			return error;
		}
		mutex_unlock(&proxy->lock);
		regulator_unregister(proxy->rdev);
		proxy->rdev = NULL;
		/* Built-in rdev/root release functions, never helper release callbacks. */
		put_device(rdev_device);
	}
	if (proxy->root)
		root_device_unregister(proxy->root);
	error = proxy->error;
	backing_error = pen_gpu_supply_put(&proxy->backing);
	mutex_destroy(&proxy->lock);
	kfree(proxy);
	return error ? error : backing_error;
}

struct pen_gpu_proxy *pen_gpu_proxy_attach(struct device *dev, const char *id)
{
	struct pen_gpu_supply *backing;
	struct pen_gpu_proxy *proxy;
	struct regulator_config config = { };
	int count, step, min_uv = INT_MAX, max_uv = 0, voltage, error;
	unsigned int index;

	mutex_lock(&pen_gpu_proxy_lifecycle_lock);
	backing = pen_gpu_supply_get(dev, id);
	if (IS_ERR(backing)) {
		proxy = ERR_PTR(PTR_ERR(backing));
		goto out;
	}
	proxy = kzalloc(sizeof(*proxy), GFP_KERNEL);
	if (!proxy) {
		pen_gpu_supply_put(&backing);
		proxy = ERR_PTR(-ENOMEM);
		goto out;
	}
	mutex_init(&proxy->lock);
	proxy->backing = backing;
	proxy->consumer = dev;
	proxy->id = !strcmp(id, "mali") ? "mali" : "mem";
	error = snprintf(proxy->name, sizeof(proxy->name), "pen-gpu-%s-%s", dev_name(dev), proxy->id);
	if (error < 0 || error >= (int)sizeof(proxy->name)) {
		error = -EINVAL;
		goto failed;
	}
	count = pen_gpu_supply_count_voltages(backing);
	if (count <= 0 || count > PEN_PROXY_MAX_VOLTAGES) {
		error = count < 0 ? count : -EOPNOTSUPP;
		goto failed;
	}
	for (index = 0; index < (unsigned int)count; ++index) {
		voltage = pen_gpu_supply_list_voltage(backing, index);
		if (voltage < 0) {
			error = voltage;
			goto failed;
		}
		if (voltage) {
			min_uv = min(min_uv, voltage);
			max_uv = max(max_uv, voltage);
		}
	}
	step = pen_gpu_supply_get_linear_step(backing);
	voltage = pen_gpu_supply_get_voltage(backing);
	if (!max_uv || step < 0 || voltage <= 0) {
		error = step < 0 ? step : voltage < 0 ? voltage : -EOPNOTSUPP;
		goto failed;
	}
	proxy->desc.name = proxy->name;
	proxy->desc.owner = THIS_MODULE;
	proxy->desc.type = REGULATOR_VOLTAGE;
	proxy->desc.ops = &pen_gpu_proxy_ops;
	proxy->desc.n_voltages = count;
	proxy->desc.uV_step = step;
	proxy->init_data.constraints.name = proxy->name;
	proxy->init_data.constraints.min_uV = min_uv;
	proxy->init_data.constraints.max_uV = max_uv;
	proxy->init_data.constraints.valid_ops_mask = REGULATOR_CHANGE_VOLTAGE | REGULATOR_CHANGE_STATUS;
	proxy->root = root_device_register(proxy->name);
	if (IS_ERR(proxy->root)) {
		error = PTR_ERR(proxy->root);
		proxy->root = NULL;
		goto failed;
	}
	config.dev = proxy->root;
	config.driver_data = proxy;
	config.init_data = &proxy->init_data;
	proxy->rdev = regulator_register(&proxy->desc, &config);
	if (IS_ERR(proxy->rdev)) {
		error = PTR_ERR(proxy->rdev);
		proxy->rdev = NULL;
		goto failed;
	}
	pr_info("pen supply %s: registered refs=%u\n", proxy->id,
		kref_read(&rdev_get_dev(proxy->rdev)->kobj.kref));
	error = regulator_register_supply_alias(dev, proxy->id, proxy->root, proxy->name);
	if (error)
		goto failed;
	proxy->alias = true;
	goto out;
failed:
	pen_gpu_proxy_destroy(proxy);
	proxy = ERR_PTR(error);
out:
	mutex_unlock(&pen_gpu_proxy_lifecycle_lock);
	return proxy;
}
EXPORT_SYMBOL_GPL(pen_gpu_proxy_attach);

int pen_gpu_proxy_get_status(struct pen_gpu_proxy *proxy, struct pen_gpu_proxy_status *status)
{
	if (IS_ERR_OR_NULL(proxy) || !status)
		return -EINVAL;
	mutex_lock(&proxy->lock);
	pen_gpu_supply_get_status(proxy->backing, &status->backing);
	status->error = proxy->error;
	status->logical_enabled = proxy->enabled;
	status->closing = proxy->closing;
	mutex_unlock(&proxy->lock);
	return 0;
}
EXPORT_SYMBOL_GPL(pen_gpu_proxy_get_status);

int pen_gpu_proxy_detach(struct pen_gpu_proxy **handle)
{
	struct pen_gpu_proxy *proxy;
	int error = 0;

	if (!handle || IS_ERR(*handle))
		return -EINVAL;
	mutex_lock(&pen_gpu_proxy_lifecycle_lock);
	proxy = *handle;
	*handle = NULL;
	if (proxy)
		error = pen_gpu_proxy_destroy(proxy);
	mutex_unlock(&pen_gpu_proxy_lifecycle_lock);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_proxy_detach);
