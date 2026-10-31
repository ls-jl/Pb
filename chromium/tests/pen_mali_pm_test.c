/* SPDX-License-Identifier: GPL-2.0-only */
#define PEN_MALI_PM_BOUNDARY 1
typedef struct { int counter; } atomic_t;
#define main policy_fixture_main
#include "gpu_opps_test.c"
#undef main
#include "gpu_pm_boundary.h"
#include "../driver-overlays/pen_mali_pm.c"
#if defined(PEN_MALI_WIRING) || defined(PEN_LEGACY_CALLBACK)
#include "real_mali_callbacks.inc"
#endif

static int turn_on(struct kbase_device *kbdev)
{
#if defined(PEN_MALI_WIRING) || defined(PEN_LEGACY_CALLBACK)
	return rk_pm_callback_power_on(kbdev);
#else
	struct rk_context *platform=kbdev->platform_context;
	mutex_lock(&platform->lock);
	int result=pen_mali_pm_power_on_locked(kbdev);
	mutex_unlock(&platform->lock); return result;
#endif
}
static int turn_off(struct kbase_device *kbdev)
{
	struct rk_context *platform=kbdev->platform_context;
	mutex_lock(&platform->lock);
#ifdef PEN_MALI_WIRING
	rk_pm_power_off_locked(kbdev,platform);
	int result=platform->pen_error;
#else
	int result=pen_mali_pm_power_off_locked(kbdev);
#endif
	mutex_unlock(&platform->lock); return result;
}
static void drain(struct kbase_device *kbdev)
{
	struct rk_context *platform=kbdev->platform_context;
	WRITE_ONCE(platform->pen_closing,true);
	kbdev->dev->power.disable_depth=1;
	mutex_lock(&platform->lock);
	(void)pen_mali_pm_after_disable_locked(kbdev);
	mutex_unlock(&platform->lock);
	assert(!platform->pm_ref_held && !platform->pen_wake_held && !platform->wake_lock.held);
	mutex_destroy(&platform->pen_target_lock);
	mutex_destroy(&platform->lock);
}

