// SPDX-License-Identifier: GPL-2.0-only
/* Bounded RK3562 VEPU idle-bit owner. No generic-PMU callback or power writes. */
#include <linux/delay.h>
#include <linux/device.h>
#include <linux/err.h>
#include <linux/errno.h>
#include <linux/kernel.h>
#include <linux/ktime.h>
#include <linux/mfd/syscon.h>
#include <linux/module.h>
#include <linux/mutex.h>
#include <linux/of.h>
#include <linux/pm_runtime.h>
#include <linux/regmap.h>
#include <linux/slab.h>
#include "pen_mpp_idle.h"

#define PEN_MPP_IDLE_MASK BIT(7)
#define PEN_MPP_POWER_MASK (BIT(3) | BIT(5))
#define PEN_MPP_IDLE_TIMEOUT_NS 10000000ULL
#define PEN_MPP_IDLE_MAX_POLLS 512

enum pen_mpp_idle_state { PEN_MPP_IDLE_READY, PEN_MPP_IDLE_OWNED, PEN_MPP_IDLE_UNKNOWN };
struct pen_mpp_idle {
	struct mutex lock;
	struct device *dev;
	struct device_node *pmu;
	struct regmap *map;
	const void *owner;
	enum pen_mpp_idle_state state;
	bool pm_held;
	int error;
};
struct pen_mpp_idle_sample { unsigned int power, request, ack, idle; };
static DEFINE_MUTEX(pen_mpp_idle_registry_lock);
static struct pen_mpp_idle *pen_mpp_idle_registered;

static struct device_node *pen_mpp_idle_child(struct device_node *parent, unsigned int id)
{
	struct device_node *child = NULL, *found = NULL;
	unsigned int reg;

	while ((child = of_get_next_available_child(parent, child))) {
		if (of_property_count_elems_of_size(child, "reg", 4) != 1 ||
		    of_property_read_u32(child, "reg", &reg) || reg != id)
			continue;
		if (found) {
			of_node_put(found);
			of_node_put(child);
			return ERR_PTR(-EINVAL);
		}
		found = of_node_get(child);
	}
	return found ? found : ERR_PTR(-ENODEV);
}

static int pen_mpp_idle_map(struct device *dev, struct device_node **pmu_out,
			  struct regmap **map_out)
{
	struct device_node *node, *provider = NULL, *pmu = NULL, *root = NULL;
	struct device_node *vi = NULL, *vepu = NULL, *parent;
	struct regmap *map;
	unsigned int value, reg[4];
	int ret = -EINVAL;

	if (!dev || !dev->of_node || !of_machine_is_compatible("rockchip,rk3562"))
		return -EINVAL;
	node = dev->of_node;
	if (!of_device_is_available(node) || !of_device_is_compatible(node, "pen,rk3562-rkvenc") ||
	    of_property_count_elems_of_size(node, "power-domains", 4) != 2 ||
	    of_property_read_u32_index(node, "power-domains", 1, &value) || value != 10 ||
	    of_property_count_elems_of_size(node, "reg", 4) != 4 ||
	    of_property_read_u32_array(node, "reg", reg, 4) ||
	    reg[0] || reg[1] != 0xff360000U || reg[2] || reg[3] != 0x6000U)
		return -EINVAL;
	provider = of_parse_phandle(node, "power-domains", 0);
	if (!provider || !of_device_is_available(provider) ||
	    !of_device_is_compatible(provider, "rockchip,rk3562-power-controller") ||
	    of_property_read_u32(provider, "#power-domain-cells", &value) || value != 1 ||
	    of_property_read_u32(provider, "#address-cells", &value) || value != 1 ||
	    of_property_read_u32(provider, "#size-cells", &value) || value != 0)
		goto out;
	vi = pen_mpp_idle_child(provider, 12);
	if (IS_ERR(vi)) { ret = PTR_ERR(vi); vi = NULL; goto out; }
	if (of_property_read_u32(vi, "#address-cells", &value) || value != 1 ||
	    of_property_read_u32(vi, "#size-cells", &value) || value != 0)
		goto out;
	vepu = pen_mpp_idle_child(vi, 10);
	if (IS_ERR(vepu)) { ret = PTR_ERR(vepu); vepu = NULL; goto out; }
	pmu = of_get_parent(provider);
	if (!pmu || !of_device_is_available(pmu) ||
	    !of_device_is_compatible(pmu, "rockchip,rk3562-pmu") ||
	    !of_device_is_compatible(pmu, "syscon") || of_find_property(pmu, "big-endian", NULL))
		goto out;
	if (of_find_property(pmu, "reg-io-width", NULL) &&
	    (of_property_read_u32(pmu, "reg-io-width", &value) || value != 4))
		goto out;
	root = of_get_parent(pmu);
	if (!root)
		goto out;
	parent = of_get_parent(root);
	if (parent) { of_node_put(parent); goto out; }
	parent = of_get_parent(node);
	if (parent != root) { of_node_put(parent); goto out; }
	of_node_put(parent);
	if (of_property_read_u32(root, "#address-cells", &value) || value != 2 ||
	    of_property_read_u32(root, "#size-cells", &value) || value != 2 ||
	    of_property_count_elems_of_size(pmu, "reg", 4) != 4 ||
	    of_property_read_u32_array(pmu, "reg", reg, 4) ||
	    reg[0] || reg[1] != 0xff258000U || reg[2] || reg[3] != 0x1000U)
		goto out;
	map = syscon_node_to_regmap(pmu);
	if (IS_ERR_OR_NULL(map)) { ret = map ? PTR_ERR(map) : -ENODEV; goto out; }
	*pmu_out = pmu;
	pmu = NULL;
	*map_out = map;
	ret = 0;
out:
	of_node_put(root);
	of_node_put(pmu);
	of_node_put(vepu);
	of_node_put(vi);
	of_node_put(provider);
	return ret;
}

