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
/* Real driver init/term functions; only kernel IO boundaries are instrumented. */
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CONFIG_OF 1
#define CONFIG_REGULATOR 1
#define CONFIG_PM_OPP 1
#define MALI_OPP_REFERENCE_TRACKING 1
#define KERNEL_VERSION(a,b,c) (((a)<<16)|((b)<<8)|(c))
#define LINUX_VERSION_CODE KERNEL_VERSION(5,10,160)
#define BASE_MAX_NR_CLOCKS_REGULATORS 2
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
#define CSTD_UNUSED(value) ((void)(value))
#define EPROBE_DEFER 517
#define ERR_PTR(error) ((void *)(intptr_t)(error))
#define PTR_ERR(pointer) ((intptr_t)(pointer))
#define IS_ERR(pointer) ((uintptr_t)(pointer)>=(uintptr_t)-4095)
#define IS_ERR_OR_NULL(pointer) (!(pointer)||IS_ERR(pointer))
#define dev_err(device,...) ((void)(device))
#define dev_dbg(device,...) ((void)(device))
#define smp_store_release(pointer,value) __atomic_store_n(pointer,value,__ATOMIC_RELEASE)
struct mutex { pthread_mutex_t value; };
static void mutex_init(struct mutex *lock) { assert(!pthread_mutex_init(&lock->value,NULL)); }
static void mutex_lock(struct mutex *lock) { assert(!pthread_mutex_lock(&lock->value)); }
static void mutex_unlock(struct mutex *lock) { assert(!pthread_mutex_unlock(&lock->value)); }
struct task_struct;
struct kbase_opp_transition;
struct device { void *of_node; };
struct platform_device { struct device dev; };
struct regulator { unsigned index; int references; };
struct clk { unsigned index; int references,prepared,other_enables; };
struct opp_table { int references; bool helper,regulators,entries; };
struct dev_pm_set_opp_data { int unused; };
#include "opp_ref_state.inc"
struct kbase_device {
    struct device *dev;
    struct regulator *regulators[2];
    struct clk *clocks[2];
    unsigned nr_regulators,nr_clocks;
    struct opp_table *opp_table;
    struct kbase_opp_ref_state opp_ref_state;
};
static struct platform_device platform;
static struct regulator supplies[2];
static struct clk clocks[2];
static struct opp_table table;
static const char *scenario;
static int fail_at,error_code,available_supplies;
static int invalid_cleanup,disable_calls,lookup_calls,prepare_calls;

