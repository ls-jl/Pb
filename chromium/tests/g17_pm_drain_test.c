/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual PM methods; kernel waits, timer/work joins and hardware are boundaries. */
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
typedef unsigned u32;
typedef struct { int value; } atomic_t;
struct mutex { unsigned held; };
typedef struct mutex spinlock_t;
struct wait_queue { unsigned initialized,wakes; };
struct work_struct { bool initialized,pending,running;unsigned joined;void (*function)(struct work_struct *); };
enum hrtimer_restart { HRTIMER_NORESTART,HRTIMER_RESTART };
struct hrtimer { bool initialized;unsigned joined;enum hrtimer_restart (*function)(struct hrtimer *); };
struct kbasep_pm_tick_timer_state {
	struct hrtimer timer;struct work_struct work;bool needed;
	unsigned remaining_ticks,configured_interval;void *wq;
};
enum kbase_shader_core_state { KBASE_SHADERS_OFF_CORESTACK_OFF,KBASE_SHADERS_WAIT_OFF_CORESTACK_ON,KBASE_SHADERS_RESET_WAIT };
struct kbase_pm_backend_data {
	bool gpu_powered,gpu_ready,poweroff_wait_in_progress,poweron_required,l2_desired;
	bool hwcnt_desired,hwcnt_disabled,gpu_clock_slow_down_wa,gpu_clock_slowed_down,gpu_clock_slow_down_desired;
	bool shaders_desired,reset_done;enum kbase_shader_core_state shaders_state;int l2_state;
	unsigned shaders_avail,gpu_cycle_counter_requests;
	struct wait_queue gpu_in_desired_state_wait,reset_done_wait,poweroff_wait;
	struct work_struct gpu_poweroff_wait_work,gpu_clock_control_work,hwcnt_disable_work;
	struct kbasep_pm_tick_timer_state shader_tick_timer;void *gpu_poweroff_wait_wq;
};
struct kbase_pm_device_data { struct mutex lock;int active_count;struct kbase_pm_backend_data backend; };
struct kbase_device {
	void *dev,*hwcnt_gpu_ctx;struct mutex hwaccess_lock;struct kbase_pm_device_data pm;
	struct { struct {
		atomic_t reset_gpu;bool pen_instrumentation_stopped,pen_pm_workers_drained;
		bool pen_reset_has_pm_ref,pen_reset_quiesced,pen_reset_ring_retired;
		bool pen_counter_pending,pen_counter_disabled;
		struct wait_queue reset_wait;struct work_struct reset_work;struct hrtimer reset_timer;void *reset_workq;
	} backend; } hwaccess;
	bool protected_mode_hwcnt_desired,protected_mode_hwcnt_disabled,poweroff_pending;
	struct work_struct protected_mode_hwcnt_disable_work;
};
#define KBASE_RESET_GPU_FAILED 5
#define KBASE_RESET_GPU_NOT_PENDING 0
#define KBASE_L2_OFF 0
#define KBASE_KTRACE_ADD(...) ((void)0)
#define KBASE_KTRACE_ADD_JM(...) ((void)0)
#define KBASE_EXPORT_TEST_API(...)
#define KBASE_DEBUG_ASSERT(x) assert(x)
#define THIS_MODULE ((void *)1)
#define PM_TIMEOUT_MS 5000
#define MALI_USE_CSF 0
#define KERNEL_VERSION(a,b,c) (((a)<<16)|((b)<<8)|(c))
#define LINUX_VERSION_CODE KERNEL_VERSION(5,10,160)
#define CLOCK_MONOTONIC 1
#define HRTIMER_MODE_REL 0
#define container_of(p,t,m) ((t *)((char *)(p)-offsetof(t,m)))
#define READ_ONCE(x) (x)
#define dev_info(...) ((void)0)
#define dev_dbg(...) ((void)0)
#define dev_err(...) ((void)0)
static unsigned warnings;
static bool warn_on(bool p) { if(p)++warnings;return p; }
#define WARN_ON(x) warn_on(x)
static int atomic_read(atomic_t *a) { return a->value; }
static void mutex_lock(struct mutex *m) { assert(!m->held++); }
static void mutex_unlock(struct mutex *m) { assert(m->held--==1); }
#define lockdep_assert_held(m) assert((m)->held==1)
#define spin_lock_irqsave(m,f) do { (f)=0;mutex_lock(m); } while(0)
#define spin_unlock_irqrestore(m,f) do { (void)(f);mutex_unlock(m); } while(0)
static void kbase_pm_lock(struct kbase_device *d) { mutex_lock(&d->pm.lock); }
static void kbase_pm_unlock(struct kbase_device *d) { mutex_unlock(&d->pm.lock); }
static int error_latch;
static unsigned waits,timeouts,policy_calls,clock_off_calls,clock_on_calls,slow_calls,normal_calls,slot_calls;
static unsigned forwarded,hwcnt_refs=2,hwcnt_puts,joins,timer_joins,queue_allocations;
static bool desired=true,late_error;
static bool terminal_join_phase;
static bool lose_stop_proof;
static long wait_result;
static struct kbase_device device;
static int pen_mali_pm_job_error(struct kbase_device *d) { (void)d;return error_latch; }
static unsigned long msecs_to_jiffies(unsigned n) { return n; }
#define wait_event_killable_timeout(q,p,t) ({ (void)(q);(void)(t);++waits; \
 if(late_error){error_latch=-EIO;}bool _ready=!!(p); \
 if(late_error){assert(_ready&&"failure_wait_still_blocked");}_ready?1L:wait_result; })
