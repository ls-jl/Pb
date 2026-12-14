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
/* Actual platform power/term + core resource term; kernel IO is instrumented. */
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stddef.h>

#define CONFIG_REGULATOR 1
#define CONFIG_OF 1
#define CONFIG_PM_OPP 1
#define MALI_OPP_REFERENCE_TRACKING 1
#define KERNEL_VERSION(a,b,c) (((a)<<16)|((b)<<8)|(c))
#define LINUX_VERSION_CODE KERNEL_VERSION(5,10,160)
#define BASE_MAX_NR_CLOCKS_REGULATORS 2
#define BIT(n) (1UL<<(n))
#define D(...) ((void)0)
#define E(...) ((void)0)
#define W(...) ((void)0)
#define dev_err(dev,...) ((void)(dev))
#define container_of(pointer,type,member) ((type *)((char *)(pointer)-offsetof(type,member)))
#define to_delayed_work(pointer) container_of(pointer,struct delayed_work,work)
#define msecs_to_jiffies(value) (value)
#define IS_ERR_OR_NULL(pointer) (!(pointer)||(uintptr_t)(pointer)>=(uintptr_t)-4095)
struct mutex { pthread_mutex_t value; };
typedef struct { int unused; } wait_queue_head_t;
typedef struct { int unused; } atomic_t;
struct task_struct;
struct regulator { unsigned id,handles,enables,peak,external; };
struct clk { unsigned id,handles,prepared,enables; };
struct device { bool enabled,suspended; unsigned usage; };
struct work_struct { unsigned unused; };
struct delayed_work { struct work_struct work; bool queued; };
struct workqueue_struct { unsigned unused; };
struct wake_lock { bool active; };
struct kbase_device;
struct monitor_dev_profile;
struct monitor_dev_info;
#include "ledger_context.inc"
#include "ledger_opp_state.inc"
struct opp_table;
struct kbase_device {
    struct device *dev;
    struct rk_context *platform_context;
    struct regulator *regulators[2];
    struct clk *clocks[2];
    unsigned nr_regulators,nr_clocks;
    struct mutex *mdev_info;
    struct opp_table *opp_table;
    struct kbase_opp_ref_state opp_ref_state;
};
static int fail_enable=-1,fail_clock=-1,resume_result;
static unsigned disable_mask,disable_budget[2],enable_calls,disable_calls,invalid_disable,puts_live;
static unsigned get_calls,put_calls,logical_frees;
#ifdef G17_LEDGER_SOURCE
static unsigned mask_at_free;
#endif
static struct rk_context *context_pointer;
static void mutex_init(struct mutex *lock) { assert(!pthread_mutex_init(&lock->value,NULL)); }
static void mutex_lock(struct mutex *lock) { assert(!pthread_mutex_lock(&lock->value)); }
static void mutex_unlock(struct mutex *lock) { assert(!pthread_mutex_unlock(&lock->value)); }
static struct rk_context *get_rk_context(struct kbase_device *gpu) { return gpu->platform_context; }
static void kbase_platform_rk_monitor_lock(struct kbase_device *gpu,struct kbase_rk_monitor_guard *guard)
{ guard->platform=gpu->platform_context;guard->info=(struct monitor_dev_info *)gpu->mdev_info;mutex_lock(gpu->mdev_info); }
static void kbase_platform_rk_monitor_unlock(struct kbase_rk_monitor_guard *guard)
{ mutex_unlock((struct mutex *)guard->info);guard->info=NULL; }
static int regulator_enable(struct regulator *reg)
{ ++enable_calls;if((int)reg->id==fail_enable) return -EIO;++reg->enables;if(reg->enables>reg->peak) reg->peak=reg->enables;return 0; }
static int regulator_disable(struct regulator *reg)
{
    ++disable_calls;
    if(!reg->enables) { ++invalid_disable;return -EINVAL; }
    if((disable_mask & BIT(reg->id)) && disable_budget[reg->id]) { --disable_budget[reg->id];return -EIO; }
    --reg->enables;return 0;
}
static void regulator_put(struct regulator *reg) { assert(reg->handles==1);puts_live+=reg->enables!=0;--reg->handles; }
static int clk_enable(struct clk *clock) { if((int)clock->id==fail_clock) return -EIO;++clock->enables;return 0; }
static void clk_disable(struct clk *clock) { assert(clock->enables);--clock->enables; }
static void clk_unprepare(struct clk *clock) { assert(clock->prepared==1 && !clock->enables);--clock->prepared; }
static void clk_put(struct clk *clock) { assert(clock->handles==1 && !clock->prepared);--clock->handles; }
static bool pm_runtime_enabled(struct device *dev) { return dev->enabled; }
static bool pm_runtime_suspended(struct device *dev) { return dev->suspended; }
static int pm_runtime_get_sync(struct device *dev)
{ ++get_calls;++dev->usage;if(resume_result>=0) dev->suspended=false;return resume_result; }
static void pm_runtime_get_noresume(struct device *dev) { ++get_calls;++dev->usage; }
static void pm_runtime_put_noidle(struct device *dev) { assert(dev->usage);++put_calls;--dev->usage; }
static int pm_runtime_put_sync_suspend(struct device *dev)
{ assert(dev->usage);++put_calls;if(!--dev->usage) dev->suspended=true;return 0; }
static void pm_runtime_disable(struct device *dev) { dev->enabled=false; }
static void wake_lock(struct wake_lock *lock) { assert(!lock->active);lock->active=true; }
static void wake_unlock(struct wake_lock *lock) { assert(lock->active);lock->active=false; }
static void wake_lock_destroy(struct wake_lock *lock) { assert(!lock->active); }
static void cancel_delayed_work_sync(struct delayed_work *work) { work->queued=false; }
static bool queue_delayed_work(struct workqueue_struct *queue,struct delayed_work *work,unsigned delay)
{ (void)queue;assert(delay==200);work->queued=true;return true; }
static void destroy_workqueue(struct workqueue_struct *queue) { assert(queue); }
static void kbase_platform_rk_remove_sysfs_files(struct device *dev) { (void)dev; }
static void kfree(void *pointer)
{
    assert(pointer==context_pointer);++logical_frees;
#ifdef G17_LEDGER_SOURCE
    mask_at_free=context_pointer->regulator_owned_mask;
#endif
}
static void dev_pm_opp_of_remove_table(struct device *dev) { (void)dev; }
static void dev_pm_opp_unregister_set_opp_helper(struct opp_table *table) { (void)table;assert(!"no OPP table in this fixture"); }
static void dev_pm_opp_put_regulators(struct opp_table *table) { (void)table;assert(!"no OPP table in this fixture"); }
static struct device *get_device(struct device *dev) { (void)dev;assert(!"no OPP quarantine in this fixture");return NULL; }
static void put_device(struct device *dev) { (void)dev;assert(!"no OPP quarantine in this fixture"); }
#define THIS_MODULE NULL
static void module_put(void *module) { (void)module;assert(!"no OPP module pin in this fixture"); }

