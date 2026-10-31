// SPDX-License-Identifier: GPL-2.0-only
/*
 * OTP/temperature policy based on Rockchip's rockchip_opp_select.c and
 * rockchip_system_monitor.c, Copyright (c) 2017, 2019
 * Fuzhou Rockchip Electronics Co., Ltd.
 * Modified 2026-10-26: module-owned public-API metadata and explicit lifetimes;
 * no private core structures, measurement fallback or regulator provider.
 */
#include <linux/device.h>
#include <linux/err.h>
#include <linux/errno.h>
#include <linux/kernel.h>
#include <linux/list.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/nvmem-consumer.h>
#include <linux/of.h>
#include <linux/pm_opp.h>
#include <linux/slab.h>
#include <linux/string.h>
#include <linux/thermal.h>

#include "pen_gpu_opps.h"

#define PEN_GPU_TEMP_ROWS 16
#define PEN_GPU_OPP_OWNERS 8

struct pen_gpu_temp_limit {
	int temperature;
	unsigned long hz;
};

struct pen_gpu_opps {
	struct list_head node;
	struct mutex update_lock, snapshot_lock;
	struct device *dev;
	struct opp_table *table;
	struct pen_gpu_opp_snapshot published;
	unsigned int original_voltage[PEN_GPU_DOMAIN_MAX_OPPS];
	struct pen_gpu_temp_limit limits[PEN_GPU_TEMP_ROWS];
	unsigned int limit_count, cold_floor;
	unsigned long hot_limit, cold_limit;
	int low, high, hysteresis;
	bool cold, hot, named, added, closing;
};

static LIST_HEAD(pen_gpu_opp_owners);
static DEFINE_MUTEX(pen_gpu_opp_owners_lock);
static unsigned int pen_gpu_opp_owners_count;

static int pen_gpu_opps_cell(struct device_node *np, const char *name, void *out, size_t bytes)
{
	struct nvmem_cell *cell;
	void *value;
	size_t length;
	int error = 0;

	cell = of_nvmem_cell_get(np, name);
	if (IS_ERR(cell))
		return PTR_ERR(cell);
	value = nvmem_cell_read(cell, &length);
	if (IS_ERR(value))
		error = PTR_ERR(value);
	else {
		if (length != bytes)
			error = -EINVAL;
		else
			memcpy(out, value, bytes);
		kfree(value);
	}
	nvmem_cell_put(cell);
	return error;
}

static int pen_gpu_opps_selector(struct device_node *np, int *selection)
{
	const char *key = "rockchip,pvtm-voltage-sel";
	u8 bytes[2];
	u32 minimum, maximum, chosen, value, previous = 0;
	int elements, error, i;

	*selection = -1;
	if (!of_property_read_bool(np, key))
		return 0;
	error = pen_gpu_opps_cell(np, "pvtm", bytes, sizeof(bytes));
	if (error)
		return error;
	value = bytes[0] | ((u32)bytes[1] << 8);
	if (!value)
		return -EOPNOTSUPP; /* No unowned clock/voltage measurement fallback. */
	if (!of_property_read_bool(np, "rockchip,pvtm-pvtpll"))
		value *= 10;
	elements = of_property_count_u32_elems(np, key);
	if (elements <= 0 || elements % 3 || elements > 3 * PEN_GPU_DOMAIN_MAX_OPPS)
		return -EINVAL;
	for (i = 0; i < elements; i += 3) {
		error = of_property_read_u32_index(np, key, i, &minimum);
		if (!error)
			error = of_property_read_u32_index(np, key, i + 1, &maximum);
		if (!error)
			error = of_property_read_u32_index(np, key, i + 2, &chosen);
		if (error)
			return error;
		if (maximum < minimum || minimum > INT_MAX || (i && minimum <= previous) || chosen > INT_MAX)
			return -EINVAL;
		/* Match the OEM's last-minimum selector, not a new interval rule. */
		if (value >= minimum)
			*selection = chosen;
		previous = minimum;
	}
	return *selection < 0 ? -EINVAL : 0;
}

static int pen_gpu_opps_optional_u32(struct device_node *np, const char *key, u32 fallback, u32 *value)
{
	*value = fallback;
	return of_property_read_bool(np, key) ? of_property_read_u32(np, key, value) : 0;
}

