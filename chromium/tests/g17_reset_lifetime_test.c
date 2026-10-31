/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual reset worker/entry methods; hardware and kernel services are spies. */
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <errno.h>
typedef uint32_t u32;
typedef long long ktime_t;
typedef struct { int value; } atomic_t;
struct work_struct { int unused; };
struct hrtimer { int unused; };
struct mutex { unsigned held; };
struct kbasep_js_device_data { struct mutex runpool_mutex; };
struct kbase_device {
#ifdef PEN_RESET_FAULT_TEST
	atomic_t pen_reset_fault;
#endif
	void *dev, *hwcnt_gpu_ctx;
	unsigned hwaccess_lock, mmu_mask_change;
	struct mutex mmu_hw_mutex;
	struct { struct { atomic_t reset_gpu; struct work_struct reset_work;
		struct hrtimer reset_timer; int reset_wait; void *reset_workq;
		bool pen_reset_has_pm_ref, pen_reset_quiesced, pen_reset_ring_retired;
		bool pen_instrumentation_stopped, pen_pm_workers_drained; } backend; } hwaccess;
	struct { struct mutex lock; int resume_wait; struct { void *pm_current_policy;
		bool protected_entry_transition_override, gpu_powered; } backend;
#ifdef PEN_RESET_GLOBAL_TEST
		int active_count,zero_active_count_wait;
#endif
	} pm;
	struct kbasep_js_device_data js_data;
	struct { uint8_t num_job_slots; } gpu_props;
	bool irq_reset_flush, protected_mode, protected_mode_hwcnt_desired;
#ifdef PEN_RESET_GLOBAL_TEST
	bool pen_reset_retired, client_drained;
#endif
};
#ifdef PEN_RESET_FAULT_TEST
bool kbase_reset_gpu_test_fault(struct kbase_device *d);
#endif
#define container_of(p,t,f) ((t *)((char *)(p)-offsetof(t,f)))
#define KBASE_KTRACE_ADD_JM(...) ((void)0)
#define KBASE_CLEAN_CACHE_MAX_LOOPS 5
#define KBASE_PM_SUSPEND_HANDLER_DONT_REACTIVATE 1
#define KBASE_PM_CORE_L2 0
#define BASE_HW_ISSUE_TMIX_8463 1
#define RESET_FLAGS_HWC_UNRECOVERABLE_ERROR 1
#define RESET_TIMEOUT 500
#define KBASE_RESET_GPU_NOT_PENDING 0
#define KBASE_RESET_GPU_PREPARED 1
#define KBASE_RESET_GPU_COMMITTED 2
#define KBASE_RESET_GPU_HAPPENING 3
#define KBASE_RESET_GPU_SILENT 4
#define KBASE_RESET_GPU_FAILED 5
#define SLOT_RB_SIZE 4
#define THIS_MODULE ((void *)1)
#define dev_dbg(d,...) ((void)(d))
#define dev_err(d,...) ((void)(d))
#define dev_warn(d,...) ((void)(d))
#define WARN_ON(p) assert(!(p))
#define WARN(p,...) assert(!(p))
#define unlikely(p) (p)
#define lockdep_assert_held(p) ((void)(p))
#define spin_lock_irqsave(p,f) do { assert(!*(p));*(p)=1;(f)=0; } while(0)
#define spin_unlock_irqrestore(p,f) do { (void)(f);assert(*(p));*(p)=0; } while(0)
#define spin_lock(p) do { assert(!*(p));*(p)=1; } while(0)
#define spin_unlock(p) do { assert(*(p));*(p)=0; } while(0)
/* A false kernel wait predicate remains blocked; it is not reset success. */
#define wait_event(q,p) do { (void)(q);if (!(p)) return -EWOULDBLOCK; } while(0)
static unsigned module_refs,leases,release_calls,reset_calls,restores,hwcnt_enable,idles,disjoint,queued,aborts;
static bool module_going,dma_live=true,clear_override;
static int reset_result,active_result;
static unsigned phase;
#ifdef PEN_RESET_GLOBAL_TEST
#define noinline __attribute__((noinline))
static int pm_drain_result,client_drain_result,instrumentation_result;
static unsigned client_drains,clock_idles,retire_wakes;
static bool lose_pm_proof,lose_client_proof,lose_owned_count;
static struct kbase_device *retire_client;
#define smp_store_release(p,v) __atomic_store_n(p,v,__ATOMIC_RELEASE)
#define smp_load_acquire(p) __atomic_load_n(p,__ATOMIC_ACQUIRE)
#define KBASE_KTRACE_ADD(...) ((void)0)
#define KBASE_DEBUG_ASSERT assert
#endif
#ifdef PEN_RESET_COUNTER_TEST
static int counter_start_result,counter_initial_result,counter_join_result,counter_abort_result;
static unsigned counter_starts,counter_initial_waits,counter_final_waits,counter_aborts;
static bool counter_owned,counter_joined;
static int pen_mali_counter_start(struct kbase_device *d) {
	assert(!d->pm.lock.held && !d->hwaccess_lock);++counter_starts;counter_owned=true;return counter_start_result;
}
static int pen_mali_counter_wait(struct kbase_device *d) {
	assert(!d->pm.lock.held && !d->hwaccess_lock && counter_owned);
	if(phase==0){++counter_initial_waits;if(!counter_initial_result)counter_joined=true;return counter_initial_result;}
	assert(phase==6 && !dma_live && counter_aborts==1);++counter_final_waits;
	if(!counter_join_result)counter_joined=true;
	return counter_join_result;
}
static int kbase_instr_hwcnt_on_quiesced_error(struct kbase_device *d) {
	assert(d->hwaccess_lock && phase==6 && !dma_live && !d->pm.backend.gpu_powered);
	assert(d->hwaccess.backend.pen_reset_quiesced);++counter_aborts;return counter_abort_result;
}
#endif
#ifdef PEN_RESET_QUIESCE_TEST
static unsigned quiesce_calls;
static int quiesce_result;
static int pen_mali_pm_quiesce(struct kbase_device *d) {
	assert(!d->pm.lock.held && !d->hwaccess_lock && !d->mmu_hw_mutex.held && !d->js_data.runpool_mutex.held);
	assert(aborts && d->hwaccess.backend.reset_gpu.value==KBASE_RESET_GPU_FAILED);
	++quiesce_calls;
	if (!quiesce_result) { dma_live=false;phase=4; }
	return quiesce_result;
}
#endif
#ifdef PEN_RESET_RETIRE_TEST
static unsigned retire_calls;
static int retire_result;
static int kbase_backend_fail_quiesced_jobs(struct kbase_device *d,ktime_t *t) {
	(void)t;assert(!dma_live && d->pm.lock.held && d->hwaccess_lock);
#ifdef PEN_RESET_CONTEXT_TEST
	assert(phase==7);
#else
	assert(phase==6);
#endif
	assert(d->hwaccess.backend.pen_reset_quiesced && !d->hwaccess.backend.pen_reset_ring_retired);
	assert(!d->protected_mode_hwcnt_desired);
	++retire_calls;return retire_result;
}
#endif
#ifdef PEN_RESET_TERMINAL_TEST
static unsigned counter_returns;
static int counter_return_result;
static int pen_mali_counter_release_failed(struct kbase_device *d) {
	assert(phase==6 && counter_joined && counter_owned && !dma_live);
	assert(!d->pm.lock.held && !d->hwaccess_lock && d->hwaccess.backend.pen_reset_quiesced);
	++counter_returns;if(!counter_return_result)counter_owned=false;return counter_return_result;
}
#endif
#ifdef PEN_RESET_CONTEXT_TEST
static unsigned context_cancel_calls;
static int context_cancel_result;
static int pen_mali_context_cancel_all(struct kbase_device *d) {
	assert(!dma_live && phase==6 && !d->pm.lock.held && !d->hwaccess_lock);
	assert(d->hwaccess.backend.pen_reset_quiesced);++context_cancel_calls;
	if(!context_cancel_result){phase=7;}return context_cancel_result;
}
#endif
static int atomic_read(atomic_t *a) { return a->value; }
static void atomic_set(atomic_t *a,int v) { a->value=v; }
static int atomic_cmpxchg(atomic_t *a,int old,int next) { int seen=a->value;if (seen==old) a->value=next;return seen; }
static bool try_module_get(void *m) { assert(m==THIS_MODULE);if (module_going) return false;++module_refs;return true; }
static void module_put(void *m) { assert(m==THIS_MODULE && module_refs);--module_refs; }
static void mutex_lock(struct mutex *m) { assert(!m->held++); }
static void mutex_unlock(struct mutex *m) { assert(m->held--==1); }
static ktime_t ktime_get_raw(void) { return 1; }
static bool kbase_is_quick_reset_enabled(struct kbase_device *d) { (void)d;return true; }
static void kbase_hwcnt_context_disable(void *p) {
	(void)p;
#ifdef PEN_RESET_COUNTER_TEST
	assert(!counter_initial_result && "synchronous_counter_stall");
#endif
}
static void kbase_hwcnt_context_enable(void *p) { (void)p;++hwcnt_enable; }
#ifdef PEN_RESET_COUNTER_TEST
static void pen_mali_counter_enable(struct kbase_device *d) {
	assert(d->hwaccess_lock && counter_joined && counter_owned);counter_owned=false;
	kbase_hwcnt_context_enable(d->hwcnt_gpu_ctx);
}
#endif
static void hrtimer_cancel(struct hrtimer *t) { (void)t; }
static int kbase_pm_context_active_handle_suspend(struct kbase_device *d,int mode) {
	(void)d;(void)mode;if (active_result>0) return 1;++leases;
#ifdef PEN_RESET_GLOBAL_TEST
	d->pm.active_count++;
#endif
	return 0;
}
static int kbase_pm_context_active_handle_suspend_checked(struct kbase_device *d,int mode) {
	if (active_result<0) return active_result;
	return kbase_pm_context_active_handle_suspend(d,mode);
}
static void kbase_disjoint_state_up(struct kbase_device *d) { (void)d;++disjoint; }
static void kbase_disjoint_state_down(struct kbase_device *d) { (void)d;assert(disjoint);--disjoint; }
static void wake_up(int *p) { (void)p;
#ifdef PEN_RESET_GLOBAL_TEST
	if (retire_client && p==&retire_client->hwaccess.backend.reset_wait && retire_client->pen_reset_retired) {
		assert(!retire_client->pm.lock.held && !retire_client->hwaccess_lock && !dma_live);
		retire_wakes++;
	}
#endif
}
static void kbase_pm_reset_start_locked(struct kbase_device *d) { assert(d->hwaccess_lock && d->mmu_mask_change);phase=1; }
static void kbase_pm_disable_interrupts_nolock(struct kbase_device *d) { assert(d->hwaccess_lock); }
static void kbase_synchronize_irqs(struct kbase_device *d) {
	assert(!d->hwaccess_lock);
#ifdef PEN_RESET_QUIESCE_TEST
	if (phase==4) { assert(!dma_live && d->irq_reset_flush && !d->pm.backend.gpu_powered);phase=5;return; }
#endif
	assert(phase==1);phase=2;
}
static void kbase_flush_mmu_wqs(struct kbase_device *d) {
	(void)d;
#ifdef PEN_RESET_QUIESCE_TEST
	if (phase==5) { assert(!dma_live && !d->pm.lock.held);phase=6;return; }
#endif
	assert(phase==2);phase=3;
}
static bool kbase_hw_has_issue(struct kbase_device *d,int issue) { (void)d;(void)issue;return false; }
static unsigned kbase_pm_get_trans_cores(struct kbase_device *d,int type) { (void)d;(void)type;return 0; }
static void kbase_debug_dump_registers(struct kbase_device *d) { (void)d; }
static void kbase_backend_reset(struct kbase_device *d,ktime_t *t) {
	(void)t;assert(d->hwaccess_lock && d->pm.lock.held);
	assert(!dma_live);++release_calls;
}
static void kbase_pm_metrics_update(struct kbase_device *d,void *t) { (void)d;(void)t; }
static void kbase_instr_hwcnt_on_before_reset(struct kbase_device *d) { (void)d;assert(phase==3); }
static int kbase_pm_init_hw(struct kbase_device *d,unsigned flags) {
	(void)flags;assert(d->pm.lock.held && phase==3);++reset_calls;
#ifdef PEN_RESET_FAULT_TEST
	if (kbase_reset_gpu_test_fault(d)) return -EIO;
#endif
	if (!reset_result) dma_live=false;
	if (clear_override) d->pm.backend.protected_entry_transition_override=false;
	return reset_result;
}
static int pen_mali_pm_abort(struct kbase_device *d,int error) { (void)d;assert(error<0);++aborts;return error; }
static void kbase_ctx_sched_restore_all_as(struct kbase_device *d) { (void)d;assert(!dma_live);++restores; }
static void kbase_pm_enable_interrupts(struct kbase_device *d) { (void)d;assert(!dma_live); }
static void kbase_pm_reset_complete(struct kbase_device *d) { (void)d;assert(!dma_live); }
static void kbase_pm_update_cores_state(struct kbase_device *d) { (void)d; }
#ifdef PEN_RESET_PM_WAIT_TEST
static int pm_wait_result;
static unsigned pm_drains,pm_failed_wakes,context_drains;
static int context_drain_result;
static int kbase_pm_wait_for_desired_state(struct kbase_device *d) { (void)d;return pm_wait_result; }
#else
static void kbase_pm_wait_for_desired_state(struct kbase_device *d) { (void)d; }
#endif
static void kbase_js_sched_all(struct kbase_device *d) { (void)d;assert(!dma_live); }
static void kbase_backend_slot_update(struct kbase_device *d) { (void)d;assert(!dma_live); }
static void kbase_pm_context_idle(struct kbase_device *d) { (void)d;assert(leases);--leases;++idles;
#ifdef PEN_RESET_GLOBAL_TEST
	assert(d->pm.active_count>0); d->pm.active_count--;
#endif
}
static void kbase_instr_hwcnt_on_unrecoverable_error(struct kbase_device *d) { (void)d; }
static void kbase_job_slot_softstop(struct kbase_device *d,int slot,void *p) { (void)d;(void)slot;(void)p; }
static bool queue_work(void *q,struct work_struct *w) { (void)q;(void)w;++queued;return true; }
static unsigned kbase_backend_nr_atoms_on_slot(struct kbase_device *d,unsigned js) { (void)d;(void)js;return 2; }
#ifdef PEN_RESET_PM_WAIT_TEST
#define wake_up_all wake_up
static void pen_mali_privileged_wake_failed(struct kbase_device *d) { assert(d->hwaccess.backend.reset_gpu.value==KBASE_RESET_GPU_FAILED); }
static void pen_mali_pm_wake_failed(struct kbase_device *d) { assert(d->hwaccess.backend.reset_gpu.value==KBASE_RESET_GPU_FAILED);++pm_failed_wakes; }
static int pen_mali_instrumentation_stop(struct kbase_device *d)
{ assert(!counter_owned&&counter_joined&&!dma_live);
#ifdef PEN_RESET_GLOBAL_TEST
	if (instrumentation_result) return instrumentation_result;
#endif
	d->hwaccess.backend.pen_instrumentation_stopped=true;return 0; }
