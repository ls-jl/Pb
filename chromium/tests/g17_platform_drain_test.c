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
/* Execute extracted driver callbacks; instrument kernel ownership boundaries. */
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
#define D(...) ((void)0)
#define E(...) ((void)0)
#define W(...) ((void)0)
#define GFP_KERNEL 0
#define WAKE_LOCK_SUSPEND 0
#define DEFAULT_UTILISATION_PERIOD_IN_MS 100
#define container_of(pointer,type,member) ((type *)((char *)(pointer)-offsetof(type,member)))
#define to_delayed_work(pointer) container_of(pointer,struct delayed_work,work)
#define msecs_to_jiffies(value) (value)
struct mutex { pthread_mutex_t value; bool initialized; };
struct work_struct { void (*callback)(struct work_struct *); };
struct delayed_work { struct work_struct work; bool queued; };
struct workqueue_struct { unsigned unused; };
struct wake_lock { bool initialized,active; };
struct kbase_device;
#include "rk_context.inc"
struct regulator { unsigned id,enables; };
struct clk { unsigned id,enables; };
struct device {
    void *of_node;
    struct kbase_device *driver_data;
    bool runtime_enabled,suspended;
    unsigned usage;
};
struct device_attribute { unsigned id; };
static struct device_attribute dev_attr_utilisation_period={0},dev_attr_utilisation={1};
struct kbase_device {
    struct device *dev;
    struct rk_context *platform_context;
    struct regulator *regulators[2];
    struct clk *clocks[2];
    unsigned nr_regulators,nr_clocks;
    struct mutex *mdev_info;
#ifdef G17_PM_REFERENCE_TEST
    void *devfreq;
    struct { struct workqueue_struct *workq; } devfreq_queue;
    struct { struct {
        void (*callback_power_runtime_on)(struct kbase_device *);
        void (*callback_power_runtime_off)(struct kbase_device *);
    } backend; } pm;
    bool is_runtime_resumed;
#endif
};
static const char *scenario;
static struct rk_context *allocation;
static unsigned allocations,frees,live_wq,wake_sources,attributes;
static unsigned sysfs_context_missing,free_before_sysfs_remove,active_wake_destroy;
static unsigned pm_gets,pm_puts,pm_disables,put_after_disable,off_failures;
static unsigned cancels,clock_disables,regulator_disables;
static bool threaded,worker_created,worker_running,put_entered,release_put;
static pthread_t worker;
static pthread_mutex_t barrier=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t changed=PTHREAD_COND_INITIALIZER;
#ifdef G17_PM_REFERENCE_TEST
static _Thread_local bool platform_locked;
static unsigned noresume_gets,noidle_puts,underflow_attempts,enable_without_lock;
static int enable_fail_at=-1;
static unsigned enable_failures;
#endif

