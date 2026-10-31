// SPDX-License-Identifier: GPL-2.0-only
/* Owned temperature subscription and QoS, no private Rockchip monitor instance. */
#include <linux/device.h>
#include <linux/err.h>
#include <linux/errno.h>
#include <linux/kernel.h>
#include <linux/list.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/notifier.h>
#include <linux/of.h>
#include <linux/pm_qos.h>
#include <linux/slab.h>
#include <linux/string.h>
#include <linux/thermal.h>
#include <linux/workqueue.h>
#include <soc/rockchip/rockchip_system_monitor.h>
#include "pen_gpu_opps.h"
#include "pen_gpu_thermal.h"

#define PEN_GPU_THERMAL_OWNERS 8
#define PEN_GPU_THERMAL_POLL_MS 2000

struct pen_gpu_thermal {
	struct list_head node;
	struct mutex apply_lock, close_lock;
	struct device *dev;
	struct pen_gpu_domain *domain;
	struct pen_gpu_opps *policy;
	struct notifier_block notifier;
	struct delayed_work work;
	struct dev_pm_qos_request qos;
	char zone[THERMAL_NAME_LENGTH];
	bool registered, stopped, drained, retained;
	int error;
};
static LIST_HEAD(pen_gpu_thermals);
static DEFINE_MUTEX(pen_gpu_thermals_lock);
static unsigned int pen_gpu_thermals_count;

static int pen_gpu_thermal_zone_name(struct pen_gpu_thermal *thermal)
{
	struct device_node *node = NULL;
	const char *name;
	bool found = false;
	int error;

	while ((node = of_find_compatible_node(node, NULL, "rockchip,system-monitor"))) {
		if (!of_device_is_available(node))
			continue;
		if (found) {
			of_node_put(node);
			return -EINVAL;
		}
		error = of_property_read_string(node, "rockchip,thermal-zone", &name);
		if (!error)
			error = strscpy(thermal->zone, name, sizeof(thermal->zone));
		if (error < 0 || !thermal->zone[0]) {
			of_node_put(node);
			return error < 0 ? error : -EINVAL;
		}
		found = true;
	}
	return found ? 0 : -ENODEV;
}

/* Only apply_lock, never Mali platform/target or devfreq locks, spans notifications. */
static int pen_gpu_thermal_sample(struct pen_gpu_thermal *thermal, bool update_qos,
	enum pen_gpu_policy_result *result)
{
	struct thermal_zone_device *zone;
	struct pen_gpu_opp_snapshot snapshot;
	unsigned long khz;
	int temperature, error;

	*result = PEN_GPU_POLICY_REGULAR;
	zone = thermal_zone_get_zone_by_name(thermal->zone);
	if (IS_ERR(zone))
		return PTR_ERR(zone);
	error = thermal_zone_get_temp(zone, &temperature);
	if (error)
		return error;
	if (temperature == THERMAL_TEMP_INVALID)
		return -EINVAL;
	error = pen_gpu_opps_temperature_result(thermal->policy, thermal->domain,
		temperature, &snapshot, result);
	if (error || !update_qos)
		return error;
	khz = snapshot.maximum_hz ? snapshot.maximum_hz / 1000 : PM_QOS_MAX_FREQUENCY_DEFAULT_VALUE;
	if (!khz || khz > INT_MAX)
		return -ERANGE;
	error = dev_pm_qos_update_request(&thermal->qos, khz);
	return error < 0 ? error : 0;
}

static int pen_gpu_thermal_update_locked(struct pen_gpu_thermal *thermal)
{
	enum pen_gpu_policy_result result;
	int error;

	if (thermal->stopped)
		return -ESHUTDOWN;
	if (thermal->error)
		return thermal->error;
	error = pen_gpu_thermal_sample(thermal, true, &result);
	if (error) {
		WRITE_ONCE(thermal->error, error);
		if (result == PEN_GPU_POLICY_CLIENT_STOPPED) {
			dev_err(thermal->dev, "pen GPU thermal update stopped with client=%d; known provider state preserved\n", error);
		} else {
			pen_gpu_domain_abort(thermal->domain, error);
			dev_err(thermal->dev, "pen GPU thermal update failed=%d; domain retained\n", error);
		}
	}
	return error;
}

