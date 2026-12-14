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
/* Real driver/OPP functions are included; kernel resource APIs are instrumented. */
#include <assert.h>
#include <limits.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint32_t u32;
#define CONFIG_OF 1
#define CONFIG_PM_OPP 1
#define CONFIG_REGULATOR 1
#define MALI_OPP_REFERENCE_TRACKING 1
#define KERNEL_VERSION(a,b,c) (((a)<<16)|((b)<<8)|(c))
#define LINUX_VERSION_CODE KERNEL_VERSION(5,10,160)
#define BASE_MAX_NR_CLOCKS_REGULATORS 2
#define ENODEV 19
#define EINVAL 22
#define EBUSY 16
#define EIO 5
#define IS_ERR(pointer) ((uintptr_t)(pointer)>=(uintptr_t)-4095)
#define IS_ERR_OR_NULL(pointer) (!(pointer)||IS_ERR(pointer))
#define PTR_ERR(pointer) ((long)(intptr_t)(pointer))
#define unlikely(value) (value)
#define READ_ONCE(value) __atomic_load_n(&(value), __ATOMIC_ACQUIRE)
#define WRITE_ONCE(value, replacement) __atomic_store_n(&(value), (replacement), __ATOMIC_RELEASE)
#define smp_load_acquire(pointer) __atomic_load_n((pointer), __ATOMIC_ACQUIRE)
#define smp_store_release(pointer,value) __atomic_store_n((pointer),(value),__ATOMIC_RELEASE)
#define dev_err(device,...) ((void)(device))
#define dev_dbg(device,...) ((void)(device))
#define dev_warn(device,...) ((void)(device))
#define D(...) ((void)0)
#define W(...) ((void)0)
#define E(...) ((void)0)
static bool warn_on(bool value) { assert(!value); return value; }
#define WARN_ON(value) warn_on(value)

struct mutex { pthread_mutex_t native; };
struct task_struct { int unused; };
static __thread struct task_struct host_task;
#define current (&host_task)
struct regulator { unsigned id, gets, enables, invalid_disables; bool opp; };
struct clk { unsigned gets, prepared; unsigned long rate; };
struct device { void *driver; unsigned holds; };
struct rockchip_opp_info { unsigned num_clks; void *clks; struct clk *scmi_clk; u32 target_rm; };
struct dev_pm_opp_supply { unsigned long u_volt, u_volt_min, u_volt_max; };
struct dev_pm_opp { struct dev_pm_opp_supply supplies[2]; struct { u32 avg, peak; } bandwidth[1]; };
struct dev_pm_set_opp_data {
    struct device *dev; struct regulator **regulators; unsigned regulator_count; struct clk *clk;
    struct { unsigned long rate; struct dev_pm_opp_supply *supplies; } old_opp, new_opp;
};
struct opp_table {
    bool enabled, helper; struct regulator **regulators; int regulator_count; struct clk *clk;
    int (*set_opp)(struct dev_pm_set_opp_data *); struct dev_pm_set_opp_data *set_opp_data;
    void **paths; int path_count, opp_list;
};
#include "opp_ref_state.inc"
struct kbase_device {
    struct device *dev; struct regulator *regulators[2]; struct clk *clocks[2];
    unsigned nr_regulators, nr_clocks; struct opp_table *opp_table;
    unsigned long current_nominal_freq;
    struct rockchip_opp_info opp_info; struct kbase_opp_ref_state opp_ref_state;
};

static struct opp_table table;
static struct dev_pm_opp old_opp, new_opp;
static unsigned references, bulk_depth, enable_calls, disable_calls, lookups;
static _Atomic unsigned module_refs;
static bool module_going;
static unsigned voltage_calls, clock_calls, bulk_calls;
static unsigned live_calls, max_live_calls;
static bool fail_voltage, fail_clock, fail_bandwidth, fail_required;
static int fail_enable = -1;
static unsigned fail_disable_mask;
static bool inject_nested, inject_foreign;
static int nested_result;
static struct kbase_device *active_gpu;
static int module_token;
static pthread_mutex_t coordination=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t condition=PTHREAD_COND_INITIALIZER;
static bool pause_icc,icc_entered,release_icc,term_entered,term_done;
static __thread bool is_term_thread;
#define THIS_MODULE (&module_token)