static int pen_gpu_opps_temperature_config(struct pen_gpu_opps *opps, struct device_node *np)
{
	const char *key = "rockchip,temp-freq-table";
	u32 low, high, hyst, floor, khz, temperature;
	unsigned int i;
	int count, error;

	error = pen_gpu_opps_optional_u32(np, "rockchip,low-temp", (u32)INT_MIN, &low);
	if (!error)
		error = pen_gpu_opps_optional_u32(np, "rockchip,high-temp", INT_MAX, &high);
	if (!error)
		error = pen_gpu_opps_optional_u32(np, "rockchip,temp-hysteresis", 0, &hyst);
	if (!error)
		error = pen_gpu_opps_optional_u32(np, "rockchip,low-temp-min-volt", 0, &floor);
	if (error)
		return error;
	if (hyst > INT_MAX || floor > INT_MAX ||
	    (s64)(s32)low + hyst > (s32)high)
		return -EINVAL;
	opps->low = (s32)low;
	opps->high = (s32)high;
	opps->hysteresis = hyst;
	opps->cold_floor = floor;
	if (!of_property_read_bool(np, key))
		key = "rockchip,high-temp-limit-table";
	if (of_property_read_bool(np, key)) {
		count = of_property_count_u32_elems(np, key);
		if (count <= 0 || count % 2 || count > 2 * PEN_GPU_TEMP_ROWS)
			return -EINVAL;
		for (i = 0; i < (unsigned int)count / 2; ++i) {
			error = of_property_read_u32_index(np, key, 2 * i, &temperature);
			if (!error)
				error = of_property_read_u32_index(np, key, 2 * i + 1, &khz);
			if (error)
				return error;
			if (!khz || (u64)khz * 1000 > ULONG_MAX ||
			    (i && (s32)temperature <= opps->limits[i - 1].temperature))
				return -EINVAL;
			opps->limits[i].temperature = (s32)temperature;
			opps->limits[i].hz = (unsigned long)khz * 1000;
		}
		opps->limit_count = count / 2;
	} else {
		error = pen_gpu_opps_optional_u32(np, "rockchip,high-temp-max-freq", 0, &khz);
		if (error || (u64)khz * 1000 > ULONG_MAX)
			return -EINVAL;
		opps->hot_limit = (unsigned long)khz * 1000;
	}
	return 0;
}