#define wait_event_timeout(q,p,t) wait_event_killable_timeout(q,p,t)
#define wait_event(q,p) do { (void)(q);++waits;if(late_error)error_latch=-EIO;assert(p); } while(0)
static void wake_up(struct wait_queue *q) { ++q->wakes; }
static void wake_up_all(struct wait_queue *q) { ++q->wakes; }
static bool kbase_pm_is_in_desired_state(struct kbase_device *d) { (void)d;return desired; }
static bool kbase_pm_is_in_desired_state_with_l2_powered(struct kbase_device *d) { (void)d;return desired; }
static bool kbase_pm_is_in_desired_state_nolock(struct kbase_device *d) { (void)d;return desired; }
static int kbase_pm_l2_update_state(struct kbase_device *d) { (void)d;++policy_calls;return 0; }
static int kbase_pm_shaders_update_state(struct kbase_device *d) { (void)d;++policy_calls;return 0; }
static void kbase_pm_trace_power_state(struct kbase_device *d) { (void)d; }
static void kbase_pm_timed_out(struct kbase_device *d) { (void)d;++timeouts; }
static bool kbase_pm_clock_off(struct kbase_device *d) { (void)d;++clock_off_calls;return true; }
static void kbase_pm_clock_on(struct kbase_device *d,bool reset) { (void)d;(void)reset;++clock_on_calls; }
static void kbase_flush_mmu_wqs(struct kbase_device *d) { (void)d; }
static void kbase_pm_update_cores_state_nolock(struct kbase_device *d) { (void)d;++policy_calls; }
static void kbase_backend_slot_update(struct kbase_device *d) { (void)d;++slot_calls; }
static void kbase_pm_l2_clock_slow(struct kbase_device *d) { (void)d;++slow_calls; }
static void kbase_pm_l2_clock_normalize(struct kbase_device *d) { (void)d;++normal_calls; }
static void hrtimer_forward_now(struct hrtimer *t,unsigned n) { (void)t;(void)n;++forwarded; }
static void hrtimer_cancel(struct hrtimer *t) { assert(t->initialized);++t->joined;++timer_joins; }
static bool cancel_work_sync(struct work_struct *w)
{
	assert(!device.pm.lock.held&&!device.hwaccess_lock.held&&w->initialized);
	if(terminal_join_phase)assert(!device.hwaccess.backend.pen_pm_workers_drained);
	if(w->running&&w->function)w->function(w);
	if(lose_stop_proof&&w==&device.pm.backend.gpu_poweroff_wait_work)device.pm.backend.gpu_powered=true;
	w->running=w->pending=false;++w->joined;++joins;return false;
}
static void kbase_hwcnt_context_disable(void *p) { (void)p;++hwcnt_refs; }
static void kbase_hwcnt_context_enable(void *p) { (void)p;assert(hwcnt_refs>2);--hwcnt_refs;++hwcnt_puts; }
static void kbase_pm_do_poweroff(struct kbase_device *d) { (void)d;++clock_off_calls; }
static void kbase_pm_wait_for_poweroff_work_complete(struct kbase_device *d) { (void)d; }
static void kbase_pm_state_machine_term(struct kbase_device *d) { (void)d; }
static void kbase_pm_policy_term(struct kbase_device *d) { (void)d; }
static void kbase_pm_ca_term(struct kbase_device *d) { (void)d; }
static void kbasep_pm_metrics_term(struct kbase_device *d) { (void)d; }
static void destroy_workqueue(void *p) { (void)p; }
static void init_waitqueue_head(struct wait_queue *q) { assert(!q->initialized++); }
static void *alloc_workqueue(const char *name,int flags,int max_active)
{ (void)name;(void)flags;(void)max_active;assert(device.hwaccess.backend.reset_wait.initialized==1);++queue_allocations;return &device; }
#define INIT_WORK(w,fn) do { (w)->initialized=true;(w)->function=(fn); } while(0)
static void pen_mali_counter_init(struct kbase_device *d) { (void)d; }
static void hrtimer_init(struct hrtimer *t,int clock,int mode) { (void)clock;(void)mode;t->initialized=true; }
static void kbasep_reset_timeout_worker(struct work_struct *w) { (void)w; }
static enum hrtimer_restart kbasep_reset_timer_callback(struct hrtimer *t) { (void)t;return HRTIMER_NORESTART; }
bool pen_mali_pm_is_drained(struct kbase_device *d);
#include "pm_drain_methods.inc"
#ifndef OLD_PM_DRAIN_CONTROL
#include "pm_drain_owner.inc"
#endif

