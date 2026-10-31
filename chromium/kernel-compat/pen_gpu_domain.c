// SPDX-License-Identifier: GPL-2.0-only
/* Owned RK3562 power/clock sequencing, 2026-10-26. No private core fields. */
#include <linux/clk.h>
#include <linux/device.h>
#include <linux/err.h>
#include <linux/errno.h>
#include <linux/kernel.h>
#include <linux/list.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/of.h>
#include <linux/of_clk.h>
#include <linux/slab.h>
#include <linux/string.h>

#include "pen_gpu_domain.h"
#include "pen_gpu_supply.h"
#include "pen_gpu_pmu.h"

#define PEN_GPU_DOMAIN_MAX_OWNERS 8

struct pen_gpu_domain {
	struct list_head node;
	struct mutex lock;
	struct device *dev;
	struct pen_gpu_supply *supply;
	struct clk *clocks[PEN_GPU_DOMAIN_CLOCKS];
	struct pen_gpu_domain_opp opps[PEN_GPU_DOMAIN_MAX_OPPS];
	unsigned int count, pending, active_clocks, voltage_floor, applied_uv;
	unsigned long applied_hz;
	enum pen_gpu_domain_state state;
	unsigned long maximum_hz;
	int error;
	bool client_failed;
};

static LIST_HEAD(pen_gpu_domains);
static DEFINE_MUTEX(pen_gpu_domains_lock);
static unsigned int pen_gpu_domains_count;

static int pen_gpu_domain_index(struct pen_gpu_domain *domain, unsigned long hz, bool exact)
{
	unsigned int i;

	if (!hz)
		return -EINVAL;
	for (i = 0; i < domain->count; ++i)
		if (domain->opps[i].hz == hz || (!exact && domain->opps[i].hz > hz))
			return i;
	return -EINVAL;
}

static unsigned int pen_gpu_domain_voltage(struct pen_gpu_domain *domain, unsigned int at)
{
	unsigned int uv = domain->opps[at].microvolt;

	return uv > domain->voltage_floor ? uv : domain->voltage_floor;
}

static void pen_gpu_domain_free(struct pen_gpu_domain *domain)
{
	unsigned int i;
	struct device *dev = domain->dev;

	for (i = PEN_GPU_DOMAIN_CLOCKS; i > 0; --i)
		if (domain->clocks[i - 1])
			clk_put(domain->clocks[i - 1]);
	mutex_lock(&pen_gpu_domains_lock);
	list_del(&domain->node);
	--pen_gpu_domains_count;
	mutex_unlock(&pen_gpu_domains_lock);
	mutex_destroy(&domain->lock);
	kfree(domain);
	put_device(dev);
	module_put(THIS_MODULE);
}

static int pen_gpu_domain_fail(struct pen_gpu_domain *domain, int error, const char *operation)
{
	smp_store_release(&domain->error, error < 0 ? error : -EIO);
	domain->state = PEN_GPU_DOMAIN_UNKNOWN;
	/* Independent owners retain all handles; nothing points back into kbdev. */
	pen_gpu_supply_mark_unknown(domain->supply, domain->error);
	dev_err(domain->dev, "pen GPU %s failed=%d; power/clock owner retained\n",
		operation, domain->error);
	return domain->error;
}

