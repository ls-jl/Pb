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
/* Shared kernel IO fixtures, real platform/core suspend callbacks below. */
#define G17_PM_REFERENCE_TEST 1
#define CONFIG_ARCH_ROCKCHIP 1
#define CONFIG_MALI_BIFROST_DEVFREQ 1
#define KBASE_PM_RUNTIME 1
#define main g17_previous_drain_entry
#include "g17_platform_drain_test.c"
#undef main

#define dev_warn(device,...) ((void)(device))
#define dev_dbg(device,...) ((void)(device))
#define DEVFREQ_WORK_SUSPEND 1
#define DEVFREQ_WORK_RESUME 2
static unsigned common_suspends,common_resumes,devfreq_suspends,devfreq_resumes;
static unsigned devfreq_flushes,runtime_ons,runtime_offs,quick_resets;
static bool common_suspended;
static struct workqueue_struct frequency_queue;
static struct kbase_device *to_kbase_device(struct device *dev) { return dev->driver_data; }
static void flush_workqueue(struct workqueue_struct *queue)
{ assert(queue==&frequency_queue);++devfreq_flushes; }
static void kbase_devfreq_enqueue_work(struct kbase_device *gpu,unsigned kind)
{
    assert(gpu->devfreq && (kind==DEVFREQ_WORK_SUSPEND || kind==DEVFREQ_WORK_RESUME));
    if (kind==DEVFREQ_WORK_SUSPEND) ++devfreq_suspends;else ++devfreq_resumes;
}
static void runtime_on(struct kbase_device *gpu) { assert(gpu->is_runtime_resumed);++runtime_ons; }
static void runtime_off(struct kbase_device *gpu) { assert(gpu->is_runtime_resumed);++runtime_offs; }
static void kbase_enable_quick_reset(struct kbase_device *gpu) { assert(gpu->dev);++quick_resets; }
static int kbase_pm_suspend(struct kbase_device *gpu)
{
    ++common_suspends;
    if (!strcmp(scenario,"common-failure")) return -EBUSY;
    common_suspended=true;
    struct rk_context *context=gpu->platform_context;
    if (context->is_powered && strcmp(scenario,"suspend-unqueued")) {
        rk_pm_callback_power_off(gpu);
        if (!strcmp(scenario,"suspend-completed")) execute_pending(context);
        if (!strcmp(scenario,"suspend-running")) {
            threaded=true;
            assert(!pthread_create(&worker,NULL,execute_running,context));worker_created=true;
            assert(!pthread_mutex_lock(&barrier));
            while (!put_entered) assert(!pthread_cond_wait(&changed,&barrier));
            assert(!pthread_mutex_unlock(&barrier));
        }
    }
    return 0;
}
static void kbase_pm_resume(struct kbase_device *gpu)
{ assert(gpu->dev && common_suspended);common_suspended=false;++common_resumes; }

#include "suspend_callbacks.inc"