static void setup(void)
{
	device.pm.backend.gpu_ready=true;
	device.pm.backend.shader_tick_timer.timer.initialized=true;
	device.pm.backend.shader_tick_timer.work.initialized=true;
	device.pm.backend.hwcnt_disable_work.initialized=true;
	device.pm.backend.gpu_poweroff_wait_work.initialized=true;
	device.protected_mode_hwcnt_disable_work.initialized=true;
	device.hwaccess.backend.reset_timer.initialized=true;
	device.pm.backend.hwcnt_disable_work.function=kbase_pm_hwcnt_disable_worker;
	device.pm.backend.gpu_poweroff_wait_work.function=kbase_pm_gpu_poweroff_wait_wq;
	device.protected_mode_hwcnt_disable_work.function=kbasep_protected_mode_hwcnt_disable_worker;
	device.pm.backend.gpu_clock_control_work.function=kbase_pm_gpu_clock_control_worker;
}
int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];setup();struct kbase_device *d=&device;
	if(!strcmp(name,"reset-init")) { assert(!kbase_reset_gpu_init(d)&&queue_allocations==1);return 0; }
	if(!strncmp(name,"wait-",5)) {
		bool l2=strstr(name,"l2")!=NULL;desired=false;
		if(strstr(name,"late"))late_error=true;
		else if(strstr(name,"failed"))error_latch=-EIO;
		else if(strstr(name,"signal"))wait_result=-EINTR;
		else if(strstr(name,"healthy"))desired=true;
		int result=l2?kbase_pm_wait_for_l2_powered(d):kbase_pm_wait_for_desired_state(d);
		if(error_latch)assert(result==-EIO&&!timeouts);
		else if(wait_result<0)assert(result==-EINTR&&!timeouts);
		else if(desired)assert(!result&&!timeouts);
		else assert(result==-ETIMEDOUT&&timeouts==1);
		return 0;
	}
	error_latch=-EIO;d->hwaccess.backend.reset_gpu.value=KBASE_RESET_GPU_FAILED;
	if(!strcmp(name,"policy")) {
		mutex_lock(&d->hwaccess_lock);kbase_pm_update_state(d);mutex_unlock(&d->hwaccess_lock);
		assert(!policy_calls);return 0;
	}
	if(!strcmp(name,"off-work")||!strcmp(name,"off-rearm")||!strcmp(name,"off-healthy")) {
		if(!strcmp(name,"off-healthy"))error_latch=0;
		d->pm.backend.poweroff_wait_in_progress=true;d->pm.backend.poweron_required=!strcmp(name,"off-rearm");
		kbase_pm_gpu_poweroff_wait_wq(&d->pm.backend.gpu_poweroff_wait_work);
		if(!strcmp(name,"off-healthy"))assert(clock_off_calls==1&&policy_calls&&!clock_on_calls&&!slot_calls);
		else assert(clock_off_calls==0&&!clock_on_calls&&!policy_calls&&!slot_calls);
		assert(!d->pm.backend.poweroff_wait_in_progress&&!d->pm.backend.poweron_required);return 0;
	}
	if(!strcmp(name,"clock-work")||!strcmp(name,"clock-healthy")) {
		if(!strcmp(name,"clock-healthy"))error_latch=0;
		d->pm.backend.gpu_clock_slow_down_desired=true;
		kbase_pm_gpu_clock_control_worker(&d->pm.backend.gpu_clock_control_work);
		assert(slow_calls==(!strcmp(name,"clock-healthy")?1u:0u)&&!normal_calls);
		if(error_latch)assert(!policy_calls);
		return 0;
	}
	if(!strcmp(name,"shader")||!strcmp(name,"shader-healthy")) {
		if(!strcmp(name,"shader-healthy"))error_latch=0;
		d->pm.backend.shader_tick_timer.needed=true;
		enum hrtimer_restart result=shader_tick_timer_callback(&d->pm.backend.shader_tick_timer.timer);
		if(error_latch)assert(result==HRTIMER_NORESTART&&!forwarded);
		else assert(result==HRTIMER_RESTART&&forwarded==1);
		return 0;
	}
