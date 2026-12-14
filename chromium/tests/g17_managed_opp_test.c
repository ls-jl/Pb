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
/* Real G17 and OPP functions; device providers/DT and task/module APIs are fixtures. */
#include <stdbool.h>
struct device; struct regulator; struct clk; struct kref; struct opp_table;
struct dev_pm_opp; struct blocking_notifier_head;
static struct regulator *regulator_get_optional(struct device *,const char *);
static int regulator_enable(struct regulator *);
static int regulator_disable(struct regulator *);
static void regulator_put(struct regulator *);
static struct clk *clk_get(struct device *,const char *);
static void clk_put(struct clk *);
static unsigned long clk_get_rate(struct clk *);
static unsigned long clk_round_rate(struct clk *,unsigned long);
static void kref_put(struct kref *,void (*)(struct kref *));
static struct dev_pm_opp *_find_freq_ceil(struct opp_table *,unsigned long *);
static int _set_opp_bw(struct opp_table *,struct dev_pm_opp *,struct device *,bool);
static int blocking_notifier_call_chain(struct blocking_notifier_head *,unsigned,void *);
static void _of_opp_free_required_opps(struct opp_table *,struct dev_pm_opp *);
static void opp_debug_remove_one(struct dev_pm_opp *);
static int _of_add_opp_table_v1(struct device *,struct opp_table *);
static int _of_add_opp_table_v2(struct device *,struct opp_table *);
#define OPP_FIXTURE_CUSTOM_REGULATORS 1
#define OPP_FIXTURE_CUSTOM_CLOCKS 1
#define OPP_FIXTURE_REAL_OPP_NODES 1
#define OPP_FIXTURE_REAL_COUNT 1
#define OPP_FIXTURE_CUSTOM_BANDWIDTH 1
#define OPP_FIXTURE_CUSTOM_NOTIFIER 1
#define WARN(condition,...) ((void)WARN_ON(condition))
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#pragma GCC diagnostic ignored "-Wunused-variable"
#include "opp_managed_fixture.h"
#pragma GCC diagnostic pop

#define CONFIG_OF 1
#define CONFIG_PM_OPP 1
#define CONFIG_REGULATOR 1
#define MALI_OPP_REFERENCE_TRACKING 1
#define BASE_MAX_NR_CLOCKS_REGULATORS 4
#define ARRAY_SIZE(value) (sizeof(value)/sizeof((value)[0]))
#define smp_load_acquire(pointer) READ_ONCE(*(pointer))
#define smp_store_release(pointer,value) WRITE_ONCE(*(pointer),value)
struct clk_bulk_data { struct clk *clk; };
struct rockchip_opp_info;
struct task_struct { int unused; };
static _Thread_local struct task_struct task;
#define current (&task)
#include "g17_managed_types.inc"
struct kbase_device {
    struct device *dev;
    struct regulator *regulators[BASE_MAX_NR_CLOCKS_REGULATORS];
    struct clk *clocks[BASE_MAX_NR_CLOCKS_REGULATORS];
    unsigned nr_regulators,nr_clocks;
    struct opp_table *opp_table;
    unsigned long current_nominal_freq;
    struct rockchip_opp_info opp_info;
    struct kbase_opp_ref_state opp_ref_state;
};
static struct kbase_device *gpu;
static const char *scenario;
static unsigned supplies,clocks_available,fault_at;
static unsigned regulator_gets,regulator_frees,platform_gets,enable_attempts;
static unsigned bulk_depth,voltage_calls,clock_calls,notifier_calls,parsed_nodes,freed_nodes;
static _Atomic unsigned module_refs;
static int module_token;
static bool module_going,notify_broker,nested_helper,foreign_helper;
static _Thread_local bool term_task;
static bool term_attempted;
static int nested_result;
#define THIS_MODULE (&module_token)
struct regulator_record { struct regulator *handle; bool core; };
static struct regulator_record regulators[12];
struct clock_record { struct clk *handle; bool prepared; };
static struct clock_record clocks[12];
int kbase_devfreq_opp_helper(struct dev_pm_set_opp_data *);
static int kbase_devfreq_set_opp_rate(struct kbase_device *,unsigned long);
void power_control_term(struct kbase_device *);

