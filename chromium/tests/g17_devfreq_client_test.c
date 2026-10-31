/* SPDX-License-Identifier: GPL-2.0-only */
#define PEN_DEVFREQ_CLIENT_TEST 1
#include <limits.h>
#include "gpu_devfreq_boundary.h"
#define IS_ENABLED(x) (x)
#define KERNEL_VERSION(a,b,c) (((a)<<16)|((b)<<8)|(c))
#define LINUX_VERSION_CODE KERNEL_VERSION(5,10,160)
#define IS_ERR_OR_NULL(p) (!(p)||IS_ERR(p))
#define dev_dbg(...) ((void)0)
#define dev_err(...) ((void)0)
#define dev_info(...) ((void)0)
#define likely(x) (x)
struct device_node { int unused; };
struct clk { unsigned long rate; };
struct dev_pm_opp { int unused; };
struct ipa_power_model_data { unsigned long dynamic_coefficient; };
struct devfreq_cooling_power {
	unsigned long dyn_power_coeff;
	unsigned long (*get_static_power)(struct devfreq *,unsigned long);
};
enum kbase_devfreq_work_type { DEVFREQ_WORK_NONE,DEVFREQ_WORK_SUSPEND,DEVFREQ_WORK_RESUME };
struct kbase_devfreq_queue_info {
	struct workqueue_struct *workq;
	struct work_struct work;
	enum kbase_devfreq_work_type req_type,acted_type;
#ifdef PEN_GPU_STOCK_DEVFREQ_REFS
	int transition_error;
	bool suspend_ref_held,closed;
#endif
};
struct kbase_device {
	struct device *dev;
	struct devfreq *devfreq;
	struct devfreq_dev_profile devfreq_profile;
	struct kbase_devfreq_queue_info devfreq_queue;
	pthread_mutex_t hwaccess_lock;
	unsigned int nr_clocks;
	struct clk *clocks[1];
	unsigned long current_freqs[1],current_nominal_freq;
	struct { struct clk *scmi_clk; } opp_info;
	struct { struct { bool gpu_clock_slow_down_wa; unsigned long gpu_clock_suspend_freq; } backend; } pm;
	struct { struct { struct { unsigned long gpu_freq_khz_max; } core_props; } props; } gpu_props;
	struct devfreq_cooling_power dfc_power;
	struct ipa_power_model_data *model_data;
	void *devfreq_table,*devfreq_cooling;
#if defined(PEN_GPU_STOCK_DEVFREQ_LIFECYCLE) || defined(LIFECYCLE_HOST_CONTROL)
	struct { struct mutex lock; int detach_error; bool closed,drained; } pen_devfreq_lifecycle;
#endif
};
static struct kbase_device *current_client;
static bool opp_error,mask_error,notifier_error,cooling_error,ipa_error,use_model,model_error;
static bool ipa_live,client_alive=true;
static int opp_refs,notifier_removes,cooling_removes;
static struct dev_pm_opp opp;
static struct device_node model;
static struct devfreq_simple_ondemand_data ondemand_data;
static struct devfreq_cooling_power kbase_ipa_power_model_ops;
static int suspend_count;
static int suspend_error,resume_error,resume_calls;
static bool terminal_resume;
#ifdef PEN_GPU_STOCK_DEVFREQ_REFS
#if defined(PEN_GPU_STOCK_DEVFREQ_LIFECYCLE) || defined(LIFECYCLE_HOST_CONTROL)
static atomic_int lifecycle_pm_error;
static atomic_bool lifecycle_pm_ready;
static int pen_mali_pm_job_error(struct kbase_device *d) { (void)d; return atomic_load(&lifecycle_pm_error); }
static bool pen_mali_pm_is_drained(struct kbase_device *d) { (void)d; return atomic_load(&lifecycle_pm_ready); }
#define smp_store_release(p,v) __atomic_store_n(p,v,__ATOMIC_RELEASE)
#define smp_load_acquire(p) __atomic_load_n(p,__ATOMIC_ACQUIRE)
#else
static int pen_mali_pm_job_error(struct kbase_device *d) { (void)d; return 0; }
#endif
#endif
static void *dev_get_drvdata(struct device *d) { return d->data; }
static void dev_set_drvdata(struct device *d,void *data) { d->data=data; }
static void *kmalloc_array(size_t n,size_t size,int flags) { return kzalloc(n*size,flags); }
static unsigned long clk_get_rate(struct clk *c) { return c->rate; }
static const char *__clk_get_name(struct clk *c) { (void)c; return "test_gpu"; }
static int dev_pm_opp_get_opp_count(struct device *d) { (void)d; return 3; }
static struct dev_pm_opp *devfreq_recommended_opp(struct device *d,unsigned long *f,u32 flags)
{ (void)d; (void)f; (void)flags; if (opp_error) return ERR_PTR(-EIO); opp_refs++; return &opp; }
static struct dev_pm_opp *dev_pm_opp_find_freq_floor(struct device *d,unsigned long *f)
{
	(void)d;
	if (*f>=300000000) *f=300000000;
	else if (*f>=200000000) *f=200000000;
	else if (*f>=100000000) *f=100000000;
	else return ERR_PTR(-ENOENT);
	opp_refs++; return &opp;
}
static struct dev_pm_opp *dev_pm_opp_find_freq_ceil(struct device *d,unsigned long *f)
{ (void)d; *f=100000000; opp_refs++; return &opp; }
static void dev_pm_opp_put(struct dev_pm_opp *p) { assert(p==&opp && opp_refs>0); opp_refs--; }
static int kbase_devfreq_target(struct device *d,unsigned long *f,u32 flags)
{ (void)d; (void)flags; assert(client_alive); *f=200000000; return 0; }
static int kbase_devfreq_status(struct device *d,struct devfreq_dev_status *s)
{ (void)d; assert(client_alive); s->current_frequency=200000000; return 0; }
static int kbase_devfreq_cur_freq(struct device *d,unsigned long *f)
{ (void)d; assert(client_alive); *f=200000000; return 0; }
static int kbase_devfreq_init_core_mask_table(struct kbase_device *d)
{
	if (mask_error) return -EIO;
	d->devfreq_table=kzalloc(16,GFP_KERNEL); return d->devfreq_table?0:-ENOMEM;
}
static void of_property_read_u32(struct device_node *n,const char *name,u32 *value)
{ (void)n; if (!strcmp(name,"dynamic-power-coefficient")) *value=use_model?0:100; }
static struct device_node *of_get_compatible_child(struct device_node *n,const char *name)
{ (void)n; (void)name; return use_model?&model:NULL; }
static void of_node_put(struct device_node *n) { assert(n==&model); }
static struct ipa_power_model_data *rockchip_ipa_power_model_init(struct device *d,const char *name)
{
	(void)d; (void)name; if (model_error) return ERR_PTR(-EIO);
	struct ipa_power_model_data *p=kzalloc(sizeof(*p),GFP_KERNEL); assert(p);
	p->dynamic_coefficient=100; return p;
}
static unsigned long kbase_devfreq_get_static_power(struct devfreq *df,unsigned long voltage)
{ (void)df; (void)voltage; assert(client_alive); return 0; }
static int kbase_ipa_init(struct kbase_device *d)
{ (void)d; if (ipa_error) return -EIO; assert(!ipa_live); ipa_live=true; return 0; }
static void kbase_ipa_term(struct kbase_device *d) { (void)d; ipa_live=false; }
static void *of_devfreq_cooling_register_power(struct device_node *n,struct devfreq *df,struct devfreq_cooling_power *p)
{
	(void)n; (void)df; (void)p;
	if (cooling_error) return ERR_PTR(-EIO);
	assert(!client_cooling_live); client_cooling_live=true; return &client_cooling_live;
}
static void devfreq_cooling_unregister(void *p)
{ assert(p==&client_cooling_live && client_cooling_live); client_cooling_live=false; cooling_removes++; }
static int devfreq_register_opp_notifier(struct device *d,struct devfreq *df)
{ (void)d; (void)df; if (notifier_error) return -EIO; assert(!client_notifier_live); client_notifier_live=true; return 0; }
static void devfreq_unregister_opp_notifier(struct device *d,struct devfreq *df)
{ (void)d; assert(df && client_notifier_live); client_notifier_live=false; notifier_removes++; }
static int devfreq_suspend_device(struct devfreq *df) { assert(df); suspend_count++; return suspend_error; }
static int devfreq_resume_device(struct devfreq *df) {
	assert(df && suspend_count>0);
	if (terminal_resume) { unsigned long f=100; assert(df->profile->target(df->parent,&f,0)==-ENODEV); }
	suspend_count--; resume_calls++; return resume_error;
}