struct pen_gpu_domain *pen_gpu_domain_get(struct device *dev,
	const struct pen_gpu_domain_opp *opps, unsigned int count,
	unsigned long initial_hz, unsigned int voltage_floor)
{
	static const char * const names[] = { "clk_mali", "clk_gpu", "clk_gpu_brg", "aclk_gpu" };
	struct pen_gpu_domain *domain, *other;
	unsigned int i;
	int index, error;

	if (!dev || !dev->of_node || !of_machine_is_compatible("rockchip,rk3562") ||
	    !of_device_is_compatible(dev->of_node, "arm,mali-bifrost"))
		return ERR_PTR(-ENODEV);
	device_lock(dev);
	error = dev->driver ? -EBUSY : 0;
	device_unlock(dev);
	if (error)
		return ERR_PTR(error);
	if (!opps || !count || count > PEN_GPU_DOMAIN_MAX_OPPS ||
	    opps[0].hz < PEN_GPU_DOMAIN_STANDBY_HZ ||
	    of_property_read_bool(dev->of_node, "mem-supply") ||
	    of_property_count_strings(dev->of_node, "clock-names") != PEN_GPU_DOMAIN_CLOCKS)
		return ERR_PTR(-EINVAL);
	for (i = 0; i < count; ++i) {
		if (!opps[i].hz || !opps[i].microvolt || opps[i].max_microvolt > INT_MAX ||
		    opps[i].max_microvolt < opps[i].microvolt || voltage_floor > opps[i].max_microvolt ||
		    (i && (opps[i].hz <= opps[i - 1].hz ||
			   opps[i].microvolt < opps[i - 1].microvolt)))
			return ERR_PTR(-EINVAL);
	}
	if (!try_module_get(THIS_MODULE))
		return ERR_PTR(-ENODEV);
	domain = kzalloc(sizeof(*domain), GFP_KERNEL);
	if (!domain) {
		module_put(THIS_MODULE);
		return ERR_PTR(-ENOMEM);
	}
	domain->dev = get_device(dev);
	mutex_init(&domain->lock);
	domain->count = count;
	domain->voltage_floor = voltage_floor;
	memcpy(domain->opps, opps, count * sizeof(*opps));
	index = pen_gpu_domain_index(domain, initial_hz, true);
	if (index < 0) {
		error = index;
		goto unreserved;
	}
	domain->pending = index;
	mutex_lock(&pen_gpu_domains_lock);
	list_for_each_entry(other, &pen_gpu_domains, node) {
		if (other->dev->of_node == dev->of_node) {
			error = -EBUSY;
			goto rejected;
		}
	}
	if (pen_gpu_domains_count == PEN_GPU_DOMAIN_MAX_OWNERS) {
		error = -ENOSPC;
		goto rejected;
	}
	list_add_tail(&domain->node, &pen_gpu_domains);
	++pen_gpu_domains_count;
	mutex_unlock(&pen_gpu_domains_lock);
	domain->supply = pen_gpu_supply_get(dev, "mali");
	if (IS_ERR(domain->supply)) {
		error = PTR_ERR(domain->supply);
		domain->supply = NULL;
		goto failed;
	}
	for (i = 0; i < PEN_GPU_DOMAIN_CLOCKS; ++i) {
		index = of_property_match_string(dev->of_node, "clock-names", names[i]);
		if (index < 0) {
			error = index;
			goto failed;
		}
		domain->clocks[i] = of_clk_get(dev->of_node, index);
		if (IS_ERR(domain->clocks[i])) {
			error = PTR_ERR(domain->clocks[i]);
			domain->clocks[i] = NULL;
			goto failed;
		}
	}
	return domain;
failed:
	pen_gpu_supply_put(&domain->supply);
	pen_gpu_domain_free(domain);
	return ERR_PTR(error);
rejected:
	mutex_unlock(&pen_gpu_domains_lock);
unreserved:
	mutex_destroy(&domain->lock);
	put_device(domain->dev);
	kfree(domain);
	module_put(THIS_MODULE);
	return ERR_PTR(error);
}
EXPORT_SYMBOL_GPL(pen_gpu_domain_get);