int dev_pm_opp_set_rate(struct device *dev, unsigned long rate);
int kbase_devfreq_opp_helper(struct dev_pm_set_opp_data *data);
static void mutex_lock(struct mutex *lock)
{
    if (is_term_thread) {
        assert(pthread_mutex_lock(&coordination)==0);
        term_entered=true; assert(pthread_cond_broadcast(&condition)==0);
        assert(pthread_mutex_unlock(&coordination)==0);
    }
    assert(pthread_mutex_lock(&lock->native) == 0);
}
static void mutex_unlock(struct mutex *lock) { assert(pthread_mutex_unlock(&lock->native) == 0); }
static bool try_module_get(void *module)
{ assert(module == THIS_MODULE); if (module_going) return false; ++module_refs; return true; }
static void module_put(void *module) { assert(module == THIS_MODULE && module_refs); --module_refs; }
static struct device *get_device(struct device *dev) { ++dev->holds; return dev; }
static void put_device(struct device *dev) { assert(dev->holds > 1); --dev->holds; }
static struct kbase_device *dev_get_drvdata(struct device *dev) { return dev->driver; }
static bool pm_runtime_active(struct device *dev) { (void)dev; return true; }
static int regulator_enable(struct regulator *reg)
{
    if (reg->opp && (int)reg->id == fail_enable) return -EIO;
    ++reg->enables; ++enable_calls; return 0;
}
static int regulator_disable(struct regulator *reg)
{
    ++disable_calls;
    if (reg->opp && (fail_disable_mask & (1u << reg->id))) return -EIO;
    if (!reg->enables) { ++reg->invalid_disables; return -EINVAL; }
    --reg->enables; return 0;
}
static void regulator_put(struct regulator *reg)
{
    if (reg) {
#ifdef G17_OPP_RETENTION_TEST
        assert(reg->gets); retention_active_puts += reg->enables != 0;
#else
        assert(reg->gets && !reg->enables);
#endif
        --reg->gets;
    }
}
static int regulator_set_voltage(struct regulator *reg, unsigned long voltage, unsigned long maximum)
{ (void)reg; (void)voltage; (void)maximum; ++voltage_calls; return fail_voltage ? -EIO : 0; }
static int regulator_set_voltage_triplet(struct regulator *reg, unsigned long minimum,
                                        unsigned long voltage, unsigned long maximum)
{ (void)minimum; return regulator_set_voltage(reg, voltage, maximum); }
static int clk_set_rate(struct clk *clock, unsigned long rate)
{ ++clock_calls; if (fail_clock) return -EIO; clock->rate = rate; return 0; }
static unsigned long clk_get_rate(struct clk *clock) { return clock->rate; }
static unsigned long clk_round_rate(struct clk *clock, unsigned long rate) { (void)clock; return rate; }
static void clk_unprepare(struct clk *clock) { assert(clock->prepared); --clock->prepared; }
static void clk_put(struct clk *clock) { assert(clock->gets); --clock->gets; }
static int clk_bulk_prepare_enable(unsigned count, void *clks)
{ (void)count; (void)clks; ++bulk_depth; ++bulk_calls; return 0; }
static void clk_bulk_disable_unprepare(unsigned count, void *clks)
{ (void)count; (void)clks; assert(bulk_depth); --bulk_depth; }
static void rockchip_get_read_margin(struct device *dev, struct rockchip_opp_info *info,
                                    unsigned long voltage, u32 *margin)
{ (void)dev; (void)info; (void)voltage; *margin = 0; }
static void rockchip_set_read_margin(struct device *dev, struct rockchip_opp_info *info,
                                    u32 margin, bool enabled)
{ (void)dev; (void)info; (void)margin; (void)enabled; }
static void rockchip_set_intermediate_rate(struct device *dev, struct rockchip_opp_info *info,
                                           struct clk *clock, unsigned long old_rate,
                                           unsigned long new_rate, bool up, bool enabled)
{ (void)dev; (void)info; (void)clock; (void)old_rate; (void)new_rate; (void)up; (void)enabled; }
static struct opp_table *_find_opp_table(struct device *dev)
{
    assert(dev == active_gpu->dev && references && table.opp_list);
#ifdef G17_TRACKED_SOURCE
    assert(module_refs>0);
#endif
    ++references; ++lookups; ++live_calls;
    if (live_calls > max_live_calls) max_live_calls = live_calls;
    return &table;
}
static void dev_pm_opp_put_opp_table(struct opp_table *opp)
{
    assert(opp == &table && references);
    --references;
    if (live_calls) --live_calls;
}
static unsigned _get_opp_count(struct opp_table *opp) { assert(opp == &table); return opp->opp_list ? 4 : 0; }
static struct dev_pm_opp *_find_freq_ceil(struct opp_table *opp, unsigned long *rate)
{ assert(opp == &table); return *rate == 100 ? &old_opp : &new_opp; }
static void dev_pm_opp_put(struct dev_pm_opp *opp) { assert(opp == &old_opp || opp == &new_opp); }
static int _set_required_opps(struct device *dev, struct opp_table *opp, struct dev_pm_opp *target, bool up)
{ (void)dev; (void)opp; (void)target; (void)up; return fail_required ? -EIO : 0; }
static void *foreign_helper(void *unused)
{ (void)unused; nested_result = kbase_devfreq_opp_helper(table.set_opp_data); return NULL; }
static int icc_set_bw(void *path, u32 avg, u32 peak)
{
    (void)path; (void)avg; (void)peak;
    unsigned voltage_before=voltage_calls, clock_before=clock_calls, bulk_before=bulk_calls;
    if (pause_icc) {
        assert(pthread_mutex_lock(&coordination)==0); icc_entered=true;
        assert(pthread_cond_broadcast(&condition)==0);
        while (!release_icc) assert(pthread_cond_wait(&condition,&coordination)==0);
        assert(pthread_mutex_unlock(&coordination)==0);
    }
    if (inject_nested) nested_result = kbase_devfreq_opp_helper(table.set_opp_data);
    if (inject_foreign) {
        pthread_t thread; assert(pthread_create(&thread, NULL, foreign_helper, NULL) == 0);
        assert(pthread_join(thread, NULL) == 0);
    }
    assert(voltage_calls==voltage_before && clock_calls==clock_before && bulk_calls==bulk_before);
    return fail_bandwidth ? -EIO : 0;
}
static bool opp_list_empty(int *list) { return !*list; }
#ifdef G17_OPP_RETENTION_TEST
#define list_empty(pointer) _Generic((pointer), int *: opp_list_empty, \
    struct list_head *: retention_list_empty)(pointer)
