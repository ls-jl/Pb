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
/* Real OPP/Mali functions are included below; only kernel boundaries are stubs. */
#include <assert.h>
#include <limits.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint32_t u32;
#define EINVAL 22
#define EIO 5
#define ERR_PTR(error) ((void *)(intptr_t)(error))
#define PTR_ERR(pointer) ((long)(intptr_t)(pointer))
#define IS_ERR(pointer) ((uintptr_t)(pointer) >= (uintptr_t)-4095)
#define WARN_ON(condition) warn_on(condition)
#define unlikely(condition) (condition)
#define dev_dbg(device, ...) ((void)(device))
#define dev_err(device, ...) ((void)(device))
#define dev_warn(device, ...) ((void)(device))
#define W(...) ((void)0)
#define D(...) ((void)0)
#define E(...) ((void)0)

struct regulator { unsigned enables, puts, invalid_disables; };
struct clk { unsigned long rate; };
struct dev_pm_opp_supply { unsigned long u_volt, u_volt_min, u_volt_max; };
struct dev_pm_opp {
    struct dev_pm_opp_supply supplies[2];
    struct { u32 avg, peak; } bandwidth[1];
};
struct device { void *driver; };
struct rockchip_opp_info {
    unsigned num_clks;
    void *clks;
    struct clk *scmi_clk;
    u32 target_rm;
};
struct kbase_device {
    struct device *dev;
    struct regulator *regulators[2];
    unsigned nr_regulators;
    struct rockchip_opp_info opp_info;
};
struct dev_pm_set_opp_data {
    struct device *dev;
    struct regulator **regulators;
    unsigned regulator_count;
    struct clk *clk;
    struct { unsigned long rate; struct dev_pm_opp_supply *supplies; } old_opp, new_opp;
};
struct opp_table {
    bool enabled;
    struct regulator **regulators;
    int regulator_count;
    struct clk *clk;
    int (*set_opp)(struct dev_pm_set_opp_data *);
    struct dev_pm_set_opp_data *set_opp_data;
    void **paths;
    int path_count;
    int opp_list;
};

static struct opp_table table;
static struct dev_pm_opp old_opp, new_opp;
static unsigned references, voltage_calls, clock_calls, bulk_depth;
static unsigned enable_calls, disable_calls;
static bool fail_voltage, fail_clock, fail_bandwidth;
static const unsigned unrelated_rail_references = 4;

static bool warn_on(bool condition) { assert(!condition); return condition; }
static struct kbase_device *dev_get_drvdata(struct device *dev) { return dev->driver; }
static bool pm_runtime_active(struct device *dev) { (void)dev; return true; }
static int regulator_enable(struct regulator *reg)
{ ++enable_calls; ++reg->enables; return 0; }
static int regulator_disable(struct regulator *reg)
{
    ++disable_calls;
    if (!reg->enables) { ++reg->invalid_disables; return -EIO; }
    --reg->enables;
    return 0;
}
static void regulator_put(struct regulator *reg) { ++reg->puts; }
static int regulator_set_voltage(struct regulator *reg, unsigned long voltage, unsigned long maximum)
{
    (void)reg; (void)voltage; (void)maximum;
    ++voltage_calls;
    return fail_voltage ? -EIO : 0;
}
static int regulator_set_voltage_triplet(struct regulator *reg, unsigned long minimum,
                                        unsigned long voltage, unsigned long maximum)
{ (void)minimum; return regulator_set_voltage(reg, voltage, maximum); }
static unsigned long clk_get_rate(struct clk *clk) { return clk->rate; }
static unsigned long clk_round_rate(struct clk *clk, unsigned long rate)
{ (void)clk; return rate; }
static int clk_set_rate(struct clk *clk, unsigned long rate)
{
    ++clock_calls;
    if (fail_clock) return -EIO;
    clk->rate = rate;
    return 0;
}
static int clk_bulk_prepare_enable(unsigned count, void *clks)
{ (void)count; (void)clks; ++bulk_depth; return 0; }
static void clk_bulk_disable_unprepare(unsigned count, void *clks)
{ (void)count; (void)clks; assert(bulk_depth); --bulk_depth; }
static void rockchip_get_read_margin(struct device *dev, struct rockchip_opp_info *info,
                                    unsigned long voltage, u32 *margin)
{ (void)dev; (void)info; (void)voltage; *margin = 0; }
static void rockchip_set_read_margin(struct device *dev, struct rockchip_opp_info *info,
                                    u32 margin, bool active)
{ (void)dev; (void)info; (void)margin; (void)active; }
static void rockchip_set_intermediate_rate(struct device *dev, struct rockchip_opp_info *info,
                                           struct clk *clk, unsigned long old_rate,
                                           unsigned long new_rate, bool up, bool active)
{ (void)dev; (void)info; (void)clk; (void)old_rate; (void)new_rate; (void)up; (void)active; }
static struct opp_table *_find_opp_table(struct device *dev)
{ (void)dev; ++references; return &table; }
static void dev_pm_opp_put_opp_table(struct opp_table *opp)
{ assert(opp == &table && references); --references; }
static unsigned _get_opp_count(struct opp_table *opp)
{ assert(opp == &table); return opp->opp_list ? 2 : 0; }
static struct dev_pm_opp *_find_freq_ceil(struct opp_table *opp, unsigned long *rate)
{ assert(opp == &table); return *rate == 100 ? &old_opp : &new_opp; }
static void dev_pm_opp_put(struct dev_pm_opp *opp)
{ assert(opp == &old_opp || opp == &new_opp); }
static int _set_required_opps(struct device *dev, struct opp_table *opp,
                              struct dev_pm_opp *target, bool up)
{ (void)dev; (void)opp; (void)target; (void)up; return 0; }
static int icc_set_bw(void *path, u32 avg, u32 peak)
{ (void)path; (void)avg; (void)peak; return fail_bandwidth ? -EIO : 0; }
static bool list_empty(int *list) { return !*list; }
static void _free_set_opp_data(struct opp_table *opp)
{ assert(opp == &table); opp->set_opp_data = NULL; }
static void kfree(void *memory) { assert(memory == table.regulators); }

