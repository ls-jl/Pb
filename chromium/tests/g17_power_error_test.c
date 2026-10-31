/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual entry methods/acquisition phases; MMIO and kernel services are spies. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define EIO 5
#define MALI_USE_CSF 0
#define KBASE_DEBUG_ASSERT(value) assert(value)
#define KBASE_KTRACE_ADD(...) ((void)0)
#define lockdep_assert_held(lock) ((void)(lock))
#define spin_lock_init(lock) ((void)(lock))
#define spin_lock_irqsave(lock,flags) do { (void)(lock); (flags)=0; } while (0)
#define spin_unlock_irqrestore(lock,flags) do { (void)(lock); (void)(flags); } while (0)
#define GPU_CONTROL_REG(value) (value)
#define BASE_HW_FEATURE_CORE_FEATURES 1
#define CORE_FEATURES 3
#define dev_err(...) ((void)0)
typedef uint32_t u32;
struct kbase_device;
struct kbase_pm_callback_conf {
	int (*power_on_callback)(struct kbase_device *);
	void (*power_off_callback)(struct kbase_device *);
};
struct kbase_pm_backend_data {
	bool gpu_powered;
	int (*callback_power_on)(struct kbase_device *);
	void (*callback_power_resume)(struct kbase_device *);
};
struct kbase_device {
	void *dev;
	struct { struct kbase_pm_backend_data backend; int lock; } pm;
	struct { int runpool_mutex; } js_data;
	int hwaccess_lock;
	bool poweroff_pending;
};
struct kbase_gpuprops_regdump { u32 coherency_features, core_features; };
static int power_result;
static unsigned on_calls, off_calls, mmio, irqs, runtime_terms, platform_terms, trace_terms;
static bool reset_seen;
static int spy_on(struct kbase_device *kbdev) { assert(kbdev); ++on_calls; return power_result; }
static void spy_off(struct kbase_device *kbdev) { assert(kbdev); ++off_calls; }
static struct kbase_pm_callback_conf power_callbacks={spy_on,spy_off};
#define POWER_MANAGEMENT_CALLBACKS (&power_callbacks)
static int kbase_ktrace_init(struct kbase_device *kbdev) { assert(kbdev); return 0; }
static int kbasep_platform_device_init(struct kbase_device *kbdev) { assert(kbdev); return 0; }
static int kbase_pm_runtime_init(struct kbase_device *kbdev) { assert(kbdev); return 0; }
static void kbase_pm_runtime_term(struct kbase_device *kbdev) { assert(kbdev); ++runtime_terms; }
static void kbasep_platform_device_term(struct kbase_device *kbdev) { assert(kbdev); ++platform_terms; }
static void kbase_ktrace_term(struct kbase_device *kbdev) { assert(kbdev); ++trace_terms; }
static int kbase_install_interrupts(struct kbase_device *kbdev) { assert(kbdev); ++irqs; return 0; }
static void kbase_gpuprops_set(struct kbase_device *kbdev)
{ assert(kbdev->pm.backend.gpu_powered); ++mmio; }
static u32 kbase_cache_get_coherency_features(struct kbase_device *kbdev)
{ assert(kbdev->pm.backend.gpu_powered); ++mmio; return 42; }
static bool kbase_is_gpu_removed(struct kbase_device *kbdev) { assert(kbdev); return false; }
static bool kbase_hw_has_feature(struct kbase_device *kbdev,int feature)
{ assert(kbdev && feature==BASE_HW_FEATURE_CORE_FEATURES); return true; }
static u32 kbase_reg_read(struct kbase_device *kbdev,int offset)
{ assert(kbdev->pm.backend.gpu_powered && offset==CORE_FEATURES); ++mmio; return 7; }
static void kbase_pm_enable_interrupts(struct kbase_device *kbdev) { assert(kbdev); ++irqs; }
#include "g17_power_error_methods.inc"

int main(int argc,char **argv)
{
	assert(argc==3); const char *kind=argv[1]; power_result=atoi(argv[2]);
	struct kbase_device kbdev={0}; kbdev.pm.backend.callback_power_on=spy_on;
	int result=0;
	if (!strcmp(kind,"early")) result=kbase_device_early_init(&kbdev);
	else if (!strcmp(kind,"features")) {
		struct kbase_gpuprops_regdump dump={99,99};
		result=kbase_backend_gpuprops_get_features(&kbdev,&dump);
		if (power_result<0) assert(dump.coherency_features==99 && dump.core_features==99);
	} else if (!strcmp(kind,"init-hw")) result=kbase_pm_init_hw(&kbdev,0);
	else { assert(!strcmp(kind,"clock")); kbase_pm_clock_on(&kbdev,false); }
	assert(on_calls==1);
	if (power_result<0) {
		assert(mmio==0 && !kbdev.pm.backend.gpu_powered && !irqs && !off_calls);
		if (strcmp(kind,"clock")) assert(result==power_result);
		if (!strcmp(kind,"early")) assert(runtime_terms==1 && platform_terms==1 && trace_terms==1);
	} else {
		assert(!result && mmio>0);
		if (!strcmp(kind,"clock")) assert(reset_seen==(power_result!=0));
		if (!strcmp(kind,"early")) assert(irqs==1 && off_calls==1);
	}
	return 0;
}
