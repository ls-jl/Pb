/* SPDX-License-Identifier: GPL-2.0-only */
#define PEN_RESET_QUIESCE_TEST 1
#define PEN_RESET_RETIRE_TEST 1
#define PEN_RESET_CONTEXT_TEST 1
#define main reset_fixture_main
#include "g17_reset_lifetime_test.c"
#undef main

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];bool power=!strncmp(name,"power",5);
	struct kbase_device d={.gpu_props.num_job_slots=3};d.pm.backend.pm_current_policy=&d;
	d.pm.backend.gpu_powered=true;d.protected_mode_hwcnt_desired=true;
	if(power)active_result=-EIO;else reset_result=-EIO;
	if(strstr(name,"on-"))quiesce_result=-EAGAIN;
	if(strstr(name,"ctxfail"))context_cancel_result=-EINVAL;
	if(strstr(name,"ringfail"))retire_result=-EUCLEAN;
	assert(kbase_prepare_to_reset_gpu_locked(&d,0));atomic_set(&d.hwaccess.backend.reset_gpu,KBASE_RESET_GPU_HAPPENING);
	kbasep_reset_timeout_worker(&d.hwaccess.backend.reset_work);
	assert(context_cancel_calls==(quiesce_result?0u:1u));
	assert(retire_calls==(!quiesce_result&&!context_cancel_result?1u:0u));
	assert(d.hwaccess.backend.pen_reset_ring_retired==(!quiesce_result&&!context_cancel_result&&!retire_result));
	assert(!d.pm.lock.held&&!d.hwaccess_lock);
	assert(module_refs==1&&leases==(power?0u:1u)&&!idles&&!hwcnt_enable);
	assert(kbase_reset_gpu_wait(&d)==-EWOULDBLOCK);
#ifdef PEN_GPU_STOCK_CONTEXT_CLOSE
	assert(close_wakes==(quiesce_result?0u:1u));
#endif
	return 0;
}
