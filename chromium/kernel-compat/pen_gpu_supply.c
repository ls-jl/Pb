// SPDX-License-Identifier: GPL-2.0-only
/* Module-owned backing supplies; no private OPP/regulator fields are accessed. */
#include <linux/device.h>
#include <linux/err.h>
#include <linux/errno.h>
#include <linux/kernel.h>
#include <linux/list.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/of.h>
#include <linux/regulator/consumer.h>
#include <linux/slab.h>
#include <linux/string.h>

#include "pen_gpu_supply.h"
#ifdef PEN_GPU_OWNED_DEVFREQ
#include "pen_gpu_devfreq.h"
#endif

#define PEN_GPU_SUPPLY_MAX_OWNERS 8
#define PEN_GPU_SUPPLY_PATH_MAX 128

struct pen_gpu_supply {
	struct list_head node;
	struct mutex lock;
	struct device *dev;
	struct regulator *backing;
	const char *id;
	char path[PEN_GPU_SUPPLY_PATH_MAX];
	enum pen_gpu_supply_state state;
	int error;
};

static LIST_HEAD(pen_gpu_supplies);
static DEFINE_MUTEX(pen_gpu_supplies_lock);
static unsigned int pen_gpu_supplies_count;

static void pen_gpu_supply_unlist(struct pen_gpu_supply *supply)
{
	mutex_lock(&pen_gpu_supplies_lock);
	list_del(&supply->node);
	--pen_gpu_supplies_count;
	mutex_unlock(&pen_gpu_supplies_lock);
}

static void pen_gpu_supply_free(struct pen_gpu_supply *supply)
{
	struct device *dev = supply->dev;

	mutex_destroy(&supply->lock);
	kfree(supply);
	put_device(dev);
	module_put(THIS_MODULE);
}

static int pen_gpu_supply_fail(struct pen_gpu_supply *supply, int error,
			       const char *operation)
{
	/* An error does not say whether the regulator core consumed a reference. */
	supply->state = PEN_GPU_SUPPLY_QUARANTINED;
	supply->error = error < 0 ? error : -EIO;
	dev_err(supply->dev, "pen supply %s: %s failed=%d; state unknown, retained\n",
		supply->id, operation, supply->error);
	return supply->error;
}

struct pen_gpu_supply *pen_gpu_supply_get(struct device *dev, const char *id)
{
	struct pen_gpu_supply *supply, *other;
	const char *path;
	int error;

	if (!dev || !dev->of_node || !id ||
	    (strcmp(id, "mali") && strcmp(id, "mem")))
		return ERR_PTR(-EINVAL);
	path = of_node_full_name(dev->of_node);
	if (!path || !path[0] || strlen(path) >= PEN_GPU_SUPPLY_PATH_MAX)
		return ERR_PTR(-EINVAL);
	if (!try_module_get(THIS_MODULE))
		return ERR_PTR(-ENODEV);
	supply = kzalloc(sizeof(*supply), GFP_KERNEL);
	if (!supply) {
		module_put(THIS_MODULE);
		return ERR_PTR(-ENOMEM);
	}
	supply->dev = get_device(dev);
	if (!supply->dev) {
		kfree(supply);
		module_put(THIS_MODULE);
		return ERR_PTR(-ENODEV);
	}
	mutex_init(&supply->lock);
	supply->id = !strcmp(id, "mali") ? "mali" : "mem";
	memcpy(supply->path, path, strlen(path) + 1);
	supply->state = PEN_GPU_SUPPLY_IDLE;

	/* Reserve before lookup/IO; a recreated device at this path is not new. */
	mutex_lock(&pen_gpu_supplies_lock);
	list_for_each_entry(other, &pen_gpu_supplies, node) {
		if (!strcmp(other->path, path) && !strcmp(other->id, supply->id)) {
			error = -EBUSY;
			goto rejected;
		}
	}
	if (pen_gpu_supplies_count == PEN_GPU_SUPPLY_MAX_OWNERS) {
		error = -ENOSPC;
		goto rejected;
	}
	list_add_tail(&supply->node, &pen_gpu_supplies);
	++pen_gpu_supplies_count;
	mutex_unlock(&pen_gpu_supplies_lock);

	/* No aliases are installed by this owner; the caller must publish later. */
	supply->backing = regulator_get_optional(dev, supply->id);
	if (IS_ERR(supply->backing)) {
		error = PTR_ERR(supply->backing);
		pen_gpu_supply_unlist(supply);
		pen_gpu_supply_free(supply);
		return ERR_PTR(error);
	}
	return supply;

rejected:
	mutex_unlock(&pen_gpu_supplies_lock);
	pen_gpu_supply_free(supply);
	return ERR_PTR(error);
}
EXPORT_SYMBOL_GPL(pen_gpu_supply_get);

int pen_gpu_supply_enable(struct pen_gpu_supply *supply)
{
	int error = 0;

	if (IS_ERR_OR_NULL(supply))
		return -EINVAL;
	mutex_lock(&supply->lock);
	if (supply->state == PEN_GPU_SUPPLY_QUARANTINED)
		error = supply->error;
	else if (supply->state == PEN_GPU_SUPPLY_IDLE) {
		error = regulator_enable(supply->backing);
		if (error)
			error = pen_gpu_supply_fail(supply, error, "enable");
		else
			supply->state = PEN_GPU_SUPPLY_ENABLED;
	}
	mutex_unlock(&supply->lock);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_supply_enable);