static int pen_gpu_opps_catalogue(struct pen_gpu_opps *opps, struct device_node *np)
{
	static const char * const unsupported[] = {
		"opp-shared", "rockchip,supported-hw", "rockchip,leakage-voltage-sel",
		"rockchip,leakage-scaling-sel", "rockchip,pvtm-scaling-sel", "rockchip,bin-scaling-sel",
		"rockchip,bin-voltage-sel", "rockchip,avs", "rockchip,avs-enable", "rockchip,avs-scale",
		"rockchip,board-irdrop", "rockchip,evb-irdrop", "rockchip,low-temp-adjust-volt",
	};
	struct device_node *child;
	struct pen_gpu_domain_opp row;
	u8 otp[6] = { 0 }, mbist = 0;
	u32 minimum, maximum, voltage, global_max, floor = 0, hot_voltage;
	u64 hz, adjusted;
	unsigned int i, j, count;
	int error, elements;
	char property[32];

	for (i = 0; i < ARRAY_SIZE(unsupported); ++i)
		if (of_property_read_bool(np, unsupported[i]))
			return -EOPNOTSUPP;
	error = pen_gpu_opps_selector(np, &opps->published.voltage_selector);
	if (error)
		return error;
	if (of_property_match_string(np, "nvmem-cell-names", "opp-info") >= 0) {
		error = pen_gpu_opps_cell(np, "opp-info", otp, sizeof(otp));
		if (error)
			return error;
		if (otp[5])
			return -EOPNOTSUPP; /* PVTPLL length programming needs its owned adapter. */
		if (otp[4] && (otp[0] | ((u32)otp[1] << 8)) > (otp[2] | ((u32)otp[3] << 8)))
			return -EINVAL;
	}
	if (of_property_match_string(np, "nvmem-cell-names", "mbist-vmin") >= 0) {
		error = pen_gpu_opps_cell(np, "mbist-vmin", &mbist, sizeof(mbist));
		if (error)
			return error;
		if (mbist && of_property_read_u32_index(np, "mbist-vmin", mbist - 1, &floor))
			return -EINVAL;
	}
	error = pen_gpu_opps_optional_u32(np, "rockchip,max-volt", INT_MAX, &global_max);
	if (!error)
		error = pen_gpu_opps_optional_u32(np, "rockchip,high-temp-max-volt", INT_MAX, &hot_voltage);
	if (error)
		return error;
	if (!global_max || global_max > INT_MAX)
		return -EINVAL;
	for_each_available_child_of_node(np, child) {
		if (opps->published.count == PEN_GPU_DOMAIN_MAX_OPPS ||
		    of_property_read_bool(child, "opp-supported-hw") ||
		    of_property_read_bool(child, "required-opps")) {
			error = -EOPNOTSUPP;
			goto child_failed;
		}
		error = of_property_read_u64(child, "opp-hz", &hz);
		if (error || !hz || (u64)(unsigned long)hz != hz || hz < PEN_GPU_DOMAIN_STANDBY_HZ) {
			error = -EINVAL;
			goto child_failed;
		}
		snprintf(property, sizeof(property), "opp-microvolt-L%d", opps->published.voltage_selector);
		if (opps->published.voltage_selector < 0 || !of_property_read_bool(child, property))
			strscpy(property, "opp-microvolt", sizeof(property));
		elements = of_property_count_u32_elems(child, property);
		if (elements != 1 && elements != 3) {
			error = -EINVAL;
			goto child_failed;
		}
		error = of_property_read_u32_index(child, property, 0, &voltage);
		if (error)
			goto child_failed;
		minimum = maximum = voltage;
		if (elements == 3) {
			error = of_property_read_u32_index(child, property, 1, &minimum);
			if (!error)
				error = of_property_read_u32_index(child, property, 2, &maximum);
		}
		if (error)
			goto child_failed;
		if (!minimum || minimum > voltage || voltage > maximum || maximum > INT_MAX) {
			error = -EINVAL;
			goto child_failed;
		}
		adjusted = voltage;
		if (otp[4] && hz >= ((u32)otp[0] | ((u32)otp[1] << 8)) * 1000000ULL &&
		    hz <= ((u32)otp[2] | ((u32)otp[3] << 8)) * 1000000ULL) {
			adjusted += (unsigned int)otp[4] * 1000;
			if (adjusted > maximum)
				adjusted = maximum;
		}
		if (adjusted < floor)
			adjusted = floor;
		if (maximum > global_max)
			maximum = global_max;
		if (adjusted > maximum || opps->cold_floor > maximum) {
			error = -EOPNOTSUPP;
			goto child_failed;
		}
		row = (struct pen_gpu_domain_opp){ (unsigned long)hz, adjusted, maximum };
		count = opps->published.count;
		for (i = 0; i < count && opps->published.opps[i].hz < hz; ++i)
			;
		if (i < count && opps->published.opps[i].hz == hz) {
			error = -EEXIST;
			goto child_failed;
		}
		for (j = count; j > i; --j) {
			opps->published.opps[j] = opps->published.opps[j - 1];
			opps->original_voltage[j] = opps->original_voltage[j - 1];
		}
		opps->published.opps[i] = row;
		opps->original_voltage[i] = voltage;
		++opps->published.count;
	}
	if (!opps->published.count)
		return -ENOENT;
	for (i = 0; i < opps->published.count; ++i) {
		if (i && opps->published.opps[i].microvolt < opps->published.opps[i - 1].microvolt)
			return -EOPNOTSUPP;
	}
	/* Preserve the OEM's first-reached voltage ceiling frequency limit. */
	for (i = 0; i + 1 < opps->published.count; ++i) {
		voltage = opps->published.opps[i].microvolt;
		if (voltage < opps->cold_floor)
			voltage = opps->cold_floor;
		if (voltage == global_max) {
			opps->cold_limit = opps->published.opps[i].hz;
			break;
		}
	}
	if (!opps->limit_count && hot_voltage < INT_MAX) {
		unsigned long safe = 0;
		for (i = 0; i < opps->published.count; ++i) {
			if (opps->published.opps[i].microvolt > hot_voltage)
				break;
			safe = opps->published.opps[i].hz;
			if (opps->published.opps[i].microvolt == hot_voltage)
				break;
		}
		if (!safe)
			return -EOPNOTSUPP;
		if (!opps->hot_limit || safe < opps->hot_limit)
			opps->hot_limit = safe;
	}
	if (opps->hot_limit && opps->hot_limit < opps->published.opps[0].hz)
		return -EOPNOTSUPP;
	for (i = 0; i < opps->limit_count; ++i)
		if (opps->limits[i].hz < opps->published.opps[0].hz)
			return -EOPNOTSUPP;
	return 0;
child_failed:
	of_node_put(child);
	return error;
}

