/* SPDX-License-Identifier: GPL-2.0-only */
/* Real helper + unchanged regulator core; hardware/locks/notifiers are fixtures. */
#define PEN_SUPPLY_REAL_REGULATOR 1
#include "gpu_supply_test_boundary.h"
#include <stdio.h>

#define PM_SUSPEND_ON 0
#define REGULATOR_CHANGE_STATUS 1
#define REGULATOR_EVENT_PRE_DISABLE 1
#define REGULATOR_EVENT_ABORT_DISABLE 2
#define REGULATOR_EVENT_DISABLE 3
#define REGULATOR_EVENT_ENABLE 4
#define NOTIFY_STOP_MASK 0x8000
#define EPERM 1
#define trace_regulator_disable(name) ((void)(name))
#define trace_regulator_disable_complete(name) ((void)(name))
#define lockdep_assert_held_once(...) ((void)0)
#define rdev_err(...) ((void)0)
static bool warn(bool value) { assert(!value); return value; }
#define WARN(value, ...) warn(value)

struct regulator_dev;
struct regulator { struct regulator_dev *rdev; unsigned enable_count, uA_load, references; int voltage; };
struct regulator_ops { int (*disable)(struct regulator_dev *); };
struct regulator_desc { const struct regulator_ops *ops; unsigned off_on_delay; };
struct regulation_constraints { bool always_on; };
struct regulator_dev {
	int use_count;
	unsigned id;
	void *ena_pin;
	int ena_gpio_state;
	unsigned last_off_jiffy;
	const struct regulator_desc *desc;
	struct regulation_constraints *constraints;
	struct { int n_coupled; } coupling_desc;
	struct regulator *supply;
};
struct ww_acquire_ctx { int unused; };
static unsigned jiffies, lock_depth, provider_disables[2];
static bool fail_load, fail_balance, veto, fail_provider_enable, fail_provider_disable;
static unsigned disable_failure_id;
static const char *rdev_get_name(struct regulator_dev *dev) { (void)dev; return "fixture"; }
static int regulator_ena_gpio_ctrl(struct regulator_dev *dev, bool enabled)
{ (void)dev; (void)enabled; assert(false); return -EIO; }
static int provider_disable(struct regulator_dev *dev)
{ ++provider_disables[dev->id]; return fail_provider_disable && dev->id == disable_failure_id ? -EIO : 0; }
static int _regulator_do_enable(struct regulator_dev *dev)
{ return fail_provider_enable && dev->id == 0 ? -EIO : 0; }
static int _regulator_is_enabled(struct regulator_dev *dev) { return dev->use_count > 0; }
static int _notifier_call_chain(struct regulator_dev *dev, unsigned event, void *data)
{ (void)data; return veto && dev->id == 0 && event == REGULATOR_EVENT_PRE_DISABLE ? NOTIFY_STOP_MASK : 0; }
static bool regulator_ops_is_valid(struct regulator_dev *dev, int op)
{ (void)dev; assert(op == REGULATOR_CHANGE_STATUS); return true; }
static int drms_uA_update(struct regulator_dev *dev) { (void)dev; return fail_load ? -EIO : 0; }
static int regulator_balance_voltage(struct regulator_dev *dev, int state)
{ (void)dev; assert(state == PM_SUSPEND_ON); return fail_balance ? -EIO : 0; }
static void regulator_lock_dependent(struct regulator_dev *dev, struct ww_acquire_ctx *ctx)
{ (void)dev; (void)ctx; assert(!lock_depth); ++lock_depth; }
static void regulator_unlock_dependent(struct regulator_dev *dev, struct ww_acquire_ctx *ctx)
{ (void)dev; (void)ctx; assert(lock_depth == 1); --lock_depth; }

#define regulator_enable actual_regulator_enable
#define regulator_disable actual_regulator_disable
#include "gpu_supply_real_regulator.inc"
#undef regulator_enable
#undef regulator_disable
static int regulator_enable(struct regulator *source) { ++enables; return actual_regulator_enable(source); }
static int regulator_disable(struct regulator *source) { ++disables; return actual_regulator_disable(source); }
static struct regulator *regulator_get_optional(struct device *dev, const char *id)
{
	assert(!strcmp(id, "mali")); ++source_gets;
	if (get_fails) return ERR_PTR(-ENODEV);
	++dev->source->references; return dev->source;
}
static void regulator_put(struct regulator *source)
{ assert(source->references && !source->enable_count); --source->references; ++source_puts; }
static int regulator_set_voltage(struct regulator *source, int min_uv, int max_uv)
{ ++writes; assert(min_uv <= max_uv); source->voltage = min_uv; return write_fails ? -EIO : 0; }
static int regulator_get_voltage(struct regulator *source)
{ ++reads; return read_fails ? -EIO : source->voltage; }
static int regulator_count_voltages(struct regulator *source) { (void)source; return 3; }
static int regulator_list_voltage(struct regulator *source, unsigned int selector)
{ (void)source; return selector < 3 ? 800000 + 100000 * (int)selector : -EINVAL; }
static int regulator_get_linear_step(struct regulator *source) { (void)source; return 100000; }