static bool core_setup(struct device *dev)
{
    struct opp_table *table;
    list_for_each_entry(table,&opp_regulator_quarantined,regulator_release_node)
        if(table->regulator_release_dev==dev && !table->regulator_release_ready)return true;
    return false;
}
static struct regulator *regulator_get_optional(struct device *dev,const char *name)
{
    unsigned id=!strcmp(name,"mali")?0:1;assert(!strcmp(name,id?"mem":"mali"));
    bool core=core_setup(dev);
    if(!core){
        ++platform_gets;
        if((!strcmp(scenario,"reg-defer") || !strcmp(scenario,"reg-io")) && id==fault_at)
            return ERR_PTR(!strcmp(scenario,"reg-defer")?-EPROBE_DEFER:-EIO);
    }else if(!strcmp(scenario,"core-reg-defer") && id==fault_at)return ERR_PTR(-EPROBE_DEFER);
    if(id>=supplies)return ERR_PTR(-ENODEV);
    struct regulator *reg=calloc(1,sizeof(*reg));assert(reg);reg->id=id;reg->handles=1;++regulator_gets;
    for(unsigned i=0;i<12;++i)if(!regulators[i].handle){regulators[i]=(struct regulator_record){reg,core};return reg;}
    assert(!"provider fixture capacity");return NULL;
}
static struct regulator_record *regulator_record(struct regulator *reg)
{ for(unsigned i=0;i<12;++i)if(regulators[i].handle==reg)return &regulators[i];assert(!"unknown regulator");return NULL; }
static int regulator_enable(struct regulator *reg)
{
    assert(regulator_record(reg)->core && reg->handles && !reg->enables);++enable_attempts;
    if(!strcmp(scenario,"enable-fail") && reg->id==fault_at)return -EIO;
    ++reg->enables;++enable_calls;return 0;
}
static int regulator_disable(struct regulator *reg)
{
    assert(regulator_record(reg)->core && reg->handles && reg->enables==1);++disable_calls;
    if(disable_mask & (1u<<reg->id))return reg->id?-EBUSY:-EIO;
    --reg->enables;return 0;
}
static void regulator_put(struct regulator *reg)
{
    if(!reg)return;
    struct regulator_record *record=regulator_record(reg);assert(reg->handles==1);
    active_puts+=!!reg->enables;++put_calls;++regulator_frees;record->handle=NULL;free(reg);
}
static struct clk *make_clock(void)
{
    struct clk *clk=calloc(1,sizeof(*clk));assert(clk);clk->rate=100;++clock_gets;
    for(unsigned i=0;i<12;++i)if(!clocks[i].handle){clocks[i]=(struct clock_record){.handle=clk};return clk;}
    assert(!"clock fixture capacity");return NULL;
}
static struct clock_record *clock_record(struct clk *clk)
{ for(unsigned i=0;i<12;++i)if(clocks[i].handle==clk)return &clocks[i];assert(!"unknown clock");return NULL; }
static struct clk *clk_get(struct device *dev,const char *name)
{ (void)dev;(void)name;if(!strcmp(scenario,"core-clock"))return ERR_PTR(-EPROBE_DEFER);return make_clock(); }
static void clk_put(struct clk *clk)
{ struct clock_record *record=clock_record(clk);assert(!record->prepared);record->handle=NULL;++clock_puts;free(clk); }
static unsigned long clk_get_rate(struct clk *clk) { ++io_calls;return clk->rate; }
static unsigned long clk_round_rate(struct clk *clk,unsigned long rate) { (void)clk;++io_calls;return rate; }
static struct clk *of_clk_get(struct device_node *node,unsigned index)
{
    assert(node);
    if((!strcmp(scenario,"clock-defer") || !strcmp(scenario,"clock-io")) && index==fault_at)
        return ERR_PTR(!strcmp(scenario,"clock-defer")?-EPROBE_DEFER:-EIO);
    if(index>=clocks_available)return ERR_PTR(-ENODEV);
    return make_clock();
}
static int clk_prepare(struct clk *clk)
{
    struct clock_record *record=clock_record(clk);assert(!record->prepared);
    unsigned index=0;for(unsigned i=0;i<12;++i)index+=clocks[i].prepared;
    if(!strcmp(scenario,"prepare-fail") && index==fault_at)return -EIO;
    record->prepared=true;return 0;
}
static void clk_unprepare(struct clk *clk) { struct clock_record *record=clock_record(clk);assert(record->prepared);record->prepared=false; }
static int clk_set_rate(struct clk *clk,unsigned long rate)
{ ++clock_calls;if(!strcmp(scenario,"rate-fail"))return -EIO;clk->rate=rate;return 0; }
static int regulator_set_voltage(struct regulator *reg,unsigned long value,unsigned long maximum)
{ assert(reg && value<=maximum);++voltage_calls;return !strcmp(scenario,"voltage-fail")?-EIO:0; }
static int clk_bulk_prepare_enable(int count,struct clk_bulk_data *data)
{ (void)count;(void)data;++bulk_depth;return 0; }
static void clk_bulk_disable_unprepare(int count,struct clk_bulk_data *data)
{ (void)count;(void)data;assert(bulk_depth);--bulk_depth; }
static struct kbase_device *dev_get_drvdata(struct device *dev) { return dev->owner; }
static bool pm_runtime_active(struct device *dev) { (void)dev;return true; }
static int rockchip_get_read_margin(struct device *dev,struct rockchip_opp_info *info,unsigned long voltage,u32 *value)
{ (void)dev;(void)info;(void)voltage;*value=0;return 0; }
static int rockchip_set_read_margin(struct device *dev,struct rockchip_opp_info *info,u32 value,bool enabled)
{ (void)dev;(void)info;(void)value;(void)enabled;return 0; }
static int rockchip_set_intermediate_rate(struct device *dev,struct rockchip_opp_info *info,struct clk *clk,
    unsigned long old_rate,unsigned long rate,bool up,bool enabled)
{ (void)dev;(void)info;(void)clk;(void)old_rate;(void)rate;(void)up;(void)enabled;return 0; }
static bool try_module_get(void *module) { assert(module==THIS_MODULE);if(module_going)return false;++module_refs;return true; }
static void module_put(void *module) { assert(module==THIS_MODULE && atomic_fetch_sub(&module_refs,1)); }
static void kref_put(struct kref *ref,void (*release)(struct kref *))
{ unsigned before=atomic_fetch_sub(&ref->refs,1);assert(before);if(before==1)release(ref); }
static void _of_opp_free_required_opps(struct opp_table *table,struct dev_pm_opp *opp)
{ (void)table;(void)opp; }
static void opp_debug_remove_one(struct dev_pm_opp *opp) { (void)opp;++freed_nodes; }
static struct dev_pm_opp *_find_freq_ceil(struct opp_table *table,unsigned long *rate)
{
    struct dev_pm_opp *opp,*best=NULL;
    mutex_lock(&table->lock);
    list_for_each_entry(opp,&table->opp_list,node)
        if(opp->available && opp->rate>=*rate && (!best || opp->rate<best->rate))best=opp;
    if(best){dev_pm_opp_get(best);*rate=best->rate;}
    mutex_unlock(&table->lock);return best?best:ERR_PTR(-ERANGE);
}
static int _of_add_opp_table_v2(struct device *dev,struct opp_table *table)
{
    (void)dev;if(!strcmp(scenario,"opp-add-fail"))return -EINVAL;
    mutex_lock(&table->lock);
    if(table->parsed_static_opps++){mutex_unlock(&table->lock);return 0;}
    for(unsigned index=0;index<2;++index){
        struct dev_pm_opp *opp=_opp_allocate(table);assert(opp);opp->opp_table=table;kref_init(&opp->kref);
        opp->rate=100+index*100;opp->available=true;
        for(int i=0;i<(table->regulator_count>0?table->regulator_count:1);++i){
            opp->supplies[i].u_volt=800000+index*10000;opp->supplies[i].u_volt_min=750000;opp->supplies[i].u_volt_max=900000;
        }
        list_add_tail(&opp->node,&table->opp_list);++parsed_nodes;
    }
    mutex_unlock(&table->lock);return !strcmp(scenario,"opp-residual-fail")?-EIO:0;
}
static int _of_add_opp_table_v1(struct device *dev,struct opp_table *table) { return _of_add_opp_table_v2(dev,table); }
static __attribute__((unused)) int kbase_platform_rk_init_opp_table(struct kbase_device *kbdev)
{ return dev_pm_opp_of_add_table(kbdev->dev); }
static void *foreign_call(void *data) { nested_result=kbase_devfreq_opp_helper(data);return NULL; }
static int _set_opp_bw(struct opp_table *table,struct dev_pm_opp *opp,struct device *dev,bool removing)
{
    (void)opp;(void)dev;(void)removing;++io_calls;
    if(pause_bandwidth){
        assert(!pthread_mutex_lock(&coordination));bandwidth_entered=true;assert(!pthread_cond_broadcast(&condition));
        while(!release_bandwidth)assert(!pthread_cond_wait(&condition,&coordination));
        assert(!pthread_mutex_unlock(&coordination));
    }
    if(nested_helper){unsigned calls=voltage_calls;nested_result=kbase_devfreq_opp_helper(table->set_opp_data);assert(voltage_calls==calls);}
    if(foreign_helper){pthread_t thread;assert(!pthread_create(&thread,NULL,foreign_call,table->set_opp_data));assert(!pthread_join(thread,NULL));}
    return fail_bandwidth?-EIO:0;
}
static int blocking_notifier_call_chain(struct blocking_notifier_head *head,unsigned event,void *data)
{
    (void)head;(void)data;
    if(event==OPP_EVENT_REMOVE){
        ++notifier_calls;
        if(notify_broker){unsigned calls=io_calls;assert(kbase_devfreq_set_opp_rate(gpu,200)==-ENODEV && io_calls==calls);}
    }
    return 0;
}
static void driver_mutex_lock(struct mutex *lock)
{
    if(term_task && lock==&gpu->opp_ref_state.lock){
        assert(!pthread_mutex_lock(&coordination));term_attempted=true;
        assert(!pthread_cond_broadcast(&condition));assert(!pthread_mutex_unlock(&coordination));
    }
    mutex_lock(lock);
}
#define mutex_lock driver_mutex_lock
#include "g17_managed_functions.inc"
#undef mutex_lock

