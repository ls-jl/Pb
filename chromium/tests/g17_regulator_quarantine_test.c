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
/* Real platform init/power/term and core term; kernel resources are instrumented. */
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CONFIG_REGULATOR 1
#define CONFIG_OF 1
#define CONFIG_PM_OPP 1
#define MALI_OPP_REFERENCE_TRACKING 1
#define KERNEL_VERSION(a,b,c) (((a)<<16)|((b)<<8)|(c))
#define LINUX_VERSION_CODE KERNEL_VERSION(5,10,160)
#define BASE_MAX_NR_CLOCKS_REGULATORS 2
#define DEFAULT_UTILISATION_PERIOD_IN_MS 100
#define GFP_KERNEL 0
#define WAKE_LOCK_SUSPEND 0
#define BIT(n) (1UL<<(n))
#define D(...) ((void)0)
#define E(...) ((void)0)
#define W(...) ((void)0)
#define dev_err(dev,...) ((void)(dev))
#define WARN_ON_ONCE(condition) assert(!(condition))
#define container_of(pointer,type,member) ((type *)((char *)(pointer)-offsetof(type,member)))
#define to_delayed_work(pointer) container_of(pointer,struct delayed_work,work)
#define msecs_to_jiffies(value) (value)
#define IS_ERR_OR_NULL(pointer) (!(pointer)||(uintptr_t)(pointer)>=(uintptr_t)-4095)
struct mutex { pthread_mutex_t value; };
#define DEFINE_MUTEX(name) struct mutex name = { PTHREAD_MUTEX_INITIALIZER }
struct list_head { struct list_head *next,*prev; };
#define LIST_HEAD(name) struct list_head name = { &name,&name }
static bool list_empty(const struct list_head *head) { return head->next==head; }
static void list_add_tail(struct list_head *node,struct list_head *head)
{ node->prev=head->prev;node->next=head;head->prev->next=node;head->prev=node; }
typedef struct { int unused; } wait_queue_head_t;
typedef struct { int value; } atomic_t;
struct task_struct;
struct regulator { unsigned id,handles,enables,peak,foreign; };
struct clk { unsigned id,handles,prepared,enables; };
struct device { bool enabled,suspended; unsigned usage,refs; void *of_node; };
struct work_struct { unsigned unused; };
struct delayed_work { struct work_struct work; bool queued; };
struct workqueue_struct { unsigned unused; };
struct wake_lock { bool active; };
struct kbase_device;
struct monitor_dev_profile;
struct monitor_dev_info;
#include "quarantine_context.inc"
#include "quarantine_opp.inc"
struct opp_table;
struct kbase_device {
    struct device *dev;
    struct rk_context *platform_context;
    struct regulator *regulators[2];
    struct clk *clocks[2];
    unsigned nr_regulators,nr_clocks;
    struct opp_table *opp_table;
    struct kbase_opp_ref_state opp_ref_state;
};
static unsigned module_refs,module_gets,module_puts,enable_calls,active_puts,invalid_disables;
static unsigned allocations,frees,disable_mask,disable_budget[2],pm_gets,pm_puts;
static int fail_enable=-1,fail_clock=-1,resume_result;
static bool module_live=true;
static unsigned module_token;
#define THIS_MODULE (&module_token)
static void mutex_init(struct mutex *lock) { assert(!pthread_mutex_init(&lock->value,NULL)); }
static void mutex_lock(struct mutex *lock) { assert(!pthread_mutex_lock(&lock->value)); }
static void mutex_unlock(struct mutex *lock) { assert(!pthread_mutex_unlock(&lock->value)); }
static void init_waitqueue_head(wait_queue_head_t *queue) { (void)queue; }
static void atomic_set(atomic_t *value,int number) { value->value=number; }
static bool try_module_get(void *module)
{ assert(module==THIS_MODULE);++module_gets;if(!module_live)return false;++module_refs;return true; }
static void module_put(void *module) { assert(module==THIS_MODULE && module_refs);--module_refs;++module_puts; }
static struct device *get_device(struct device *dev) { ++dev->refs;return dev; }
static void put_device(struct device *dev) { assert(dev->refs>1);--dev->refs; }
static void *kzalloc(size_t size,int flags) { (void)flags;++allocations;return calloc(1,size); }
static void kfree(void *pointer)
{
    struct rk_context *platform=pointer;assert(platform);++frees;
    assert(!pthread_mutex_destroy(&platform->lock.value));
    assert(!pthread_mutex_destroy(&platform->monitor_refs_lock.value));
    assert(!pthread_mutex_destroy(&platform->monitor_publish_lock.value));
    free(pointer);
}
static struct rk_context *get_rk_context(struct kbase_device *gpu) { return gpu->platform_context; }
static void kbase_platform_rk_monitor_lock(struct kbase_device *gpu,struct kbase_rk_monitor_guard *guard)
{ guard->platform=gpu->platform_context;guard->info=NULL; }
static void kbase_platform_rk_monitor_unlock(struct kbase_rk_monitor_guard *guard) { (void)guard; }
static int regulator_enable(struct regulator *reg)
{
    ++enable_calls;
#ifdef G17_QUARANTINE_SOURCE
    assert(module_refs && module_live);
#endif
    if((int)reg->id==fail_enable)return -EIO;
    ++reg->enables;if(reg->enables>reg->peak)reg->peak=reg->enables;return 0;
}
static int regulator_disable(struct regulator *reg)
{
    if(!reg->enables){ ++invalid_disables;return -EINVAL; }
    if((disable_mask & BIT(reg->id)) && disable_budget[reg->id]){ --disable_budget[reg->id];return -EIO; }
    --reg->enables;return 0;
}
static void regulator_put(struct regulator *reg) { assert(reg->handles==1);active_puts+=reg->enables!=0;--reg->handles; }
static int clk_enable(struct clk *clock) { if((int)clock->id==fail_clock)return -EIO;++clock->enables;return 0; }
static void clk_disable(struct clk *clock) { assert(clock->enables);--clock->enables; }
static void clk_unprepare(struct clk *clock) { assert(clock->prepared==1 && !clock->enables);--clock->prepared; }
static void clk_put(struct clk *clock) { assert(clock->handles==1 && !clock->prepared);--clock->handles; }
static bool pm_runtime_enabled(struct device *dev) { return dev->enabled; }
static bool pm_runtime_suspended(struct device *dev) { return dev->suspended; }
static int pm_runtime_get_sync(struct device *dev)
{ ++pm_gets;++dev->usage;if(resume_result>=0)dev->suspended=false;return resume_result; }
static void pm_runtime_get_noresume(struct device *dev) { ++pm_gets;++dev->usage; }
static void pm_runtime_put_noidle(struct device *dev) { assert(dev->usage);++pm_puts;--dev->usage; }
static int pm_runtime_put_sync_suspend(struct device *dev)
{ assert(dev->usage);++pm_puts;if(!--dev->usage)dev->suspended=true;return 0; }
static void pm_runtime_enable(struct device *dev) { dev->enabled=true; }
static void pm_runtime_disable(struct device *dev) { dev->enabled=false; }
static void wake_lock_init(struct wake_lock *lock,int type,const char *name) { (void)type;(void)name;lock->active=false; }
static void wake_lock(struct wake_lock *lock) { assert(!lock->active);lock->active=true; }
static void wake_unlock(struct wake_lock *lock) { assert(lock->active);lock->active=false; }
static void wake_lock_destroy(struct wake_lock *lock) { assert(!lock->active); }
static void cancel_delayed_work_sync(struct delayed_work *work) { work->queued=false; }
static bool queue_delayed_work(struct workqueue_struct *queue,struct delayed_work *work,unsigned delay)
{ assert(queue && delay==200);work->queued=true;return true; }
static struct workqueue_struct *create_freezable_workqueue(const char *name) { (void)name;return calloc(1,sizeof(struct workqueue_struct)); }
static void destroy_workqueue(struct workqueue_struct *queue) { assert(queue);free(queue); }
#define INIT_DEFERRABLE_WORK(work,function) ((void)(work),(void)(function))
static int of_property_read_u32(void *node,const char *name,unsigned *value) { (void)node;(void)name;(void)value;return -ENOENT; }
static int kbase_platform_rk_create_sysfs_files(struct device *dev) { assert(dev);return 0; }
static void kbase_platform_rk_remove_sysfs_files(struct device *dev) { assert(dev); }
static void dev_pm_opp_of_remove_table(struct device *dev) { (void)dev; }
static void dev_pm_opp_unregister_set_opp_helper(struct opp_table *table) { (void)table;assert(!"OPP is independently tested"); }
static void dev_pm_opp_put_regulators(struct opp_table *table) { (void)table;assert(!"OPP is independently tested"); }