static void pen_mpp_idle_free(struct pen_mpp_idle *idle)
{
	struct device *dev = idle->dev;

	of_node_put(idle->pmu);
	mutex_destroy(&idle->lock);
	kfree(idle);
	put_device(dev);
	module_put(THIS_MODULE);
}

struct pen_mpp_idle *pen_mpp_idle_get(struct device *dev)
{
	struct device_node *pmu = NULL;
	struct regmap *map = NULL;
	struct pen_mpp_idle *idle;
	int ret = pen_mpp_idle_map(dev, &pmu, &map);

	if (ret)
		return ERR_PTR(ret);
	idle = kzalloc(sizeof(*idle), GFP_KERNEL);
	if (!idle) { of_node_put(pmu); return ERR_PTR(-ENOMEM); }
	if (!try_module_get(THIS_MODULE)) {
		of_node_put(pmu);
		kfree(idle);
		return ERR_PTR(-ENODEV);
	}
	idle->dev = get_device(dev);
	idle->pmu = pmu;
	idle->map = map;
	idle->state = PEN_MPP_IDLE_READY;
	mutex_init(&idle->lock);
	mutex_lock(&pen_mpp_idle_registry_lock);
	if (pen_mpp_idle_registered) {
		mutex_unlock(&pen_mpp_idle_registry_lock);
		pen_mpp_idle_free(idle);
		return ERR_PTR(-EBUSY);
	}
	pen_mpp_idle_registered = idle;
	mutex_unlock(&pen_mpp_idle_registry_lock);
	return idle;
}
EXPORT_SYMBOL_GPL(pen_mpp_idle_get);

static int pen_mpp_idle_sample(struct pen_mpp_idle *idle, struct pen_mpp_idle_sample *s)
{
	int ret = regmap_read(idle->map, 0x230, &s->power);

	if (!ret) ret = regmap_read(idle->map, 0x110, &s->request);
	if (!ret) ret = regmap_read(idle->map, 0x120, &s->ack);
	if (!ret) ret = regmap_read(idle->map, 0x128, &s->idle);
	return ret;
}

static int pen_mpp_idle_wait(struct pen_mpp_idle *idle, bool requested, u64 began)
{
	struct pen_mpp_idle_sample s;
	unsigned int count, target = requested ? PEN_MPP_IDLE_MASK : 0;
	bool matched = false;
	int ret;

	for (count = 0; count < PEN_MPP_IDLE_MAX_POLLS; ++count) {
		if (ktime_get_ns() - began >= PEN_MPP_IDLE_TIMEOUT_NS)
			return -ETIMEDOUT;
		ret = pen_mpp_idle_sample(idle, &s);
		if (ret)
			return ret;
		if (s.power & PEN_MPP_POWER_MASK)
			return -EHOSTDOWN;
		if (ktime_get_ns() - began >= PEN_MPP_IDLE_TIMEOUT_NS)
			return -ETIMEDOUT;
		if ((s.request & PEN_MPP_IDLE_MASK) == target &&
		    (s.ack & PEN_MPP_IDLE_MASK) == target && (s.idle & PEN_MPP_IDLE_MASK) == target) {
			if (matched)
				return 0;
			matched = true;
			continue;
		}
		matched = false;
		usleep_range(25, 50);
	}
	return -ETIMEDOUT;
}

