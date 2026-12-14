// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
#ifndef PEN_GPU_PROXY_BOUNDARY_H
#define PEN_GPU_PROXY_BOUNDARY_H
#define PEN_SUPPLY_REAL_REGULATOR 1
#define PEN_SUPPLY_PROXY_BOUNDARY 1
struct kref { unsigned int refs; };
#include "gpu_supply_test_boundary.h"
#include <limits.h>
#include <stdio.h>
#define pr_info(...) do { if (0) printf(__VA_ARGS__); } while (0)
typedef uint64_t u64;

#define EOPNOTSUPP 95
#define EEXIST 17
#define REGULATOR_VOLTAGE 0
#define REGULATOR_CHANGE_VOLTAGE 1
#define REGULATOR_CHANGE_STATUS 2
#define REGULATOR_STATUS_OFF 0
#define REGULATOR_STATUS_ON 1
#define REGULATOR_STATUS_ERROR 2
#define min(a, b) ((a) < (b) ? (a) : (b))
#define max(a, b) ((a) > (b) ? (a) : (b))
static unsigned kref_read(const struct kref *ref) { return ref->refs; }
static const char *dev_name(const struct device *dev) { return dev->name; }

struct regulator_dev;
struct regulator_ops {
	int (*enable)(struct regulator_dev *);
	int (*disable)(struct regulator_dev *);
	int (*is_enabled)(struct regulator_dev *);
	int (*get_status)(struct regulator_dev *);
	int (*get_voltage)(struct regulator_dev *);
	int (*list_voltage)(struct regulator_dev *, unsigned);
	int (*set_voltage)(struct regulator_dev *, int, int, unsigned *);
};
struct regulator_desc {
	const char *name;
	void *owner;
	int type;
	const struct regulator_ops *ops;
	unsigned n_voltages, uV_step;
};
struct regulator_init_data {
	struct { const char *name; int min_uV, max_uV, valid_ops_mask; bool apply_uV, boot_on, always_on; } constraints;
};
struct regulator_config { struct device *dev; void *driver_data; struct regulator_init_data *init_data; };
struct regulator_dev {
	struct device dev;
	const struct regulator_desc *desc;
	void *driver_data;
	unsigned users;
};
struct regulator {
	unsigned references, held;
	int voltage;
	struct regulator_dev *provider;
};
static u64 fake_clock;
static struct device *pending_link_puts[16];
static unsigned pending_links;
static inline u64 ktime_get_ns(void) { return fake_clock; }
static inline void usleep_range(unsigned long low, unsigned long high)
{
	assert(low <= high); fake_clock += (u64)high * 1000;
	while (pending_links) put_device(pending_link_puts[--pending_links]);
}
static struct regulator_dev *published_provider;
#ifndef PEN_PROXY_REAL_ALIAS
static struct device *aliased_consumer;
static bool alias_live;
#endif
static bool foreign_alias, root_fails, register_fails, alias_fails, enumeration_fails;
static bool readback_fails;
static bool native_registration;
static unsigned roots, providers, alias_removals;
static int enable_error_phase, disable_error_phase;
#ifdef PEN_PROXY_REAL_ALIAS
struct regulator_supply_alias;
static struct regulator_supply_alias *regulator_find_supply_alias(struct device *, const char *);
static void regulator_supply_alias(struct device **, const char **);
int regulator_register_supply_alias(struct device *, const char *, struct device *, const char *);
void regulator_unregister_supply_alias(struct device *, const char *);
#define dev_dbg(...) ((void)0)
static bool test_alias_live(struct device *dev)
{ return regulator_find_supply_alias(dev, "mali") != NULL; }
static void test_seed_foreign_alias(struct device *dev)
{
	static struct device foreign;
	foreign.references = 1; foreign.source = dev->source;
	snprintf(foreign.name, sizeof(foreign.name), "foreign-provider");
	assert(!regulator_register_supply_alias(dev, "mali", &foreign, "foreign"));
}
#else
static bool test_alias_live(struct device *dev) { (void)dev; return alias_live; }
static void test_seed_foreign_alias(struct device *dev) { (void)dev; alias_live = true; }
#endif
static void root_release(struct device *dev) { free(dev); }
static struct device *root_device_register(const char *name)
{
	if (root_fails) return ERR_PTR(-ENOMEM);
	struct device *dev = calloc(1, sizeof(*dev)); assert(dev);
	dev->references = dev->kobj.kref.refs = 1; dev->managed = true;
	dev->release = root_release; snprintf(dev->name, sizeof(dev->name), "%s", name);
	++roots; return dev;
}
static void root_device_unregister(struct device *dev)
{ assert(roots); --roots; put_device(dev); }
static void provider_release(struct device *dev)
{
	struct regulator_dev *provider = entry_of(dev, struct regulator_dev, dev);
	struct device *parent = dev->parent;
	free(provider); put_device(parent);
}
static struct regulator_dev *regulator_register(const struct regulator_desc *desc,
						 const struct regulator_config *config)
{
	assert(!published_provider && config->dev && desc->owner == THIS_MODULE);
	assert(!config->init_data->constraints.apply_uV && !config->init_data->constraints.boot_on &&
	       !config->init_data->constraints.always_on);
	if (register_fails) return ERR_PTR(-ENOMEM);
	struct regulator_dev *rdev = calloc(1, sizeof(*rdev)); assert(rdev);
	rdev->desc = desc; rdev->driver_data = config->driver_data;
	/* Negative control for class/parent/debug ownership observed on stock. */
	rdev->dev.references = rdev->dev.kobj.kref.refs = native_registration ? 4 : 1;
	rdev->dev.managed = true; rdev->dev.release = provider_release;
	rdev->dev.parent = get_device(config->dev);
	published_provider = rdev; ++providers;
	assert(desc->ops->get_voltage(rdev) > 0 && desc->ops->list_voltage(rdev, 0) > 0);
	assert(desc->ops->get_status(rdev) == REGULATOR_STATUS_OFF);
	return rdev;
}
static void regulator_unregister(struct regulator_dev *rdev)
{
	assert(published_provider == rdev && !rdev->users && rdev->dev.references == 2);
	published_provider = NULL; --providers; put_device(&rdev->dev);
}
static void *rdev_get_drvdata(struct regulator_dev *rdev) { return rdev->driver_data; }
static struct device *rdev_get_dev(struct regulator_dev *rdev) { return &rdev->dev; }
#ifndef PEN_PROXY_REAL_ALIAS
static int regulator_register_supply_alias(struct device *dev, const char *id,
					   struct device *target, const char *name)
{
	assert(!strcmp(id, "mali") && target == published_provider->dev.parent && name);
	if (alias_fails) return -EEXIST;
	assert(!alias_live); alias_live = true; aliased_consumer = dev; return 0;
}
static void regulator_unregister_supply_alias(struct device *dev, const char *id)
{
	assert(alias_live && !foreign_alias && dev == aliased_consumer && !strcmp(id, "mali"));
	alias_live = false; aliased_consumer = NULL; ++alias_removals;
}
#endif
static struct regulator *regulator_get_optional(struct device *dev, const char *id)
{
	assert(!strcmp(id, "mali"));
#ifdef PEN_PROXY_REAL_ALIAS
	struct device *selected = dev;
	const char *selected_id = id;
	regulator_supply_alias(&selected, &selected_id);
	bool mapped = published_provider && selected == published_provider->dev.parent &&
		!strcmp(selected_id, published_provider->desc->name);
#else
	struct device *selected = dev;
	bool mapped = alias_live && !foreign_alias && dev == aliased_consumer;
#endif
	if (mapped) {
		struct regulator *consumer = calloc(1, sizeof(*consumer)); assert(consumer);
		consumer->provider = published_provider; consumer->references = 1;
		get_device(&published_provider->dev); assert(try_module_get(THIS_MODULE));
		/* Stateless device-link removal drops this supplier ref asynchronously. */
		get_device(&published_provider->dev);
		return consumer;
	}
	++source_gets;
	if (get_fails) return ERR_PTR(-ENODEV);
	assert(selected->source); ++selected->source->references; return selected->source;
}
static void regulator_put(struct regulator *reg)
{
	assert(!reg->held && reg->references);
	if (reg->provider) {
		struct device *dev = &reg->provider->dev;
		free(reg); module_put(THIS_MODULE); put_device(dev);
		assert(pending_links < 16); pending_link_puts[pending_links++] = dev; return;
	}
	--reg->references; ++source_puts;
}
static int regulator_enable(struct regulator *reg)
{
	if (reg->provider) {
		struct regulator_dev *rdev = reg->provider;
		int error = rdev->users ? 0 : rdev->desc->ops->enable(rdev);
		if (!error) { ++rdev->users; ++reg->held; }
		return error;
	}
	++enables;
	if (enable_error_phase == 1) return -EIO;
	++reg->held; return enable_error_phase == 2 ? -EIO : 0;
}
static int regulator_disable(struct regulator *reg)
{
	assert(reg->held);
	if (reg->provider) {
		struct regulator_dev *rdev = reg->provider;
		assert(rdev->users);
		int error = rdev->users == 1 ? rdev->desc->ops->disable(rdev) : 0;
		if (!error) { --rdev->users; --reg->held; }
		return error;
	}
	++disables;
	if (disable_error_phase == 1) return -EIO;
	--reg->held; return disable_error_phase == 2 ? -EIO : 0;
}
static int regulator_set_voltage(struct regulator *reg, int min_uv, int max_uv)
{
	if (reg->provider) {
		unsigned selector = 0;
		return reg->provider->desc->ops->set_voltage(reg->provider, min_uv, max_uv, &selector);
	}
	++writes; assert(min_uv <= max_uv); reg->voltage = min_uv;
	return write_fails ? -EIO : 0;
}
static int regulator_get_voltage(struct regulator *reg)
{
	if (reg->provider) return reg->provider->desc->ops->get_voltage(reg->provider);
	++reads; return read_fails || (readback_fails && writes) ? -EIO : reg->voltage;
}
static int regulator_count_voltages(struct regulator *reg)
{ return reg->provider ? (int)reg->provider->desc->n_voltages : enumeration_fails ? -EIO : 3; }
static int regulator_list_voltage(struct regulator *reg, unsigned selector)
{
	if (reg->provider) return reg->provider->desc->ops->list_voltage(reg->provider, selector);
	return selector < 3 ? 800000 + 100000 * (int)selector : -EINVAL;
}
static int regulator_get_linear_step(struct regulator *reg)
{ return reg->provider ? (int)reg->provider->desc->uV_step : 100000; }
#endif