int pen_gpu_thermal_refresh(struct pen_gpu_thermal *thermal)
{
	int error;

	if (IS_ERR_OR_NULL(thermal))
		return -ENODEV;
	mutex_lock(&thermal->apply_lock);
	error = pen_gpu_thermal_update_locked(thermal);
	mutex_unlock(&thermal->apply_lock);
	/* A queued worker may be waiting for apply_lock; join only after unlocking. */
	if (error && error != -ESHUTDOWN)
		cancel_delayed_work_sync(&thermal->work);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_thermal_refresh);

static void pen_gpu_thermal_work(struct work_struct *work)
{
	struct pen_gpu_thermal *thermal = container_of(to_delayed_work(work), struct pen_gpu_thermal, work);

	mutex_lock(&thermal->apply_lock);
	if (!thermal->stopped && !thermal->error) {
		if (!pen_gpu_thermal_update_locked(thermal)) {
			mod_delayed_work(system_freezable_wq, &thermal->work,
				msecs_to_jiffies(PEN_GPU_THERMAL_POLL_MS));
		}
	}
	mutex_unlock(&thermal->apply_lock);
}

static int pen_gpu_thermal_notify(struct notifier_block *notifier, unsigned long event, void *data)
{
	struct pen_gpu_thermal *thermal = container_of(notifier, struct pen_gpu_thermal, notifier);

	if (event != SYSTEM_MONITOR_CHANGE_TEMP || !data)
		return NOTIFY_DONE;
	/* Coalesce wakeups, then read the configured sensor, not an older payload. */
	mutex_lock(&thermal->apply_lock);
	if (!thermal->stopped && !thermal->error)
		mod_delayed_work(system_freezable_wq, &thermal->work, 0);
	mutex_unlock(&thermal->apply_lock);
	return NOTIFY_OK;
}

void pen_gpu_thermal_stop(struct pen_gpu_thermal *thermal)
{
	bool registered;

	if (IS_ERR_OR_NULL(thermal))
		return;
	mutex_lock(&thermal->close_lock);
	if (thermal->drained) {
		mutex_unlock(&thermal->close_lock);
		return;
	}
	mutex_lock(&thermal->apply_lock);
	thermal->stopped = true;
	registered = thermal->registered;
	thermal->registered = false;
	mutex_unlock(&thermal->apply_lock);
	if (registered)
		rockchip_system_monitor_unregister_notifier(&thermal->notifier);
	cancel_delayed_work_sync(&thermal->work);
	thermal->drained = true;
	mutex_unlock(&thermal->close_lock);
}
EXPORT_SYMBOL_GPL(pen_gpu_thermal_stop);

static void pen_gpu_thermal_free(struct pen_gpu_thermal *thermal)
{
	struct device *dev = thermal->dev;

	mutex_lock(&pen_gpu_thermals_lock);
	list_del(&thermal->node);
	--pen_gpu_thermals_count;
	mutex_unlock(&pen_gpu_thermals_lock);
	mutex_destroy(&thermal->apply_lock);
	mutex_destroy(&thermal->close_lock);
	kfree(thermal);
	put_device(dev);
	module_put(THIS_MODULE);
}

static int pen_gpu_thermal_retain(struct pen_gpu_thermal **owner, int error)
{
	struct pen_gpu_thermal *thermal = *owner;

	/* Stopped callbacks cannot dereference these borrowed owners again. */
	thermal->domain = NULL;
	thermal->policy = NULL;
	thermal->retained = true;
	WRITE_ONCE(thermal->error, error < 0 ? error : -EIO);
	*owner = NULL;
	dev_err(thermal->dev, "pen GPU thermal QoS retained independently until reboot\n");
	return thermal->error;
}

int pen_gpu_thermal_put(struct pen_gpu_thermal **owner)
{
	struct pen_gpu_thermal *thermal;
	int error = 0;

	if (!owner || !*owner)
		return 0;
	thermal = *owner;
	pen_gpu_thermal_stop(thermal);
	if (freq_qos_request_active(&thermal->qos.data.freq)) {
		error = dev_pm_qos_remove_request(&thermal->qos);
		if (error < 0 && freq_qos_request_active(&thermal->qos.data.freq))
			return pen_gpu_thermal_retain(owner, error);
	}
	*owner = NULL;
	pen_gpu_thermal_free(thermal);
	return error < 0 ? error : 0;
}
EXPORT_SYMBOL_GPL(pen_gpu_thermal_put);

int pen_gpu_thermal_abort(struct pen_gpu_thermal **owner, int error)
{
	if (!owner || !*owner)
		return 0;
	pen_gpu_thermal_stop(*owner);
	return pen_gpu_thermal_retain(owner, error);
}
EXPORT_SYMBOL_GPL(pen_gpu_thermal_abort);