int pen_gpu_domain_prepare(struct pen_gpu_domain *domain)
{
	unsigned long hz;
	unsigned int uv, pending_uv, i;
	int index, error = 0;

	if (IS_ERR_OR_NULL(domain))
		return -EINVAL;
	mutex_lock(&domain->lock);
	if (domain->error) {
		error = domain->error;
		goto out;
	}
	if (domain->state != PEN_GPU_DOMAIN_OFF)
		goto out;
	hz = clk_get_rate(domain->clocks[0]);
	index = pen_gpu_domain_index(domain, hz, false);
	if (index < 0) {
		error = index;
		goto out;
	}
	uv = pen_gpu_domain_voltage(domain, index);
	pending_uv = pen_gpu_domain_voltage(domain, domain->pending);
	if (pending_uv > uv)
		uv = pending_uv;
	error = pen_gpu_supply_set_voltage(domain->supply, uv, INT_MAX);
	if (error)
		goto unknown;
	error = pen_gpu_supply_enable(domain->supply);
	if (error)
		goto unknown;
	/* A successful request is not sufficient evidence of a powered rail. */
	error = pen_gpu_supply_get_voltage(domain->supply);
	if (error < 0)
		goto unknown;
	if ((unsigned int)error < uv) {
		error = -EIO;
		goto unknown;
	}
	error = 0;
	for (i = 0; i < PEN_GPU_DOMAIN_CLOCKS; ++i) {
		error = clk_prepare_enable(domain->clocks[i]);
		if (error)
			goto unknown;
		++domain->active_clocks;
	}
	if (clk_get_rate(domain->clocks[0]) != hz) {
		error = -EIO;
		goto unknown;
	}
	domain->applied_hz = hz;
	domain->applied_uv = uv;
	domain->state = PEN_GPU_DOMAIN_PREPARED;
	goto out;
unknown:
	error = pen_gpu_domain_fail(domain, error, "prepare");
out:
	mutex_unlock(&domain->lock);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_domain_prepare);

static int pen_gpu_domain_apply(struct pen_gpu_domain *domain)
{
	unsigned long hz = domain->opps[domain->pending].hz;
	unsigned int uv = pen_gpu_domain_voltage(domain, domain->pending);
	int error;

	if (clk_get_rate(domain->clocks[0]) != domain->applied_hz)
		return pen_gpu_domain_fail(domain, -EIO, "unexpected clock rate");
	if (uv > domain->applied_uv) {
		error = pen_gpu_supply_set_voltage(domain->supply, uv, INT_MAX);
		if (error)
			return pen_gpu_domain_fail(domain, error, "raise voltage");
		domain->applied_uv = uv;
	}
	if (hz != domain->applied_hz) {
		error = clk_set_rate(domain->clocks[0], hz);
		if (error || clk_get_rate(domain->clocks[0]) != hz)
			return pen_gpu_domain_fail(domain, error ? error : -EIO, "set clock rate");
		domain->applied_hz = hz;
	}
	if (uv < domain->applied_uv) {
		error = pen_gpu_supply_set_voltage(domain->supply, uv, INT_MAX);
		if (error)
			return pen_gpu_domain_fail(domain, error, "lower voltage");
		domain->applied_uv = uv;
	}
	return 0;
}

static int pen_gpu_domain_prepared_headroom(struct pen_gpu_domain *domain)
{
	unsigned int uv = pen_gpu_domain_voltage(domain, domain->pending);
	int error;

	if (uv <= domain->applied_uv)
		return 0;
	error = pen_gpu_supply_set_voltage(domain->supply, uv, INT_MAX);
	if (error)
		return pen_gpu_domain_fail(domain, error, "prepared voltage headroom");
	domain->applied_uv = uv;
	return 0;
}

int pen_gpu_domain_activate(struct pen_gpu_domain *domain)
{
	int error;

	if (IS_ERR_OR_NULL(domain))
		return -EINVAL;
	mutex_lock(&domain->lock);
	if (domain->error)
		error = domain->error;
	else if (domain->state == PEN_GPU_DOMAIN_OFF)
		error = -EINVAL;
	else {
		error = pen_gpu_domain_apply(domain);
		if (!error)
			domain->state = PEN_GPU_DOMAIN_ACTIVE;
	}
	mutex_unlock(&domain->lock);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_domain_activate);