#include "pen_gpu_supply.c"

int main(int argc, char **argv)
{
	assert(argc == 2);
	const char *scenario = argv[1];
	struct device_node node = { .full_name = "/gpu@ff320000" };
	const struct regulator_ops ops = { .disable = provider_disable };
	const struct regulator_desc desc = { .ops = &ops };
	struct regulation_constraints constraints = {0};
	struct regulator_dev parent = { .id = 1, .desc = &desc, .constraints = &constraints };
	struct regulator upstream = { .rdev = &parent };
	struct regulator_dev physical = { .desc = &desc, .constraints = &constraints };
	struct regulator source = { .rdev = &physical, .voltage = 800000 };
	struct device dev = { .of_node = &node, .references = 1, .source = &source };
	struct pen_gpu_supply *owner = pen_gpu_supply_get(&dev, "mali");
	struct pen_gpu_supply_status status;
	bool starting_failure = !strncmp(scenario, "enable-", 7);
	bool supply = !strcmp(scenario, "supply-failure") || !strcmp(scenario, "enable-rollback-failure");
	bool shared = !strcmp(scenario, "shared-load-failure") || !strcmp(scenario, "shared-normal");
	bool normal = !strcmp(scenario, "normal") || !strcmp(scenario, "shared-normal");
	assert(!IS_ERR(owner));
	if (shared) physical.use_count = 1;
	if (supply) physical.supply = &upstream;
	if (starting_failure) {
		fail_provider_enable = true;
		fail_provider_disable = supply;
		disable_failure_id = 1;
		assert(pen_gpu_supply_enable(owner) == -EIO);
	} else {
		assert(!pen_gpu_supply_enable(owner));
		assert(source.enable_count == 1);
		fail_provider_disable = !strcmp(scenario, "provider-failure") || supply;
		disable_failure_id = supply ? 1 : 0;
		fail_load = !strcmp(scenario, "load-failure") || !strcmp(scenario, "shared-load-failure");
		source.uA_load = fail_load ? 100 : 0;
		fail_balance = !strcmp(scenario, "balance-failure");
		physical.coupling_desc.n_coupled = fail_balance ? 2 : 1;
		veto = !strcmp(scenario, "notifier-veto");
		int result = pen_gpu_supply_disable(owner);
		assert(result == (normal ? 0 : veto ? -EINVAL : -EIO));
	}
	assert(!lock_depth);
	if (normal) {
		assert(!pen_gpu_supply_put(&owner));
		assert(!owner && !module_refs && dev.references == 1 && source_puts == 1);
		assert(source.enable_count == 0 && physical.use_count == (shared ? 1 : 0));
		if (shared) assert(!provider_disables[0]);
		pen_gpu_supply_exit();
		return 0;
	}
	assert(!pen_gpu_supply_get_status(owner, &status));
	assert(status.state == PEN_GPU_SUPPLY_QUARANTINED && status.error < 0);
	unsigned before[] = { enables, disables, writes, reads, provider_disables[0], provider_disables[1] };
	assert(pen_gpu_supply_enable(owner) == status.error);
	assert(pen_gpu_supply_disable(owner) == status.error);
	assert(pen_gpu_supply_set_voltage(owner, 800000, 950000) == status.error);
	assert(pen_gpu_supply_get_voltage(owner) == status.error);
	assert(pen_gpu_supply_put(&owner) == status.error && !owner);
	assert(!pen_gpu_supply_put(&owner));
	assert(before[0] == enables && before[1] == disables && before[2] == writes && before[3] == reads);
	assert(before[4] == provider_disables[0] && before[5] == provider_disables[1]);
	assert(source_puts == 0 && source.references == 1 && dev.references == 2 && module_refs == 1);
	assert(PTR_ERR(pen_gpu_supply_get(&dev, "mali")) == -EBUSY && source_gets == 1);
	if (shared) assert(source.enable_count == 0 && physical.use_count == 1 && !provider_disables[0]);
	if (supply) assert(source.enable_count == 0 && upstream.enable_count == 1 && parent.use_count == 1);
	if (!strcmp(scenario, "provider-failure") || veto) assert(source.enable_count == 1);
	printf("{\"scenario\":\"%s\",\"consumer_enables\":%u,\"provider_users\":%d,\"retained\":true}\n",
	       scenario, source.enable_count, physical.use_count);
	return 0;
}
