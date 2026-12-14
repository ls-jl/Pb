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
/* Real g17 and Rockchip register/unregister functions; kernel IO is modeled. */
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdatomic.h>
#include <string.h>
#include <stddef.h>

#define CONFIG_MALI_BIFROST_DEVFREQ 1
#define CONFIG_DEVFREQ_THERMAL 1
#define IS_ENABLED(value) (value)
#define GFP_KERNEL 0
#define WAKE_LOCK_SUSPEND 0
#define DEFAULT_UTILISATION_PERIOD_IN_MS 100
#define DEVFREQ_WORK_NONE 0
#define DEVFREQ_WORK_RESUME 1
#define D(...) ((void)0)
#define E(...) ((void)0)
#define W(...) ((void)0)
#define dev_err(dev,...) ((void)(dev))
#define dev_dbg(dev,...) ((void)(dev))
#define dev_info(dev,...) ((void)(dev))
#define READ_ONCE(value) __atomic_load_n(&(value),__ATOMIC_ACQUIRE)
#define WRITE_ONCE(value,new_value) __atomic_store_n(&(value),new_value,__ATOMIC_RELEASE)
#define ERR_PTR(error) ((void *)(intptr_t)(error))
#define PTR_ERR(pointer) ((intptr_t)(pointer))
#define IS_ERR(pointer) ((uintptr_t)(pointer)>=(uintptr_t)-4095)
#define IS_ERR_OR_NULL(pointer) (!(pointer)||IS_ERR(pointer))
#define container_of(pointer,type,member) ((type *)((char *)(pointer)-offsetof(type,member)))
#define to_delayed_work(pointer) container_of(pointer,struct delayed_work,work)
#define msecs_to_jiffies(value) (value)
#define KBASE_TLSTREAM_AUX_DEVFREQ_TARGET(gpu,rate) ((void)(gpu),(void)(rate))
typedef uint32_t u32;
typedef uint64_t u64;
struct mutex { pthread_mutex_t value; bool initialized; };
typedef struct { atomic_int value; } atomic_t;
typedef struct { pthread_mutex_t lock; pthread_cond_t changed; bool initialized; } wait_queue_head_t;
static atomic_int waiting_guards,waiting_list_writer,guard_ready,release_reader;
static pthread_mutex_t phase_lock=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t phase_changed=PTHREAD_COND_INITIALIZER;
static void signal_phase(void) { assert(!pthread_mutex_lock(&phase_lock));assert(!pthread_cond_broadcast(&phase_changed));assert(!pthread_mutex_unlock(&phase_lock)); }
static void await_flag(atomic_int *flag)
{ assert(!pthread_mutex_lock(&phase_lock));while(!atomic_load(flag)) assert(!pthread_cond_wait(&phase_changed,&phase_lock));assert(!pthread_mutex_unlock(&phase_lock)); }
static void pause_reader(void) { atomic_store(&guard_ready,1);signal_phase();await_flag(&release_reader); }
static void mutex_init(struct mutex *lock) { assert(!lock->initialized && !pthread_mutex_init(&lock->value,NULL));lock->initialized=true; }
static void mutex_lock(struct mutex *lock) { assert(lock->initialized && !pthread_mutex_lock(&lock->value)); }
static void mutex_unlock(struct mutex *lock) { assert(lock->initialized && !pthread_mutex_unlock(&lock->value)); }
static void destroy_mutex(struct mutex *lock) { if(lock->initialized) { assert(!pthread_mutex_destroy(&lock->value));lock->initialized=false; } }
#define atomic_set(pointer,n) atomic_store(&(pointer)->value,(n))
#define atomic_read(pointer) atomic_load(&(pointer)->value)
#define atomic_inc(pointer) ((void)atomic_fetch_add(&(pointer)->value,1))
#define atomic_dec_and_test(pointer) (atomic_fetch_sub(&(pointer)->value,1)==1)
static void init_waitqueue_head(wait_queue_head_t *queue)
{ assert(!pthread_mutex_init(&queue->lock,NULL) && !pthread_cond_init(&queue->changed,NULL));queue->initialized=true; }
#define wait_event(queue,condition) do { \
    assert(!pthread_mutex_lock(&(queue).lock)); \
    while(!(condition)) { atomic_store(&waiting_guards,1);signal_phase(); \
        assert(!pthread_cond_wait(&(queue).changed,&(queue).lock)); } \
    assert(!pthread_mutex_unlock(&(queue).lock)); \
} while(0)
static void wake_up_all(wait_queue_head_t *queue)
{ assert(!pthread_mutex_lock(&queue->lock));assert(!pthread_cond_broadcast(&queue->changed));assert(!pthread_mutex_unlock(&queue->lock)); }
struct work_struct { void (*callback)(struct work_struct *); };
struct delayed_work { struct work_struct work; bool queued; };
struct workqueue_struct { unsigned marker; };
struct wake_lock { bool initialized,active; };
struct kbase_device;
struct monitor_dev_profile;
struct monitor_dev_info;
#include "monitor_context.inc"
struct list_head { struct list_head *next,*prev; };
static struct list_head monitor_dev_list;
static pthread_rwlock_t mdev_list_sem=PTHREAD_RWLOCK_INITIALIZER;
static atomic_uint registered,unregistered,removed_before_unregister,qos_rejections,profile_aliases;
static void list_add(struct list_head *node,struct list_head *head)
{ node->next=head->next;node->prev=head;head->next->prev=node;head->next=node;atomic_fetch_add(&registered,1); }
static void list_del(struct list_head *node)
{ assert(node->next && node->prev);node->prev->next=node->next;node->next->prev=node->prev;node->next=node->prev=NULL;atomic_fetch_add(&unregistered,1); }
static void down_write(pthread_rwlock_t *lock)
{ atomic_store(&waiting_list_writer,1);signal_phase();assert(!pthread_rwlock_wrlock(lock)); }
static void up_write(pthread_rwlock_t *lock) { assert(!pthread_rwlock_unlock(lock)); }
struct device_node { unsigned marker; };
struct device { struct device_node *of_node; void *driver_data; struct device *parent; bool enabled,suspended; unsigned usage; };
struct regulator { unsigned enables; };
struct clk { unsigned long rate; unsigned enables; };
struct opp_info { struct clk *scmi_clk; };
struct monitor_dev_info;
struct monitor_dev_profile {
    int type;
    int (*low_temp_adjust)(struct monitor_dev_info *,int);
    int (*high_temp_adjust)(struct monitor_dev_info *,int);
    int (*update_volt)(struct monitor_dev_info *);
    void *data;
    struct opp_info *opp_info;
    bool is_checked;
};
struct qos_request { bool active; struct device *dev; };
struct monitor_dev_info {
    struct device *dev;
    struct monitor_dev_profile *devp;
    struct mutex volt_adjust_mutex;
    struct list_head node;
    struct qos_request max_temp_freq_req,min_sta_freq_req,max_sta_freq_req,dev_max_freq_req;
    void *low_temp_adjust_table,*opp_table,*set_opp_data;
};
#define MONITOR_TPYE_CPU 0
#define MONITOR_TPYE_DEV 1
struct devfreq_dev_status { unsigned unused; };
struct devfreq_dev_profile {
    unsigned long initial_freq,*freq_table;
    unsigned polling_ms,max_state;
    int (*target)(struct device *,unsigned long *,u32);
    int (*get_dev_status)(struct device *,struct devfreq_dev_status *);
    int (*get_cur_freq)(struct device *,unsigned long *);
    void (*exit)(struct device *);
};
struct devfreq { struct device dev; struct devfreq_dev_profile *profile; bool removed; };
struct devfreq_cooling_power { unsigned long dyn_power_coeff; unsigned long (*get_static_power)(struct devfreq *,unsigned long); };
struct model { unsigned long dynamic_coefficient; };
struct kbase_device {
    struct device *dev;
    struct rk_context *platform_context;
    struct monitor_dev_info *mdev_info;
    struct devfreq *devfreq;
    struct opp_info opp_info;
    struct devfreq_dev_profile devfreq_profile;
    struct devfreq_cooling_power dfc_power;
    struct model *model_data;
    void *devfreq_cooling,*devfreq_table;
    struct { struct { struct { unsigned long gpu_freq_khz_max; } core_props; } props; } gpu_props;
    struct { unsigned req_type,acted_type; struct work_struct work; struct workqueue_struct *workq; } devfreq_queue;
    struct mutex hwaccess_lock;
    struct clk *clocks[2];
    struct regulator *regulators[2];
    unsigned nr_clocks,nr_regulators;
    unsigned long current_nominal_freq,current_freqs[2];
    bool notifier;
};
static const char *scenario;
static unsigned coefficient;
static bool fixture_cleanup;
static void *system_monitor=(void *)1;
struct allocation { void *pointer; size_t bytes; bool live; };
static struct allocation allocations[256];
static unsigned allocation_count;
static pthread_mutex_t allocation_lock=PTHREAD_MUTEX_INITIALIZER;
static void *kzalloc(size_t bytes,int flags)
{
    (void)flags;
#ifdef G17_TRACKED_MONITOR_SOURCE
    if(bytes==sizeof(struct monitor_dev_profile) && !strcmp(scenario,"profile-oom")) return NULL;
#endif
    if(bytes==sizeof(struct monitor_dev_info) && !strcmp(scenario,"monitor-oom")) return NULL;
    void *pointer=calloc(1,bytes);assert(pointer);
    assert(!pthread_mutex_lock(&allocation_lock) && allocation_count<256);
    allocations[allocation_count++]=(struct allocation){pointer,bytes,true};
    assert(!pthread_mutex_unlock(&allocation_lock));return pointer;
}
static void kfree(void *pointer)
{
    if(!pointer) return;
    assert(!pthread_mutex_lock(&allocation_lock));
    struct allocation *found=NULL;
    for(unsigned i=0;i<allocation_count;++i) if(allocations[i].pointer==pointer && allocations[i].live) found=&allocations[i];
    assert(found);found->live=false;size_t bytes=found->bytes;
    assert(!pthread_mutex_unlock(&allocation_lock));
    if(bytes==sizeof(struct monitor_dev_info)) destroy_mutex(&((struct monitor_dev_info *)pointer)->volt_adjust_mutex);
    if(bytes==sizeof(struct rk_context)) {
        struct rk_context *context=pointer;destroy_mutex(&context->lock);
#ifdef G17_TRACKED_MONITOR_SOURCE
        destroy_mutex(&context->monitor_publish_lock);destroy_mutex(&context->monitor_refs_lock);
        if(context->monitor_idle.initialized) {
            assert(!pthread_mutex_destroy(&context->monitor_idle.lock));assert(!pthread_cond_destroy(&context->monitor_idle.changed));
        }
#endif
    }
    free(pointer);
}
static struct kbase_device *dev_get_drvdata(struct device *dev) { return dev->driver_data; }
static void dev_set_drvdata(struct device *dev,void *data) { dev->driver_data=data; }
static struct rk_context *get_rk_context(struct kbase_device *gpu) { return gpu->platform_context; }
static int device_create_file(struct device *dev,void *attr) { (void)dev;(void)attr;return 0; }
static void device_remove_file(struct device *dev,void *attr) { (void)dev;(void)attr; }
static int dev_attr_utilisation_period,dev_attr_utilisation;
static int of_property_read_u32(void *node,const char *name,u32 *value)
{ assert(node);if(!strcmp(name,"dynamic-power-coefficient")) *value=coefficient;return 0; }
static struct device_node *of_get_compatible_child(void *node,const char *name) { (void)node;(void)name;return NULL; }
static void of_node_put(struct device_node *node) { (void)node; }
static struct workqueue_struct *create_freezable_workqueue(const char *name) { (void)name;return kzalloc(sizeof(struct workqueue_struct),0); }
static struct workqueue_struct *alloc_ordered_workqueue(const char *name,int flags)
{ (void)name;(void)flags;if(!strcmp(scenario,"work-fail")) return NULL;return kzalloc(sizeof(struct workqueue_struct),0); }
static void destroy_workqueue(struct workqueue_struct *queue) { kfree(queue); }
#define INIT_DEFERRABLE_WORK(item,fn) ((item)->work.callback=(fn))
#define INIT_WORK(item,fn) ((item)->callback=(fn))
#define spin_lock_irqsave(lock,flags) do { (flags)=0;mutex_lock(lock); } while(0)
#define spin_unlock_irqrestore(lock,flags) do { (void)(flags);mutex_unlock(lock); } while(0)
static void cancel_delayed_work_sync(struct delayed_work *work) { work->queued=false; }
static bool queue_delayed_work(struct workqueue_struct *queue,struct delayed_work *work,unsigned delay)
{ (void)queue;(void)delay;work->queued=true;return true; }
static void wake_lock_init(struct wake_lock *lock,int type,const char *name) { (void)type;(void)name;lock->initialized=true; }
static void wake_lock_destroy(struct wake_lock *lock) { assert(!lock->active);lock->initialized=false; }
static void wake_lock(struct wake_lock *lock) { assert(!lock->active);lock->active=true; }
static void wake_unlock(struct wake_lock *lock) { assert(lock->active);lock->active=false; }
static void pm_runtime_enable(struct device *dev) { dev->enabled=true; }
static void pm_runtime_disable(struct device *dev) { dev->enabled=false; }
static bool pm_runtime_enabled(struct device *dev) { return dev->enabled; }
static bool pm_runtime_suspended(struct device *dev) { return dev->suspended; }
static int pm_runtime_get_sync(struct device *dev)
{ ++dev->usage;dev->suspended=false;if(!strcmp(scenario,"held-power-on")) pause_reader();return 0; }
static void pm_runtime_get_noresume(struct device *dev) { ++dev->usage; }
static void pm_runtime_put_noidle(struct device *dev) { assert(dev->usage);--dev->usage; }
static int pm_runtime_put_sync_suspend(struct device *dev)
{ assert(dev->usage);if(!strcmp(scenario,"held-power-off")) pause_reader();if(!--dev->usage) dev->suspended=true;return 0; }
static int regulator_enable(struct regulator *reg) { ++reg->enables;return 0; }
static int regulator_disable(struct regulator *reg) { assert(reg->enables);--reg->enables;return 0; }
static int clk_enable(struct clk *clock) { ++clock->enables;return 0; }
static void clk_disable(struct clk *clock) { assert(clock->enables);--clock->enables; }
static unsigned long clk_get_rate(struct clk *clock) { return clock->rate; }
static const char *__clk_get_name(struct clk *clock) { (void)clock;return "gpu"; }
static void qos_reenter(struct device *dev);
static bool freq_qos_request_active(struct qos_request *req) { return req->active; }
static void freq_qos_remove_request(struct qos_request *req) { req->active=false; }
static bool dev_pm_qos_request_active(struct qos_request *req) { return req->active; }
static void dev_pm_qos_remove_request(struct qos_request *req)
{ assert(req->active);req->active=false;if(!fixture_cleanup) qos_reenter(req->dev); }
static void rockchip_system_monitor_parse_supplies(struct device *dev,struct monitor_dev_info *info) { (void)dev;(void)info; }
static int monitor_device_parse_dt(struct device *dev,struct monitor_dev_info *info)
{ (void)dev;info->set_opp_data=kzalloc(11,0);return !strcmp(scenario,"monitor-parse-fail")?-EINVAL:0; }
static void rockchip_system_monitor_early_regulator_init(struct monitor_dev_info *info) { (void)info; }
static void rockchip_system_monitor_wide_temp_init(struct monitor_dev_info *info)
{ info->low_temp_adjust_table=kzalloc(13,0);info->opp_table=kzalloc(17,0); }
static int rockchip_monitor_check_rate_volt(struct monitor_dev_info *info) { assert(info->devp);return 0; }
static void rockchip_system_monitor_freq_qos_requset(struct monitor_dev_info *info)
{ info->dev_max_freq_req=(struct qos_request){true,info->dev}; }
static int rockchip_monitor_dev_low_temp_adjust(struct monitor_dev_info *info,int temp) { (void)info;(void)temp;return 0; }
static int rockchip_monitor_dev_high_temp_adjust(struct monitor_dev_info *info,int temp) { (void)info;(void)temp;return 0; }

