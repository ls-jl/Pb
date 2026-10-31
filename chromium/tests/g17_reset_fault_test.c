/* SPDX-License-Identifier: GPL-2.0-only */
#define PEN_RESET_FAULT_TEST 1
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
typedef unsigned long long u64;
#define CAP_SYS_ADMIN 21
#define RESET_FLAGS_NONE 0
static bool admin = true;
static bool capable(int capability) { assert(capability==CAP_SYS_ADMIN); return admin; }
static void kbase_reset_gpu(struct kbase_device *d)
{
	assert(!d->hwaccess_lock && !d->pm.lock.held);
	assert(atomic_read(&d->pen_reset_fault)==1);
	assert(atomic_read(&d->hwaccess.backend.reset_gpu)==KBASE_RESET_GPU_PREPARED);
	atomic_set(&d->hwaccess.backend.reset_gpu,KBASE_RESET_GPU_HAPPENING);
	kbasep_reset_timeout_worker(&d->hwaccess.backend.reset_work);
}
#include "g17_reset_fault_request.inc"
#include "g17_reset_fault_debugfs.inc"

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];
	struct kbase_device d={.gpu_props.num_job_slots=3};retire_client=&d;
	d.pm.backend.pm_current_policy=&d;
	if(!strcmp(name,"permission")) admin=false;
	if(!strcmp(name,"busy")) atomic_set(&d.hwaccess.backend.reset_gpu,KBASE_RESET_GPU_COMMITTED);
	if(!strcmp(name,"module-going")) module_going=true;
	if(!strcmp(name,"already-armed")) atomic_set(&d.pen_reset_fault,1);
	if(!strcmp(name,"already-consumed")) atomic_set(&d.pen_reset_fault,2);
	if(!strcmp(name,"already-cancelled")) atomic_set(&d.pen_reset_fault,3);
	if(!strcmp(name,"provider-error")) pm_error=-EHOSTDOWN;
	if(!strcmp(name,"retained")) context_drain_result=-EIO;
	if(!strcmp(name,"physical-retained")) quiesce_result=-EIO;
	if(!strcmp(name,"early-counter-error")) counter_initial_result=-ETIMEDOUT;
	if(!strcmp(name,"suspended")) active_result=1;
	if(!strcmp(name,"foreign-refs")) {module_refs=2;d.pm.active_count=3;}
	const unsigned module_before=module_refs;
	u64 fault=99,status=99;
	if(!strcmp(name,"independent-device")) {
		struct kbase_device other={0};
		atomic_set(&d.hwaccess.backend.reset_gpu,KBASE_RESET_GPU_HAPPENING);
		atomic_set(&other.hwaccess.backend.reset_gpu,KBASE_RESET_GPU_HAPPENING);
		atomic_set(&d.pen_reset_fault,1);
		assert(!kbase_reset_gpu_test_fault(&other));
		assert(kbase_reset_gpu_test_fault(&d) && !kbase_reset_gpu_test_fault(&d));
		assert(!kbase_reset_gpu_test_fault(&other));return 0;
	}
	const int result=kbase_device_debugfs_reset_fault_write(&d,!strcmp(name,"invalid")?2:1);
	assert(!kbase_device_debugfs_reset_fault_read(&d,&fault));
	assert(!kbase_device_debugfs_reset_status_read(&d,&status));
	if(!strcmp(name,"permission") || !strcmp(name,"invalid") || !strcmp(name,"provider-error") ||
	   !strcmp(name,"module-going") || !strcmp(name,"busy") || !strncmp(name,"already-",8)) {
		int expected=!strcmp(name,"permission")?-EPERM:(!strcmp(name,"invalid")?-EINVAL:
			(!strcmp(name,"provider-error")?-EHOSTDOWN:(!strncmp(name,"already-",8)?-EALREADY:-EBUSY)));
		assert(result==expected && module_refs==module_before && !reset_calls && !disjoint && !aborts);
		assert(fault==(!strcmp(name,"already-armed")?1u:(!strcmp(name,"already-consumed")?2u:(!strcmp(name,"already-cancelled")?3u:0u))));
		return 0;
	}
	if(!strcmp(name,"suspended")) {
		assert(!result && fault==3 && !status && !reset_calls && !module_refs && !aborts);
		atomic_set(&d.hwaccess.backend.reset_gpu,KBASE_RESET_GPU_HAPPENING);
		assert(!kbase_reset_gpu_test_fault(&d));return 0;
	}
	assert(result==-EIO && !disjoint && !restores && !release_calls);
	assert(fault==(!strcmp(name,"early-counter-error")?3u:2u));
	if(!strcmp(name,"retained") || !strcmp(name,"physical-retained")) {
		assert(status==2 && !d.pen_reset_retired && module_refs==1 && d.pm.active_count==1);
		assert(kbase_reset_gpu_wait(&d)==-EWOULDBLOCK);
	} else {
		assert(status==3 && d.pen_reset_retired && module_refs==module_before);
		assert(d.pm.active_count==(!strcmp(name,"foreign-refs")?3:0));
		assert(!kbase_reset_gpu_wait(&d));
	}
	assert(kbase_device_debugfs_reset_fault_write(&d,1)==-EALREADY);
	return 0;
}