#ifndef PEN_PM_TEST_MAIN
#define PEN_PM_TEST_MAIN main
#endif
int PEN_PM_TEST_MAIN(int argc,char **argv)
{
	assert(argc==2); const char *scenario=argv[1]; setup(5);
	if (!strcmp(scenario,"thermal-cap") || !strcmp(scenario,"raced-thermal-cap")) {
		add_property("rockchip,high-temp",&high,4); add_property("rockchip,high-temp-max-freq",&hot_khz,4);
	}
	struct regulator backing={.voltage=825000};
	struct device dev={.of_node=&gpu,.source=&backing,.references=1};
	dev.power.runtime_status=RPM_SUSPENDED;
	struct rk_context platform={0}; mutex_init(&platform.lock);
	struct kbase_device kbdev={.dev=&dev,.platform_context=&platform};
	accepted_device=&dev; accepted_kbdev=&kbdev;
	accepted_policy=pen_gpu_opps_get(&dev); assert(!IS_ERR(accepted_policy));
	struct pen_gpu_opp_snapshot snapshot;
	assert(!pen_gpu_opps_snapshot(accepted_policy,&snapshot));
	accepted_domain=pen_gpu_domain_get(&dev,snapshot.opps,snapshot.count,300000000,snapshot.voltage_floor);
	assert(!IS_ERR(accepted_domain));
	if (!strcmp(scenario,"unprepared")) {
		assert(pen_mali_pm_bind(&kbdev)==-EINVAL);
		assert(!pen_gpu_domain_put(&accepted_domain)); assert(!pen_gpu_opps_put(&accepted_policy));
		mutex_destroy(&platform.lock); check_closed(&dev); return 0;
	}
	assert(!pen_gpu_domain_prepare(accepted_domain));
	if (!strcmp(scenario,"missing-context")) {
		missing_context=true; assert(pen_mali_pm_bind(&kbdev)==-ENODEV);
		assert(!platform.pen_bound);
		assert(!pen_gpu_domain_power_off(accepted_domain)); assert(!pen_gpu_domain_put(&accepted_domain));
		assert(!pen_gpu_opps_put(&accepted_policy)); mutex_destroy(&platform.lock); check_closed(&dev); return 0;
	}
	assert(!pen_mali_pm_bind(&kbdev));
	assert(pen_mali_pm_bind(&kbdev)==-EINVAL);
	assert(!pen_mali_pm_error(&kbdev));
	if (!strcmp(scenario,"disabled-not-resuming")) {
		dev.power.disable_depth=1;
		assert(pm_runtime_active(&dev)); /* Real helper says active even while suspended. */
		unsigned calls=operation_count;
		assert(turn_on(&kbdev)==-EHOSTDOWN && !resume_calls && operation_count==calls);
		drain(&kbdev);
		assert(!pen_gpu_domain_power_off(accepted_domain)); assert(!pen_gpu_domain_put(&accepted_domain));
		assert(!pen_gpu_opps_put(&accepted_policy)); check_closed(&dev); return 0;
	}
	if (!strcmp(scenario,"already-active")) resume_result=1;
	else if (!strcmp(scenario,"resume-fails")) resume_result=-EIO;
	else if (!strcmp(scenario,"activate-fails")) rate_write_error=true;
	else if (!strcmp(scenario,"resume-clock-drift")) drift_during_resume=true;
	else if (!strcmp(scenario,"resume-flushes-target")) target_during_resume=true;
	else if (!strcmp(scenario,"suspend-flushes-target")) target_during_suspend=true;
	else if (!strcmp(scenario,"foreign-pm-ref")) dev.power.usage_count.counter=7;
	else if (!strcmp(scenario,"system-resume")) {
		dev.power.disable_depth=1;
		assert(!pen_mali_pm_system_resume(&kbdev,true));
	}
	int baseline=dev.power.usage_count.counter;
	int on=turn_on(&kbdev);
	struct pen_gpu_domain_status status;
	assert(!pen_gpu_domain_get_status(accepted_domain,&status));
#ifdef PEN_LEGACY_CALLBACK
	assert(status.state==PEN_GPU_DOMAIN_ACTIVE);
#endif
	if (resume_result<0 || rate_write_error || drift_during_resume) {
		assert(on<0 && status.state==PEN_GPU_DOMAIN_UNKNOWN && platform.pen_error);
		unsigned calls=operation_count;
		assert(turn_on(&kbdev)<0 && turn_off(&kbdev)<0 && calls==operation_count);
		drain(&kbdev);
		assert(dev.power.usage_count.counter==baseline);
		assert(pen_gpu_domain_put(&accepted_domain)<0 && !accepted_domain);
		assert(!pen_gpu_opps_put(&accepted_policy));
		assert(pen_gpu_domains_count==1 && module_refs==2 && backing.held==1); return 0;
	}
	assert(on==(!strcmp(scenario,"already-active")?0:1));
	assert(status.state==PEN_GPU_DOMAIN_ACTIVE && platform.is_powered && platform.pm_ref_held);
	assert(dev.power.usage_count.counter==baseline+1 && wake_acquired==1);
	assert(status.applied_hz==kbdev.current_nominal_freq && (rate_writes || target_during_resume));
	assert(!turn_on(&kbdev) && dev.power.usage_count.counter==baseline+1 && wake_acquired==1);
	if (!strcmp(scenario,"external-domain-failure")) {
		assert(!platform.pen_error && pen_gpu_domain_abort(accepted_domain,-EIO)==-EIO);
		unsigned calls=operation_count; unsigned long hz=700000000;
		assert(turn_on(&kbdev)==-EIO && platform.pen_error==-EIO);
		assert(pen_mali_pm_target(&kbdev,&hz,0)==-EIO && calls==operation_count);
		drain(&kbdev); assert(dev.power.usage_count.counter==baseline);
		assert(pen_gpu_domain_put(&accepted_domain)<0 && !pen_gpu_opps_put(&accepted_policy));
		assert(module_refs==2 && pen_gpu_domains_count==1); return 0;
	}
	if (!strcmp(scenario,"thermal-cap")) {
		assert(!pen_gpu_opps_temperature(accepted_policy,accepted_domain,80000,&snapshot));
		unsigned long hz=700000000;
		assert(!pen_mali_pm_target(&kbdev,&hz,0) && hz==500000000 && kbdev.current_nominal_freq==hz);
	}
	if (!strcmp(scenario,"raced-thermal-cap")) {
		/* Temperature changes after the PM caller copied its old policy snapshot. */
		thermal_during_recommend=true;
		unsigned long hz=700000000;
		assert(!pen_mali_pm_target(&kbdev,&hz,0) && !thermal_during_recommend);
		assert(hz==500000000 && kbdev.current_nominal_freq==hz && clocks[0].rate==hz);
	}
	if (!strcmp(scenario,"target-fails")) {
		unsigned long hz=700000000; rate_write_error=true;
		assert(pen_mali_pm_target(&kbdev,&hz,0)==-EIO);
		drain(&kbdev);
		assert(dev.power.usage_count.counter==baseline);
		assert(pen_gpu_domain_put(&accepted_domain)<0); assert(!pen_gpu_opps_put(&accepted_policy));
		assert(pen_gpu_domains_count==1 && module_refs==2); return 0;
	}
	if (!strcmp(scenario,"explicit-abort")) {
		unsigned changes=operation_count;
		assert(pen_mali_pm_abort(&kbdev,-EIO)==-EIO);
		assert(pen_mali_pm_abort(&kbdev,-EINVAL)==-EIO);
		assert(pen_mali_pm_error(&kbdev)==-EIO && changes==operation_count);
		assert(pen_mali_pm_abort(NULL,-EIO)==-ENODEV);
		drain(&kbdev);
		assert(pen_gpu_domain_put(&accepted_domain)<0 && !pen_gpu_opps_put(&accepted_policy));
		assert(pen_gpu_domains_count==1 && module_refs==2); return 0;
	}
	if (!strcmp(scenario,"suspend-fails")) suspend_result=-EIO;
	bool deferred=!strcmp(scenario,"suspend-domain-on") || !strcmp(scenario,"suspend-domain-unstable");
	if (!strcmp(scenario,"suspend-domain-on")) pmu_off=false;
	if (!strcmp(scenario,"suspend-domain-unstable")) pmu_error=-EAGAIN;
	if (!strcmp(scenario,"suspend-domain-read-error")) pmu_error=-EIO;
	int off=turn_off(&kbdev);
	if (suspend_result || pmu_error==-EIO) {
		assert(off==-EIO && !platform.pm_ref_held && dev.power.usage_count.counter==baseline);
		drain(&kbdev);
		assert(pen_gpu_domain_put(&accepted_domain)<0); assert(!pen_gpu_opps_put(&accepted_policy));
		assert(pen_gpu_domains_count==1 && module_refs==2 && backing.held==1); return 0;
	}
	assert(!off && !platform.is_powered && !platform.pm_ref_held && wake_returned==1);
	assert(dev.power.usage_count.counter==baseline && !turn_off(&kbdev));
	assert(!pen_gpu_domain_get_status(accepted_domain,&status));
	assert(status.state==(baseline || deferred || !strcmp(scenario,"system-resume")?PEN_GPU_DOMAIN_PREPARED:PEN_GPU_DOMAIN_OFF));
	if (deferred) {
		assert(!platform.pen_error && status.active_clocks==4 && backing.held==1);
		assert(kbdev.current_freqs[0]==PEN_GPU_DOMAIN_STANDBY_HZ);
		assert(turn_on(&kbdev)==1 && !platform.pen_error);
		pmu_error=0; pmu_off=true;
		assert(!turn_off(&kbdev));
	}
	if (!strcmp(scenario,"system-suspend-prepares")) {
		dev.power.disable_depth=1;
		mutex_lock(&platform.lock);
		assert(!pen_mali_pm_prepare_system_suspend_locked(&kbdev));
		mutex_unlock(&platform.lock);
		assert(!pen_gpu_domain_get_status(accepted_domain,&status) && status.state==PEN_GPU_DOMAIN_PREPARED);
		assert(backing.held==1 && !platform.pm_ref_held);
		assert(!pen_mali_pm_system_resume(&kbdev,true));
		assert(turn_on(&kbdev)==1 && !turn_off(&kbdev));
		assert(!pen_mali_pm_system_resume(&kbdev,false));
	}
	if (!strcmp(scenario,"system-resume")) assert(!pen_mali_pm_system_resume(&kbdev,false));
	if (!strcmp(scenario,"cached-target")) {
		unsigned long hz=700000000; unsigned changes=operation_count;
		assert(!pen_mali_pm_target(&kbdev,&hz,0) && kbdev.current_nominal_freq==hz && changes==operation_count);
		resume_result=1;
		assert(!turn_on(&kbdev));
		assert(!pen_gpu_domain_get_status(accepted_domain,&status) && status.applied_hz==hz);
		assert(!turn_off(&kbdev));
	}
	if (!strcmp(scenario,"repeated")) for (unsigned i=0;i<9;++i) {
		resume_result=i%2; assert(turn_on(&kbdev)==(resume_result?0:1));
		assert(!turn_off(&kbdev) && dev.power.usage_count.counter==baseline);
	}
	if (!strcmp(scenario,"closing")) {
		WRITE_ONCE(platform.pen_closing,true);
		unsigned changes=operation_count; unsigned long hz=400000000;
		assert(turn_on(&kbdev)==-ESHUTDOWN && pen_mali_pm_target(&kbdev,&hz,0)==-ESHUTDOWN);
		assert(changes==operation_count);
	}
	drain(&kbdev);
	/* The real root performs this only after unregister + genpd detach. */
	assert(!pen_gpu_domain_power_off(accepted_domain)); assert(!pen_gpu_domain_put(&accepted_domain));
	assert(!pen_gpu_opps_put(&accepted_policy)); check_closed(&dev);
	assert(dev.power.usage_count.counter==baseline && wake_acquired==wake_returned);
	return 0;
}