int pen_gpu_domain_deactivate(struct pen_gpu_domain *domain)
{
	int error = 0;

	if (IS_ERR_OR_NULL(domain))
		return -EINVAL;
	mutex_lock(&domain->lock);
	if (domain->error)
		error = domain->error;
	else if (domain->state == PEN_GPU_DOMAIN_OFF)
		error = -EINVAL;
	else if (domain->state == PEN_GPU_DOMAIN_ACTIVE) {
		if (clk_get_rate(domain->clocks[0]) != domain->applied_hz) {
			error = pen_gpu_domain_fail(domain, -EIO, "unexpected standby clock");
			goto out;
		}
		if (domain->applied_hz != PEN_GPU_DOMAIN_STANDBY_HZ) {
			error = clk_set_rate(domain->clocks[0], PEN_GPU_DOMAIN_STANDBY_HZ);
			if (error || clk_get_rate(domain->clocks[0]) != PEN_GPU_DOMAIN_STANDBY_HZ) {
				error = pen_gpu_domain_fail(domain, error ? error : -EIO, "standby clock rate");
				goto out;
			}
		}
		domain->applied_hz = PEN_GPU_DOMAIN_STANDBY_HZ;
		/* Keep voltage headroom until PM is down; target updates now cache. */
		domain->state = PEN_GPU_DOMAIN_PREPARED;
	}
out:
	mutex_unlock(&domain->lock);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_domain_deactivate);

int pen_gpu_domain_set_target(struct pen_gpu_domain *domain, unsigned long hz)
{
	int index, error = 0;

	if (IS_ERR_OR_NULL(domain))
		return -EINVAL;
	mutex_lock(&domain->lock);
	index = pen_gpu_domain_index(domain, hz, true);
	if (domain->error)
		error = domain->error;
	else if (index < 0)
		error = index;
	else {
		if (domain->maximum_hz && hz > domain->maximum_hz)
			index = pen_gpu_domain_index(domain, domain->maximum_hz, true);
		domain->pending = index;
		if (domain->state == PEN_GPU_DOMAIN_ACTIVE)
			error = pen_gpu_domain_apply(domain);
		else if (domain->state == PEN_GPU_DOMAIN_PREPARED)
			error = pen_gpu_domain_prepared_headroom(domain);
	}
	mutex_unlock(&domain->lock);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_domain_set_target);

static int pen_gpu_domain_constraints_locked(struct pen_gpu_domain *domain,
	unsigned int microvolt, unsigned long maximum_hz)
{
	unsigned int i;
	int limit, error = 0;

	if (domain->error)
		return domain->error;
	limit = maximum_hz ? pen_gpu_domain_index(domain, maximum_hz, true) : (int)domain->count - 1;
	if (limit < 0)
		return limit;
	for (i = 0; i < domain->count; ++i) {
		if (microvolt > domain->opps[i].max_microvolt)
			return -EINVAL;
	}
	domain->voltage_floor = microvolt;
	domain->maximum_hz = maximum_hz;
	if (domain->pending > (unsigned int)limit)
		domain->pending = limit;
	if (domain->state == PEN_GPU_DOMAIN_ACTIVE)
		error = pen_gpu_domain_apply(domain);
	else if (domain->state == PEN_GPU_DOMAIN_PREPARED)
		error = pen_gpu_domain_prepared_headroom(domain);
	return error;
}

int pen_gpu_domain_set_floor(struct pen_gpu_domain *domain, unsigned int microvolt)
{
	int error;

	if (IS_ERR_OR_NULL(domain))
		return -EINVAL;
	mutex_lock(&domain->lock);
	error = pen_gpu_domain_constraints_locked(domain, microvolt, domain->maximum_hz);
	mutex_unlock(&domain->lock);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_domain_set_floor);

int pen_gpu_domain_set_constraints_result(struct pen_gpu_domain *domain,
	unsigned int microvolt, unsigned long maximum_hz,
	enum pen_gpu_policy_result *result)
{
	int error;