#include "opp_power.inc"

int main(int argc, char **argv)
{
    assert(argc == 5);
    bool custom = !strcmp(argv[1], "custom");
    unsigned count = (unsigned)strtoul(argv[2], NULL, 10);
    bool rate_zero = !strcmp(argv[3], "zero");
    assert(count >= 1 && count <= 2 && (custom || count == 1));
    fail_voltage = !strcmp(argv[4], "voltage");
    fail_clock = !strcmp(argv[4], "clock");
    fail_bandwidth = !strcmp(argv[4], "bandwidth");

    /* Separate handles may share a physical rail; their enables are not shared. */
    struct regulator platform_regs[2] = {0}, opp_regs[2] = {0};
    struct regulator *platform_handles[] = { &platform_regs[0], &platform_regs[1] };
    struct regulator *opp_handles[] = { &opp_regs[0], &opp_regs[1] };
    struct clk clock = { .rate = 100 };
    struct device dev = {0};
    struct kbase_device gpu = { .dev = &dev, .nr_regulators = count };
    memcpy(gpu.regulators, platform_handles, sizeof(platform_handles));
    dev.driver = &gpu;
    struct dev_pm_opp_supply old_supply[2] = {{0}}, new_supply[2] = {{0}};
    struct dev_pm_set_opp_data data = {
        .old_opp.supplies = old_supply, .new_opp.supplies = new_supply
    };
    void *paths[] = { &dev };
    table = (struct opp_table){
        .regulators = opp_handles, .regulator_count = (int)count, .clk = &clock,
        .set_opp = custom ? kbase_devfreq_opp_helper : NULL, .set_opp_data = &data,
        .paths = paths, .path_count = 1, .opp_list = 1
    };
    references = 1;
    old_opp.supplies[0].u_volt = old_opp.supplies[1].u_volt = 800000;
    new_opp.supplies[0].u_volt = new_opp.supplies[1].u_volt = 900000;

    assert(rk_pm_enable_regulator(&gpu) == 0);
    int result = dev_pm_opp_set_rate(&dev, 200);
    bool enabled_after_rate = table.enabled;
    unsigned opp_enables = opp_regs[0].enables + opp_regs[1].enables;
    if (rate_zero) assert(dev_pm_opp_set_rate(&dev, 0) == 0);
    /* OPP entries have been removed before real driver termination. */
    table.opp_list = 0;
    rk_pm_disable_regulator(&gpu);
    dev_pm_opp_put_regulators(&table);

    unsigned invalid = 0, residual = 0, puts = 0;
    for (unsigned i = 0; i < count; ++i) {
        invalid += opp_regs[i].invalid_disables + platform_regs[i].invalid_disables;
        residual += opp_regs[i].enables + platform_regs[i].enables;
        puts += opp_regs[i].puts;
    }
    unsigned expected_residual = !custom && fail_bandwidth ? 1 : 0;
    assert(!references && !bulk_depth && residual == expected_residual && puts == count);
    int expected_result = fail_clock && custom ? -EINVAL :
        ((fail_voltage || fail_clock || fail_bandwidth) ? -EIO : 0);
    assert(result == expected_result);
    unsigned expected_invalid = custom && !result ? (rate_zero ? 1 : count) : 0;
    assert(invalid == expected_invalid);
    assert(opp_enables == (!custom && !fail_voltage && !fail_clock ? 1u : 0u));
    printf("{\"helper\":\"%s\",\"regulators\":%u,\"rate_zero\":%s,"
           "\"failure\":\"%s\",\"result\":%d,\"table_enabled_after_rate\":%s,"
           "\"opp_owned_enables\":%u,\"invalid_disables\":%u,"
           "\"residual_owned_enables\":%u,"
           "\"unrelated_rail_references\":%u,\"voltage_calls\":%u,"
           "\"clock_calls\":%u,\"enable_calls\":%u,\"disable_calls\":%u}\n",
           custom ? "custom" : "generic", count, rate_zero ? "true" : "false",
           argv[4], result, enabled_after_rate ? "true" : "false", opp_enables,
           invalid, residual, unrelated_rail_references, voltage_calls, clock_calls, enable_calls, disable_calls);
    return 0;
}
