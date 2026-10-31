/* SPDX-License-Identifier: GPL-2.0-only */
#include "gpu_devfreq_boundary.h"
#include "../kernel-compat/pen_gpu_devfreq.c"

/* ARM64 tail transfer is checked separately on the actual helper ELF. */
void pen_gpu_devfreq_core_exit(struct device *parent)
{
	struct rcu_head *head=pen_gpu_devfreq_prepare_core_exit(parent);
	if (head) call_rcu(head,pen_gpu_devfreq_core_exit_rcu);
}
static pthread_mutex_t event_lock=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t event_cond=PTHREAD_COND_INITIALIZER;
static bool target_blocked, entered_target, finish_target, backend_alive=true;
static atomic_bool removal_started, removal_finished;
static int targets, statuses, frequencies;
static int client_target(struct device *d,unsigned long *frequency,u32 flags)
{
	(void)d; (void)flags; assert(backend_alive); targets++;
	if (target_blocked) {
		assert(!pthread_mutex_lock(&event_lock)); entered_target=true;
		assert(!pthread_cond_broadcast(&event_cond));
		while (!finish_target) assert(!pthread_cond_wait(&event_cond,&event_lock));
		assert(!pthread_mutex_unlock(&event_lock));
	}
	*frequency=200; return 0;
}
static int client_status(struct device *d,struct devfreq_dev_status *status)
{
	(void)d; assert(backend_alive); statuses++; status->current_frequency=200; return 0;
}
static int client_frequency(struct device *d,unsigned long *frequency)
{
	(void)d; assert(backend_alive); frequencies++; *frequency=200; return 0;
}
static void invalid_exit(struct device *d) { (void)d; assert(false); }
static void *run_target(void *arg)
{
	struct devfreq *df=arg; unsigned long frequency=100;
	assert(df->profile->target(df->parent,&frequency,0)==0); return NULL;
}
static void *run_remove(void *arg)
{
	struct devfreq *df=arg; atomic_store(&removal_started,true);
	assert(!pen_gpu_devfreq_remove(df->parent,df));
	atomic_store(&removal_finished,true); return NULL;
}
static void assert_detached(struct device *dev, struct devfreq_dev_profile *profile)
{
	unsigned long frequency=100; struct devfreq_dev_status status={0};
	backend_alive=false;
	assert(profile->target(dev,&frequency,0)==-ENODEV);
	assert(profile->get_dev_status(dev,&status)==-ENODEV);
	if (profile->get_cur_freq) assert(profile->get_cur_freq(dev,&frequency)==-ENODEV);
}
int main(int argc,char **argv)
{
	assert(argc==2); const char *scenario=argv[1];
	struct device parent={ .refs=1 },foreign={ .refs=1 };
	unsigned long table[]={100,200,300};
	struct devfreq_simple_ondemand_data data={ .upthreshold=90,.downdifferential=10 };
	struct devfreq_dev_profile profile={ .initial_freq=100,.polling_ms=100,
		.target=client_target,.get_dev_status=client_status,.get_cur_freq=client_frequency,
		.freq_table=table,.max_state=3 };
	if (!strcmp(scenario,"descending")) { table[0]=300; table[1]=200; table[2]=100; }
	unsigned long original_first=table[0];
	if (!strcmp(scenario,"queue-fail")) {
		queue_failure=true; assert(pen_gpu_devfreq_init()==-ENOMEM); return 0;
	}
	assert(!pen_gpu_devfreq_init());
	int expected=0;
	if (!strcmp(scenario,"allocation-1")) { fail_allocation_at=1; expected=-ENOMEM; }
	else if (!strcmp(scenario,"allocation-2")) { fail_allocation_at=2; expected=-ENOMEM; }
	else if (!strcmp(scenario,"module-going")) { module_going=true; expected=-ESHUTDOWN; }
	else if (!strcmp(scenario,"invalid-exit")) { profile.exit=invalid_exit; expected=-EINVAL; }
	else if (!strcmp(scenario,"invalid-table")) { table[1]=table[0]; expected=-EINVAL; }
	else if (!strcmp(scenario,"invalid-order")) { table[1]=300; table[2]=200; expected=-EINVAL; }
	else if (!strcmp(scenario,"invalid-count")) { profile.max_state=257; expected=-EINVAL; }
	else if (!strcmp(scenario,"invalid-target")) { profile.target=NULL; expected=-EINVAL; }
	else if (!strcmp(scenario,"optional-frequency")) profile.get_cur_freq=NULL;
	else if (!strncmp(scenario,"add-error",9)) { add_error=true; expected=-EIO;
		late_exit=!strcmp(scenario,"add-error-late"); add_error_exits=!strcmp(scenario,"add-error-sync"); }
	else if (!strcmp(scenario,"remove-error")) remove_error=true;
	struct devfreq *df=pen_gpu_devfreq_add(&parent,&profile,&data);
	if (expected) {
		assert(IS_ERR(df) && PTR_ERR(df)==expected);
		if (add_error) {
			assert_detached(&parent,&pen_devfreq_registration->profile);
			assert(modules==1 && parent.refs==2 && allocations==2);
			if (!strcmp(scenario,"add-error-early")) {
				assert(PTR_ERR(pen_gpu_devfreq_add(&parent,&profile,&data))==-EBUSY);
				assert(modules==1 && allocations==2 && parent.refs==2);
				/* Ambiguous early failure is intentionally bounded and retained. */
				assert(!rcu_work && !retire_work && !removes); return 0;
			}
			if (late_exit) release_core();
		} else assert(!pen_devfreq_registration && !modules && !allocations && parent.refs==1);
		pen_gpu_devfreq_term();
		assert(!modules && !allocations && parent.refs==1 && !pen_devfreq_registration); return 0;
	}
	assert(df==&registered && modules==1 && parent.refs==2 && allocations==2);
	struct devfreq_dev_profile *copied=df->profile;
	assert(copied!=&profile && copied->freq_table!=table && df->data!=&data);
	data.upthreshold=1; table[0]=1;
	assert(copied->freq_table[0]==original_first && df->data->upthreshold==90);
	if (!strcmp(scenario,"duplicate")) {
		assert(PTR_ERR(pen_gpu_devfreq_add(&parent,&profile,&data))==-EBUSY);
		assert(PTR_ERR(pen_gpu_devfreq_add(&foreign,&profile,&data))==-EBUSY);
		assert(allocations==2 && modules==1 && parent.refs==2 && foreign.refs==1);
	}
	if (!strcmp(scenario,"wrong-owner")) {
		bool returned=true;
		assert(pen_gpu_devfreq_remove_suspended(&foreign,df,&returned)==-ENOENT && !returned);
		assert(pen_gpu_devfreq_remove_suspended(&parent,df,NULL)==-EINVAL);
		assert(pen_gpu_devfreq_remove(&foreign,df)==-ENOENT);
		assert(pen_gpu_devfreq_remove(&parent,(void *)0x1234)==-EINVAL);
		assert(!removes && pen_devfreq_registration->attached);
	}
	unsigned long frequency=100; struct devfreq_dev_status status={0};
	assert(!copied->target(&parent,&frequency,0) && frequency==200);
	assert(!copied->get_dev_status(&parent,&status) && status.current_frequency==200);
	if (copied->get_cur_freq) assert(!copied->get_cur_freq(&parent,&frequency) && frequencies==1);
	if (!strcmp(scenario,"concurrent")) {
		late_exit=true; target_blocked=true; pthread_t worker,remover;
		assert(!pthread_create(&worker,NULL,run_target,df));
		assert(!pthread_mutex_lock(&event_lock));
		while (!entered_target) assert(!pthread_cond_wait(&event_cond,&event_lock));
		atomic_store(&watched_join_mutex,&pen_devfreq_registration->calls);
		assert(!pthread_create(&remover,NULL,run_remove,df));
		while (!atomic_load(&joined_mutex_attempted)) sched_yield();
		assert(atomic_load(&removal_started));
		assert(!atomic_load(&removal_finished));
		finish_target=true; assert(!pthread_cond_broadcast(&event_cond));
		assert(!pthread_mutex_unlock(&event_lock));
		assert(!pthread_join(worker,NULL) && !pthread_join(remover,NULL));
		atomic_store(&watched_join_mutex,NULL);
		assert(atomic_load(&removal_finished));
	} else {
		late_exit=strcmp(scenario,"sync-remove")!=0;
		if (!strncmp(scenario,"owned-",6)) {
			bool returned=false;
			core_suspend_count=!strcmp(scenario,"owned-foreign")?2:1;
			if (!strcmp(scenario,"owned-error")) core_resume_error=-EIO;
			if (!strcmp(scenario,"owned-remove-error")) remove_error=true;
			assert(pen_gpu_devfreq_remove_suspended(&parent,df,&returned)==(remove_error?-EIO:0) && returned);
			assert(core_resume_calls==1 && core_suspend_count==(!strcmp(scenario,"owned-foreign")?1:0));
			returned=true;
			assert(pen_gpu_devfreq_remove_suspended(&parent,df,&returned)==-EINVAL && !returned);
			assert(core_resume_calls==1);
		} else assert(pen_gpu_devfreq_remove(&parent,df)==(remove_error?-EIO:0));
	}
	assert_detached(&parent,copied);
	assert(pen_gpu_devfreq_remove(&parent,df)==-EINVAL && removes==1);
	assert(modules==1 && parent.refs==2 && allocations==2);
	if (remove_error) {
		/* Failed unregister cannot be declared released or repeatedly removed. */
		assert(!rcu_work && !retire_work); return 0;
	}
	if (registered.profile) release_core();
	assert(modules==1 && !retire_work && rcu_work);
	rcu_barrier();
	assert(modules==1 && retire_work && !rcu_work);
	/* Drop parent/reference only on the sleeping worker, then join at exit. */
	pen_gpu_devfreq_term();
	assert(!modules && parent.refs==1 && !allocations && !pen_devfreq_registration);
	assert(!mock_queue.live && !retire_work && !rcu_work && !warnings);
	return 0;
}