	if (!result)
		return -EINVAL;
	*result = PEN_GPU_POLICY_REGULAR;
	if (IS_ERR_OR_NULL(domain))
		return -EINVAL;
	mutex_lock(&domain->lock);
	if (domain->error) {
		error = domain->error;
		if (domain->client_failed && domain->state != PEN_GPU_DOMAIN_UNKNOWN)
			*result = PEN_GPU_POLICY_CLIENT_STOPPED;
	} else {
		error = pen_gpu_domain_constraints_locked(domain, microvolt, maximum_hz);
	}
	mutex_unlock(&domain->lock);
	return error;
}

int pen_gpu_domain_set_constraints(struct pen_gpu_domain *domain,
	unsigned int microvolt, unsigned long maximum_hz)
{
	enum pen_gpu_policy_result result;

	return pen_gpu_domain_set_constraints_result(domain, microvolt, maximum_hz, &result);
}
EXPORT_SYMBOL_GPL(pen_gpu_domain_set_constraints);

static int pen_gpu_domain_off_locked(struct pen_gpu_domain *domain)
{
	struct pen_gpu_pmu_status physical;
	int error;

	if (domain->state == PEN_GPU_DOMAIN_UNKNOWN)
		return domain->error;
	if (domain->state == PEN_GPU_DOMAIN_OFF)
		return 0;
	if (domain->state == PEN_GPU_DOMAIN_ACTIVE && !domain->client_failed)
		return -EBUSY;
	/* RPM_SUSPENDED may mean genpd deliberately kept the domain powered. */
	error = pen_gpu_pmu_read(domain->dev->of_node, &physical);
	if (error == -EAGAIN || (!error && !physical.off_and_idle))
		return -EAGAIN;
	if (error)
		return pen_gpu_domain_fail(domain, error, "physical power readback");
	while (domain->active_clocks)
		clk_disable_unprepare(domain->clocks[--domain->active_clocks]);
	/* Disabled consumers still vote in this core; relax only our own request. */
	error = pen_gpu_supply_set_voltage(domain->supply, 0, INT_MAX);
	if (error)
		return pen_gpu_domain_fail(domain, error, "release voltage vote");
	error = pen_gpu_supply_disable(domain->supply);
	if (error)
		return pen_gpu_domain_fail(domain, error, "disable supply");
	domain->state = PEN_GPU_DOMAIN_OFF;
	domain->applied_hz = 0;
	domain->applied_uv = 0;
	return 0;
}

int pen_gpu_domain_power_off(struct pen_gpu_domain *domain)
{
	int error;

	if (IS_ERR_OR_NULL(domain))
		return -EINVAL;
	mutex_lock(&domain->lock);
	error = pen_gpu_domain_off_locked(domain);
	mutex_unlock(&domain->lock);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_domain_power_off);

int pen_gpu_domain_get_status(struct pen_gpu_domain *domain, struct pen_gpu_domain_status *status)
{
	if (IS_ERR_OR_NULL(domain) || !status)
		return -EINVAL;
	mutex_lock(&domain->lock);
	status->state = domain->state;
	status->pending_hz = domain->opps[domain->pending].hz;
	status->applied_hz = domain->applied_hz;
	status->active_clocks = domain->active_clocks;
	status->voltage_floor = domain->voltage_floor;
	status->error = domain->error;
	mutex_unlock(&domain->lock);
	return 0;
}
EXPORT_SYMBOL_GPL(pen_gpu_domain_get_status);

int pen_gpu_domain_error(struct pen_gpu_domain *domain)
{
	if (IS_ERR_OR_NULL(domain))
		return -EINVAL;
	return smp_load_acquire(&domain->error);
}
EXPORT_SYMBOL_GPL(pen_gpu_domain_error);

int pen_gpu_domain_check_policy_result(struct pen_gpu_domain *domain, struct device *dev,
	const struct pen_gpu_domain_opp *opps, unsigned int count,
	enum pen_gpu_policy_result *result)
{
	unsigned int i;
	int error = 0;