#ifndef OLD_PM_DRAIN_CONTROL
	if(!strcmp(name,"wake")) {
		pen_mali_pm_wake_failed(d);assert(d->pm.backend.gpu_in_desired_state_wait.wakes==1);
		assert(d->pm.backend.reset_done_wait.wakes==1&&!d->pm.backend.reset_done);
		d->hwaccess.backend.reset_gpu.value=0;pen_mali_pm_wake_failed(d);
		assert(d->pm.backend.reset_done_wait.wakes==1);return 0;
	}
	d->hwaccess.backend.pen_reset_quiesced=true;d->hwaccess.backend.pen_reset_ring_retired=true;
	d->hwaccess.backend.pen_instrumentation_stopped=true;
	if(!strcmp(name,"healthy-halt")) {
		error_latch=0;d->hwaccess.backend.reset_gpu.value=0;d->hwaccess.backend.pen_pm_workers_drained=true;
		kbase_hwaccess_pm_halt(d);assert(clock_off_calls==1);return 0;
	}
	if(!strcmp(name,"unproven"))d->hwaccess.backend.pen_reset_quiesced=false;
	if(!strcmp(name,"counter-pending"))d->hwaccess.backend.pen_counter_pending=true;
	if(!strcmp(name,"counter-owned"))d->hwaccess.backend.pen_counter_disabled=true;
	if(!strcmp(name,"powered"))d->pm.backend.gpu_powered=true;
	if(!strcmp(name,"unproven")||!strcmp(name,"counter-pending")||!strcmp(name,"counter-owned")||!strcmp(name,"powered")) {
		assert(pen_mali_pm_drain(d)==-EINVAL&&!joins&&!timer_joins);return 0;
	}
	d->pm.backend.hwcnt_disabled=true;++hwcnt_refs; /* Normal PM's own disable. */
	if(!strcmp(name,"pm-running")) {
		d->pm.backend.hwcnt_disabled=false;--hwcnt_refs;d->pm.backend.hwcnt_disable_work.running=true;
	}
	if(!strcmp(name,"protected-owned")||!strcmp(name,"late-powered")) { d->protected_mode_hwcnt_disabled=true;++hwcnt_refs; }
	if(!strcmp(name,"protected-running"))d->protected_mode_hwcnt_disable_work.running=true;
	if(!strcmp(name,"poweroff-running"))d->pm.backend.gpu_poweroff_wait_work.running=true;
	if(!strcmp(name,"clock-enabled")) {
		d->pm.backend.gpu_clock_slow_down_wa=true;d->pm.backend.gpu_clock_control_work.initialized=true;
		d->pm.backend.gpu_clock_control_work.running=true;
	}
	d->pm.backend.poweroff_wait_in_progress=true;d->pm.backend.poweron_required=true;
	lose_stop_proof=!strcmp(name,"late-powered");terminal_join_phase=true;
	int result=pen_mali_pm_drain(d);terminal_join_phase=false;
	if(lose_stop_proof) {
		assert(result==-EIO&&!d->hwaccess.backend.pen_pm_workers_drained&&hwcnt_refs==4);
		return 0;
	}
	assert(!result);
	assert(pen_mali_pm_is_drained(d)&&d->hwaccess.backend.pen_pm_workers_drained);
	assert(!d->pm.backend.poweroff_wait_in_progress&&!d->pm.backend.poweron_required);
	assert(!d->protected_mode_hwcnt_disabled&&d->pm.backend.hwcnt_disabled&&hwcnt_refs==3);
	assert(joins==(d->pm.backend.gpu_clock_slow_down_wa?5u:4u)&&timer_joins==2);
	unsigned done=joins,put=hwcnt_puts;assert(!pen_mali_pm_drain(d)&&joins==done&&hwcnt_puts==put);
	kbase_hwaccess_pm_halt(d);assert(!clock_off_calls&&!policy_calls);
	kbase_hwaccess_pm_term(d);assert(hwcnt_refs==2&&!clock_on_calls);
	return 0;
#else
	assert(!"unknown control case");return 1;
#endif
}