static struct platform_device *to_platform_device(struct device *dev)
{ assert(dev==&platform.dev);return &platform; }
static struct regulator *regulator_get_optional(struct device *dev,const char *name)
{
    assert(dev==&platform.dev);
    unsigned at=!strcmp(name,"mali")?0:1;
    assert(!strcmp(name,at?"mem":"mali"));
    if (!strcmp(scenario,"reg-get") && (int)at==fail_at) return ERR_PTR(error_code);
    if ((int)at>=available_supplies) return ERR_PTR(-ENODEV);
    ++supplies[at].references;return &supplies[at];
}
static void regulator_put(struct regulator *reg)
{
    if (!reg) return; /* The real kernel permits NULL here. */
    assert(reg==&supplies[0] || reg==&supplies[1]);
    if (reg->references<=0) ++invalid_cleanup;
    else --reg->references;
}
static int regulator_disable(struct regulator *reg)
{ (void)reg;assert(!"init fixture must never own enabled OPP regulators");return -EIO; }
static struct clk *of_clk_get(void *node,unsigned at)
{
    assert(node==&platform && at<2);++lookup_calls;
    if (!strcmp(scenario,"clk-get") && (int)at==fail_at) return ERR_PTR(error_code);
    ++clocks[at].references;return &clocks[at];
}
static int clk_prepare(struct clk *clock)
{
    assert(clock->references==1);++prepare_calls;
    if (!strcmp(scenario,"clk-prepare") && (int)clock->index==fail_at) return error_code;
    ++clock->prepared;return 0;
}
static void clk_unprepare(struct clk *clock)
{
    if (clock->references<=0 || clock->prepared<=0) ++invalid_cleanup;
    else --clock->prepared;
}
static void clk_put(struct clk *clock)
{ if (clock->references<=0) ++invalid_cleanup;else --clock->references; }
static void clk_disable_unprepare(struct clk *clock)
{ ++disable_calls;--clock->other_enables;clk_unprepare(clock); }
static bool __clk_is_enabled(struct clk *clock) { return clock->other_enables>0; }
static int kbase_devfreq_opp_helper(struct dev_pm_set_opp_data *data)
{ (void)data;return 0; }
static struct opp_table *dev_pm_opp_set_regulators(struct device *dev,const char *const *names,unsigned count)
{
    assert(dev==&platform.dev && !strcmp(names[0],"mali") && count>0 && count<=2);
    assert(!table.references);table.references=1;table.regulators=true;return &table;
}
static struct opp_table *dev_pm_opp_register_set_opp_helper(struct device *dev,int (*callback)(struct dev_pm_set_opp_data *))
{
    assert(dev==&platform.dev && table.references==1 && callback==kbase_devfreq_opp_helper);
    ++table.references;table.helper=true;return &table;
}
static void dev_pm_opp_unregister_set_opp_helper(struct opp_table *opp)
{ assert(opp==&table && table.helper && !table.entries);table.helper=false;--table.references; }
static void dev_pm_opp_put_regulators(struct opp_table *opp)
{ assert(opp==&table && table.regulators && !table.helper);table.regulators=false;--table.references; }
static int dev_pm_opp_of_add_table(struct device *dev)
{ assert(dev==&platform.dev && !table.entries);table.entries=true;++table.references;return 0; }
static void dev_pm_opp_of_remove_table(struct device *dev)
{ assert(dev==&platform.dev);if (table.entries) { table.entries=false;--table.references; } }
static int kbase_platform_rk_init_opp_table(struct kbase_device *gpu)
{ return dev_pm_opp_of_add_table(gpu->dev); }
static struct device *get_device(struct device *dev)
{ (void)dev;assert(!"unexpected quarantine in init fixture");return NULL; }
static void put_device(struct device *dev)
{ (void)dev;assert(!"unexpected device pin in init fixture"); }
#define THIS_MODULE NULL
static void module_put(void *module)
{ (void)module;assert(!"unexpected module pin in init fixture"); }

#include "power_control.inc"

int main(int argc,char **argv)
{
    assert(argc==6);scenario=argv[1];fail_at=atoi(argv[2]);error_code=atoi(argv[3]);
    available_supplies=atoi(argv[4]);bool repeat=atoi(argv[5]);
    assert(fail_at>=0 && fail_at<2 && available_supplies>=0 && available_supplies<=2);
    platform.dev.of_node=&platform;
    for (unsigned i=0;i<2;++i) { supplies[i].index=i;clocks[i].index=i;clocks[i].other_enables=7; }
    struct kbase_device gpu={.dev=&platform.dev};
    int result=power_control_init(&gpu);
    assert(gpu.opp_ref_state.initialized);
    unsigned reported_regulators=gpu.nr_regulators,reported_clocks=gpu.nr_clocks;
    if (!result) { power_control_term(&gpu);if (repeat) power_control_term(&gpu); }
    unsigned stale=0;
    for (unsigned i=0;i<2;++i) {
        assert(!supplies[i].references && !clocks[i].references && !clocks[i].prepared);
        stale+=gpu.regulators[i]!=NULL;stale+=gpu.clocks[i]!=NULL;
    }
    assert(!table.references && !table.helper && !table.entries && !table.regulators);
    assert(!pthread_mutex_destroy(&gpu.opp_ref_state.lock.value));
    printf("{\"result\":%d,\"invalid_cleanup\":%d,\"disable_calls\":%d,"
           "\"stale_pointers\":%u,\"lookup_calls\":%d,\"prepare_calls\":%d,"
           "\"reported_regulators\":%u,\"reported_clocks\":%u,"
           "\"remaining_nr_regulators\":%u,\"remaining_nr_clocks\":%u,"
           "\"other_enables\":[%d,%d]}\n",result,invalid_cleanup,disable_calls,stale,
           lookup_calls,prepare_calls,reported_regulators,reported_clocks,
           gpu.nr_regulators,gpu.nr_clocks,clocks[0].other_enables,clocks[1].other_enables);
    return 0;
}