	if (!result)
		return -EINVAL;
	*result = PEN_GPU_POLICY_REGULAR;
	if (IS_ERR_OR_NULL(domain) || !opps)
		return -EINVAL;
	mutex_lock(&domain->lock);
	if (domain->error) {
		error = domain->error;
		if (domain->client_failed && domain->state != PEN_GPU_DOMAIN_UNKNOWN)
			*result = PEN_GPU_POLICY_CLIENT_STOPPED;
	} else if (domain->dev != dev || domain->count != count)
		error = -EINVAL;
	else
		for (i = 0; i < count; ++i)
			if (domain->opps[i].hz != opps[i].hz ||
			    domain->opps[i].microvolt != opps[i].microvolt ||
			    domain->opps[i].max_microvolt != opps[i].max_microvolt) {
				error = -EINVAL;
				break;
			}
	mutex_unlock(&domain->lock);
	return error;
}

int pen_gpu_domain_check_policy(struct pen_gpu_domain *domain, struct device *dev,
	const struct pen_gpu_domain_opp *opps, unsigned int count)
{
	enum pen_gpu_policy_result result;

	return pen_gpu_domain_check_policy_result(domain, dev, opps, count, &result);
}

int pen_gpu_domain_abort(struct pen_gpu_domain *domain, int error)
{
	if (IS_ERR_OR_NULL(domain) || error >= 0)
		return -EINVAL;
	mutex_lock(&domain->lock);
	if (domain->state == PEN_GPU_DOMAIN_UNKNOWN)
		error = domain->error;
	else
		error = pen_gpu_domain_fail(domain, error, "caller PM/drain");
	mutex_unlock(&domain->lock);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_domain_abort);

int pen_gpu_domain_fail_client(struct pen_gpu_domain *domain, int error)
{
	if (IS_ERR_OR_NULL(domain) || error >= 0)
		return -EINVAL;
	mutex_lock(&domain->lock);
	if (!domain->error) {
		/* The GPU client failed, not one of this owner's provider calls.
		 * Seal transitions, but do not poison a known regulator handle.
		 */
		domain->client_failed = true;
		smp_store_release(&domain->error, error);
	}
	error = domain->error;
	mutex_unlock(&domain->lock);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_domain_fail_client);

int pen_gpu_domain_confirm_off(struct pen_gpu_domain *domain)
{
	struct pen_gpu_pmu_status physical;
	int error;

	if (IS_ERR_OR_NULL(domain))
		return -EINVAL;
	mutex_lock(&domain->lock);
	if ((!domain->client_failed && domain->state != PEN_GPU_DOMAIN_UNKNOWN) || domain->error >= 0) {
		error = -EINVAL;
		goto out;
	}
	error = pen_gpu_pmu_read(domain->dev->of_node, &physical);
	if (!error && !physical.off_and_idle)
		error = -EAGAIN;
out:
	mutex_unlock(&domain->lock);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_domain_confirm_off);

int pen_gpu_domain_put(struct pen_gpu_domain **handle)
{
	struct pen_gpu_domain *domain;
	int error;

	if (!handle || IS_ERR(*handle))
		return -EINVAL;
	domain = *handle;
	if (!domain)
		return 0;
	mutex_lock(&domain->lock);
	if (domain->state == PEN_GPU_DOMAIN_PREPARED || domain->state == PEN_GPU_DOMAIN_ACTIVE) {
		mutex_unlock(&domain->lock);
		return -EBUSY;
	}
	error = domain->state == PEN_GPU_DOMAIN_UNKNOWN ? domain->error : 0;
	*handle = NULL;
	mutex_unlock(&domain->lock);
	if (error)
		return error;
	error = pen_gpu_supply_put(&domain->supply);
	if (error)
		return pen_gpu_domain_fail(domain, error, "return supply");
	pen_gpu_domain_free(domain);
	return 0;
}
EXPORT_SYMBOL_GPL(pen_gpu_domain_put);