static int pen_mali_context_drain_all(struct kbase_device *d)
{ assert(d->hwaccess.backend.pen_reset_ring_retired&&!dma_live);++context_drains;return context_drain_result; }
static int pen_mali_pm_drain(struct kbase_device *d)
{ assert(context_drains&&!counter_owned&&!dma_live);++pm_drains;
#ifdef PEN_RESET_GLOBAL_TEST
	if (pm_drain_result) return pm_drain_result;
#endif
	d->hwaccess.backend.pen_pm_workers_drained=true;return 0; }
#endif
#ifdef PEN_RESET_GLOBAL_TEST
static int kbase_devfreq_drain(struct kbase_device *d) {
	assert(d->hwaccess.backend.pen_pm_workers_drained && !d->pm.lock.held && !d->hwaccess_lock);
	++client_drains; if (client_drain_result) return client_drain_result; d->client_drained=true;
	if (lose_owned_count) d->pm.active_count=0;
	return 0;
}
static bool kbase_devfreq_is_drained(struct kbase_device *d) { return d->client_drained && !lose_client_proof; }
static bool pen_mali_pm_is_drained(struct kbase_device *d) { return d->hwaccess.backend.pen_pm_workers_drained && !lose_pm_proof; }
static void kbase_clk_rate_trace_manager_gpu_idle(struct kbase_device *d) {
	assert(d->pm.lock.held && !d->hwaccess_lock && !dma_live && d->pm.active_count==0);
	assert(d->js_data.runpool_mutex.held);
	assert(!d->pen_reset_retired); clock_idles++;
}
#ifdef PEN_RESET_FAULT_TEST
static int pm_error;
static int pen_mali_pm_error(struct kbase_device *d) { (void)d;return pm_error; }
#else
static int pen_mali_pm_error(struct kbase_device *d) { (void)d; return -EIO; }
#endif
#endif
#include "g17_reset_methods.inc"

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];
	struct kbase_device d={.gpu_props.num_job_slots=3};d.pm.backend.pm_current_policy=&d;
	if (!strcmp(name,"init-fails")) reset_result=-EIO;
	if (!strcmp(name,"power-fails")) active_result=-EIO;
	if (!strcmp(name,"suspended")) active_result=1;
	if (!strcmp(name,"override")) { d.pm.backend.protected_entry_transition_override=true;clear_override=true; }
	if (!strcmp(name,"module-going") || !strcmp(name,"silent-module-going")) module_going=true;
	if (!strcmp(name,"busy") || !strcmp(name,"silent-busy")) atomic_set(&d.hwaccess.backend.reset_gpu,KBASE_RESET_GPU_HAPPENING);
	bool silent=!strncmp(name,"silent-",7);
	if (silent) {
		int result=kbase_reset_gpu_silent(&d);
		if (module_going) { assert(result==-ENODEV && !module_refs && !queued);return 0; }
		if (!strcmp(name,"silent-busy")) { assert(result==-EAGAIN && !module_refs && !queued);return 0; }
		assert(!result && queued==1);
	} else {
		bool prepared=kbase_prepare_to_reset_gpu_locked(&d,0);
		if (module_going || !strcmp(name,"busy")) { assert(!prepared && !module_refs && !disjoint);return 0; }
		assert(prepared);atomic_set(&d.hwaccess.backend.reset_gpu,KBASE_RESET_GPU_HAPPENING);
	}
