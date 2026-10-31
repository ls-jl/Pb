/* SPDX-License-Identifier: GPL-2.0-only */
/* Real PM/soft-job/JM methods; power, kernel scheduling and bus IO are spies. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
typedef uint64_t u64;
typedef uint32_t u32;
#define KBASE_DEBUG_ASSERT(p) assert(p)
#define KBASE_DEBUG_ASSERT_MSG(p,...) assert(p)
#define KBASE_KTRACE_ADD(...) ((void)0)
#define KBASE_EXPORT_TEST_API(...) /* no dynamic test exports */
#define dev_dbg(dev,...) ((void)(dev))
#define fallthrough __attribute__((fallthrough))
#define KBASE_REG_GPU_WR 1
#define BASE_JD_EVENT_JOB_CANCELLED 3
#define BASE_JD_EVENT_DONE 1
enum kbase_pm_suspend_handler {
	KBASE_PM_SUSPEND_HANDLER_NOT_POSSIBLE,
	KBASE_PM_SUSPEND_HANDLER_DONT_REACTIVATE,
	KBASE_PM_SUSPEND_HANDLER_DONT_INCREASE
};
struct list_head { int unused; };
struct kbasep_js_device_data { int runpool_mutex; struct list_head suspended_soft_jobs_list; };
struct kbase_device {
	void *dev;
	struct { int active_count, zero_active_count_wait; } pm;
	struct kbasep_js_device_data js_data;
	struct { struct kbase_context *active_kctx[3]; } hwaccess;
	int error, power_error;
	unsigned error_reads, fail_after_read;
	bool suspending;
};
struct kbase_context { struct kbase_device *kbdev; };
struct kbase_jd_atom { struct kbase_context *kctx; u64 jc; int event_code; struct list_head dep_item[2]; };
struct timespec64 { int64_t tv_sec, tv_nsec; };
struct base_dump_cpu_gpu_counters { u64 sec, usec, system_time, cycle_counter; };
struct kbase_vmap_struct { int unused; };
static unsigned locks, powers, idles, trace_active, trace_idle, wakes, clocks, waiting, reads, pulled, ran;
static struct base_dump_cpu_gpu_counters output;
static void kbase_pm_lock(struct kbase_device *d) { (void)d; assert(!locks++); }
static void kbase_pm_unlock(struct kbase_device *d) { (void)d; assert(locks--==1); }
static bool kbase_pm_is_suspending(struct kbase_device *d) { return d->suspending; }
static int pen_mali_pm_error(struct kbase_device *d) {
	assert(locks);
	if (++d->error_reads==d->fail_after_read) d->error=-EIO;
	return d->error;
}
static int pen_mali_pm_io_error(struct kbase_device *d) { return d->error; }
static void kbase_hwaccess_pm_gpu_active(struct kbase_device *d) {
	assert(locks); ++powers; if (d->power_error) d->error=d->power_error;
}
static void kbase_hwaccess_pm_gpu_idle(struct kbase_device *d) { assert(locks); (void)d; ++idles; }
static void kbase_clk_rate_trace_manager_gpu_active(struct kbase_device *d) { (void)d; ++trace_active; }
static void kbase_clk_rate_trace_manager_gpu_idle(struct kbase_device *d) { (void)d; ++trace_idle; }
static void wake_up(int *q) { (void)q; ++wakes; }
static void mutex_lock(int *m) { (void)m; ++clocks; }
static void mutex_unlock(int *m) { (void)m; assert(clocks--); }
static void list_add_tail(struct list_head *a,struct list_head *b) { (void)a; (void)b; ++waiting; }
static void kbasep_add_waiting_soft_job(struct kbase_jd_atom *a) { (void)a; ++waiting; }
static void kbase_backend_get_gpu_time(struct kbase_device *d,u64 *c,u64 *s,struct timespec64 *t) {
	assert(!d->error); ++reads; *c=42; *s=12; t->tv_sec=1; t->tv_nsec=2000;
}
static void *kbase_vmap_prot(struct kbase_context *c,u64 a,size_t n,int f,struct kbase_vmap_struct *m) {
	(void)c; (void)a; (void)n; (void)f; (void)m; return &output;
}
static void kbase_vunmap(struct kbase_context *c,struct kbase_vmap_struct *m) { (void)c; (void)m; }
static struct kbase_jd_atom pulled_atom;
static struct kbase_jd_atom *kbase_js_pull(struct kbase_context *c,unsigned j) {
	(void)c; (void)j; ++pulled; return &pulled_atom;
}
static void kbase_backend_run_atom(struct kbase_device *d,struct kbase_jd_atom *a) { (void)d; (void)a; ++ran; }
#include "g17_job_methods.inc"

int main(int argc,char **argv)
{
	assert(argc==2); const char *name=argv[1];
	struct kbase_device d={0}; struct kbase_context c={.kbdev=&d};
	struct kbase_jd_atom a={.kctx=&c,.jc=1};
	bool soft=!strncmp(name,"soft-",5), kick=!strncmp(name,"kick-",5);
	if (strstr(name,"pre-error") || strstr(name,"fatal")) d.error=-EIO;
	if (strstr(name,"power-error")) d.power_error=-EIO;
	if (strstr(name,"suspend")) d.suspending=true;
	if (strstr(name,"nested")) d.pm.active_count=2;
	if (strstr(name,"post-error")) d.fail_after_read=2;
	int initial=d.pm.active_count;
	if (kick) {
		d.hwaccess.active_kctx[0]=&c;
		assert(!kbase_jm_next_job(&d,0,2));
		assert(pulled==(d.error?0u:2u) && ran==pulled);
	} else if (soft) {
		int result=kbase_dump_cpu_gpu_time(&a);
		if (d.suspending && !d.error) {
			assert(result==1 && waiting==2 && !reads);
		} else if (d.error) {
			assert(!result && a.event_code==BASE_JD_EVENT_JOB_CANCELLED);
			assert(!waiting && !reads && !idles && !trace_active);
		} else {
			assert(!result && a.event_code==BASE_JD_EVENT_DONE);
			assert(reads==1 && idles==1 && !waiting && output.cycle_counter==42);
		}
		assert(d.pm.active_count==initial);
	} else if (!strcmp(name,"legacy-error")) {
		d.error=-EIO;
		assert(!kbase_pm_context_active_handle_suspend(&d,KBASE_PM_SUSPEND_HANDLER_NOT_POSSIBLE));
		assert(d.pm.active_count==initial+1);
		kbase_pm_context_idle(&d);
		assert(d.pm.active_count==initial);
	} else {
		int result=kbase_pm_context_active_handle_suspend_checked(&d,KBASE_PM_SUSPEND_HANDLER_DONT_INCREASE);
		if (d.error) {
			assert(result==-EIO && d.pm.active_count==initial);
			assert(!trace_active && !trace_idle && !idles);
			assert(wakes==(initial?0u:(powers?1u:0u)));
		} else if (d.suspending) {
			assert(result==1 && !d.pm.active_count && !powers && !idles);
		} else {
			assert(!result && d.pm.active_count==initial+1);
			kbase_pm_context_idle(&d);
			assert(d.pm.active_count==initial && idles==(initial?0u:1u));
		}
	}
	assert(!locks && !clocks);
	return 0;
}