static int pen_gpu_opps_metadata(struct pen_gpu_opps *opps, unsigned int floor)
{
	unsigned int i, uv;
	int error;

	for (i = 0; i < opps->published.count; ++i) {
		uv = opps->published.opps[i].microvolt;
		if (floor > uv)
			uv = floor;
		error = dev_pm_opp_adjust_voltage(opps->dev, opps->published.opps[i].hz,
			uv, uv, opps->published.opps[i].max_microvolt);
		if (error)
			return error;
	}
	return 0;
}

static int pen_gpu_opps_remove(struct pen_gpu_opps *opps)
{
	struct dev_pm_opp *borrowed;
	unsigned int i;
	int count;

	if (opps->added) {
		dev_pm_opp_of_remove_table(opps->dev);
		opps->added = false;
	}
	if (opps->table) {
		count = dev_pm_opp_get_opp_count(opps->dev);
		if (count != 0)
			return count < 0 ? count : -EBUSY;
		/* An unavailable but borrowed OPP also prevents freeing its property. */
		for (i = 0; i < opps->published.count; ++i) {
			borrowed = dev_pm_opp_find_freq_exact(opps->dev, opps->published.opps[i].hz, false);
			if (!IS_ERR(borrowed)) {
				dev_pm_opp_put(borrowed);
				return -EBUSY;
			}
			if (PTR_ERR(borrowed) != -ERANGE)
				return PTR_ERR(borrowed);
		}
		if (opps->named)
			dev_pm_opp_put_prop_name(opps->table);
		else
			dev_pm_opp_put_opp_table(opps->table);
		opps->table = NULL;
	}
	return 0;
}

static void pen_gpu_opps_free(struct pen_gpu_opps *opps)
{
	struct device *dev = opps->dev;

	mutex_lock(&pen_gpu_opp_owners_lock);
	list_del(&opps->node);
	--pen_gpu_opp_owners_count;
	mutex_unlock(&pen_gpu_opp_owners_lock);
	mutex_destroy(&opps->update_lock);
	mutex_destroy(&opps->snapshot_lock);
	kfree(opps);
	put_device(dev);
	module_put(THIS_MODULE);
}

struct pen_gpu_opps *pen_gpu_opps_get(struct device *dev)
{
	struct pen_gpu_opps *opps, *other;
	struct device_node *np;
	struct dev_pm_opp *opp;
	unsigned int i;
	int error, count;
	char name[16];

