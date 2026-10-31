/* SPDX-License-Identifier: GPL-2.0-only */
/* Execute the production coordinator; services are phase/error spies, not HW. */
#include <assert.h>
#include <stdbool.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
typedef long ktime_t;
struct kbase_device {
	void *dev;
	int hwaccess_lock;
	bool irq_reset_flush;
	struct { int lock, resume_wait; struct { bool gpu_powered; } backend; } pm;
	struct { struct { bool pen_reset_quiesced, pen_reset_ring_retired; } backend; } hwaccess;
};
static int phase,fail_phase,logged_error,devfreq_calls;
static bool pm_proven;
static int step(struct kbase_device *d,int expected,bool locked)
{
	assert(phase==expected);
	assert(d->hwaccess_lock==(int)locked);
	assert(d->pm.lock==(int)(expected==8));
	phase++;
	return fail_phase==expected?-EIO:0;
}
static int pen_mali_pm_quiesce(struct kbase_device *d) { return step(d,0,false); }
static void kbase_synchronize_irqs(struct kbase_device *d) { assert(d->irq_reset_flush && !d->pm.backend.gpu_powered); assert(!step(d,1,false)); }
static void kbase_flush_mmu_wqs(struct kbase_device *d) { assert(!step(d,2,false)); }
static int kbase_instr_hwcnt_on_quiesced_error(struct kbase_device *d) { assert(d->hwaccess.backend.pen_reset_quiesced); return step(d,3,true); }
static int pen_mali_counter_wait(struct kbase_device *d) { return step(d,4,false); }
static int pen_mali_counter_release_failed(struct kbase_device *d) { return step(d,5,false); }
static int pen_mali_instrumentation_stop(struct kbase_device *d) { return step(d,6,false); }
static int pen_mali_context_cancel_all(struct kbase_device *d) { return step(d,7,false); }
static int kbase_backend_fail_quiesced_jobs(struct kbase_device *d,ktime_t *t) { assert(*t==123); return step(d,8,true); }
static int pen_mali_context_drain_all(struct kbase_device *d) { assert(d->hwaccess.backend.pen_reset_ring_retired); return step(d,9,false); }
static int pen_mali_pm_drain(struct kbase_device *d) { int e=step(d,10,false); pm_proven=!e; return e; }
static int kbase_devfreq_drain(struct kbase_device *d) { assert(pm_proven); devfreq_calls++; return step(d,11,false); }
static void lock(int *p) { assert(!*p); *p=1; }
static void unlock(int *p) { assert(*p); *p=0; }
#define spin_lock_irqsave(p,f) do { (f)=0; lock(p); } while (0)
#define spin_unlock_irqrestore(p,f) do { assert(!(f)); unlock(p); } while (0)
#define mutex_lock lock
#define mutex_unlock unlock
static void wake_up_all(int *p) { (void)p; assert(phase==4); }
static ktime_t ktime_get_raw(void) { return 123; }
static void dev_err(void *dev,const char *format,...)
{
	(void)dev; va_list ap; va_start(ap,format); logged_error=va_arg(ap,int); va_end(ap);
}
#include "devfreq_coordinator.inc"
int main(int argc,char **argv)
{
	assert(argc==2); fail_phase=atoi(argv[1]); logged_error=999;
	struct kbase_device d={ .pm.backend.gpu_powered=true };
	kbasep_reset_quiesce(&d);
	assert(!d.hwaccess_lock && !d.pm.lock);
	assert(logged_error==(fail_phase<0?0:-EIO));
	assert(phase==(fail_phase<0?12:fail_phase+1));
	assert(devfreq_calls==(fail_phase<0||fail_phase==11));
	return 0;
}