#include "kernel_monitor.inc"

struct dev_pm_opp { unsigned unused; };
static struct dev_pm_opp opp;
static struct dev_pm_opp *devfreq_recommended_opp(struct device *dev,unsigned long *rate,u32 flags)
{ (void)dev;(void)rate;(void)flags;return !strcmp(scenario,"opp-fail")?ERR_PTR(-EINVAL):&opp; }
static void dev_pm_opp_put(struct dev_pm_opp *value) { assert(value==&opp); }
static int kbase_devfreq_set_opp_rate(struct kbase_device *gpu,unsigned long rate)
{ if(!strcmp(scenario,"held-target")) pause_reader();gpu->current_nominal_freq=rate;return 0; }
static int kbase_devfreq_status(struct device *dev,struct devfreq_dev_status *status) { (void)dev;(void)status;return 0; }
static int kbase_devfreq_cur_freq(struct device *dev,unsigned long *rate) { (void)dev;*rate=400;return 0; }
static void kbase_devfreq_exit(struct device *dev);
static struct devfreq_simple_ondemand_data { u32 upthreshold,downdifferential; } ondemand_data;
static int kbase_devfreq_init_freq_table(struct kbase_device *gpu,struct devfreq_dev_profile *profile)
{ (void)gpu;if(!strcmp(scenario,"table-fail")) return -EINVAL;profile->freq_table=kzalloc(2*sizeof(unsigned long),0);profile->freq_table[0]=800000000;profile->max_state=2;return 0; }
static int kbase_devfreq_init_core_mask_table(struct kbase_device *gpu)
{ if(!strcmp(scenario,"core-fail")) return -EINVAL;gpu->devfreq_table=kzalloc(19,0);return 0; }
static struct devfreq *devfreq_add_device(struct device *dev,struct devfreq_dev_profile *profile,const char *name,void *data)
{ (void)name;(void)data;if(!strcmp(scenario,"add-fail")) return ERR_PTR(-EINVAL);struct devfreq *value=kzalloc(sizeof(*value),0);value->dev.parent=dev;value->profile=profile;return value; }
static int devfreq_remove_device(struct devfreq *value)
{
    assert(value && !value->removed);
    for(struct list_head *node=monitor_dev_list.next;node!=&monitor_dev_list;node=node->next) {
        struct monitor_dev_info *info=container_of(node,struct monitor_dev_info,node);
        if(info->dev==value->dev.parent) atomic_fetch_add(&removed_before_unregister,1);
    }
    value->removed=true;value->profile->exit(value->dev.parent);return 0;
}
static int devfreq_register_opp_notifier(struct device *dev,struct devfreq *value)
{ (void)value;if(!strcmp(scenario,"notifier-fail")) return -EINVAL;dev_get_drvdata(dev)->notifier=true;return 0; }
static void devfreq_unregister_opp_notifier(struct device *dev,struct devfreq *value)
{ assert(value && !value->removed && dev_get_drvdata(dev)->notifier);dev_get_drvdata(dev)->notifier=false; }
static void kbase_devfreq_suspend_resume_worker(struct work_struct *work) { (void)work; }
static int kbase_ipa_init(struct kbase_device *gpu) { (void)gpu;return !strcmp(scenario,"ipa-fail")?-EIO:0; }
static void kbase_ipa_term(struct kbase_device *gpu) { (void)gpu; }
static struct model *rockchip_ipa_power_model_init(struct device *dev,const char *name) { (void)dev;(void)name;return NULL; }
static unsigned long kbase_devfreq_get_static_power(struct devfreq *value,unsigned long voltage) { (void)value;return voltage; }
static struct devfreq_cooling_power kbase_ipa_power_model_ops;
static void *of_devfreq_cooling_register_power(struct device_node *node,struct devfreq *value,struct devfreq_cooling_power *power)
{ (void)node;(void)value;(void)power;return !strcmp(scenario,"cooling-fail")?ERR_PTR(-EIO):kzalloc(23,0); }
static void devfreq_cooling_unregister(void *cooling) { assert(!IS_ERR_OR_NULL(cooling));kfree(cooling); }