static struct kbase_device *new_gpu(const char *path)
{
    struct kbase_device *kbdev=calloc(1,sizeof(*kbdev));assert(kbdev);
    struct device *dev=calloc(1,sizeof(*dev));assert(dev);atomic_init(&dev->refs,1);dev->name=strdup("gpu@0");
    dev->of_node=calloc(1,sizeof(*dev->of_node));assert(dev->of_node);dev->of_node->full_name=strdup(path);
    dev->owner=kbdev;kbdev->dev=dev;return kbdev;
}
static void free_gpu(struct kbase_device *kbdev)
{
    if(kbdev->opp_ref_state.initialized){mutex_destroy(&kbdev->opp_ref_state.lock);mutex_destroy(&kbdev->opp_ref_state.close_lock);}
    kbdev->dev->owner=NULL;put_device(kbdev->dev);free(kbdev);
}
static void *one_rate(void *data) { assert(!kbase_devfreq_set_opp_rate(data,200));return NULL; }
static void *one_close(void *data) { term_task=true;power_control_term(data);return NULL; }
static int foreign_owner(struct dev_pm_set_opp_data *data) { (void)data;assert(!"foreign helper must remain unused");return -EIO; }

int main(int argc,char **argv)
{
    assert(argc==6);scenario=argv[1];supplies=strtoul(argv[2],NULL,10);clocks_available=strtoul(argv[3],NULL,10);
    fault_at=strtoul(argv[4],NULL,10);disable_mask=strtoul(argv[5],NULL,10);
    assert(supplies<=2 && clocks_available<=4 && fault_at<4);
    gpu=new_gpu("/gpu@0");struct opp_table *foreign=NULL;
    if(!strcmp(scenario,"preexisting")){
        const char *names[]={"mali","mem"};foreign=dev_pm_opp_set_regulators(gpu->dev,names,supplies);assert(!IS_ERR(foreign));
        assert(dev_pm_opp_register_set_opp_helper(gpu->dev,foreign_owner)==foreign);
        assert(!dev_pm_opp_of_add_table(gpu->dev));
    }
    fail_map=!strcmp(scenario,"map-oom");
    int init=power_control_init(gpu);
    fail_map=false;
    bool expected_failure=!strcmp(scenario,"reg-defer") || !strcmp(scenario,"reg-io") ||
        !strcmp(scenario,"clock-defer") || !strcmp(scenario,"clock-io") || !strcmp(scenario,"prepare-fail") ||
        !strcmp(scenario,"core-clock") || !strcmp(scenario,"core-reg-defer") || !strcmp(scenario,"map-oom") ||
        !strcmp(scenario,"opp-add-fail") || !strcmp(scenario,"opp-residual-fail") || !!foreign;
    assert((init<0)==expected_failure && gpu->opp_ref_state.initialized);
    struct opp_table *managed=gpu->opp_table;
    struct opp_table *borrow=NULL;
    int rate=0;
    if(!init){
        assert(power_control_init(gpu)==-EALREADY);
        if(!strcmp(scenario,"borrowed-tail")){
            borrow=dev_pm_opp_get_opp_table(gpu->dev);assert(borrow==managed);
            /* Ordinary clock-only API borrowers own their device lifetime. */
            if(!supplies)get_device(gpu->dev);
        }
        module_going=!strcmp(scenario,"module-going");
        fail_bandwidth=!strcmp(scenario,"bandwidth-fail") || !strcmp(scenario,"rollback-fail");
        nested_helper=!strcmp(scenario,"nested");foreign_helper=!strcmp(scenario,"foreign");
        notify_broker=true;
        if(!strcmp(scenario,"concurrent-close")){
            pause_bandwidth=true;pthread_t producer,a,b;
            assert(!pthread_create(&producer,NULL,one_rate,gpu));
            assert(!pthread_mutex_lock(&coordination));while(!bandwidth_entered)assert(!pthread_cond_wait(&condition,&coordination));
            assert(!pthread_mutex_unlock(&coordination));assert(!pthread_create(&a,NULL,one_close,gpu));
            assert(!pthread_mutex_lock(&coordination));while(!term_attempted)assert(!pthread_cond_wait(&condition,&coordination));
            assert(!gpu->opp_ref_state.closed);assert(!pthread_mutex_unlock(&coordination));
            assert(!pthread_create(&b,NULL,one_close,gpu));
            assert(!pthread_mutex_lock(&coordination));release_bandwidth=true;assert(!pthread_cond_broadcast(&condition));assert(!pthread_mutex_unlock(&coordination));
            assert(!pthread_join(producer,NULL) && !pthread_join(a,NULL) && !pthread_join(b,NULL));
        }else{
            rate=kbase_devfreq_set_opp_rate(gpu,!strcmp(scenario,"same-initial")?100:200);
            bool rate_failure=module_going || fail_bandwidth || !strcmp(scenario,"enable-fail") ||
                !strcmp(scenario,"rate-fail") || !strcmp(scenario,"voltage-fail");
            assert((rate<0)==rate_failure);
            if(nested_helper)assert(nested_result==-EBUSY);
            if(foreign_helper)assert(nested_result==-EINVAL);
            if(!strcmp(scenario,"repeat"))for(unsigned i=0;i<32;++i)assert(!kbase_devfreq_set_opp_rate(gpu,i%2?100:200));
            notify_broker=true;power_control_term(gpu);
        }
    }
    unsigned before=io_calls+disable_calls+put_calls;
    power_control_term(gpu);power_control_term(gpu);
    assert(before==io_calls+disable_calls+put_calls && !module_refs && !bulk_depth && !active_puts);
    assert(kbase_devfreq_set_opp_rate(gpu,200)==-ENODEV && before==io_calls+disable_calls+put_calls);
    assert(gpu->opp_ref_state.closed && !gpu->nr_regulators && !gpu->nr_clocks && !gpu->opp_table);
    assert(!gpu->opp_ref_state.cookie && !gpu->opp_ref_state.retained_count);
    int close_error=gpu->opp_ref_state.close_error;
    bool retained=!list_empty(&opp_regulator_quarantined);
    if(foreign){
        assert(foreign->set_opp==foreign_owner && foreign->parsed_static_opps==1);
        dev_pm_opp_of_remove_table(gpu->dev);dev_pm_opp_unregister_set_opp_helper(foreign);dev_pm_opp_put_regulators(foreign);
    }
    struct device *held=gpu->dev;
    if(retained){
        struct opp_table *table=container_of(opp_regulator_quarantined.next,struct opp_table,regulator_release_node);
        assert(table->regulator_release_finished && !table->set_opp && close_error<0);
    }
    free_gpu(gpu);gpu=NULL;
    if(borrow){
        assert(!device_frees);dev_pm_opp_put_opp_table(borrow);
        if(!supplies)put_device(held);
    }
    if(retained){
        assert(!device_frees && dev_pm_opp_set_rate(held,200)==-EBUSY);
        struct opp_table *original=container_of(opp_regulator_quarantined.next,struct opp_table,regulator_release_node);
        u64 original_cookie=original->regulator_release_cookie;
        gpu=new_gpu("/gpu@0");before=regulator_gets+clock_gets;
        assert(power_control_init(gpu)==-EBUSY && !gpu->opp_ref_state.initialized);
        assert(before==regulator_gets+clock_gets);free_gpu(gpu);gpu=NULL;
        /* A different physical identity is not poisoned by the failed group. */
        const char *original_scenario=scenario;unsigned original_mask=disable_mask;
        scenario="normal";disable_mask=0;fail_bandwidth=false;module_going=false;
        gpu=new_gpu("/gpu@1");assert(!power_control_init(gpu));
        assert(gpu->opp_ref_state.cookie>original_cookie && !kbase_devfreq_set_opp_rate(gpu,200));
        power_control_term(gpu);assert(!gpu->opp_ref_state.close_error);free_gpu(gpu);gpu=NULL;
        assert(opp_regulator_quarantined.next==&original->regulator_release_node && list_is_singular(&opp_regulator_quarantined));
        scenario=original_scenario;disable_mask=original_mask;
    }else{
        assert(list_empty(&opp_tables) && device_frees==1 && regulator_gets==regulator_frees && clock_gets==clock_puts);
        for(unsigned i=0;i<8;++i)assert(!observed_tables[i]);
        assert(parsed_nodes==freed_nodes && map_allocs==map_frees);
        if(init<0 && strcmp(scenario,"preexisting")){
            const char *original_scenario=scenario;
            scenario="normal";module_going=false;fail_bandwidth=false;notify_broker=true;
            gpu=new_gpu("/gpu@0");assert(!power_control_init(gpu));
            assert(!kbase_devfreq_set_opp_rate(gpu,200));power_control_term(gpu);
            assert(!gpu->opp_ref_state.close_error);free_gpu(gpu);gpu=NULL;scenario=original_scenario;
            assert(device_frees==2 && list_empty(&opp_tables));
            assert(regulator_gets==regulator_frees && clock_gets==clock_puts && map_allocs==map_frees);
        }
    }
    printf("{\"scenario\":\"%s\",\"supplies\":%u,\"clocks\":%u,\"init\":%d,\"rate\":%d,\"close\":%d,"
        "\"retained\":%s,\"active_puts\":%u,\"module_refs\":%u,\"enables\":%u,\"disables\":%u,"
        "\"table_frees\":%u,\"map_allocs\":%u,\"map_frees\":%u,\"parsed\":%u,\"freed_nodes\":%u,\"notifiers\":%u}\n",
        scenario,supplies,clocks_available,init,rate,close_error,retained?"true":"false",active_puts,module_refs,
        enable_calls,disable_calls,table_frees,map_allocs,map_frees,parsed_nodes,freed_nodes,notifier_calls);
    return 0;
}
