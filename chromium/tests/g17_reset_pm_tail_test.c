/* SPDX-License-Identifier: GPL-2.0-only */
#define PEN_RESET_COUNTER_TEST 1
#define PEN_RESET_QUIESCE_TEST 1
#define PEN_RESET_RETIRE_TEST 1
#define PEN_RESET_CONTEXT_TEST 1
#define PEN_RESET_TERMINAL_TEST 1
#define PEN_RESET_PM_WAIT_TEST 1
#define main old_reset_fixture_main
#include "g17_reset_lifetime_test.c"
#undef main
int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];struct kbase_device d={.gpu_props.num_job_slots=3};
	d.pm.backend.pm_current_policy=&d;
	if(!strcmp(name,"late-error"))pm_wait_result=-EIO;
	if(!strcmp(name,"hardware-error"))reset_result=-EIO;
	if(!strcmp(name,"context-error")) {reset_result=-EIO;context_drain_result=-ETIMEDOUT;}
	if(!strcmp(name,"counter-error"))counter_initial_result=-ETIMEDOUT;
	assert(kbase_prepare_to_reset_gpu_locked(&d,0));atomic_set(&d.hwaccess.backend.reset_gpu,KBASE_RESET_GPU_HAPPENING);
	kbasep_reset_timeout_worker(&d.hwaccess.backend.reset_work);
	if(!strcmp(name,"healthy")) {
		assert(d.hwaccess.backend.reset_gpu.value==KBASE_RESET_GPU_NOT_PENDING);
		assert(!module_refs&&!leases&&!disjoint&&!pm_drains&&hwcnt_enable==1);return 0;
	}
	assert(d.hwaccess.backend.reset_gpu.value==KBASE_RESET_GPU_FAILED);
	assert(!disjoint&&module_refs==1&&leases==(!strcmp(name,"counter-error")?0u:1u));
	assert(!hwcnt_enable&&counter_returns==1&&!counter_owned&&context_drains==1);
#ifdef PEN_GPU_STOCK_PM_DRAIN
	assert(pm_drains==(context_drain_result?0u:1u)&&pm_failed_wakes==1);
	assert(d.hwaccess.backend.pen_pm_workers_drained==!context_drain_result);
#endif
	assert(kbase_reset_gpu_wait(&d)==-EWOULDBLOCK); /* PM error/drain is not retirement permission. */
	return 0;
}