#include "platform_monitor.inc"
#include "devfreq_monitor.inc"

static void qos_reenter(struct device *dev)
{
    struct kbase_device *gpu=dev_get_drvdata(dev);
    assert(gpu->devfreq && !gpu->devfreq->removed);
    unsigned long rate=600000000;
    int result=kbase_devfreq_target(dev,&rate,0);
#ifdef G17_TRACKED_MONITOR_SOURCE
    assert(result==-EINVAL);atomic_fetch_add(&qos_rejections,1);
#else
    (void)result;
#endif
}
static void *held_guard(void *data)
{
#ifdef G17_TRACKED_MONITOR_SOURCE
    struct kbase_device *gpu=data;struct kbase_rk_monitor_guard guard;
    kbase_platform_rk_monitor_lock(gpu,&guard);assert(guard.info);
    atomic_store(&guard_ready,1);signal_phase();await_flag(&release_reader);
    assert(!((struct devfreq *)guard.info->devp->data)->removed);
    kbase_platform_rk_monitor_unlock(&guard);
#else
    (void)data;
#endif
    return NULL;
}
static void *held_external(void *data)
{
    struct kbase_device *gpu=data;
    assert(!pthread_rwlock_rdlock(&mdev_list_sem));
    struct monitor_dev_info *info=gpu->mdev_info;assert(info);
    atomic_store(&guard_ready,1);signal_phase();await_flag(&release_reader);
    assert(!((struct devfreq *)info->devp->data)->removed);
    assert(!pthread_rwlock_unlock(&mdev_list_sem));return NULL;
}
static void *close_devfreq(void *data) { kbase_backend_devfreq_term(data);return NULL; }
static void *held_platform_path(void *data)
{
    struct kbase_device *gpu=data;
    if(!strcmp(scenario,"held-power-on")) assert(rk_pm_callback_power_on(gpu)==1);
    else if(!strcmp(scenario,"held-power-off")) {
        rk_pm_callback_power_off(gpu);
        gpu->platform_context->work.queued=false;
        gpu->platform_context->work.work.callback(&gpu->platform_context->work.work);
    } else {
        unsigned long rate=600000000;assert(kbase_devfreq_target(gpu->dev,&rate,0)==0);
    }
    return NULL;
}

