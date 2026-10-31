/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual PM/close bodies; hardware, scheduler and context teardown are spies. */
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>

enum kbase_pm_suspend_handler {
	KBASE_PM_SUSPEND_HANDLER_NOT_POSSIBLE,
	KBASE_PM_SUSPEND_HANDLER_DONT_REACTIVATE,
	KBASE_PM_SUSPEND_HANDLER_DONT_INCREASE
};
enum { KBASE_RESET_GPU_NOT_PENDING, KBASE_RESET_GPU_FAILED };
struct kbase_device {
	void *dev;
	struct { int active_count, zero_active_count_wait, resume_wait;
		bool suspending; struct { bool gpu_powered; } backend; } pm;
	struct { struct { int reset_gpu; bool pen_reset_quiesced; } backend; } hwaccess;
	int hwaccess_lock, error, power_error;
};
struct kbase_context { struct kbase_device *kbdev; int mem_pools; };
static struct kbase_device *device;
static unsigned locks, powers, idles, trace_active, trace_idle, wakes, waits, destroys, joins;
static unsigned mode;
static bool expected_logical;
static bool mixed_owner;
static const int context_init[2] = {0};
#define KBASE_DEBUG_ASSERT(x) assert(x)
#define KBASE_DEBUG_ASSERT_MSG(x,...) assert(x)
#define WARN_ON(x) (assert(!(x)), false)
#define KBASE_KTRACE_ADD(...) ((void)0)
#define KBASE_EXPORT_TEST_API(...)
#define KBASE_EXPORT_SYMBOL(...)
#define dev_dbg(d,...) ((void)(d))
#define fallthrough __attribute__((fallthrough))
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
#define spin_lock_irqsave(m,f) do { (f)=0; assert(!(*(m))++); } while(0)
#define spin_unlock_irqrestore(m,f) do { (void)(f); assert((*(m))--==1); } while(0)
#define atomic_read(p) (*(p))
static void kbase_pm_lock(struct kbase_device *d) { (void)d; assert(!locks++); }
static void kbase_pm_unlock(struct kbase_device *d) { (void)d; assert(locks--==1); }
static bool kbase_pm_is_suspending(struct kbase_device *d) { return d->pm.suspending; }
static int pen_mali_pm_error(struct kbase_device *d) { assert(locks); return d->error; }
static int pen_mali_pm_job_error(struct kbase_device *d) { return d->error; }
static void kbase_hwaccess_pm_gpu_active(struct kbase_device *d) {
	assert(locks); ++powers; if(d->power_error)d->error=d->power_error;
}
static void kbase_hwaccess_pm_gpu_idle(struct kbase_device *d) { (void)d; assert(locks); ++idles; }
static void kbase_clk_rate_trace_manager_gpu_active(struct kbase_device *d) { (void)d; ++trace_active; }
static void kbase_clk_rate_trace_manager_gpu_idle(struct kbase_device *d) { (void)d; ++trace_idle; }
static void wake_up(int *q) { (void)q; ++wakes; }
static void pen_mali_context_begin_destroy(struct kbase_context *c) { (void)c; ++joins; }
static void kbase_mem_pool_group_mark_dying(int *p) { (void)p; assert(joins==1); }
void kbase_pm_context_idle(struct kbase_device *d);
static void kbase_context_term_partial(struct kbase_context *c, unsigned n) {
	assert(n==2 && c->kbdev->pm.active_count>0 && !locks); ++destroys;
	if(mixed_owner)kbase_pm_context_idle(c->kbdev);
}
static void wait_step(void) {
	assert(!locks && !device->hwaccess_lock);
	/* An unsatisfied old resume-only wait is a controlled failure, not a hang. */
	assert(++waits<4 && "close_wait_made_no_progress");
	if(mode==1)device->pm.suspending=false;
	if(mode==2){device->error=-EIO; device->hwaccess.backend.reset_gpu=KBASE_RESET_GPU_FAILED;}
	if(mode==2 || mode==3){
		if(waits>1){device->pm.backend.gpu_powered=false; device->hwaccess.backend.pen_reset_quiesced=true;}
	}
	if(mode==4){device->pm.backend.gpu_powered=false;device->hwaccess.backend.pen_reset_quiesced=true;}
}
#define wait_event(q,p) do { (void)(q); while(!(p))wait_step(); } while(0)
#include "g17_close_pm_methods.inc"

int main(int argc,char **argv) {
	assert(argc==2);const char *name=argv[1];struct kbase_device d={0};device=&d;
	struct kbase_context c={.kbdev=&d};d.pm.backend.gpu_powered=true;
	if(strstr(name,"nested"))d.pm.active_count=3;
	if(!strcmp(name,"fatal-mixed")){d.pm.active_count=1;mixed_owner=true;}
	int initial=d.pm.active_count;
	if(!strcmp(name,"resume")){d.pm.suspending=true;mode=1;}
	if(!strcmp(name,"fail-during-suspend")){d.pm.suspending=true;mode=2;expected_logical=true;}
	if(strstr(name,"fatal") || !strcmp(name,"unproven") || !strcmp(name,"undrained")){
		d.error=-EIO;d.hwaccess.backend.reset_gpu=KBASE_RESET_GPU_FAILED;expected_logical=true;
		if(strcmp(name,"unproven") && strcmp(name,"undrained")){d.pm.backend.gpu_powered=false;d.hwaccess.backend.pen_reset_quiesced=true;}
		else mode=3;
		if(!strcmp(name,"undrained"))d.pm.backend.gpu_powered=false;
	}
	if(!strcmp(name,"fatal-suspended"))d.pm.suspending=true;
	if(!strcmp(name,"failed-power")){d.power_error=-EIO;mode=4;expected_logical=true;
		d.hwaccess.backend.reset_gpu=KBASE_RESET_GPU_FAILED;}
	kbase_destroy_context(&c);
	assert(destroys==1 && d.pm.active_count==initial-(mixed_owner?1:0) && !locks && !d.hwaccess_lock);
	if(expected_logical){assert(!idles && !trace_active);
		assert(trace_idle==(d.pm.active_count?0u:1u));
		assert(powers==(!strcmp(name,"failed-power")?1u:0u));}
	else {assert(powers==(initial?0u:1u) && idles==powers && trace_active==powers && trace_idle==powers);}
	if(!strcmp(name,"fatal-suspended"))assert(!waits);
	if(!strcmp(name,"unproven") || !strcmp(name,"undrained") || !strcmp(name,"fail-during-suspend"))assert(waits==2);
	return 0;
}
