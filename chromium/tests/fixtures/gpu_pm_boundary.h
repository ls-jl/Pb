// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
#ifndef PEN_MALI_PM_BOUNDARY_H
#define PEN_MALI_PM_BOUNDARY_H
#include "gpu_opps_boundary.h"
#include "pen_gpu_opps.h"
#include "pen_mali_pm.h"
#define READ_ONCE(p) __atomic_load_n(&(p),__ATOMIC_ACQUIRE)
#define WRITE_ONCE(p,v) __atomic_store_n(&(p),(v),__ATOMIC_RELEASE)
#define cmpxchg(p,old,value) __sync_val_compare_and_swap((p),(old),(value))
#define min(a,b) ((a)<(b)?(a):(b))
#define max(a,b) ((a)>(b)?(a):(b))
#define EHOSTDOWN 112
#define EUCLEAN 117
#define D(...) do { if (0) printf(__VA_ARGS__); } while (0)
#define E(...) do { if (0) printf(__VA_ARGS__); } while (0)
#define RPM_GET_PUT 4
#define RPM_ACTIVE 0
#define RPM_SUSPENDED 1
#define DEVFREQ_FLAG_LEAST_UPPER_BOUND 1
struct wake_lock { unsigned held; };
struct delayed_work { int unused; };
struct rk_context {
	struct mutex lock, pen_target_lock;
	struct pen_gpu_domain *pen_domain;
	struct pen_gpu_opps *pen_policy;
	bool pen_bound, pen_closing, pen_wake_held, pen_system_resume;
	bool is_powered, pm_ref_held;
	bool pen_runtime_disabled;
	int pen_error;
	struct wake_lock wake_lock;
	struct delayed_work work;
};
struct kbase_device {
	struct device *dev;
	struct rk_context *platform_context;
	unsigned long current_nominal_freq, current_freqs[4], current_voltages[4];
#ifdef PEN_PM_RETIRED_TEST
	bool pen_reset_retired;
	struct { struct { atomic_t reset_gpu; } backend; } hwaccess;
	struct { struct { bool gpu_powered; } backend; } pm;
#endif
};
static struct rk_context *get_rk_context(const struct kbase_device *kbdev)
{ return kbdev->platform_context; }
static void check_locked(struct mutex *lock)
{ assert(pthread_mutex_trylock(&lock->native)==EBUSY); }
#define lockdep_assert_held(lock) check_locked(lock)
static unsigned wake_acquired, wake_returned;
static void wake_lock(struct wake_lock *lock)
{ assert(!lock->held); ++lock->held; ++wake_acquired; }
static void wake_unlock(struct wake_lock *lock)
{ assert(lock->held==1); --lock->held; ++wake_returned; }
static struct device *accepted_device;
static struct kbase_device *accepted_kbdev;
static struct pen_gpu_domain *accepted_domain;
static struct pen_gpu_opps *accepted_policy;
static bool missing_context;
static bool thermal_during_recommend;
#ifdef PEN_PM_RETIRED_TEST
#define KBASE_RESET_GPU_FAILED 5
static bool pm_cleanup_observe;
static unsigned pm_retirement_acquires,pm_reset_reads,pm_powered_reads,pm_cleanup_calls;
static bool boundary_retirement_acquire(const bool *value)
{
	if (pm_cleanup_observe) {
		assert(value==&accepted_kbdev->pen_reset_retired);
		assert(!pm_reset_reads && !pm_powered_reads);
		++pm_retirement_acquires;
	}
	return __atomic_load_n(value,__ATOMIC_ACQUIRE);
}
#undef smp_load_acquire
#define smp_load_acquire(p) boundary_retirement_acquire(p)
static int atomic_read(const atomic_t *value)
{
	if (pm_cleanup_observe) {
		assert(value==&accepted_kbdev->hwaccess.backend.reset_gpu);
		assert(pm_retirement_acquires==1 && !pm_powered_reads);
		++pm_reset_reads;
	}
	return __atomic_load_n(&value->counter,__ATOMIC_RELAXED);
}
static void boundary_pm_read(const void *address)
{
	if (pm_cleanup_observe && address==&accepted_kbdev->pm.backend.gpu_powered) {
		assert(pm_retirement_acquires==1 && pm_reset_reads==1);
		++pm_powered_reads;
	}
}
#undef READ_ONCE
#define READ_ONCE(p) (boundary_pm_read(&(p)),__atomic_load_n(&(p),__ATOMIC_ACQUIRE))
static int boundary_domain_power_off(struct pen_gpu_domain *domain)
{
	if (pm_cleanup_observe) {
		struct rk_context *p=accepted_kbdev->platform_context;
		assert(domain==accepted_domain);
		check_locked(&p->lock);
		check_locked(&p->pen_target_lock);
		assert(pm_retirement_acquires==1 && pm_reset_reads==1 && pm_powered_reads==1);
		++pm_cleanup_calls;
	}
	return pen_gpu_domain_power_off(domain);
}
#define pen_gpu_domain_power_off(domain) boundary_domain_power_off(domain)
#endif
#ifdef PEN_GPU_STOCK_FATAL_QUIESCE
static unsigned pm_cancel_calls,pm_barrier_calls,pm_disable_calls;
static bool fatal_leave_domain_on;
#endif
#if defined(PEN_MALI_WIRING) || defined(PEN_LEGACY_CALLBACK) || defined(PEN_GPU_STOCK_FATAL_QUIESCE)
static bool cancel_delayed_work_sync(struct delayed_work *work)
{
	assert(work==&accepted_kbdev->platform_context->work);
#ifdef PEN_GPU_STOCK_FATAL_QUIESCE
	struct rk_context *p=accepted_kbdev->platform_context;
	assert(!pthread_mutex_trylock(&p->lock.native));pthread_mutex_unlock(&p->lock.native);
	assert(!pthread_mutex_trylock(&p->pen_target_lock.native));pthread_mutex_unlock(&p->pen_target_lock.native);
	++pm_cancel_calls;
#endif
	return false;
}
#endif
int kbase_pen_power_context(struct kbase_device *kbdev,struct pen_gpu_domain **domain,struct pen_gpu_opps **policy)
{
	if (missing_context || !kbdev || kbdev->dev!=accepted_device) return -ENODEV;
	*domain=accepted_domain; *policy=accepted_policy; return 0;
}
static struct dev_pm_opp *pm_find_opp(struct device *dev,unsigned long *hz,bool floor)
{
	assert(dev==accepted_device);
	struct dev_pm_opp *chosen=NULL;
	for (unsigned i=0;i<core.count;++i) {
		struct dev_pm_opp *opp=&core.rows[i];
		if (!opp->refs || !opp->available || (floor?opp->hz>*hz:opp->hz<*hz)) continue;
		if (!chosen || (floor?opp->hz>chosen->hz:opp->hz<chosen->hz)) chosen=opp;
	}
	if (!chosen) return ERR_PTR(-ERANGE);
	if (thermal_during_recommend) {
		struct pen_gpu_opp_snapshot snapshot;
		thermal_during_recommend=false;
		assert(!pen_gpu_opps_temperature(accepted_policy,accepted_domain,80000,&snapshot));
	}
	*hz=chosen->hz; ++chosen->refs; return chosen;
}
static struct dev_pm_opp *dev_pm_opp_find_freq_floor(struct device *dev,unsigned long *hz)
{ return pm_find_opp(dev,hz,true); }
#ifdef PEN_STOCK_INLINE_PM
static struct dev_pm_opp *dev_pm_opp_find_freq_ceil(struct device *dev,unsigned long *hz)
{ return pm_find_opp(dev,hz,false); }
#else
static struct dev_pm_opp *devfreq_recommended_opp(struct device *dev,unsigned long *hz,u32 flags)
{
	struct dev_pm_opp *opp=pm_find_opp(dev,hz,flags&DEVFREQ_FLAG_LEAST_UPPER_BOUND);
	return IS_ERR(opp)?pm_find_opp(dev,hz,!(flags&DEVFREQ_FLAG_LEAST_UPPER_BOUND)):opp;
}
#endif
static void atomic_inc(atomic_t *value) { __atomic_add_fetch(&value->counter,1,__ATOMIC_RELAXED); }
static bool atomic_add_unless(atomic_t *value,int add,int unless)
{
	int old=__atomic_load_n(&value->counter,__ATOMIC_RELAXED);
	do {
		if (old==unless) return false;
	} while (!__atomic_compare_exchange_n(&value->counter,&old,old+add,false,__ATOMIC_RELAXED,__ATOMIC_RELAXED));
	return true;
}
static int resume_result, suspend_result;
static unsigned resume_calls, suspend_calls;
static bool target_during_resume, target_during_suspend, drift_during_resume;
static unsigned long callback_target=600000000;
static void *pm_worker_target(void *unused)
{
	(void)unused; unsigned long hz=callback_target;
	assert(!pen_mali_pm_target(accepted_kbdev,&hz,0)); return NULL;
}
static void pm_may_flush_devfreq(bool run)
{
	struct rk_context *platform=accepted_kbdev->platform_context;
	assert(!pthread_mutex_trylock(&platform->pen_target_lock.native));
	assert(!pthread_mutex_unlock(&platform->pen_target_lock.native));
	if (run) {
		pthread_t thread; assert(!pthread_create(&thread,NULL,pm_worker_target,NULL));
		assert(!pthread_join(thread,NULL));
	}
}
static int __pm_runtime_resume(struct device *dev,int flags)
{
	assert(dev==accepted_device && flags==RPM_GET_PUT); ++resume_calls;
	atomic_inc(&dev->power.usage_count); record('R',0,dev->power.usage_count.counter);
	struct pen_gpu_domain_status status;
	assert(!pen_gpu_domain_get_status(accepted_domain,&status) && status.state==PEN_GPU_DOMAIN_PREPARED);
	assert(status.active_clocks==4 && dev->source->held==1);
	pm_may_flush_devfreq(target_during_resume);
	if (drift_during_resume) clocks[0].rate=700000000;
	if (resume_result>=0) dev->power.runtime_status=RPM_ACTIVE;
	return resume_result;
}
static int __pm_runtime_suspend(struct device *dev,int flags)
{
#ifdef PEN_GPU_STOCK_FATAL_QUIESCE
	if (accepted_kbdev->platform_context->pen_error) {
		assert(dev==accepted_device && (flags==RPM_GET_PUT || !flags));++suspend_calls;
		if (flags==RPM_GET_PUT) { assert(dev->power.usage_count.counter>0);--dev->power.usage_count.counter; }
		pm_may_flush_devfreq(false);
		if (suspend_result<0) return suspend_result;
		if (dev->power.usage_count.counter) return -EAGAIN;
		dev->power.runtime_status=RPM_SUSPENDED;
		if (!fatal_leave_domain_on) pmu_off=true;
		return 0;
	}
#endif
	assert(dev==accepted_device && flags==RPM_GET_PUT); ++suspend_calls;
	assert(dev->power.usage_count.counter>0); --dev->power.usage_count.counter;
	record('S',0,dev->power.usage_count.counter);
	struct pen_gpu_domain_status status;
	assert(!pen_gpu_domain_get_status(accepted_domain,&status) && status.state==PEN_GPU_DOMAIN_PREPARED);
	assert(status.applied_hz==200000000 && dev->source->held==1);
	pm_may_flush_devfreq(target_during_suspend);
	if (!suspend_result && !dev->power.usage_count.counter) dev->power.runtime_status=RPM_SUSPENDED;
	return suspend_result;
}
#ifdef PEN_STOCK_INLINE_PM
#include "stock_pm_inline.inc"
#else
static inline bool pm_runtime_enabled(struct device *dev) { return !dev->power.disable_depth; }
static inline bool pm_runtime_active(struct device *dev) { return dev->power.runtime_status==RPM_ACTIVE || dev->power.disable_depth; }
static inline bool pm_runtime_status_suspended(struct device *dev) { return dev->power.runtime_status==RPM_SUSPENDED; }
static inline void pm_runtime_get_noresume(struct device *dev) { atomic_inc(&dev->power.usage_count); }
static inline void pm_runtime_put_noidle(struct device *dev) { atomic_add_unless(&dev->power.usage_count,-1,0); }
static inline int pm_runtime_get_sync(struct device *dev) { return __pm_runtime_resume(dev,RPM_GET_PUT); }
static inline int pm_runtime_put_sync_suspend(struct device *dev) { return __pm_runtime_suspend(dev,RPM_GET_PUT); }
#ifdef PEN_GPU_STOCK_FATAL_QUIESCE
static inline int pm_runtime_suspend(struct device *dev) { return __pm_runtime_suspend(dev,0); }
#endif
#endif
#ifdef PEN_GPU_STOCK_FATAL_QUIESCE
static int pm_runtime_barrier(struct device *dev)
{
	assert(dev==accepted_device);
	struct rk_context *p=accepted_kbdev->platform_context;
	assert(!pthread_mutex_trylock(&p->lock.native));pthread_mutex_unlock(&p->lock.native);
	assert(!pthread_mutex_trylock(&p->pen_target_lock.native));pthread_mutex_unlock(&p->pen_target_lock.native);
	++pm_barrier_calls;return 0;
}
static void pm_runtime_disable(struct device *dev)
{ assert(dev==accepted_device);++dev->power.disable_depth;++pm_disable_calls; }
#endif
#ifdef PEN_LEGACY_CALLBACK
struct kbase_rk_monitor_guard { unsigned unused; };
static int rk_pm_enable_regulator(struct kbase_device *kbdev,unsigned long *acquired)
{ assert(kbdev==accepted_kbdev); *acquired=0; return 0; }
static int rk_pm_disable_regulator_mask(struct kbase_device *kbdev,unsigned long mask)
{ assert(kbdev==accepted_kbdev && !mask); return 0; }
static int rk_pm_enable_clk(struct kbase_device *kbdev)
{ assert(kbdev==accepted_kbdev); return 0; }
static void rk_pm_disable_clk(struct kbase_device *kbdev) { assert(kbdev==accepted_kbdev); }
static void kbase_platform_rk_monitor_lock(struct kbase_device *kbdev,struct kbase_rk_monitor_guard *guard)
{ assert(kbdev==accepted_kbdev && guard); }
static void kbase_platform_rk_monitor_unlock(struct kbase_rk_monitor_guard *guard) { assert(guard); }
#endif
#endif