static void mutex_init(struct mutex *lock)
{ assert(!lock->initialized && !pthread_mutex_init(&lock->value,NULL));lock->initialized=true; }
static void mutex_lock(struct mutex *lock)
{
    assert(lock->initialized && !pthread_mutex_lock(&lock->value));
#ifdef G17_PM_REFERENCE_TEST
    if (allocation && lock==&allocation->lock) platform_locked=true;
#endif
}
static void mutex_unlock(struct mutex *lock)
{
#ifdef G17_PM_REFERENCE_TEST
    if (allocation && lock==&allocation->lock) { assert(platform_locked);platform_locked=false; }
#endif
    assert(lock->initialized && !pthread_mutex_unlock(&lock->value));
}
static struct rk_context *get_rk_context(struct kbase_device *gpu) { return gpu->platform_context; }
static void *kzalloc(size_t size,int flags)
{
    (void)flags;assert(size==sizeof(*allocation) && !allocation);
    if (!strcmp(scenario,"alloc-fail")) return NULL;
    allocation=calloc(1,size);assert(allocation);++allocations;return allocation;
}
static void kfree(void *pointer)
{
    assert(pointer && pointer==allocation);
    free_before_sysfs_remove+=attributes!=0;
    if (allocation->lock.initialized) assert(!pthread_mutex_destroy(&allocation->lock.value));
    free(allocation);allocation=NULL;++frees;
}
static int of_property_read_u32(void *node,const char *name,unsigned *value)
{ assert(node && !strcmp(name,"power-off-delay-ms") && *value==200);return -ENOENT; }
static struct workqueue_struct *create_freezable_workqueue(const char *name)
{
    assert(!strcmp(name,"gpu_power_off_wq") && !live_wq);
    if (!strcmp(scenario,"wq-fail")) return NULL;
    struct workqueue_struct *queue=calloc(1,sizeof(*queue));assert(queue);++live_wq;return queue;
}
static void destroy_workqueue(struct workqueue_struct *queue)
{ assert(queue && live_wq && !worker_running);free(queue);--live_wq; }
#define INIT_DEFERRABLE_WORK(item,function) ((item)->work.callback=(function))
static void wake_lock_init(struct wake_lock *lock,int type,const char *name)
{ assert(!lock->initialized && type==0 && !strcmp(name,"gpu"));lock->initialized=true;++wake_sources; }
static void wake_lock(struct wake_lock *lock)
{ assert(lock->initialized && !lock->active);lock->active=true; }
static void wake_unlock(struct wake_lock *lock)
{ assert(lock->initialized && lock->active);lock->active=false; }
static void wake_lock_destroy(struct wake_lock *lock)
{
    assert(lock->initialized && wake_sources);active_wake_destroy+=lock->active;
    lock->active=false;lock->initialized=false;--wake_sources;
}
static int device_create_file(struct device *dev,struct device_attribute *attr)
{
    struct rk_context *context=dev->driver_data->platform_context;
    if (!context || !context->lock.initialized) ++sysfs_context_missing;
    if ((!strcmp(scenario,"sysfs-first") && !attr->id) ||
        (!strcmp(scenario,"sysfs-second") && attr->id)) return -EIO;
    assert(!(attributes & (1u<<attr->id)));attributes|=1u<<attr->id;return 0;
}
static void device_remove_file(struct device *dev,struct device_attribute *attr)
{
    if ((attributes & (1u<<attr->id)) && !dev->driver_data->platform_context)
        ++sysfs_context_missing;
    attributes&=~(1u<<attr->id);
}
static void pm_runtime_enable(struct device *dev) { assert(!dev->runtime_enabled);dev->runtime_enabled=true; }
static void pm_runtime_disable(struct device *dev) { ++pm_disables;dev->runtime_enabled=false; }
static bool pm_runtime_enabled(struct device *dev) { return dev->runtime_enabled; }
static bool pm_runtime_suspended(struct device *dev) { return dev->suspended; }
static int pm_runtime_get_sync(struct device *dev)
{
    assert(dev->runtime_enabled);++pm_gets;++dev->usage;dev->suspended=false;
#ifdef G17_PM_REFERENCE_TEST
    dev->driver_data->is_runtime_resumed=true;
#endif
    return 0;
}
static void pm_runtime_put_noidle(struct device *dev) { assert(dev->usage);--dev->usage; }
#ifdef G17_PM_REFERENCE_TEST
static void pm_runtime_get_noresume(struct device *dev) { ++noresume_gets;++dev->usage; }
static void tracked_put_noidle(struct device *dev)
{ ++noidle_puts;pm_runtime_put_noidle(dev); }
#define pm_runtime_put_noidle tracked_put_noidle
#endif
static int pm_runtime_put_sync_suspend(struct device *dev)
{
    ++pm_puts;
    if (threaded) {
        assert(!pthread_mutex_lock(&barrier));put_entered=true;
        assert(!pthread_cond_broadcast(&changed));
        while (!release_put) assert(!pthread_cond_wait(&changed,&barrier));
        assert(!pthread_mutex_unlock(&barrier));
    }
#ifdef G17_PM_REFERENCE_TEST
    if (!dev->usage) { ++underflow_attempts;return -EIO; }
#else
    assert(dev->usage);
#endif
    --dev->usage;
    if (dev->usage) return 0; /* RPM_GET_PUT does not suspend other users. */
    if (!dev->runtime_enabled) { ++put_after_disable;return -EACCES; }
    if (!strcmp(scenario,"off-fail")) { ++off_failures;return -EIO; }
    dev->suspended=true;
#ifdef G17_PM_REFERENCE_TEST
    dev->driver_data->is_runtime_resumed=false;
#endif
    return 0;
}
static void rockchip_monitor_volt_adjust_lock(struct mutex *monitor) { if(monitor) mutex_lock(monitor); }
static void rockchip_monitor_volt_adjust_unlock(struct mutex *monitor) { if(monitor) mutex_unlock(monitor); }
static int regulator_enable(struct regulator *reg)
{
#ifdef G17_PM_REFERENCE_TEST
    if (!platform_locked) ++enable_without_lock;
    if ((int)reg->id==enable_fail_at && enable_failures) { --enable_failures;return -EIO; }
#endif
    ++reg->enables;return 0;
}
static int regulator_disable(struct regulator *reg)
{
    assert(reg->enables);++regulator_disables;
    if (!strcmp(scenario,"reg-disable-fail") && reg->id==0) return -EIO;
    --reg->enables;return 0;
}
static int clk_enable(struct clk *clock) { ++clock->enables;return 0; }
static void clk_disable(struct clk *clock) { assert(clock->enables);--clock->enables;++clock_disables; }
static bool queue_delayed_work(struct workqueue_struct *queue,struct delayed_work *work,unsigned delay)
{ assert(queue && live_wq && delay==200);bool old=work->queued;work->queued=true;return !old; }
static void cancel_delayed_work_sync(struct delayed_work *work)
{
    ++cancels;work->queued=false;
    if (worker_created) {
        assert(!pthread_mutex_lock(&barrier));release_put=true;
        assert(!pthread_cond_broadcast(&changed) && !pthread_mutex_unlock(&barrier));
        assert(!pthread_join(worker,NULL));worker_created=false;
    }
}

