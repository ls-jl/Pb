/* SPDX-License-Identifier: GPL-2.0-only */
#define PEN_RESET_COUNTER_TEST 1
#define PEN_RESET_QUIESCE_TEST 1
#define PEN_RESET_RETIRE_TEST 1
#define PEN_RESET_CONTEXT_TEST 1
#define PEN_RESET_TERMINAL_TEST 1
#define PEN_RESET_PM_WAIT_TEST 1
#define PEN_RESET_GLOBAL_TEST 1
#define main old_reset_fixture_main
#include "g17_reset_lifetime_test.c"
#undef main

int main(int argc,char **argv)
{
	assert(argc==2); const char *name=argv[1];
	if (!strcmp(name,"healthy") || !strcmp(name,"suspended") || !strcmp(name,"busy") ||
	    !strcmp(name,"silent-busy") || !strcmp(name,"module-going") || !strcmp(name,"silent-module-going"))
		return old_reset_fixture_main(argc,argv);
	struct kbase_device d={ .gpu_props.num_job_slots=3 }; retire_client=&d;
	d.pm.backend.pm_current_policy=&d;
	bool counter=!strcmp(name,"counter-error"),power=!strcmp(name,"power-error") || !strcmp(name,"no-pm-foreign");
	bool foreign=!strcmp(name,"foreign-refs"),retained=strstr(name,"retain-")!=NULL;
	unsigned foreign_refs=(foreign||!strcmp(name,"no-pm-foreign"))?3:0;
	unsigned foreign_modules=foreign?3:0; module_refs=foreign_modules;
	d.pm.active_count=foreign_refs;
	reset_result=-EIO;
	if (counter) counter_initial_result=-ETIMEDOUT;
	if (power) active_result=-EIO;
	if (!strcmp(name,"late-error")) { reset_result=0; pm_wait_result=-EIO; }
	if (!strcmp(name,"retain-physical")) quiesce_result=-EIO;
	if (!strcmp(name,"retain-counter")) counter_return_result=-EIO;
	if (!strcmp(name,"retain-counter-join")) counter_join_result=-EIO;
	if (!strcmp(name,"retain-counter-abort")) counter_abort_result=-EIO;
	if (!strcmp(name,"retain-sampling")) instrumentation_result=-EIO;
	if (!strcmp(name,"retain-cancel")) context_cancel_result=-EIO;
	if (!strcmp(name,"retain-rings")) retire_result=-EIO;
	if (!strcmp(name,"retain-context")) context_drain_result=-EIO;
	if (!strcmp(name,"retain-pm")) pm_drain_result=-EIO;
	if (!strcmp(name,"retain-client")) client_drain_result=-EIO;
	if (!strcmp(name,"retain-pm-proof")) lose_pm_proof=true;
	if (!strcmp(name,"retain-client-proof")) lose_client_proof=true;
	if (!strcmp(name,"retain-owner-count")) lose_owned_count=true;
	assert(kbase_prepare_to_reset_gpu_locked(&d,0));
	atomic_set(&d.hwaccess.backend.reset_gpu,KBASE_RESET_GPU_HAPPENING);
	assert(module_refs==foreign_modules+1 && kbase_reset_gpu_wait(&d)==-EWOULDBLOCK);
	kbasep_reset_timeout_worker(&d.hwaccess.backend.reset_work);
	assert(d.hwaccess.backend.reset_gpu.value==KBASE_RESET_GPU_FAILED && !disjoint);
	assert(!d.pm.lock.held && !d.hwaccess_lock && !d.mmu_hw_mutex.held && !d.js_data.runpool_mutex.held);
	if (retained) {
		assert(module_refs==foreign_modules+1 && !d.pen_reset_retired && !retire_wakes);
		assert(d.pm.active_count==(lose_owned_count?0:(int)foreign_refs+1) && d.hwaccess.backend.pen_reset_has_pm_ref);
		assert(kbase_reset_gpu_wait(&d)==-EWOULDBLOCK);
		assert(kbase_reset_gpu_wait_result(&d)==-EIO);
		return 0;
	}
	assert(module_refs==foreign_modules && d.pm.active_count==(int)foreign_refs);
	assert(!d.hwaccess.backend.pen_reset_has_pm_ref && d.pen_reset_retired);
	assert(retire_wakes==1 && client_drains==1 && pm_drains==1);
	assert(clock_idles==((counter||power||foreign)?0u:1u));
	assert(!kbase_reset_gpu_wait(&d) && kbase_reset_gpu_wait_result(&d)==-EIO);
#ifndef RESET_REFS_OLD_CONTROL
	assert(kbase_pm_retire_failed_reset(&d)==-EALREADY);
	assert(d.pm.active_count==(int)foreign_refs && module_refs==foreign_modules && retire_wakes==1);
	assert(!kbase_prepare_to_reset_gpu_locked(&d,0) && module_refs==foreign_modules);
#endif
	return 0;
}