#ifndef OLD_CONTROL
	assert(module_refs==1);
#endif
	kbasep_reset_timeout_worker(&d.hwaccess.backend.reset_work);
	assert(!d.pm.lock.held && !d.mmu_hw_mutex.held && !d.js_data.runpool_mutex.held && !d.hwaccess_lock && !d.mmu_mask_change);
	if (reset_result || active_result<0) {
		assert(!release_calls && !restores && !idles && !hwcnt_enable);
		assert(dma_live && module_refs==1 && leases==(active_result<0?0u:1u));
		assert(aborts==1 && atomic_read(&d.hwaccess.backend.reset_gpu)==KBASE_RESET_GPU_FAILED);
		assert(d.hwaccess.backend.pen_reset_has_pm_ref==(active_result>=0));
		assert(!kbase_backend_slot_free(&d,0));
		assert(kbase_reset_gpu_wait(&d)==-EWOULDBLOCK);
	} else {
		assert(!module_refs && !leases && !aborts && !disjoint);
		assert(!d.hwaccess.backend.pen_reset_has_pm_ref);
		assert(atomic_read(&d.hwaccess.backend.reset_gpu)==KBASE_RESET_GPU_NOT_PENDING);
		assert(release_calls==(active_result>0 || clear_override?0u:1u));
		assert(restores==(active_result>0?0u:1u));
		assert(!kbase_reset_gpu_wait(&d));
	}
	return 0;
}