	if (!dev || !dev->of_node || !of_machine_is_compatible("rockchip,rk3562") ||
	    !of_device_is_compatible(dev->of_node, "arm,mali-bifrost"))
		return ERR_PTR(-ENODEV);
	if (of_property_read_bool(dev->of_node, "mem-supply"))
		return ERR_PTR(-EOPNOTSUPP);
	device_lock(dev);
	error = dev->driver ? -EBUSY : 0;
	device_unlock(dev);
	if (error)
		return ERR_PTR(error);
	count = dev_pm_opp_get_opp_count(dev);
	if (count != -ENODEV)
		return ERR_PTR(count < 0 ? count : -EBUSY);
	if (!try_module_get(THIS_MODULE))
		return ERR_PTR(-ENODEV);
	opps = kzalloc(sizeof(*opps), GFP_KERNEL);
	if (!opps) {
		module_put(THIS_MODULE);
		return ERR_PTR(-ENOMEM);
	}
	opps->dev = get_device(dev);
	mutex_init(&opps->update_lock);
	mutex_init(&opps->snapshot_lock);
	mutex_lock(&pen_gpu_opp_owners_lock);
	list_for_each_entry(other, &pen_gpu_opp_owners, node)
		if (other->dev->of_node == dev->of_node) {
			error = -EBUSY;
			goto rejected;
		}
	if (pen_gpu_opp_owners_count == PEN_GPU_OPP_OWNERS) {
		error = -ENOSPC;
		goto rejected;
	}
	list_add_tail(&opps->node, &pen_gpu_opp_owners);
	++pen_gpu_opp_owners_count;
	mutex_unlock(&pen_gpu_opp_owners_lock);
	np = of_parse_phandle(dev->of_node, "operating-points-v2", 0);
	if (!np) {
		error = -ENOENT;
		goto failed;
	}
	error = of_device_is_compatible(np, "operating-points-v2") ?
		pen_gpu_opps_temperature_config(opps, np) : -ENODEV;
	if (!error)
		error = pen_gpu_opps_catalogue(opps, np);
	of_node_put(np);
	if (error)
		goto failed;
	if (opps->published.voltage_selector >= 0) {
		snprintf(name, sizeof(name), "L%d", opps->published.voltage_selector);
		opps->named = true;
		opps->table = dev_pm_opp_set_prop_name(dev, name);
	} else {
		opps->table = dev_pm_opp_get_opp_table(dev);
	}
	if (IS_ERR(opps->table)) {
		error = PTR_ERR(opps->table);
		opps->table = NULL;
		goto failed;
	}
	error = dev_pm_opp_of_add_table(dev);
	if (error)
		goto failed;
	opps->added = true;
	count = dev_pm_opp_get_opp_count(dev);
	if (count < 0 || (unsigned int)count != opps->published.count) {
		error = -EINVAL;
		goto failed;
	}
	for (i = 0; i < opps->published.count; ++i) {
		opp = dev_pm_opp_find_freq_exact(dev, opps->published.opps[i].hz, true);
		if (IS_ERR(opp)) {
			error = PTR_ERR(opp);
			goto failed;
		}
		error = dev_pm_opp_get_voltage(opp) == opps->original_voltage[i] ? 0 : -EINVAL;
		dev_pm_opp_put(opp);
		if (error)
			goto failed;
	}
	error = pen_gpu_opps_metadata(opps, opps->cold_floor);
	if (error)
		goto failed;
	opps->cold = true;
	opps->published.voltage_floor = opps->cold_floor;
	opps->published.maximum_hz = opps->cold_limit;
	return opps;
failed:
	if (pen_gpu_opps_remove(opps)) {
		opps->closing = true;
		opps->published.error = error;
		dev_err(dev, "pen OPP constructor could not drain metadata; owner retained\n");
	} else {
		pen_gpu_opps_free(opps);
	}
	return ERR_PTR(error);
rejected:
	mutex_unlock(&pen_gpu_opp_owners_lock);
	mutex_destroy(&opps->update_lock);
	mutex_destroy(&opps->snapshot_lock);
	put_device(opps->dev);
	kfree(opps);
	module_put(THIS_MODULE);
	return ERR_PTR(error);
}
EXPORT_SYMBOL_GPL(pen_gpu_opps_get);

int pen_gpu_opps_snapshot(struct pen_gpu_opps *opps, struct pen_gpu_opp_snapshot *snapshot)
{
	int error;

	if (IS_ERR_OR_NULL(opps) || !snapshot)
		return -EINVAL;
	mutex_lock(&opps->snapshot_lock);
	*snapshot = opps->published;
	error = opps->closing ? -ESHUTDOWN : snapshot->error;
	mutex_unlock(&opps->snapshot_lock);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_opps_snapshot);

int pen_gpu_opps_temperature_result(struct pen_gpu_opps *opps, struct pen_gpu_domain *domain,
	int temperature, struct pen_gpu_opp_snapshot *snapshot,
	enum pen_gpu_policy_result *result)
{
	unsigned long limit = 0, rounded = 0;
	unsigned int floor, i;
	bool cold, hot;
	int error;

