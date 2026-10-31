/* SPDX-License-Identifier: GPL-2.0-only */
#define main devfreq_component_fixture_main
#include "g17_devfreq_client_test.c"
#undef main

static pthread_mutex_t lifecycle_events=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t lifecycle_cv=PTHREAD_COND_INITIALIZER;
static bool hook_entered,hook_allowed;
static atomic_bool init_finished,term_finished,drain_finished,second_finished;
static int init_result,drain_result,second_result;
static void block_core(void)
{
#ifndef LIFECYCLE_HOST_CONTROL
	/* The first caller reaches this hook before any competing thread starts. */
	int probe=pthread_mutex_trylock(&current_client->pen_devfreq_lifecycle.lock.lock);
	if (!probe) assert(!pthread_mutex_unlock(&current_client->pen_devfreq_lifecycle.lock.lock));
	assert(probe==EBUSY);
#endif
	assert(!pthread_mutex_lock(&lifecycle_events)); hook_entered=true;
	assert(!pthread_cond_broadcast(&lifecycle_cv));
	while (!hook_allowed) assert(!pthread_cond_wait(&lifecycle_cv,&lifecycle_events));
	assert(!pthread_mutex_unlock(&lifecycle_events));
}
static void late_init_failure(void) { atomic_store(&lifecycle_pm_error,-EIO); }
static void late_proof_loss(void) { atomic_store(&lifecycle_pm_ready,false); }
static void await_core(void)
{
	assert(!pthread_mutex_lock(&lifecycle_events));
	while (!hook_entered) assert(!pthread_cond_wait(&lifecycle_cv,&lifecycle_events));
	assert(!pthread_mutex_unlock(&lifecycle_events));
}
static void release_core_hook(void)
{
	assert(!pthread_mutex_lock(&lifecycle_events)); hook_allowed=true;
	assert(!pthread_cond_broadcast(&lifecycle_cv));
	assert(!pthread_mutex_unlock(&lifecycle_events));
}
static void *initialize_client(void *p) { init_result=kbase_devfreq_init(p); atomic_store(&init_finished,true); return NULL; }
static void *terminate_client(void *p) { kbase_devfreq_term(p); atomic_store(&term_finished,true); return NULL; }
#ifndef LIFECYCLE_HOST_CONTROL
static void *drain_client(void *p) { drain_result=kbase_devfreq_drain(p); atomic_store(&drain_finished,true); return NULL; }
static void *second_drain(void *p) { second_result=kbase_devfreq_drain(p); atomic_store(&second_finished,true); return NULL; }
#endif