int main(int argc,char **argv)
{
    (void)held_guard;(void)held_external;(void)close_devfreq;(void)held_platform_path;(void)init_waitqueue_head;(void)wake_up_all;
    assert(argc==3);scenario=argv[1];coefficient=strtoul(argv[2],NULL,10);
    if(!strcmp(scenario,"monitor-absent")) system_monitor=NULL;
    monitor_dev_list.next=monitor_dev_list.prev=&monitor_dev_list;
    struct device_node node={0};struct device devs[2]={{.of_node=&node,.suspended=true},{.of_node=&node,.suspended=true}};
    struct clk clocks[2]={{.rate=400000000},{.rate=400000000}};
    struct regulator supplies[2]={{0},{0}};struct kbase_device gpus[2]={0};
    unsigned devices=!strcmp(scenario,"two-devices")?2:1;
    int result=0;
    for(unsigned i=0;i<devices;++i) {
        gpus[i].dev=&devs[i];devs[i].driver_data=&gpus[i];
        gpus[i].clocks[0]=&clocks[i];gpus[i].regulators[0]=&supplies[i];gpus[i].nr_clocks=1;gpus[i].nr_regulators=1;
        mutex_init(&gpus[i].hwaccess_lock);assert(!kbase_platform_rk_init(&gpus[i]));
        result=kbase_devfreq_init(&gpus[i]);
        if(result) break;
    }
    bool alias=false;
    if(devices==2) {
        alias=gpus[0].mdev_info && gpus[0].mdev_info->devp->data!=gpus[0].devfreq;
        if(alias) atomic_fetch_add(&profile_aliases,1);
    }
    if(!result && (!strcmp(scenario,"power-cycle") || !strcmp(scenario,"power-held") || !strcmp(scenario,"held-power-off"))) {
        assert(rk_pm_callback_power_on(&gpus[0])==1);
        if(!strcmp(scenario,"power-cycle")) {
            rk_pm_callback_power_off(&gpus[0]);gpus[0].platform_context->work.queued=false;
            gpus[0].platform_context->work.work.callback(&gpus[0].platform_context->work.work);
        }
    }
    bool race=!strncmp(scenario,"held-",5);
#ifdef G17_TRACKED_MONITOR_SOURCE
    if(race) {
        pthread_t reader,closer;
        atomic_store(&waiting_list_writer,0);
        void *(*entry)(void *)=!strcmp(scenario,"held-reader")?held_guard:
            !strcmp(scenario,"held-external")?held_external:held_platform_path;
        assert(!pthread_create(&reader,NULL,entry,&gpus[0]));
        await_flag(&guard_ready);assert(!pthread_create(&closer,NULL,close_devfreq,&gpus[0]));
        await_flag(!strcmp(scenario,"held-external")?&waiting_list_writer:&waiting_guards);
        assert(gpus[0].devfreq && !gpus[0].devfreq->removed);
        assert(atomic_load(&unregistered)==0);
        atomic_store(&release_reader,1);signal_phase();
        assert(!pthread_join(reader,NULL) && !pthread_join(closer,NULL));
    }
#else
    (void)race;
#endif
    for(unsigned i=0;i<devices;++i) {
        if(gpus[i].devfreq) kbase_backend_devfreq_term(&gpus[i]);
        kbase_backend_devfreq_term(&gpus[i]);
#ifdef G17_TRACKED_MONITOR_SOURCE
        kbase_platform_rk_monitor_unregister(&gpus[i]);
        assert(!gpus[i].mdev_info && !get_rk_context(&gpus[i])->monitor_profile && !atomic_read(&get_rk_context(&gpus[i])->monitor_users));
        if(devices==2 && i==0)
            assert(gpus[1].mdev_info && gpus[1].mdev_info->devp->data==gpus[1].devfreq && !gpus[1].devfreq->removed);
#endif
    }
    unsigned live_monitors=0;
    for(struct list_head *item=monitor_dev_list.next;item!=&monitor_dev_list;item=item->next) ++live_monitors;
#ifdef G17_TRACKED_MONITOR_SOURCE
    assert(!live_monitors && !atomic_load(&removed_before_unregister) && !alias);
    /* Before fixture disposal, only owned platform contexts/queues and modeled
     * kernel devfreq objects may remain. Lost profile/buffer pointers must fail. */
    for(unsigned i=0;i<allocation_count;++i) if(allocations[i].live) {
        size_t bytes=allocations[i].bytes;
        assert(bytes==sizeof(struct rk_context) || bytes==sizeof(struct workqueue_struct) || bytes==sizeof(struct devfreq));
        if(bytes==sizeof(struct devfreq)) assert(((struct devfreq *)allocations[i].pointer)->removed);
    }
    for(unsigned i=0;i<devices;++i) { kbase_platform_rk_term(&gpus[i]);destroy_mutex(&gpus[i].hwaccess_lock); }
    for(unsigned i=0;i<allocation_count;++i) if(allocations[i].live)
        assert(allocations[i].bytes==sizeof(struct devfreq) && ((struct devfreq *)allocations[i].pointer)->removed);
#endif
    printf("{\"scenario\":\"%s\",\"coefficient\":%u,\"result\":%d,\"registered\":%u,\"unregistered\":%u,"
        "\"live_monitors\":%u,\"remove_before_unregister\":%u,\"profile_aliases\":%u,\"qos_rejections\":%u,"
        "\"waited_mali_reader\":%s,\"waited_external_reader\":%s}\n",scenario,coefficient,result,
        atomic_load(&registered),atomic_load(&unregistered),live_monitors,atomic_load(&removed_before_unregister),
        atomic_load(&profile_aliases),atomic_load(&qos_rejections),atomic_load(&waiting_guards)?"true":"false",
        (race && !strcmp(scenario,"held-external") && atomic_load(&waiting_list_writer))?"true":"false");
    /* Dispose control witnesses only after recording; not production cleanup. */
    fixture_cleanup=true;
    while(monitor_dev_list.next!=&monitor_dev_list)
        rockchip_system_monitor_unregister(container_of(monitor_dev_list.next,struct monitor_dev_info,node));
    for(unsigned i=0;i<devices;++i) { gpus[i].mdev_info=NULL;kbase_platform_rk_term(&gpus[i]);destroy_mutex(&gpus[i].hwaccess_lock); }
    for(unsigned i=0;i<allocation_count;++i) if(allocations[i].live) kfree(allocations[i].pointer);
    assert(!pthread_rwlock_destroy(&mdev_list_sem));
    assert(!pthread_mutex_destroy(&allocation_lock) && !pthread_mutex_destroy(&phase_lock) && !pthread_cond_destroy(&phase_changed));
    return 0;
}
