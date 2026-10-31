/* SPDX-License-Identifier: GPL-2.0-only */
/* Reuse the reset kernel-service spies, not a second reset state machine. */
#define main reset_lifetime_fixture_main
#include "g17_reset_lifetime_test.c"
#undef main
typedef uint64_t u64;
#define RESET_FLAGS_NONE 0
static int result_error=-EIO;
static int pen_mali_pm_error(struct kbase_device *d) { (void)d;return result_error; }
static void kbase_pm_context_active(struct kbase_device *d) { (void)d;++leases; }
/* Kernel work dispatch is synchronous in this boundary; production bodies run. */
static void kbase_reset_gpu(struct kbase_device *d)
{
	atomic_set(&d->hwaccess.backend.reset_gpu,KBASE_RESET_GPU_HAPPENING);
	kbasep_reset_timeout_worker(&d->hwaccess.backend.reset_work);
}
#include "g17_reset_result_methods.inc"
#ifdef OLD_RESULT_CONTROL
#define kbase_reset_gpu_wait_result kbase_reset_gpu_wait
#endif

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];
	struct kbase_device d={.gpu_props.num_job_slots=3};d.pm.backend.pm_current_policy=&d;
	if (!strcmp(name,"pending") || !strcmp(name,"happening")) {
		atomic_set(&d.hwaccess.backend.reset_gpu,!strcmp(name,"pending")?KBASE_RESET_GPU_PREPARED:KBASE_RESET_GPU_HAPPENING);
		assert(kbase_reset_gpu_wait_result(&d)==-EWOULDBLOCK);
		assert(!module_refs && !leases && !release_calls);return 0;
	}
	bool retained=!strncmp(name,"retained-",9),failed=retained || !strcmp(name,"reset-error") || !strcmp(name,"power-error") || !strcmp(name,"async-error");
	if (retained) {
		atomic_set(&d.hwaccess.backend.reset_gpu,KBASE_RESET_GPU_FAILED);module_refs=leases=1;
		if (!strcmp(name,"retained-specific")) result_error=-EHOSTDOWN;
		if (!strcmp(name,"retained-no-reason")) result_error=0;
		if (!strcmp(name,"retained-positive-reason")) result_error=1;
	} else if (failed) {
		if (!strcmp(name,"power-error")) active_result=-EIO;
		else reset_result=-EIO;
	}
	int expected=failed?(result_error<0?result_error:-EIO):0;
	int result=kbase_device_debugfs_reset_write(&d,!strcmp(name,"async-error")?0:1);
	assert(result==(!strcmp(name,"async-error")?0:expected));
	if (failed) {
		assert(atomic_read(&d.hwaccess.backend.reset_gpu)==KBASE_RESET_GPU_FAILED);
		assert(module_refs==1 && leases==(!strcmp(name,"power-error")?0u:1u));
		assert(dma_live && !release_calls && !restores);
		assert(kbase_reset_gpu_wait(&d)==-EWOULDBLOCK);
		for (unsigned i=0;i<3;++i) assert(kbase_reset_gpu_wait_result(&d)==expected);
		assert(module_refs==1 && !release_calls);
	} else {
		assert(!module_refs && !leases && !dma_live && release_calls==1);
		assert(!kbase_reset_gpu_wait(&d) && !kbase_reset_gpu_wait_result(&d));
	}
	return 0;
}