static int pen_gpu_supply_disable_locked(struct pen_gpu_supply *supply)
{
	int error;

	if (supply->state == PEN_GPU_SUPPLY_QUARANTINED)
		return supply->error;
	if (supply->state == PEN_GPU_SUPPLY_IDLE)
		return -EALREADY;
	error = regulator_disable(supply->backing);
	if (error)
		return pen_gpu_supply_fail(supply, error, "disable");
	supply->state = PEN_GPU_SUPPLY_IDLE;
	return 0;
}

int pen_gpu_supply_disable(struct pen_gpu_supply *supply)
{
	int error;

	if (IS_ERR_OR_NULL(supply))
		return -EINVAL;
	mutex_lock(&supply->lock);
	error = pen_gpu_supply_disable_locked(supply);
	mutex_unlock(&supply->lock);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_supply_disable);

int pen_gpu_supply_set_voltage(struct pen_gpu_supply *supply, int min_uv, int max_uv)
{
	int error;

	if (IS_ERR_OR_NULL(supply) || min_uv < 0 || max_uv < min_uv)
		return -EINVAL;
	mutex_lock(&supply->lock);
	if (supply->state == PEN_GPU_SUPPLY_QUARANTINED)
		error = supply->error;
	else {
		error = regulator_set_voltage(supply->backing, min_uv, max_uv);
		if (error)
			error = pen_gpu_supply_fail(supply, error, "set_voltage");
	}
	mutex_unlock(&supply->lock);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_supply_set_voltage);

int pen_gpu_supply_get_voltage(struct pen_gpu_supply *supply)
{
	int voltage;

	if (IS_ERR_OR_NULL(supply))
		return -EINVAL;
	mutex_lock(&supply->lock);
	voltage = supply->state == PEN_GPU_SUPPLY_QUARANTINED ? supply->error :
		regulator_get_voltage(supply->backing);
	mutex_unlock(&supply->lock);
	return voltage;
}
EXPORT_SYMBOL_GPL(pen_gpu_supply_get_voltage);

int pen_gpu_supply_count_voltages(struct pen_gpu_supply *supply)
{
	int count;

	if (IS_ERR_OR_NULL(supply))
		return -EINVAL;
	mutex_lock(&supply->lock);
	count = supply->state == PEN_GPU_SUPPLY_QUARANTINED ? supply->error :
		regulator_count_voltages(supply->backing);
	mutex_unlock(&supply->lock);
	return count;
}

int pen_gpu_supply_list_voltage(struct pen_gpu_supply *supply, unsigned int selector)
{
	int voltage;

	if (IS_ERR_OR_NULL(supply))
		return -EINVAL;
	mutex_lock(&supply->lock);
	voltage = supply->state == PEN_GPU_SUPPLY_QUARANTINED ? supply->error :
		regulator_list_voltage(supply->backing, selector);
	mutex_unlock(&supply->lock);
	return voltage;
}

int pen_gpu_supply_get_linear_step(struct pen_gpu_supply *supply)
{
	int step;

	if (IS_ERR_OR_NULL(supply))
		return -EINVAL;
	mutex_lock(&supply->lock);
	step = supply->state == PEN_GPU_SUPPLY_QUARANTINED ? supply->error :
		regulator_get_linear_step(supply->backing);
	mutex_unlock(&supply->lock);
	return step;
}

int pen_gpu_supply_mark_unknown(struct pen_gpu_supply *supply, int error)
{
	if (IS_ERR_OR_NULL(supply))
		return -EINVAL;
	mutex_lock(&supply->lock);
	if (supply->state != PEN_GPU_SUPPLY_QUARANTINED)
		pen_gpu_supply_fail(supply, error, "dependent operation");
	error = supply->error;
	mutex_unlock(&supply->lock);
	return error;
}

int pen_gpu_supply_get_status(struct pen_gpu_supply *supply,
			      struct pen_gpu_supply_status *status)
{
	if (IS_ERR_OR_NULL(supply) || !status)
		return -EINVAL;
	mutex_lock(&supply->lock);
	status->state = supply->state;
	status->error = supply->error;
	mutex_unlock(&supply->lock);
	return 0;
}
EXPORT_SYMBOL_GPL(pen_gpu_supply_get_status);

int pen_gpu_supply_put(struct pen_gpu_supply **handle)
{
	struct pen_gpu_supply *supply;
	int error = 0;

	if (!handle || IS_ERR(*handle))
		return -EINVAL;
	supply = *handle;
	if (!supply)
		return 0;
	mutex_lock(&supply->lock);
	if (supply->state == PEN_GPU_SUPPLY_ENABLED)
		error = pen_gpu_supply_disable_locked(supply);
	else if (supply->state == PEN_GPU_SUPPLY_QUARANTINED)
		error = supply->error;
	*handle = NULL;
	mutex_unlock(&supply->lock);
	if (error)
		return error;
	regulator_put(supply->backing);
	pen_gpu_supply_unlist(supply);
	pen_gpu_supply_free(supply);
	return 0;
}
EXPORT_SYMBOL_GPL(pen_gpu_supply_put);

static int __init pen_gpu_supply_init(void)
{
#ifdef PEN_GPU_OWNED_DEVFREQ
	return pen_gpu_devfreq_init();
#else
	return 0;
#endif
}

static void __exit pen_gpu_supply_exit(void)
{
#ifdef PEN_GPU_OWNED_DEVFREQ
	pen_gpu_devfreq_term();
#endif
	/* Every active/quarantined owner acquired a helper guard before IO. */
	WARN_ON(!list_empty(&pen_gpu_supplies));
}

module_init(pen_gpu_supply_init);
module_exit(pen_gpu_supply_exit);
MODULE_DESCRIPTION("Pen GPU backing-supply ownership prototype");
MODULE_LICENSE("GPL v2");