int pen_gpu_thermal_error(struct pen_gpu_thermal *thermal)
{
	return IS_ERR_OR_NULL(thermal) ? -ENODEV : READ_ONCE(thermal->error);
}
EXPORT_SYMBOL_GPL(pen_gpu_thermal_error);

struct pen_gpu_thermal *pen_gpu_thermal_get(struct device *dev,
	struct pen_gpu_domain *domain, struct pen_gpu_opps *policy)
{
	struct pen_gpu_thermal *thermal, *other;
	struct pen_gpu_opp_snapshot snapshot;
	struct pen_gpu_domain_status status;
	enum pen_gpu_policy_result result;
	unsigned long khz;
	int error;

	if (!dev || IS_ERR_OR_NULL(domain) || IS_ERR_OR_NULL(policy))
		return ERR_PTR(-EINVAL);
	if (!try_module_get(THIS_MODULE))
		return ERR_PTR(-ENODEV);
	thermal = kzalloc(sizeof(*thermal), GFP_KERNEL);
	if (!thermal) {
		module_put(THIS_MODULE);
		return ERR_PTR(-ENOMEM);
	}
	thermal->dev = get_device(dev);
	thermal->domain = domain;
	thermal->policy = policy;
	mutex_init(&thermal->apply_lock);
	mutex_init(&thermal->close_lock);
	INIT_DELAYED_WORK(&thermal->work, pen_gpu_thermal_work);
	thermal->notifier.notifier_call = pen_gpu_thermal_notify;
	mutex_lock(&pen_gpu_thermals_lock);
	list_for_each_entry(other, &pen_gpu_thermals, node)
		if (other->dev == dev) {
			error = -EBUSY;
			goto rejected;
		}
	if (pen_gpu_thermals_count == PEN_GPU_THERMAL_OWNERS) {
		error = -ENOSPC;
		goto rejected;
	}
	list_add_tail(&thermal->node, &pen_gpu_thermals);
	++pen_gpu_thermals_count;
	mutex_unlock(&pen_gpu_thermals_lock);
	error = pen_gpu_thermal_zone_name(thermal);
	if (!error)
		error = pen_gpu_opps_snapshot(policy, &snapshot);
	if (!error)
		error = pen_gpu_domain_check_policy(domain, dev, snapshot.opps, snapshot.count);
	if (!error)
		error = pen_gpu_domain_get_status(domain, &status);
	if (!error && status.state != PEN_GPU_DOMAIN_OFF && status.state != PEN_GPU_DOMAIN_PREPARED)
		error = status.state == PEN_GPU_DOMAIN_UNKNOWN ? (status.error ? status.error : -EIO) : -EBUSY;
	if (!error)
		error = pen_gpu_thermal_sample(thermal, false, &result);
	if (!error)
		error = pen_gpu_opps_snapshot(policy, &snapshot);
	if (error)
		goto failed;
	khz = snapshot.maximum_hz ? snapshot.maximum_hz / 1000 : PM_QOS_MAX_FREQUENCY_DEFAULT_VALUE;
	if (!khz || khz > INT_MAX) {
		error = -ERANGE;
		goto failed;
	}
	error = dev_pm_qos_add_request(dev, &thermal->qos, DEV_PM_QOS_MAX_FREQUENCY, khz);
	if (error < 0)
		goto failed;
	error = rockchip_system_monitor_register_notifier(&thermal->notifier);
	if (error)
		goto failed;
	mutex_lock(&thermal->apply_lock);
	thermal->registered = true;
	/* Close the initial-read/subscription gap before admitting real GPU work. */
	error = pen_gpu_thermal_sample(thermal, true, &result);
	if (!error)
		mod_delayed_work(system_freezable_wq, &thermal->work, msecs_to_jiffies(PEN_GPU_THERMAL_POLL_MS));
	mutex_unlock(&thermal->apply_lock);
	if (!error)
		return thermal;
failed:
	pen_gpu_thermal_put(&thermal);
	return ERR_PTR(error);
rejected:
	mutex_unlock(&pen_gpu_thermals_lock);
	mutex_destroy(&thermal->apply_lock);
	mutex_destroy(&thermal->close_lock);
	put_device(dev);
	kfree(thermal);
	module_put(THIS_MODULE);
	return ERR_PTR(error);
}
EXPORT_SYMBOL_GPL(pen_gpu_thermal_get);