int main(int argc,char **argv)
{
	assert(argc==2); const char *scenario=argv[1];
	struct device parent={ .refs=1 }; struct clk clock={ .rate=300000000 };
	struct kbase_device *d=calloc(1,sizeof(*d)); assert(d);
	d->dev=&parent; d->clocks[0]=&clock; d->nr_clocks=1; parent.data=d; current_client=d;
	assert(!pthread_mutex_init(&d->hwaccess_lock,NULL)); assert(!pen_gpu_devfreq_init()); late_exit=true;
#ifdef LIFECYCLE_HOST_CONTROL
	if (!strcmp(scenario,"pre-failed")) atomic_store(&lifecycle_pm_error,-EIO);
	else { assert(!strcmp(scenario,"late-init")); client_add_hook=late_init_failure; }
	assert(kbase_devfreq_init(d)==-EIO);
	return 0;
#else
	kbase_devfreq_lifecycle_init(d);
	if (!strcmp(scenario,"early-fatal")) {
		atomic_store(&lifecycle_pm_error,-EIO); atomic_store(&lifecycle_pm_ready,true);
		assert(!kbase_devfreq_drain(d) && kbase_devfreq_is_drained(d));
		assert(kbase_devfreq_init(d)==-ESHUTDOWN && !adds);
	} else if (!strcmp(scenario,"init-vs-drain")) {
		pthread_t creator,drainer; client_add_hook=block_core;
		assert(!pthread_create(&creator,NULL,initialize_client,d)); await_core();
		atomic_store(&lifecycle_pm_error,-EIO); atomic_store(&lifecycle_pm_ready,true);
		atomic_store(&watched_join_mutex,&d->pen_devfreq_lifecycle.lock);
		assert(!pthread_create(&drainer,NULL,drain_client,d));
		while (!atomic_load(&joined_mutex_attempted)) sched_yield();
		assert(!atomic_load(&init_finished) && !atomic_load(&drain_finished)); release_core_hook();
		assert(!pthread_join(creator,NULL) && !pthread_join(drainer,NULL));
		assert(init_result==-EIO && !drain_result && removes==1);
		assert(kbase_devfreq_is_drained(d));
	} else if (!strcmp(scenario,"failed-init")) {
		fail_allocation_at=1; assert(kbase_devfreq_init(d)==-EFAULT);
		assert(kbase_devfreq_init(d)==-ESHUTDOWN && !adds);
		atomic_store(&lifecycle_pm_error,-EIO); atomic_store(&lifecycle_pm_ready,true);
		assert(!kbase_devfreq_drain(d) && kbase_devfreq_is_drained(d));
	} else if (!strcmp(scenario,"pre-failed")) {
		atomic_store(&lifecycle_pm_error,-EIO); assert(kbase_devfreq_init(d)==-EIO && !adds);
		assert(!kbase_devfreq_is_drained(d) && kbase_devfreq_drain(d)==-EINVAL);
		atomic_store(&lifecycle_pm_ready,true); assert(!kbase_devfreq_drain(d));
	} else {
		if (!strcmp(scenario,"late-init")) client_add_hook=late_init_failure;
		int expected=!strcmp(scenario,"late-init")?-EIO:0;
		assert(kbase_devfreq_init(d)==expected);
		if (expected) assert(!d->devfreq && removes==1);
		if (!strcmp(scenario,"healthy-refusal")) {
			assert(kbase_devfreq_drain(d)==-EINVAL && d->devfreq && !d->pen_devfreq_lifecycle.closed);
			assert(!kbase_devfreq_is_drained(d));
		}
		if (!strcmp(scenario,"normal-first")) { kbase_devfreq_term(d); kbase_devfreq_term(d); assert(removes==1); }
		if (!strcmp(scenario,"owned") || !strcmp(scenario,"foreign-owned")) {
			if (!strcmp(scenario,"foreign-owned")) suspend_count=3;
			kbase_devfreq_enqueue_work(d,DEVFREQ_WORK_SUSPEND);
			struct work_struct *w=client_work; client_work=NULL; w->function(w);
			assert(d->devfreq_queue.suspend_ref_held); terminal_resume=true;
		}
		atomic_store(&lifecycle_pm_error,-EIO); atomic_store(&lifecycle_pm_ready,true);
		if (!strcmp(scenario,"late-proof")) client_remove_hook=late_proof_loss;
		if (!strcmp(scenario,"remove-error")) remove_error=true;
		if (!strcmp(scenario,"term-vs-drain") || !strcmp(scenario,"drain-vs-term") || !strcmp(scenario,"double-drain")) {
			pthread_t first,second; client_remove_hook=block_core;
			bool normal_first=!strcmp(scenario,"term-vs-drain");
			assert(!pthread_create(&first,NULL,normal_first?terminate_client:drain_client,d)); await_core();
			atomic_store(&watched_join_mutex,&d->pen_devfreq_lifecycle.lock);
			void *(*after)(void *)=!strcmp(scenario,"double-drain")?second_drain:(normal_first?drain_client:terminate_client);
			assert(!pthread_create(&second,NULL,after,d));
			while (!atomic_load(&joined_mutex_attempted)) sched_yield();
			assert(!atomic_load(&drain_finished) && !atomic_load(&second_finished) && !atomic_load(&term_finished));
			release_core_hook(); assert(!pthread_join(first,NULL) && !pthread_join(second,NULL));
			assert(!drain_result && !second_result && removes==1);
		} else {
			int drained=kbase_devfreq_drain(d);
			assert(drained==((remove_error||!strcmp(scenario,"late-proof"))?-EIO:0));
		}
		if (!strcmp(scenario,"remove-error")) {
			assert(!kbase_devfreq_is_drained(d) && kbase_devfreq_drain(d)==-EIO && removes==1);
			assert(!d->devfreq && modules==1 && allocations==2); return 0;
		}
		if (!strcmp(scenario,"late-proof")) {
			assert(!kbase_devfreq_is_drained(d)); client_remove_hook=NULL;
			atomic_store(&lifecycle_pm_ready,true); assert(!kbase_devfreq_drain(d) && removes==1);
		}
		assert(kbase_devfreq_is_drained(d));
	}
	atomic_store(&watched_join_mutex,NULL);
	assert(!kbase_devfreq_drain(d)); kbase_devfreq_term(d);
	assert(kbase_devfreq_init(d)==-ESHUTDOWN);
	assert(!d->devfreq && !d->devfreq_queue.workq && !d->devfreq_queue.suspend_ref_held);
	assert(!client_queue.live && !client_notifier_live && !client_cooling_live && !ipa_live);
	assert(!d->devfreq_profile.freq_table && !d->devfreq_table && !d->model_data);
	assert(suspend_count==(!strcmp(scenario,"foreign-owned")?3:0));
	if (terminal_resume) assert(resume_calls==1);
	parent.data=NULL; client_alive=false; free(d); current_client=NULL;
	if (registered.profile) release_core();
	pen_gpu_devfreq_term(); assert(!modules && !allocations && parent.refs==1);
	return 0;
#endif
}