	if (!result)
		return -EINVAL;
	*result = PEN_GPU_POLICY_REGULAR;
	if (IS_ERR_OR_NULL(opps) || IS_ERR_OR_NULL(domain) || !snapshot || temperature == THERMAL_TEMP_INVALID)
		return -EINVAL;
	mutex_lock(&opps->update_lock);
	if (opps->closing || opps->published.error) {
		error = opps->closing ? -ESHUTDOWN : opps->published.error;
		goto out;
	}
	error = pen_gpu_domain_check_policy_result(domain, opps->dev,
		opps->published.opps, opps->published.count, result);
	if (error)
		goto out;
	cold = opps->cold;
	hot = opps->hot;
	if (temperature < opps->low)
		cold = true;
	else if ((s64)temperature > (s64)opps->low + opps->hysteresis)
		cold = false;
	if (temperature > opps->high)
		hot = true;
	else if ((s64)temperature < (s64)opps->high - opps->hysteresis)
		hot = false;
	if (opps->limit_count) {
		for (i = 0; i < opps->limit_count; ++i)
			if (temperature > opps->limits[i].temperature)
				limit = opps->limits[i].hz;
	} else if (hot) {
		limit = opps->hot_limit;
	}
	if (cold && opps->cold_limit && (!limit || opps->cold_limit < limit))
		limit = opps->cold_limit;
	if (limit) {
		for (i = 0; i < opps->published.count; ++i)
			if (opps->published.opps[i].hz <= limit)
				rounded = opps->published.opps[i].hz;
		if (!rounded) {
			error = -ERANGE;
			goto out;
		}
		limit = rounded;
	}
	floor = cold ? opps->cold_floor : 0;
	error = pen_gpu_domain_set_constraints_result(domain, floor, limit, result);
	if (error && *result == PEN_GPU_POLICY_CLIENT_STOPPED)
		goto out;
	if (error)
		goto failed;
	mutex_lock(&opps->snapshot_lock);
	opps->published.voltage_floor = floor;
	opps->published.maximum_hz = limit;
	mutex_unlock(&opps->snapshot_lock);
	if (cold != opps->cold) {
		error = pen_gpu_opps_metadata(opps, floor);
		if (error)
			goto failed;
	}
	opps->cold = cold;
	opps->hot = hot;
	error = 0;
	goto out;
failed:
	mutex_lock(&opps->snapshot_lock);
	opps->published.error = error;
	mutex_unlock(&opps->snapshot_lock);
out:
	pen_gpu_opps_snapshot(opps, snapshot);
	mutex_unlock(&opps->update_lock);
	return error;
}

int pen_gpu_opps_temperature(struct pen_gpu_opps *opps, struct pen_gpu_domain *domain,
			     int temperature, struct pen_gpu_opp_snapshot *snapshot)
{
	enum pen_gpu_policy_result result;

	return pen_gpu_opps_temperature_result(opps, domain, temperature, snapshot, &result);
}
EXPORT_SYMBOL_GPL(pen_gpu_opps_temperature);

int pen_gpu_opps_abort(struct pen_gpu_opps **handle, int error)
{
	struct pen_gpu_opps *opps;

	if (!handle || IS_ERR(*handle))
		return -EINVAL;
	opps = *handle;
	if (!opps)
		return 0;
	if (error >= 0)
		error = -EIO;
	mutex_lock(&opps->update_lock);
	mutex_lock(&opps->snapshot_lock);
	opps->closing = true;
	opps->published.error = error;
	mutex_unlock(&opps->snapshot_lock);
	*handle = NULL;
	mutex_unlock(&opps->update_lock);
	/* Registry/device/module ownership outlives the caller; no table mutation. */
	dev_err(opps->dev, "pen OPP binding/drain unknown=%d; metadata owner retained\n", error);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_opps_abort);

int pen_gpu_opps_put(struct pen_gpu_opps **handle)
{
	struct pen_gpu_opps *opps;
	int error;

	if (!handle || IS_ERR(*handle))
		return -EINVAL;
	opps = *handle;
	if (!opps)
		return 0;
	mutex_lock(&opps->update_lock);
	mutex_lock(&opps->snapshot_lock);
	opps->closing = true;
	mutex_unlock(&opps->snapshot_lock);
	error = pen_gpu_opps_remove(opps);
	*handle = NULL;
	mutex_unlock(&opps->update_lock);
	if (error) {
		dev_err(opps->dev, "pen OPP borrowers not drained=%d; owner retained\n", error);
		return error;
	}
	pen_gpu_opps_free(opps);
	return 0;
}
EXPORT_SYMBOL_GPL(pen_gpu_opps_put);
