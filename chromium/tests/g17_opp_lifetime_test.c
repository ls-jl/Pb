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
/* Instrument kernel API boundaries; the included driver functions are real. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CONFIG_OF 1
#define CONFIG_REGULATOR 1
#define CONFIG_PM_OPP 1
#define KERNEL_VERSION(a,b,c) (((a)<<16)|((b)<<8)|(c))
#define LINUX_VERSION_CODE KERNEL_VERSION(5,10,160)
#define BASE_MAX_NR_CLOCKS_REGULATORS 2
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
#define CSTD_UNUSED(value) ((void)(value))
#define ENODEV 19
#define ENOENT 2
#define EBUSY 16
#define EPROBE_DEFER 517
#define ERR_PTR(error) ((void *)(intptr_t)(error))
#define PTR_ERR(pointer) ((intptr_t)(pointer))
#define IS_ERR(pointer) ((uintptr_t)(pointer)>=(uintptr_t)-4095)
#define IS_ERR_OR_NULL(pointer) (!(pointer)||IS_ERR(pointer))
#define dev_err(device,...) ((void)(device))
#define dev_dbg(device,...) ((void)(device))

struct device { void *of_node; };
struct platform_device { struct device dev; };
struct regulator { int references; };
struct clk { int references,prepared; };
struct opp_table { int references; bool regulators,helper,entries; };
struct dev_pm_set_opp_data { int unused; };
struct kbase_device {
    struct device *dev;
    struct regulator *regulators[2];
    struct clk *clocks[2];
    unsigned nr_regulators,nr_clocks;
    struct opp_table *opp_table;
};
static struct platform_device platform;
static struct regulator regulator;
static struct clk clock_source;
static struct opp_table table;
static int scenario,invalid_cleanup,unregistered,returned;

static struct platform_device *to_platform_device(struct device *dev)
{ assert(dev==&platform.dev);return &platform; }
static struct regulator *regulator_get_optional(struct device *dev,const char *name)
{
    assert(dev==&platform.dev);
    if(strcmp(name,"mali"))return ERR_PTR(-ENODEV);
    ++regulator.references;return &regulator;
}
static void regulator_put(struct regulator *reg)
{ assert(reg==&regulator && reg->references>0);--reg->references; }
static struct clk *of_clk_get(void *node,unsigned index)
{
    assert(node==&platform);
    if(index)return ERR_PTR(-ENOENT);
    ++clock_source.references;return &clock_source;
}
static int clk_prepare(struct clk *clk) { ++clk->prepared;return 0; }
static void clk_unprepare(struct clk *clk) { assert(clk->prepared>0);--clk->prepared; }
static void clk_put(struct clk *clk) { assert(clk->references>0);--clk->references; }
static void clk_disable_unprepare(struct clk *clk) { clk_unprepare(clk); }
static bool __clk_is_enabled(struct clk *clk) { (void)clk;return false; }
static int kbase_devfreq_opp_helper(struct dev_pm_set_opp_data *data)
{ (void)data;return 0; }
static struct opp_table *dev_pm_opp_set_regulators(struct device *dev,const char *const *names,unsigned count)
{
    assert(dev==&platform.dev && !strcmp(names[0],"mali") && count==1);
    if(scenario==2)return ERR_PTR(-ENODEV);
    assert(!table.references);table.references=1;table.regulators=true;return &table;
}
static struct opp_table *dev_pm_opp_register_set_opp_helper(struct device *dev,int (*callback)(struct dev_pm_set_opp_data *))
{
    assert(dev==&platform.dev && table.references==1 && callback==kbase_devfreq_opp_helper);
    if(scenario==1)return ERR_PTR(-EBUSY);
    ++table.references;table.helper=true;return &table;
}
static void dev_pm_opp_put_regulators(struct opp_table *opp)
{
    if(opp!=&table || !table.regulators || table.references<=0) { ++invalid_cleanup;return; }
    table.regulators=false;--table.references;++returned;
}
static void dev_pm_opp_unregister_set_opp_helper(struct opp_table *opp)
{
    assert(opp==&table && table.references>0 && table.helper && !table.entries);
    table.helper=false;--table.references;++unregistered;
}
static int dev_pm_opp_of_add_table(struct device *dev)
{
    assert(dev==&platform.dev && table.references==2 && !table.entries);
    table.entries=true;++table.references;return 0;
}
static void dev_pm_opp_of_remove_table(struct device *dev)
{
    assert(dev==&platform.dev);
    if(table.entries){table.entries=false;--table.references;}
}
static int kbase_platform_rk_init_opp_table(struct kbase_device *kbdev)
{ return dev_pm_opp_of_add_table(kbdev->dev); }

#include "power_control.inc"

int main(int argc,char **argv)
{
    assert(argc==2);scenario=atoi(argv[1]);assert(scenario>=0 && scenario<=3);
    platform.dev.of_node=&platform;
    struct kbase_device kbdev={.dev=&platform.dev};
    assert(power_control_init(&kbdev)==0);
    power_control_term(&kbdev);
    if(scenario==3)power_control_term(&kbdev);
    assert(!clock_source.references && !clock_source.prepared && !regulator.references);
    printf("{\"scenario\":%d,\"references\":%d,\"callback_registered\":%s,"
           "\"invalid_cleanup\":%d,\"unregistered\":%d,\"returned\":%d}\n",
           scenario,table.references,table.helper?"true":"false",invalid_cleanup,unregistered,returned);
    return 0;
}
