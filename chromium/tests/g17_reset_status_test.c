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
typedef unsigned long long u64;
static bool retirement_read;
static bool tracked_load(bool *value)
{
	assert(!retirement_read);
	retirement_read = true;
	return *value;
}
static int tracked_atomic_read(atomic_t *value)
{
	assert(retirement_read);
	retirement_read = false;
	return atomic_read(value);
}
#undef smp_load_acquire
#define smp_load_acquire(value) tracked_load(value)
#define atomic_read(value) tracked_atomic_read(value)
#include "g17_reset_status_method.inc"
#undef atomic_read

int main(int argc, char **argv)
{
	assert(argc == 2);
	struct kbase_device d = { .gpu_props.num_job_slots = 3 };
	u64 value = 99;
	const char *name = argv[1];
	retire_client = &d;
	d.pm.backend.pm_current_policy = &d;
	assert(!kbase_device_debugfs_reset_status_read(&d, &value) && value == 0);
	if (!strcmp(name, "invalid-state")) {
		atomic_set(&d.hwaccess.backend.reset_gpu, 99);
		assert(kbase_device_debugfs_reset_status_read(&d, &value) == -EUCLEAN);
		assert(value == 0);
		return 0;
	}
	if (!strcmp(name, "inconsistent-publication")) {
		d.pen_reset_retired = true;
		assert(kbase_device_debugfs_reset_status_read(&d, &value) == -EUCLEAN);
		assert(value == 0);
		return 0;
	}
	reset_result = !strcmp(name, "healthy") ? 0 : -EIO;
	const unsigned foreign = !strcmp(name, "retired-foreign") ? 2 : 0;
	module_refs = foreign;
	d.pm.active_count = foreign;
	if (!strcmp(name, "retained")) context_drain_result = -EIO;
	assert(kbase_prepare_to_reset_gpu_locked(&d, 0));
	assert(!kbase_device_debugfs_reset_status_read(&d, &value) && value == 1);
	atomic_set(&d.hwaccess.backend.reset_gpu, KBASE_RESET_GPU_COMMITTED);
	assert(!kbase_device_debugfs_reset_status_read(&d, &value) && value == 1);
	atomic_set(&d.hwaccess.backend.reset_gpu, KBASE_RESET_GPU_SILENT);
	assert(!kbase_device_debugfs_reset_status_read(&d, &value) && value == 1);
	atomic_set(&d.hwaccess.backend.reset_gpu, KBASE_RESET_GPU_HAPPENING);
	assert(!kbase_device_debugfs_reset_status_read(&d, &value) && value == 1);
	kbasep_reset_timeout_worker(&d.hwaccess.backend.reset_work);
	assert(!kbase_device_debugfs_reset_status_read(&d, &value));
	if (!strcmp(name, "healthy")) {
		assert(value == 0 && module_refs == 0 && !d.pen_reset_retired);
	} else if (!strcmp(name, "retained")) {
		assert(value == 2 && module_refs == 1 && !d.pen_reset_retired);
		assert(kbase_reset_gpu_wait(&d) == -EWOULDBLOCK);
	} else {
		assert(!strcmp(name, "retired") || !strcmp(name, "retired-foreign"));
		assert(value == 3 && module_refs == foreign && d.pm.active_count == (int)foreign && d.pen_reset_retired);
		assert(!kbase_reset_gpu_wait(&d));
	}
	const unsigned refs = module_refs;
	const int count = d.pm.active_count;
	const bool retired = d.pen_reset_retired;
	const int state = atomic_read(&d.hwaccess.backend.reset_gpu);
	for (unsigned i = 0; i < 10; ++i)
		assert(!kbase_device_debugfs_reset_status_read(&d, &value));
	assert(module_refs == refs && d.pm.active_count == count &&
		d.pen_reset_retired == retired && atomic_read(&d.hwaccess.backend.reset_gpu) == state);
	return 0;
}