#else
#define list_empty(pointer) opp_list_empty(pointer)
#endif
static void _free_set_opp_data(struct opp_table *opp) { assert(opp == &table); opp->set_opp_data = NULL; }
static void kfree(void *memory)
{
#ifdef G17_OPP_RETENTION_TEST
    if (memory && memory != table.regulators) { ++retention_frees; free(memory); }
#else
    assert(memory == table.regulators);
#endif
}
static void dev_pm_opp_of_remove_table(struct device *dev)
{ assert(dev == active_gpu->dev); if (table.opp_list) { table.opp_list = 0; --references; } }
static void dev_pm_opp_unregister_set_opp_helper(struct opp_table *opp)
{ assert(opp == &table && opp->helper && !opp->opp_list); opp->helper = false; opp->set_opp = NULL; --references; }

#include "opp_reference.inc"

#ifndef G17_OPP_RETENTION_TEST
static void *repeat_rates(void *argument)
{
    unsigned long rate = (unsigned long)(uintptr_t)argument;
    for (unsigned i = 0; i < 64; ++i) assert(kbase_devfreq_set_opp_rate(active_gpu, rate) == 0);
    return NULL;
}

static void *one_rate(void *unused)
{ (void)unused; assert(kbase_devfreq_set_opp_rate(active_gpu,500)==0); return NULL; }
static void *close_table(void *unused)
{
    (void)unused; is_term_thread=true; power_control_term(active_gpu);
    assert(pthread_mutex_lock(&coordination)==0); term_done=true;
    assert(pthread_cond_broadcast(&condition)==0 && pthread_mutex_unlock(&coordination)==0);
    return NULL;
}