#include "regulator_power.inc"

static void turn_off(struct kbase_device *gpu)
{ rk_pm_callback_power_off(gpu);gpu->platform_context->work.queued=false;rk_pm_power_off_delay_work(&gpu->platform_context->work.work); }

int main(int argc,char **argv)
{
    assert(argc==4);const char *scenario=argv[1];unsigned count=strtoul(argv[2],NULL,10);bool retry=atoi(argv[3]);
    assert(count<=2);
    struct regulator regs[2]={{.id=0,.handles=1,.external=7},{.id=1,.handles=1,.external=7}};
    struct clk clocks[2]={{.id=0,.handles=1,.prepared=1},{.id=1,.handles=1,.prepared=1}};
    struct device dev={.enabled=true,.suspended=true};struct mutex monitor;mutex_init(&monitor);
    struct workqueue_struct queue={0};struct rk_context platform={.delay_ms=200,.power_off_wq=&queue};mutex_init(&platform.lock);
    struct kbase_device gpu={.dev=&dev,.platform_context=&platform,.mdev_info=&monitor,
        .regulators={&regs[0],&regs[1]},.clocks={&clocks[0],&clocks[1]},.nr_regulators=count,.nr_clocks=count?count:1};
    platform.kbdev=&gpu;context_pointer=&platform;
    /* Optional absent handles are not owned by the driver. */
    for(unsigned i=count;i<2;++i) { gpu.regulators[i]=NULL;regs[i].handles=0; }
    for(unsigned i=gpu.nr_clocks;i<2;++i) { gpu.clocks[i]=NULL;clocks[i].handles=clocks[i].prepared=0; }
    if(!strcmp(scenario,"enable0")) fail_enable=0;
    if(!strcmp(scenario,"enable1") || !strcmp(scenario,"rollback0")) fail_enable=1;
    if(!strcmp(scenario,"clock0") || !strcmp(scenario,"clock-disable0") || !strcmp(scenario,"clock-disable1")) fail_clock=0;
    if(!strcmp(scenario,"clock1")) fail_clock=1;
    if(!strncmp(scenario,"resume",6)) resume_result=-EIO;
    if(!strcmp(scenario,"disable0") || !strcmp(scenario,"transient0") || !strcmp(scenario,"rollback0") ||
       !strcmp(scenario,"clock-disable0") || !strcmp(scenario,"resume-disable0") || !strcmp(scenario,"blocked-retry")) disable_mask=BIT(0);
    if(!strcmp(scenario,"disable1") || !strcmp(scenario,"transient1") || !strcmp(scenario,"clock-disable1") || !strcmp(scenario,"resume-disable1")) disable_mask=BIT(1);
    if(!strcmp(scenario,"disable-both")) disable_mask=3;
    for(unsigned i=0;i<2;++i) disable_budget[i]=!strncmp(scenario,"transient",9)?1:1000;
    int result=rk_pm_callback_power_on(&gpu);
    if(!result || result==1) {
        if(!strcmp(scenario,"repeated-on")) {
            unsigned before=enable_calls;assert(rk_pm_callback_power_on(&gpu)==0 && enable_calls==before);
        }
        if(!strcmp(scenario,"held-before-clock-fail")) ++dev.usage;
        turn_off(&gpu);
        if(!strcmp(scenario,"held-before-clock-fail")) {
            fail_clock=0;result=rk_pm_callback_power_on(&gpu);assert(result==-EIO && dev.usage==1);
            for(unsigned i=0;i<count;++i) assert(regs[i].enables==1);
        }
    }
    unsigned observed[2]={regs[0].enables,regs[1].enables};
    char mask_json[32]="null",error_json[32]="null",free_mask_json[32]="null";
#ifdef G17_LEDGER_SOURCE
    unsigned long mask=platform.regulator_owned_mask;int latched=platform.regulator_error;
    snprintf(mask_json,sizeof(mask_json),"%lu",mask);snprintf(error_json,sizeof(error_json),"%d",latched);
    for(unsigned i=0;i<count;++i) assert(!!(mask & BIT(i))==!!regs[i].enables);
    assert(platform.is_regulator_on==!!mask);
#endif
    unsigned blocked=0;
    if(!strcmp(scenario,"blocked-retry")) {
        unsigned before=enable_calls;
        for(unsigned attempt=0;attempt<3;++attempt) if(rk_pm_callback_power_on(&gpu)<0) ++blocked;
#ifdef G17_LEDGER_SOURCE
        assert(blocked==3 && enable_calls==before && !platform.is_powered && !dev.usage);
#else
        (void)before;
#endif
    }
    if(!strcmp(scenario,"held-before-clock-fail")) { assert(dev.usage==1);--dev.usage;dev.suspended=true; }
    if(retry) {
        fail_enable=fail_clock=-1;resume_result=0;disable_mask=0;
        assert(rk_pm_callback_power_on(&gpu)>=0);turn_off(&gpu);
#ifdef G17_LEDGER_SOURCE
        assert(!platform.regulator_owned_mask && !platform.regulator_error);
        for(unsigned i=0;i<count;++i) assert(!regs[i].enables && regs[i].peak<=1);
#endif
    }
    kbase_platform_rk_term(&gpu);
    /* Real later core cleanup observes the still-active consumer on persistent failure. */
    power_control_term(&gpu);
    assert(logical_frees==1 && get_calls==put_calls && !dev.usage && !platform.wake_lock.active);
    for(unsigned i=0;i<2;++i) assert(!regs[i].handles && regs[i].external==7 && !clocks[i].handles && !clocks[i].enables);
#ifdef G17_LEDGER_SOURCE
    assert(!invalid_disable);
    if(retry || !strncmp(scenario,"transient",9) || !disable_mask) assert(!puts_live && !mask_at_free);
    snprintf(free_mask_json,sizeof(free_mask_json),"%u",mask_at_free);
#endif
    printf("{\"scenario\":\"%s\",\"count\":%u,\"retry\":%s,\"result\":%d,"
        "\"observed_enables\":[%u,%u],\"observed_mask\":%s,\"latched_error\":%s,"
        "\"peak_enables\":[%u,%u],\"blocked_retries\":%u,\"invalid_disables\":%u,"
        "\"active_puts\":%u,\"mask_at_logical_free\":%s,\"get_calls\":%u,\"put_calls\":%u}\n",
        scenario,count,retry?"true":"false",result,observed[0],observed[1],mask_json,error_json,
        regs[0].peak,regs[1].peak,blocked,invalid_disable,puts_live,free_mask_json,get_calls,put_calls);
    assert(!pthread_mutex_destroy(&platform.lock.value) && !pthread_mutex_destroy(&monitor.value));
    return 0;
}