int main(int argc,char **argv)
{
    (void)pm_runtime_get_noresume;
    assert(argc==6);scenario=argv[1];unsigned count=strtoul(argv[2],NULL,10);
    const char *profile=argv[3];unsigned external=strtoul(argv[4],NULL,10);bool repeat=atoi(argv[5]);
    assert(count==1 || count==2);assert(external==0 || external==3);
    bool on_enabled=profile[0]=='1',off_enabled=profile[1]=='1';
    assert(strlen(profile)==2);
    struct regulator regs[2]={{.id=0},{.id=1}};
    struct clk clocks[2]={{.id=0},{.id=1}};
    struct device dev={.suspended=on_enabled};
    struct mutex monitor={0};mutex_init(&monitor);
    struct kbase_device gpu={.dev=&dev,.mdev_info=&monitor,.nr_regulators=count,.nr_clocks=count,
        .regulators={&regs[0],&regs[1]},.clocks={&clocks[0],&clocks[1]},
        .devfreq=&dev,.devfreq_queue={.workq=&frequency_queue},
        .pm.backend={.callback_power_runtime_on=runtime_on,.callback_power_runtime_off=runtime_off}};
    dev.driver_data=&gpu;dev.of_node=&dev;
    assert(kbase_platform_rk_init(&gpu)==0);
    struct rk_context *context=gpu.platform_context;
    dev.usage=external;dev.runtime_enabled=on_enabled;
    bool counter=!strcmp(scenario,"counter"),idle=!strcmp(scenario,"suspend-idle");
    if (!idle) assert(rk_pm_callback_power_on(&gpu)==1);
    dev.runtime_enabled=off_enabled;
    int result=0;
    if (counter) {
        rk_pm_callback_power_off(&gpu);execute_pending(context);
        for (unsigned cycle=1;cycle<(repeat?128u:1u);++cycle) {
            dev.runtime_enabled=on_enabled;
            assert(rk_pm_callback_power_on(&gpu)>=0);
            dev.runtime_enabled=off_enabled;
            rk_pm_callback_power_off(&gpu);execute_pending(context);
        }
    } else {
        if (!strcmp(scenario,"hold-failure0") || !strcmp(scenario,"hold-failure1")) {
            rk_pm_callback_power_off(&gpu);execute_pending(context);
            /* Make a later ensure-supply acquisition fail, after successful off. */
            enable_fail_at=!strcmp(scenario,"hold-failure0")?0:1;enable_failures=1;
        }
        result=kbase_device_suspend(&dev);
        if (worker_created) cancel_delayed_work_sync(&context->work);
        threaded=false;
        if (context->work.queued) execute_pending(context);
        if (repeat && !strcmp(scenario,"suspend-idle")) {
            unsigned prior=regulator_disables;
            assert(kbase_platform_rk_enable_regulator(&gpu)==0);
            assert(regulator_disables==prior);
        }
    }
    unsigned observed_regulators=0,observed_clocks=0;
    for (unsigned i=0;i<count;++i) { observed_regulators+=regs[i].enables;observed_clocks+=clocks[i].enables; }
    unsigned observed_usage=dev.usage,observed_gets=pm_gets+noresume_gets,observed_puts=pm_puts+noidle_puts;
    bool queued=context->work.queued,observed_powered=context->is_powered;
    unsigned unlocked=enable_without_lock;
#ifdef G17_TRACKED_PM_SOURCE
    bool held=context->pm_ref_held;
    const char *held_json=held?"true":"false";
#else
    const char *held_json="null"; /* Absent state is not evidence of no ownership. */
#endif
    bool failed_hold=!strcmp(scenario,"hold-failure0") || !strcmp(scenario,"hold-failure1");
    if (!counter && !strcmp(scenario,"common-failure")) {
        assert(result==-EBUSY && !common_suspended && !devfreq_suspends);
    } else if (!counter) {
        assert(!result && common_suspended && devfreq_suspends==1 && devfreq_flushes==1);
#ifdef G17_TRACKED_PM_SOURCE
        assert(!observed_powered && !observed_clocks && !queued && !held);
        assert(observed_usage==external && !underflow_attempts && !unlocked);
        if (failed_hold) assert(!observed_regulators);
        else assert(observed_regulators==count);
#endif
        assert(kbase_device_resume(&dev)==0);
        assert(!common_suspended && common_resumes==1 && devfreq_resumes==1 && quick_resets==1);
    }
#ifdef G17_TRACKED_PM_SOURCE
    if (counter) {
        assert(observed_usage==external && !underflow_attempts && !held);
        assert(observed_gets==(repeat?128u:1u) && observed_puts==observed_gets && !unlocked && !observed_clocks);
    }
#endif
    /* End only fixture-owned external users; never decrement one consumed by the control. */
    if (dev.usage>=external) { dev.usage-=external;dev.suspended=true; }
    dev.runtime_enabled=true;
    enable_failures=0;
    kbase_platform_rk_term(&gpu);
    if (repeat) kbase_platform_rk_term(&gpu);
    assert(!allocation && !gpu.platform_context && !attributes && !live_wq && !wake_sources);
    printf("{\"scenario\":\"%s\",\"count\":%u,\"profile\":\"%s\",\"external\":%u,\"repeat\":%s,"
        "\"result\":%d,\"pm_usage\":%u,\"pm_gets\":%u,\"pm_puts\":%u,\"noresume_gets\":%u,\"noidle_puts\":%u,"
        "\"underflow_attempts\":%u,\"unlocked_enables\":%u,\"regulator_enables\":%u,\"clock_enables\":%u,"
        "\"queued\":%s,\"powered\":%s,\"owned_pm_ref\":%s,\"failed_hold_ignored\":%s,"
        "\"common_suspends\":%u,\"common_resumes\":%u,\"runtime_ons\":%u,\"runtime_offs\":%u}\n",
        scenario,count,profile,external,repeat?"true":"false",result,observed_usage,observed_gets,observed_puts,
        noresume_gets,noidle_puts,underflow_attempts,unlocked,observed_regulators,observed_clocks,
        queued?"true":"false",observed_powered?"true":"false",held_json,
        (failed_hold && !result && observed_regulators!=count)?"true":"false",
        common_suspends,common_resumes,runtime_ons,runtime_offs);
    assert(!pthread_mutex_destroy(&monitor.value));
    assert(!pthread_mutex_destroy(&barrier) && !pthread_cond_destroy(&changed));
    return 0;
}