int main(int argc, char **argv)
{
    /* The control driver does not call the new ownership APIs. */
    (void)mutex_lock; (void)mutex_unlock; (void)try_module_get; (void)module_put;
    (void)get_device; (void)put_device; (void)current;
    assert(argc == 3);
    const char *scenario = argv[1];
    unsigned count = (unsigned)strtoul(argv[2], NULL, 10);
    assert(count == 1 || count == 2);
    struct regulator platform[2] = {{.id=0,.gets=1}, {.id=1,.gets=1}};
    struct regulator opp_regs[2] = {{.id=0,.gets=1,.opp=true}, {.id=1,.gets=1,.opp=true}};
    struct regulator *opp_handles[] = {&opp_regs[0], &opp_regs[1]};
    struct clk clocks[2] = {{.gets=1,.prepared=1,.rate=100}, {.gets=1,.prepared=1,.rate=100}};
    struct device dev = {.holds=1};
    struct kbase_device gpu = {.dev=&dev, .nr_regulators=count, .nr_clocks=count,
        .opp_table=&table, .current_nominal_freq=100};
    struct kbase_opp_ref_state *state=&gpu.opp_ref_state;
    assert(pthread_mutex_init(&state->lock.native,NULL)==0); state->initialized=true;
    active_gpu=&gpu; dev.driver=&gpu;
    for (unsigned i=0; i<count; ++i) { gpu.regulators[i]=&platform[i]; gpu.clocks[i]=&clocks[i]; }
    struct dev_pm_opp_supply old_supply[2]={{0}}, new_supply[2]={{0}};
    struct dev_pm_set_opp_data data={.old_opp.supplies=old_supply,.new_opp.supplies=new_supply};
    void *paths[]={&dev};
    table=(struct opp_table){.helper=true,.regulators=opp_handles,.regulator_count=(int)count,
        .clk=&clocks[0],.set_opp=kbase_devfreq_opp_helper,.set_opp_data=&data,.paths=paths,.path_count=1,.opp_list=1};
    references=3;
    old_opp.supplies[0].u_volt=old_opp.supplies[1].u_volt=800000;
    new_opp.supplies[0].u_volt=new_opp.supplies[1].u_volt=900000;
    assert(rk_pm_enable_regulator(&gpu)==0);
    bool guard_checked=false;
    int guard_result=0;
    if (!strcmp(scenario,"no-state")) {
        unsigned before=lookups; state->initialized=false;
        assert(kbase_devfreq_set_opp_rate(NULL,200)==-EINVAL && lookups==before);
        guard_result=kbase_devfreq_set_opp_rate(&gpu,200); guard_checked=true;
        assert(guard_result==-EINVAL && lookups==before);
        state->initialized=true;
    }
    if (!strcmp(scenario,"module-going")) {
        unsigned before=lookups; module_going=true;
        guard_result=kbase_devfreq_set_opp_rate(&gpu,200); guard_checked=true;
        assert(guard_result==-ENODEV && lookups==before && !module_refs);
        module_going=false;
    }
    fail_voltage=!strcmp(scenario,"voltage"); fail_clock=!strcmp(scenario,"clock");
    fail_bandwidth=!strcmp(scenario,"bandwidth") || !strcmp(scenario,"retry") || strstr(scenario,"quarantine");
    fail_required=!strcmp(scenario,"required-before") || !strcmp(scenario,"required-after");
    if (!strcmp(scenario,"enable0")) fail_enable=0;
    if (!strcmp(scenario,"enable1")) { assert(count==2); fail_enable=1; }
    if (strstr(scenario,"quarantine")) fail_disable_mask=(1u<<count)-1;
    inject_nested=!strcmp(scenario,"nested"); inject_foreign=!strcmp(scenario,"foreign");
    if (!strcmp(scenario,"unmanaged")) {
        unsigned voltage_before=voltage_calls, clock_before=clock_calls, bulk_before=bulk_calls;
        data.dev=&dev; data.regulators=opp_handles; data.regulator_count=count; data.clk=&clocks[0];
        guard_result=kbase_devfreq_opp_helper(&data); guard_checked=true;
        assert(guard_result==-EINVAL);
        assert(voltage_calls==voltage_before && clock_calls==clock_before && bulk_calls==bulk_before);
    }
    unsigned long requested=!strcmp(scenario,"required-after")?50:!strcmp(scenario,"same-initial")?100:200;
    int result=kbase_devfreq_set_opp_rate(&gpu,requested);
    bool failure=fail_voltage || fail_clock || fail_bandwidth || fail_required || fail_enable>=0;
    assert((result<0)==failure && !bulk_depth && !state->transition && !state->owner && references==3);
    unsigned retained=state->retained_count;
    if (strstr(scenario,"quarantine")) {
        assert(retained==count && module_refs==1 && !state->regulators_committed);
        unsigned before=lookups;
        assert(kbase_devfreq_set_opp_rate(&gpu,300)==-ENODEV && lookups==before);
        if (!strcmp(scenario,"quarantine-recover")) fail_disable_mask=0;
        if (!strcmp(scenario,"quarantine-partial0")) fail_disable_mask=1;
        if (!strcmp(scenario,"quarantine-partial1")) fail_disable_mask=2;
    } else {
        assert(!retained && !module_refs);
        for (unsigned i=0;i<count;++i) assert(opp_regs[i].enables==(!failure?1u:0u));
    }
    if (!strcmp(scenario,"retry")) {
        fail_bandwidth=false; assert(kbase_devfreq_set_opp_rate(&gpu,200)==0);
        assert(state->regulators_committed);
    }
    if (!failure) {
        assert(gpu.current_nominal_freq==requested);
        unsigned enables=enable_calls;
        if (!strncmp(scenario,"late-",5)) {
            fail_voltage=!strcmp(scenario,"late-voltage");
            fail_clock=!strcmp(scenario,"late-clock");
            fail_bandwidth=!strcmp(scenario,"late-bandwidth");
            assert(kbase_devfreq_set_opp_rate(&gpu,300)<0 && state->regulators_committed);
            for (unsigned i=0;i<count;++i) assert(opp_regs[i].enables==1);
            assert(enable_calls==enables && !state->retained_count);
            fail_voltage=fail_clock=fail_bandwidth=false;
            assert(kbase_devfreq_set_opp_rate(&gpu,400)==0);
        }
        assert(kbase_devfreq_set_opp_rate(&gpu,300)==0);
        assert(kbase_devfreq_set_opp_rate(&gpu,300)==0 && enable_calls==enables);
        unsigned before_zero=lookups;
        assert(kbase_devfreq_set_opp_rate(&gpu,0)==-EINVAL && lookups==before_zero);
        if (inject_nested) assert(nested_result==-EBUSY);
        if (inject_foreign) assert(nested_result==-EINVAL);
        if (!strcmp(scenario,"threads")) {
            pthread_t a,b; assert(pthread_create(&a,NULL,repeat_rates,(void *)(uintptr_t)200)==0);
            assert(pthread_create(&b,NULL,repeat_rates,(void *)(uintptr_t)300)==0);
            assert(pthread_join(a,NULL)==0 && pthread_join(b,NULL)==0);
            assert(enable_calls==enables && max_live_calls==1);
            assert(gpu.current_nominal_freq==clocks[0].rate);
        }
    }
    fail_voltage=fail_clock=fail_bandwidth=fail_required=false; fail_enable=-1;
    rk_pm_disable_regulator(&gpu);
    if (!strcmp(scenario,"concurrent-close")) {
        pthread_t rate_thread,term_thread; pause_icc=true;
        assert(pthread_create(&rate_thread,NULL,one_rate,NULL)==0);
        assert(pthread_mutex_lock(&coordination)==0);
        while (!icc_entered) assert(pthread_cond_wait(&condition,&coordination)==0);
        assert(pthread_mutex_unlock(&coordination)==0);
        assert(pthread_create(&term_thread,NULL,close_table,NULL)==0);
        assert(pthread_mutex_lock(&coordination)==0);
        while (!term_entered) assert(pthread_cond_wait(&condition,&coordination)==0);
        assert(!term_done && references==4 && table.opp_list && table.helper);
        release_icc=true; assert(pthread_cond_broadcast(&condition)==0);
        assert(pthread_mutex_unlock(&coordination)==0);
        assert(pthread_join(rate_thread,NULL)==0 && pthread_join(term_thread,NULL)==0 && term_done);
    } else power_control_term(&gpu);
    unsigned before=lookups;
    assert(kbase_devfreq_set_opp_rate(&gpu,200)==-ENODEV && lookups==before);
    bool quarantined=state->retained_count!=0;
    bool partial=!strncmp(scenario,"quarantine-partial",18);
    assert(quarantined==(!strcmp(scenario,"quarantine-persist") || partial));
    assert(references==(quarantined?1u:0u) && !table.helper && !bulk_depth);
    assert(module_refs==(quarantined?1u:0u) && dev.holds==(quarantined?2u:1u));
    for (unsigned i=0;i<count;++i) {
        assert(!platform[i].gets && !platform[i].enables && !platform[i].invalid_disables);
        assert(!clocks[i].gets && !clocks[i].prepared && !opp_regs[i].invalid_disables);
        assert(opp_regs[i].gets==(quarantined?1u:0u));
        assert(opp_regs[i].enables==(quarantined && (fail_disable_mask&(1u<<i))?1u:0u));
    }
    if (partial) {
        assert(state->retained_count==1 && state->retained[0]->enables==1);
        fail_disable_mask=0; power_control_term(&gpu);
        assert(!references && !state->retained_count && !module_refs && dev.holds==1);
        for (unsigned i=0;i<count;++i) assert(!opp_regs[i].gets && !opp_regs[i].enables);
    }
    if (!quarantined) power_control_term(&gpu);
    assert(pthread_mutex_destroy(&state->lock.native)==0);
    printf("{\"scenario\":\"%s\",\"regulators\":%u,\"result\":%d,\"guard_checked\":%s,\"guard_result\":%d,"
           "\"callback_checked\":%s,\"callback_result\":%d,\"close_overlap_checked\":%s,\"retained_after_transition\":%u,"
           "\"quarantined_after_first_term\":%s,\"quarantined_at_exit\":%s,"
           "\"references\":%u,\"module_refs\":%u,\"device_holds\":%u,"
           "\"enable_calls\":%u,\"disable_calls\":%u,\"maximum_parallel_core_calls\":%u}\n",
           scenario,count,result,guard_checked?"true":"false",guard_result,
           inject_nested||inject_foreign?"true":"false",nested_result,term_done?"true":"false",
           retained,quarantined?"true":"false",state->retained_count?"true":"false",
           references,module_refs,dev.holds,
           enable_calls,disable_calls,max_live_calls);
    return 0;
}
#endif