int pen_mpp_idle_begin(struct pen_mpp_idle *idle, const void *owner)
{
	struct pen_mpp_idle_sample before, after;
	u64 began;
	int ret;

	if (IS_ERR_OR_NULL(idle) || !owner)
		return -EINVAL;
	mutex_lock(&idle->lock);
	if (idle->owner) { ret = -EBUSY; goto unlock; }
	ret = pm_runtime_get_if_in_use(idle->dev);
	if (ret <= 0) { ret = ret ? ret : -EHOSTDOWN; goto out; }
	ret = pen_mpp_idle_sample(idle, &before);
	if (!ret) ret = pen_mpp_idle_sample(idle, &after);
	if (ret)
		goto return_pm;
	if (((before.power ^ after.power) & PEN_MPP_POWER_MASK) ||
	    ((before.request ^ after.request) & PEN_MPP_IDLE_MASK) ||
	    ((before.ack ^ after.ack) & PEN_MPP_IDLE_MASK) ||
	    ((before.idle ^ after.idle) & PEN_MPP_IDLE_MASK)) {
		ret = -EAGAIN;
		goto return_pm;
	}
	if (after.power & PEN_MPP_POWER_MASK) { ret = -EHOSTDOWN; goto return_pm; }
	if ((after.request | after.ack | after.idle) & PEN_MPP_IDLE_MASK) {
		ret = -EBUSY;
		goto return_pm;
	}
	/* From the first write attempt onward, errors retain the independent owner. */
	idle->owner = owner;
	idle->pm_held = true;
	idle->state = PEN_MPP_IDLE_UNKNOWN;
	began = ktime_get_ns();
	ret = regmap_write(idle->map, 0x110, (PEN_MPP_IDLE_MASK << 16) | PEN_MPP_IDLE_MASK);
	mb();
	if (!ret) ret = pen_mpp_idle_wait(idle, true, began);
	if (!ret) idle->state = PEN_MPP_IDLE_OWNED;
	goto out;
return_pm:
	pm_runtime_put_noidle(idle->dev);
out:
	idle->error = ret;
unlock:
	mutex_unlock(&idle->lock);
	return ret;
}
EXPORT_SYMBOL_GPL(pen_mpp_idle_begin);

int pen_mpp_idle_end(struct pen_mpp_idle *idle, const void *owner)
{
	struct pen_mpp_idle_sample s;
	u64 began;
	int ret;

	if (IS_ERR_OR_NULL(idle) || !owner)
		return -EINVAL;
	mutex_lock(&idle->lock);
	if (!idle->owner) { ret = -EALREADY; goto unlock; }
	if (idle->owner != owner) { ret = -ESTALE; goto unlock; }
	idle->state = PEN_MPP_IDLE_UNKNOWN;
	ret = pen_mpp_idle_sample(idle, &s);
	if (ret)
		goto out;
	if (s.power & PEN_MPP_POWER_MASK) { ret = -EHOSTDOWN; goto out; }
	began = ktime_get_ns();
	ret = regmap_write(idle->map, 0x110, PEN_MPP_IDLE_MASK << 16);
	mb();
	if (!ret) ret = pen_mpp_idle_wait(idle, false, began);
	if (!ret) {
		idle->owner = NULL;
		idle->state = PEN_MPP_IDLE_READY;
		idle->pm_held = false;
		pm_runtime_put_noidle(idle->dev);
	}
out:
	idle->error = ret;
unlock:
	mutex_unlock(&idle->lock);
	return ret;
}
EXPORT_SYMBOL_GPL(pen_mpp_idle_end);

int pen_mpp_idle_owned(struct pen_mpp_idle *idle, const void *owner)
{
	int ret;

	if (IS_ERR_OR_NULL(idle) || !owner)
		return -EINVAL;
	mutex_lock(&idle->lock);
	ret = !idle->owner ? 0 : idle->owner == owner ? 1 : -ESTALE;
	mutex_unlock(&idle->lock);
	return ret;
}
EXPORT_SYMBOL_GPL(pen_mpp_idle_owned);

int pen_mpp_idle_put(struct pen_mpp_idle **slot)
{
	struct pen_mpp_idle *idle;

	if (!slot || IS_ERR_OR_NULL(*slot))
		return -EINVAL;
	idle = *slot;
	mutex_lock(&idle->lock);
	if (idle->owner || idle->pm_held || idle->state != PEN_MPP_IDLE_READY) {
		mutex_unlock(&idle->lock);
		return -EBUSY;
	}
	mutex_lock(&pen_mpp_idle_registry_lock);
	if (pen_mpp_idle_registered != idle) {
		mutex_unlock(&pen_mpp_idle_registry_lock);
		mutex_unlock(&idle->lock);
		return -ESTALE;
	}
	pen_mpp_idle_registered = NULL;
	mutex_unlock(&pen_mpp_idle_registry_lock);
	*slot = NULL;
	mutex_unlock(&idle->lock);
	pen_mpp_idle_free(idle);
	return 0;
}
EXPORT_SYMBOL_GPL(pen_mpp_idle_put);

static int __init pen_mpp_idle_module_init(void) { return 0; }
static void __exit pen_mpp_idle_module_exit(void) { WARN_ON_ONCE(pen_mpp_idle_registered); }
module_init(pen_mpp_idle_module_init);
module_exit(pen_mpp_idle_module_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Bounded owned RK3562 VEPU idle handshake; no power transitions");
