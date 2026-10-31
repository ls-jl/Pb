/* SPDX-License-Identifier: GPL-2.0-only */
static void wake_up_all(int *q);
#define PEN_RESET_QUIESCE_TEST 1
#define PEN_RESET_RETIRE_TEST 1
#define PEN_RESET_CONTEXT_TEST 1
#define PEN_RESET_COUNTER_TEST 1
#define main reset_fixture_main
#include "g17_reset_lifetime_test.c"
#undef main
static unsigned close_wakes;
static void wake_up_all(int *q)
{
	struct kbase_device *d=container_of(q,struct kbase_device,pm.resume_wait);
	assert(phase==6 && counter_joined && !dma_live && !d->pm.lock.held && !d->hwaccess_lock);
	++close_wakes;
}

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];struct kbase_device d={.gpu_props.num_job_slots=3};
	d.pm.backend.pm_current_policy=&d;d.pm.backend.gpu_powered=true;d.protected_mode_hwcnt_desired=true;
	bool healthy=!strcmp(name,"healthy") || !strcmp(name,"suspended") || !strcmp(name,"override");
	if(!strncmp(name,"counter-",8))counter_initial_result=-ETIMEDOUT;
	if(!strncmp(name,"queue-",6))counter_start_result=-EBUSY;
	if(!strncmp(name,"power-",6))active_result=-EIO;
	if(!strncmp(name,"reset-",6))reset_result=-EIO;
	if(strstr(name,"-on-"))quiesce_result=-EAGAIN;
	if(strstr(name,"-abortfail-"))counter_abort_result=-EINVAL;
	if(strstr(name,"-joinfail"))counter_join_result=-ETIMEDOUT;
	if(strstr(name,"-ctxfail"))context_cancel_result=-EINVAL;
	if(strstr(name,"-ringfail"))retire_result=-EUCLEAN;
#ifdef PEN_RESET_TERMINAL_TEST
	if(strstr(name,"-returnfail"))counter_return_result=-EIO;
#endif
	if(!strcmp(name,"suspended"))active_result=1;
	if(!strcmp(name,"override")){d.pm.backend.protected_entry_transition_override=true;clear_override=true;}
	assert(kbase_prepare_to_reset_gpu_locked(&d,0));atomic_set(&d.hwaccess.backend.reset_gpu,KBASE_RESET_GPU_HAPPENING);
	kbasep_reset_timeout_worker(&d.hwaccess.backend.reset_work);
	assert(counter_starts==1 && counter_initial_waits==(counter_start_result?0u:1u));
	assert(!d.pm.lock.held && !d.hwaccess_lock && !d.mmu_hw_mutex.held && !d.js_data.runpool_mutex.held);
	if(healthy){
		assert(!module_refs && !leases && !aborts && !counter_owned && hwcnt_enable==1);
		assert(!quiesce_calls && !counter_final_waits && !counter_aborts);return 0;
	}
	assert(module_refs==1 && !hwcnt_enable && aborts==1);
	assert(atomic_read(&d.hwaccess.backend.reset_gpu)==KBASE_RESET_GPU_FAILED);
	assert(leases==(!strncmp(name,"reset-",6)?1u:0u));
	assert(counter_aborts==(quiesce_result?0u:1u));
	assert(counter_final_waits==(!quiesce_result && !counter_abort_result?1u:0u));
	bool drained=!quiesce_result && !counter_abort_result && !counter_join_result;
#ifdef PEN_RESET_TERMINAL_TEST
	assert(counter_returns==(drained?1u:0u));
	assert(counter_owned==(!drained || counter_return_result));
	drained=drained && !counter_return_result;
#else
	assert(counter_owned);
#endif
	assert(context_cancel_calls==(drained?1u:0u) && close_wakes==(drained?1u:0u));
	assert(retire_calls==(drained&&!context_cancel_result?1u:0u));
	assert(d.hwaccess.backend.pen_reset_ring_retired==(drained&&!context_cancel_result&&!retire_result));
	assert(kbase_reset_gpu_wait(&d)==-EWOULDBLOCK);return 0;
}