#include "platform_drain.inc"

static void execute_pending(struct rk_context *context)
{
    assert(context->work.queued);context->work.queued=false;
    context->work.work.callback(&context->work.work);
}
static void *execute_running(void *pointer)
{
    struct rk_context *context=pointer;
    worker_running=true;execute_pending(context);worker_running=false;return NULL;
}

int main(int argc,char **argv)
{
    assert(argc==4);scenario=argv[1];unsigned count=strtoul(argv[2],NULL,10);bool repeat=atoi(argv[3]);
    assert(count==1 || count==2);
    struct regulator regs[2]={{.id=0},{.id=1}};
    struct clk clocks[2]={{.id=0},{.id=1}};
    struct device dev={.suspended=true};
    struct mutex monitor={0};mutex_init(&monitor);
    struct kbase_device gpu={.dev=&dev,.mdev_info=!strcmp(scenario,"no-monitor")?NULL:&monitor,.nr_regulators=count,.nr_clocks=count,
        .regulators={&regs[0],&regs[1]},.clocks={&clocks[0],&clocks[1]}};
    dev.driver_data=&gpu;dev.of_node=&dev;
    int result=kbase_platform_rk_init(&gpu);
    bool failed=!strcmp(scenario,"alloc-fail") || !strcmp(scenario,"wq-fail") ||
        !strcmp(scenario,"sysfs-first") || !strcmp(scenario,"sysfs-second");
    assert((result<0)==failed);
    if (!result) {
        if (!strcmp(scenario,"cycles")) {
            for (unsigned cycle=0;cycle<128;++cycle) {
                assert(rk_pm_callback_power_on(&gpu)==1);
                rk_pm_callback_power_off(&gpu);
                execute_pending(gpu.platform_context);
                assert(!dev.usage && dev.suspended && !gpu.platform_context->is_powered);
            }
        } else if (strcmp(scenario,"idle")) {
            assert(rk_pm_callback_power_on(&gpu)==1);
            assert(gpu.platform_context->is_powered && dev.usage==1);
            if (!strcmp(scenario,"foreign-active") || !strcmp(scenario,"late-suspended")) ++dev.usage;
            if (!strcmp(scenario,"pm-disabled")) dev.runtime_enabled=false;
            if (strcmp(scenario,"unqueued")) rk_pm_callback_power_off(&gpu);
            if (!strcmp(scenario,"completed") || !strcmp(scenario,"late-suspended")) {
                execute_pending(gpu.platform_context);
                if (!strcmp(scenario,"late-suspended")) { assert(dev.usage==1);--dev.usage;dev.suspended=true; }
            }
            if (!strcmp(scenario,"running")) {
                threaded=true;
                assert(!pthread_create(&worker,NULL,execute_running,gpu.platform_context));worker_created=true;
                assert(!pthread_mutex_lock(&barrier));
                while (!put_entered) assert(!pthread_cond_wait(&changed,&barrier));
                assert(!pthread_mutex_unlock(&barrier));
            }
        }
        kbase_platform_rk_term(&gpu);
        if (repeat) kbase_platform_rk_term(&gpu);
    }
    assert(!gpu.platform_context && !live_wq && !wake_sources && !attributes && !worker_created);
    unsigned regulators=0,clock_enables=0;
    for (unsigned i=0;i<count;++i) { regulators+=regs[i].enables;clock_enables+=clocks[i].enables; }
    bool complete=!allocation && !regulators && !clock_enables && !dev.usage;
    unsigned leaks=allocations-frees;
    printf("{\"scenario\":\"%s\",\"count\":%u,\"repeat\":%s,\"result\":%d,"
        "\"context_leaks\":%u,\"regulator_enables\":%u,\"clock_enables\":%u,"
        "\"pm_usage\":%u,\"pm_gets\":%u,\"pm_puts\":%u,\"pm_disables\":%u,"
        "\"put_after_disable\":%u,\"off_failures\":%u,\"cancels\":%u,"
        "\"active_wake_destroy\":%u,\"sysfs_context_missing\":%u,\"free_before_sysfs_remove\":%u,"
        "\"clock_disables\":%u,\"regulator_disables\":%u,\"cleanup_complete\":%s}\n",
        scenario,count,repeat?"true":"false",result,leaks,regulators,clock_enables,dev.usage,
        pm_gets,pm_puts,pm_disables,put_after_disable,off_failures,cancels,active_wake_destroy,
        sysfs_context_missing,free_before_sysfs_remove,clock_disables,regulator_disables,complete?"true":"false");
    /* Dispose instrumented old-driver leaks after recording, not as source cleanup. */
    if (allocation) { assert(!attributes);kfree(allocation); }
    assert(!pthread_mutex_destroy(&monitor.value));
    assert(!pthread_mutex_destroy(&barrier) && !pthread_cond_destroy(&changed));
    return 0;
}