#include "quarantine_power.inc"

int main(int argc,char **argv)
{
    assert(argc==5);const char *scenario=argv[1];unsigned count=strtoul(argv[2],NULL,10);
    unsigned failures=strtoul(argv[3],NULL,10);bool recover=atoi(argv[4]);assert(count<=2);
    struct regulator regs[2]={{.id=0,.handles=1,.foreign=7},{.id=1,.handles=1,.foreign=7}};
    struct clk clocks[2]={{.id=0,.handles=1,.prepared=1},{.id=1,.handles=1,.prepared=1}};
    struct device dev={.suspended=true,.refs=1};
    struct kbase_device *gpu=calloc(1,sizeof(*gpu));assert(gpu);gpu->dev=&dev;
    gpu->nr_regulators=count;gpu->nr_clocks=count?count:1;
    for(unsigned i=0;i<2;++i){
        if(i<count)gpu->regulators[i]=&regs[i];else regs[i].handles=0;
        if(i<gpu->nr_clocks)gpu->clocks[i]=&clocks[i];else clocks[i].handles=clocks[i].prepared=0;
    }
    assert(kbase_platform_rk_init(gpu)==0);
    disable_mask=failures;disable_budget[0]=disable_budget[1]=10000;
    if(!strcmp(scenario,"transient"))disable_budget[0]=disable_budget[1]=1;
    if(!strcmp(scenario,"enable0"))fail_enable=0;
    if(!strcmp(scenario,"enable1"))fail_enable=1;
    if(!strcmp(scenario,"clock0"))fail_clock=0;
    if(!strcmp(scenario,"clock1"))fail_clock=1;
    if(!strcmp(scenario,"resume"))resume_result=-EIO;
    if(!strcmp(scenario,"going"))module_live=false;
    if(!strcmp(scenario,"foreign-pm"))dev.usage=1;
    int result=rk_pm_callback_power_on(gpu);
    if(!strcmp(scenario,"going") && count){
#ifdef G17_QUARANTINE_SOURCE
        assert(result==-ENODEV && !enable_calls && !pm_gets);
#endif
    }
    if(result>=0){
        unsigned enables=enable_calls,gets=module_gets;
        assert(rk_pm_callback_power_on(gpu)==0 && enables==enable_calls && gets==module_gets);
        if(!strcmp(scenario,"held-before-clock-fail"))++dev.usage;
        rk_pm_callback_power_off(gpu);
        rk_pm_power_off_delay_work(&gpu->platform_context->work.work);
        if(!strcmp(scenario,"held-before-clock-fail")){
            enables=enable_calls;gets=module_gets;fail_clock=0;
            assert(rk_pm_callback_power_on(gpu)==-EIO);
            assert(enable_calls==enables && module_gets==gets && dev.usage==1);
            for(unsigned i=0;i<count;++i)assert(regs[i].enables==1);
            --dev.usage;dev.suspended=true;
        }
    }
    if(!strcmp(scenario,"foreign-pm")){ assert(dev.usage==1);--dev.usage;dev.suspended=true; }
    if(recover){
        fail_enable=fail_clock=-1;resume_result=0;disable_mask=0;module_live=true;
        assert(rk_pm_callback_power_on(gpu)>=0);rk_pm_callback_power_off(gpu);
        rk_pm_power_off_delay_work(&gpu->platform_context->work.work);
    }
    if(!strcmp(scenario,"blocked-retry") && !recover && gpu->platform_context->regulator_error){
        unsigned enables=enable_calls,gets=module_gets;
        for(unsigned attempt=0;attempt<8;++attempt)assert(rk_pm_callback_power_on(gpu)==-EIO);
        assert(enable_calls==enables && module_gets==gets);
    }
    unsigned before_mask=gpu->platform_context->regulator_owned_mask;
    kbase_platform_rk_term(gpu);assert(!gpu->platform_context);
    kbase_platform_rk_term(gpu); /* A detached context must not be retained twice. */
    power_control_term(gpu);power_control_term(gpu);
    free(gpu); /* Inspect retention only after the real owner has been freed. */
    unsigned retained=0,held=0;
#ifdef G17_QUARANTINE_SOURCE
    for(struct list_head *node=rk_pm_quarantined.next;node!=&rk_pm_quarantined;node=node->next){
        struct rk_context *platform=container_of(node,struct rk_context,quarantine_node);++retained;
        assert(!platform->kbdev && !platform->power_off_wq && !platform->work.queued);
        assert(platform->quarantine_dev==&dev && platform->regulator_module_pinned);
        for(unsigned i=0;i<2;++i)if(platform->regulator_owned_mask & BIT(i)){
            assert(platform->quarantine_regulators[i]==&regs[i]);++held;
            assert(regs[i].handles==1 && regs[i].enables==1);
        }else assert(!platform->quarantine_regulators[i] && !regs[i].handles && !regs[i].enables);
    }
    assert(retained<=1 && !active_puts && !invalid_disables);
    assert(module_refs==retained && dev.refs==1+retained && allocations==frees+retained);
    assert(rk_pm_quarantine_active()==!!retained);
    struct kbase_device rebound={.dev=&dev};unsigned allocated=allocations;
    if(retained){
        for(unsigned attempt=0;attempt<16;++attempt)assert(kbase_platform_rk_init(&rebound)==-EBUSY);
        assert(!rebound.platform_context && allocations==allocated);
    }
    assert(!pthread_mutex_destroy(&rk_pm_quarantine_lock.value));
#else
    assert(!module_refs && !module_gets && !module_puts && dev.refs==1 && allocations==frees);
    (void)list_empty;(void)list_add_tail;(void)try_module_get;
#endif
    assert(pm_gets==pm_puts && !dev.usage);
    for(unsigned i=0;i<2;++i)assert(regs[i].peak<=1 && regs[i].foreign==7 && !clocks[i].handles && !clocks[i].enables);
    printf("{\"scenario\":\"%s\",\"count\":%u,\"failures\":%u,\"recover\":%s,\"result\":%d,"
        "\"mask_before_term\":%u,\"retained_contexts\":%u,\"retained_handles\":%u,\"active_puts\":%u,"
        "\"module_refs\":%u,\"module_gets\":%u,\"module_puts\":%u,\"device_refs\":%u}\n",
        scenario,count,failures,recover?"true":"false",result,before_mask,retained,held,active_puts,
        module_refs,module_gets,module_puts,dev.refs);
    return 0;
}
