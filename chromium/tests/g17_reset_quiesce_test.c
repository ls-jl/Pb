/* SPDX-License-Identifier: GPL-2.0-only */
#define PEN_RESET_QUIESCE_TEST 1
#define main reset_ordering_fixture_main
#include "g17_reset_lifetime_test.c"
#undef main

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];
	struct kbase_device d={.gpu_props.num_job_slots=3};d.pm.backend.pm_current_policy=&d;
	d.pm.backend.gpu_powered=true;
	bool power=!strncmp(name,"power-",6);
	if (power) active_result=-EIO;else reset_result=-EIO;
	if (strstr(name,"busy")) quiesce_result=-EBUSY;
	if (strstr(name,"on")) quiesce_result=-EAGAIN;
	if (strstr(name,"read-error")) quiesce_result=-EIO;
	assert(kbase_prepare_to_reset_gpu_locked(&d,0));
	atomic_set(&d.hwaccess.backend.reset_gpu,KBASE_RESET_GPU_HAPPENING);
	kbasep_reset_timeout_worker(&d.hwaccess.backend.reset_work);
	assert(quiesce_calls==1);
	assert(!d.pm.lock.held && !d.hwaccess_lock && !d.mmu_hw_mutex.held);
	assert(!release_calls && !restores && !hwcnt_enable && !idles);
	assert(module_refs==1 && leases==(power?0u:1u));
	assert(atomic_read(&d.hwaccess.backend.reset_gpu)==KBASE_RESET_GPU_FAILED);
	assert(kbase_reset_gpu_wait(&d)==-EWOULDBLOCK);
	if (quiesce_result) {
		assert(dma_live && !d.hwaccess.backend.pen_reset_quiesced);
		assert(d.pm.backend.gpu_powered);
	} else {
		assert(!dma_live && phase==6 && d.hwaccess.backend.pen_reset_quiesced);
		assert(!d.pm.backend.gpu_powered && d.irq_reset_flush);
	}
	return 0;
}
