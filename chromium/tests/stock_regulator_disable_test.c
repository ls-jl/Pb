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
/* Includes unchanged Linux functions; provider/notifier/locking IO is a fixture. */
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#define EIO 5
#define EINVAL 22
#define PM_SUSPEND_ON 0
#define REGULATOR_CHANGE_STATUS 1
#define REGULATOR_EVENT_PRE_DISABLE 1
#define REGULATOR_EVENT_ABORT_DISABLE 2
#define REGULATOR_EVENT_DISABLE 3
#define NOTIFY_STOP_MASK 0x8000
#define ERR_PTR(error) ((void *)(long)(error))
#define rdev_err(...) ((void)0)
#define trace_regulator_disable(name) ((void)(name))
#define trace_regulator_disable_complete(name) ((void)(name))
#define lockdep_assert_held_once(...) ((void)0)

struct regulator_dev;
struct regulator { struct regulator_dev *rdev; unsigned enable_count, uA_load; };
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

static unsigned warnings, lock_depth, provider_calls[2];
static bool fail_provider, fail_load, fail_balance, veto;
static bool warn(bool condition) { warnings += condition; return condition; }
#define WARN(condition, ...) warn(condition)
static unsigned jiffies;
static const char *rdev_get_name(struct regulator_dev *dev)
{ (void)dev; return "fixture"; }
static int regulator_ena_gpio_ctrl(struct regulator_dev *dev, bool enabled)
{ (void)dev; (void)enabled; assert(false); return -EIO; }
static int provider_disable(struct regulator_dev *dev)
{ ++provider_calls[dev->id]; return fail_provider && dev->id == 0 ? -EIO : 0; }
static int _notifier_call_chain(struct regulator_dev *dev, unsigned event, void *data)
{ (void)data; return veto && dev->id == 0 && event == REGULATOR_EVENT_PRE_DISABLE ? NOTIFY_STOP_MASK : 0; }
static bool regulator_ops_is_valid(struct regulator_dev *dev, int operation)
{ (void)dev; assert(operation == REGULATOR_CHANGE_STATUS); return true; }
static int drms_uA_update(struct regulator_dev *dev)
{ (void)dev; return fail_load ? -EIO : 0; }
static int regulator_balance_voltage(struct regulator_dev *dev, int state)
{ (void)dev; assert(state == PM_SUSPEND_ON); return fail_balance ? -EIO : 0; }
static void regulator_lock_dependent(struct regulator_dev *dev, struct ww_acquire_ctx *ctx)
{ (void)dev; (void)ctx; assert(!lock_depth); ++lock_depth; }
static void regulator_unlock_dependent(struct regulator_dev *dev, struct ww_acquire_ctx *ctx)
{ (void)dev; (void)ctx; assert(lock_depth == 1); --lock_depth; }

#include "stock_regulator_disable.inc"

int main(int argc, char **argv)
{
    assert(argc == 2);
    const char *scenario = argv[1];
    struct regulation_constraints constraints = {0};
    const struct regulator_ops ops = { .disable = provider_disable };
    const struct regulator_desc desc = { .ops = &ops };
    struct regulator_dev physical = { .use_count = 1, .desc = &desc, .constraints = &constraints };
    struct regulator consumer = { .rdev = &physical, .enable_count = 1 };
    struct regulator_dev child = { .id = 1, .use_count = 1, .desc = &desc,
                                   .constraints = &constraints, .supply = &consumer };
    struct regulator child_consumer = { .rdev = &child, .enable_count = 1 };
    bool shared = !strcmp(scenario, "shared") || !strcmp(scenario, "shared-load-retry");
    bool supply = !strcmp(scenario, "supply-failure");
    fail_provider = !strcmp(scenario, "provider-failure") || supply;
    fail_load = !strcmp(scenario, "load-failure") || !strcmp(scenario, "shared-load-retry");
    fail_balance = !strcmp(scenario, "balance-failure");
    veto = !strcmp(scenario, "notifier-veto");
    consumer.uA_load = fail_load ? 100 : 0;
    physical.coupling_desc.n_coupled = fail_balance ? 2 : 1;
    physical.use_count += shared;
    struct regulator *active = supply ? &child_consumer : &consumer;
    int result = regulator_disable(active);
    assert(!lock_depth && !warnings);
    bool reference_consumed = active->enable_count == 0;
    if (fail_load || fail_balance || supply) {
        assert(result == -EIO && reference_consumed);
    } else if (fail_provider || veto) {
        assert(result < 0 && !reference_consumed);
    } else {
        assert(result == 0 && reference_consumed);
    }
    assert(physical.use_count == (supply || fail_provider || veto ? 1 : shared ? 1 : 0));
    if (supply) assert(child.use_count == 0 && consumer.enable_count == 1);
    bool retry_disabled_foreign = false;
    if (!strcmp(scenario, "shared-load-retry")) {
        /* Counterexample: retrying a consumed error powers off the other user. */
        unsigned before = provider_calls[0];
        fail_load = false;
        assert(regulator_disable(&consumer) == -EINVAL);
        retry_disabled_foreign = provider_calls[0] > before;
        assert(retry_disabled_foreign && physical.use_count == 0 && !consumer.enable_count);
    }
    printf("{\"scenario\":\"%s\",\"result\":%d,\"reference_consumed\":%s,"
           "\"retry_disabled_foreign\":%s,\"physical_use_count\":%d}\n",
           scenario, result, reference_consumed ? "true" : "false",
           retry_disabled_foreign ? "true" : "false", physical.use_count);
    return 0;
}
