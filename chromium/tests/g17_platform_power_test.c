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
/* Include real Rockchip driver functions; instrument their kernel boundaries. */
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define EIO 5
#define D(...) ((void)0)
#define E(...) ((void)0)
#define W(...) ((void)0)

struct mutex { unsigned depth; };
struct regulator { unsigned id, enables; };
struct clk { unsigned id, enables; };
struct device { bool runtime_enabled; unsigned usage; };
struct rk_context {
    bool is_powered, is_regulator_on;
    struct mutex lock;
    unsigned work, wake_lock;
};
struct kbase_device {
    struct device *dev;
    struct rk_context *platform_context;
    struct regulator *regulators[2];
    struct clk *clocks[2];
    unsigned nr_regulators, nr_clocks;
    struct mutex *mdev_info;
};

static int fail_regulator = -1, fail_clock = -1, resume_result;
static unsigned cancel_calls, get_calls, put_calls;

static struct rk_context *get_rk_context(struct kbase_device *gpu)
{ return gpu->platform_context; }
static void mutex_lock(struct mutex *lock) { assert(!lock->depth); ++lock->depth; }
static void mutex_unlock(struct mutex *lock) { assert(lock->depth == 1); --lock->depth; }
static void cancel_delayed_work_sync(unsigned *work) { (void)work; ++cancel_calls; }
static int regulator_enable(struct regulator *regulator)
{
    if ((int)regulator->id == fail_regulator) return -EIO;
    ++regulator->enables;
    return 0;
}
static int regulator_disable(struct regulator *regulator)
{ assert(regulator->enables); --regulator->enables; return 0; }
static int clk_enable(struct clk *clock)
{
    if ((int)clock->id == fail_clock) return -EIO;
    ++clock->enables;
    return 0;
}
static void clk_disable(struct clk *clock) { assert(clock->enables); --clock->enables; }
static bool pm_runtime_enabled(struct device *dev) { return dev->runtime_enabled; }
static int pm_runtime_get_sync(struct device *dev)
{ ++get_calls; ++dev->usage; return resume_result; }
static void pm_runtime_put_noidle(struct device *dev)
{ assert(dev->usage); ++put_calls; --dev->usage; }
static void rockchip_monitor_volt_adjust_lock(struct mutex *monitor) { mutex_lock(monitor); }
static void rockchip_monitor_volt_adjust_unlock(struct mutex *monitor) { mutex_unlock(monitor); }
static void wake_lock(unsigned *count) { assert(!*count); ++*count; }

#include "platform_power.inc"

int main(int argc, char **argv)
{
    /* The original caller omits these unwind operations; keep strict warnings. */
    (void)rk_pm_disable_clk;
    (void)rk_pm_disable_regulator;
    (void)pm_runtime_put_noidle;
    assert(argc == 4);
    const char *scenario = argv[1];
    bool held = !strcmp(argv[2], "held");
    unsigned count = (unsigned)strtoul(argv[3], NULL, 10);
    assert(count == 1 || count == 2);
    bool already = !strcmp(scenario, "already-powered");
    struct regulator regs[2] = {{.id = 0}, {.id = 1}};
    struct clk clocks[2] = {{.id = 0}, {.id = 1}};
    struct device dev = {.runtime_enabled = strcmp(scenario, "pm-disabled") != 0};
    struct mutex monitor = {0};
    struct rk_context context = {.is_regulator_on = held, .is_powered = already};
    struct kbase_device gpu = {
        .dev = &dev, .platform_context = &context, .mdev_info = &monitor,
        .regulators = {&regs[0], &regs[1]}, .nr_regulators = count,
        .clocks = {&clocks[0], &clocks[1]}, .nr_clocks = count
    };
    for (unsigned i = 0; i < count; ++i) {
        regs[i].enables = held;
        clocks[i].enables = already;
    }
    if (already) { assert(held); dev.usage = 1; context.wake_lock = 1; }
    if (!strcmp(scenario, "reg0")) fail_regulator = 0;
    if (!strcmp(scenario, "reg1")) fail_regulator = 1;
    if (!strcmp(scenario, "clk0")) fail_clock = 0;
    if (!strcmp(scenario, "clk1")) fail_clock = 1;
    resume_result = !strcmp(scenario, "resume-failure") ? -EIO :
        (!strcmp(scenario, "already-active") ? 1 : 0);
    bool failure = fail_clock >= 0 || fail_regulator >= 0 || resume_result < 0;
    assert(!(held && fail_regulator >= 0));
    int result = rk_pm_callback_power_on(&gpu);
    assert(!context.lock.depth && cancel_calls == 1);
    unsigned observed_regs[] = {regs[0].enables, regs[1].enables};
    unsigned observed_clocks[] = {clocks[0].enables, clocks[1].enables};
    unsigned observed_usage = dev.usage, observed_monitor = monitor.depth;
    bool powered = context.is_powered, regulator_on = context.is_regulator_on;
    bool retried = false;
    if (!failure) assert(result == ((already || resume_result == 1) ? 0 : 1));

#ifdef PATCHED
    if (failure) {
        assert(result == -EIO && !context.is_powered && !context.wake_lock);
        assert(context.is_regulator_on == held && !monitor.depth && !dev.usage);
        for (unsigned i = 0; i < count; ++i)
            assert(regs[i].enables == held && !clocks[i].enables);
        assert(put_calls == (!strcmp(scenario, "resume-failure") ? 1u : 0u));
        fail_regulator = fail_clock = -1;
        resume_result = 0;
        assert(rk_pm_callback_power_on(&gpu) == 1);
        retried = true;
    }
#endif
    if (!failure || retried) {
        assert(context.is_powered && context.is_regulator_on && !monitor.depth);
        assert(context.wake_lock == 1 && dev.usage == (dev.runtime_enabled ? 1u : 0u));
        for (unsigned i = 0; i < count; ++i) assert(regs[i].enables == 1 && clocks[i].enables == 1);
        unsigned previous_gets = get_calls;
        assert(rk_pm_callback_power_on(&gpu) == 0);
        assert(get_calls == previous_gets && context.wake_lock == 1 && !context.lock.depth);
        for (unsigned i = 0; i < count; ++i) assert(regs[i].enables == 1 && clocks[i].enables == 1);
    }
    printf("{\"scenario\":\"%s\",\"resource_count\":%u,\"held_regulators\":%s,\"result\":%d,"
           "\"regulator_enables\":[%u,%u],\"clock_enables\":[%u,%u],"
           "\"pm_usage\":%u,\"monitor_lock_depth\":%u,\"powered\":%s,"
           "\"regulator_on\":%s,\"retry_verified\":%s}\n",
           scenario, count, held ? "true" : "false", result, observed_regs[0], observed_regs[1],
           observed_clocks[0], observed_clocks[1], observed_usage, observed_monitor,
           powered ? "true" : "false", regulator_on ? "true" : "false", retried ? "true" : "false");
    return 0;
}