#include "../kernel-compat/pen_gpu_devfreq.c"
void pen_gpu_devfreq_core_exit(struct device *parent)
{
	struct rcu_head *head=pen_gpu_devfreq_prepare_core_exit(parent);
	if (head) call_rcu(head,pen_gpu_devfreq_core_exit_rcu);
}
#include "devfreq_client_methods.inc"

int main(int argc,char **argv)
{
	assert(argc==2); const char *scenario=argv[1];
	struct device parent={ .refs=1 };
	struct clk clock={ .rate=300000000 };
	struct kbase_device *d=calloc(1,sizeof(*d)); assert(d);
	d->dev=&parent; d->clocks[0]=&clock; d->nr_clocks=1; parent.data=d; current_client=d;
	assert(!pthread_mutex_init(&d->hwaccess_lock,NULL));
#ifdef PEN_GPU_STOCK_DEVFREQ_LIFECYCLE
	kbase_devfreq_lifecycle_init(d);
#endif
	assert(!pen_gpu_devfreq_init()); late_exit=true;
	int expected=0;
	if (!strcmp(scenario,"no-clock")) { d->nr_clocks=0; expected=-ENODEV; }
	else if (!strcmp(scenario,"opp-error")) { opp_error=true; expected=-EIO; }
	else if (!strcmp(scenario,"mask-error")) { mask_error=true; expected=-EIO; }
	else if (!strcmp(scenario,"allocation-1")) { fail_allocation_at=1; expected=-EFAULT; }
	else if (!strcmp(scenario,"allocation-2")) { fail_allocation_at=2; expected=-ENOMEM; }
	else if (!strcmp(scenario,"allocation-3")) { fail_allocation_at=3; expected=-ENOMEM; }
	else if (!strcmp(scenario,"allocation-4")) { fail_allocation_at=4; expected=-ENOMEM; }
	else if (!strcmp(scenario,"module-going")) { module_going=true; expected=-ESHUTDOWN; }
	else if (!strcmp(scenario,"work-error")) { client_queue_failure=true; expected=-ENOMEM; }
	else if (!strcmp(scenario,"notifier-error")) { notifier_error=true; expected=-EIO; }
	else if (!strncmp(scenario,"add-error",9)) { add_error=true; expected=-EIO;
		late_exit=strcmp(scenario,"add-error-sync")!=0; add_error_exits=!late_exit;
		if (!strcmp(scenario,"add-error-early")) late_exit=false; }
	else if (!strcmp(scenario,"cooling-error")) { cooling_error=true; expected=-EIO; }
	else if (!strcmp(scenario,"model-cooling-error")) { use_model=cooling_error=true; expected=-EIO; }
	else if (!strcmp(scenario,"ipa-error")) { use_model=model_error=ipa_error=true; expected=-EIO; }
	else if (!strcmp(scenario,"model")) use_model=true;
	else if (!strcmp(scenario,"model-fallback")) use_model=model_error=true;
	int result=kbase_devfreq_init(d);
	assert(result==expected && !opp_refs);
	if (!expected) {
		assert(d->devfreq==&registered && d->devfreq_profile.max_state==3);
#ifndef LEGACY_CLIENT_CONTROL
		assert(registered.profile!=&d->devfreq_profile && registered.profile->freq_table!=d->devfreq_profile.freq_table);
#endif
		assert(d->devfreq_profile.freq_table[0]==300000000 && d->devfreq_profile.freq_table[2]==100000000);
		unsigned long frequency=100000000; struct devfreq_dev_status status={0};
		assert(!registered.profile->target(&parent,&frequency,0));
		assert(!registered.profile->get_dev_status(&parent,&status));
		assert(!registered.profile->get_cur_freq(&parent,&frequency));
		if (!strcmp(scenario,"queued")) kbase_devfreq_enqueue_work(d,DEVFREQ_WORK_SUSPEND);
#ifdef PEN_GPU_STOCK_DEVFREQ_REFS
		if (!strncmp(scenario,"owned-",6)) {
			if (!strcmp(scenario,"owned-foreign")) suspend_count=3;
			if (!strcmp(scenario,"owned-suspend-error")) suspend_error=-EIO;
			kbase_devfreq_enqueue_work(d,DEVFREQ_WORK_SUSPEND);
			struct work_struct *w=client_work; client_work=NULL; w->function(w);
			assert(d->devfreq_queue.suspend_ref_held);
			if (!strcmp(scenario,"owned-resume-error")) {
				resume_error=-EIO; kbase_devfreq_enqueue_work(d,DEVFREQ_WORK_RESUME);
				w=client_work; client_work=NULL; w->function(w);
				assert(!d->devfreq_queue.suspend_ref_held);
			}
			terminal_resume=d->devfreq_queue.suspend_ref_held;
		}
#endif
		if (!strcmp(scenario,"remove-error")) remove_error=true;
		if (!strcmp(scenario,"sync-remove")) late_exit=false;
		kbase_devfreq_term(d);
#ifdef PEN_GPU_STOCK_DEVFREQ_REFS
		assert(!d->devfreq_queue.suspend_ref_held);
		assert(suspend_count==(!strcmp(scenario,"owned-foreign")?3:0));
		if (!strncmp(scenario,"owned-",6)) assert(resume_calls==1);
#endif
	}
	assert(!client_queue.live && !client_work && !client_notifier_live && !client_cooling_live && !ipa_live);
#ifndef LEGACY_CLIENT_CONTROL
	assert(!d->devfreq && !d->devfreq_profile.freq_table && !d->devfreq_table && !d->model_data);
	assert(!registered.dev.data);
#endif
	parent.data=NULL; client_alive=false; free(d); current_client=NULL;
#ifdef LEGACY_CLIENT_CONTROL
	/* Core still holds the real Mali-embedded profile after actual term. */
	release_core(); assert(false);
#endif
	if (!strcmp(scenario,"add-error-early") || remove_error) {
		assert(modules==1 && allocations==2 && parent.refs==2 && pen_devfreq_registration);
		assert(!retire_work && !rcu_work); return 0;
	}
	if (registered.profile) {
		unsigned long f=100;
		assert(registered.profile->target(&parent,&f,0)==-ENODEV);
		release_core();
	}
	pen_gpu_devfreq_term();
	assert(!modules && !allocations && parent.refs==1 && !pen_devfreq_registration);
	return 0;
}
