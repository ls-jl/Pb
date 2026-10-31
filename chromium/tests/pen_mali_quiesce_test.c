/* SPDX-License-Identifier: GPL-2.0-only */
#define PEN_PM_TEST_MAIN pm_fixture_main
#include "pen_mali_pm_test.c"
#include "real_mali_runtime.inc"

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];setup(5);
	struct regulator backing={.voltage=825000};
	struct device dev={.of_node=&gpu,.source=&backing,.references=1};
	dev.power.runtime_status=RPM_SUSPENDED;
	struct rk_context platform={0};mutex_init(&platform.lock);
	struct kbase_device kbdev={.dev=&dev,.platform_context=&platform};
	accepted_device=&dev;accepted_kbdev=&kbdev;
	accepted_policy=pen_gpu_opps_get(&dev);assert(!IS_ERR(accepted_policy));
	struct pen_gpu_opp_snapshot snapshot;
	assert(!pen_gpu_opps_snapshot(accepted_policy,&snapshot));
	accepted_domain=pen_gpu_domain_get(&dev,snapshot.opps,snapshot.count,300000000,snapshot.voltage_floor);
	assert(!IS_ERR(accepted_domain) && !pen_gpu_domain_prepare(accepted_domain));
	assert(!pen_mali_pm_bind(&kbdev));
#ifdef PEN_GPU_STOCK_CONTEXT_CANCEL
	assert(pen_mali_pm_job_error(NULL)==-ENODEV);
	/* Admission can run under JD/IRQ-side locks and must allow healthy idle. */
	mutex_lock(&platform.lock);mutex_lock(&platform.pen_target_lock);mutex_lock(&accepted_domain->lock);
	assert(!pen_mali_pm_job_error(&kbdev));
	mutex_unlock(&accepted_domain->lock);mutex_unlock(&platform.pen_target_lock);mutex_unlock(&platform.lock);
	platform.pen_bound=false;assert(pen_mali_pm_job_error(&kbdev)==-ENODEV);platform.pen_bound=true;
#endif
	if (!strcmp(name,"foreign-ref")) dev.power.usage_count.counter=7;
	assert(turn_on(&kbdev)==1);pmu_off=false;
	assert(!rk_pm_callback_runtime_on(&kbdev));
#ifdef OLD_RUNTIME_CONTROL
	assert(pen_mali_pm_abort(&kbdev,-EIO)==-EIO);
	assert(rk_pm_callback_runtime_on(&kbdev)<0);
	return 0;
#else
#ifdef PEN_GPU_STOCK_CONTEXT_CANCEL
	if(!strcmp(name,"domain-admission-failure")) {
		assert(pen_gpu_domain_abort(accepted_domain,-ERANGE)==-ERANGE && !platform.pen_error);
		mutex_lock(&accepted_domain->lock);assert(pen_mali_pm_job_error(&kbdev)==-ERANGE);mutex_unlock(&accepted_domain->lock);
		assert(platform.pen_error==-ERANGE);drain(&kbdev);
		assert(pen_gpu_domain_put(&accepted_domain)==-ERANGE && !pen_gpu_opps_put(&accepted_policy));return 0;
	}
#endif
	assert(pen_gpu_domain_confirm_off(accepted_domain)==-EINVAL);
	if (!strcmp(name,"before-abort") || !strcmp(name,"missing-context")) {
		int result=pen_mali_pm_quiesce(!strcmp(name,"missing-context")?NULL:&kbdev);
		assert(result==(!strcmp(name,"missing-context")?-ENODEV:-EINVAL));
		assert(!pm_barrier_calls && !pm_disable_calls && !pm_cancel_calls);
		pmu_off=true;assert(!turn_off(&kbdev));drain(&kbdev);
		assert(!pen_gpu_domain_put(&accepted_domain) && !pen_gpu_opps_put(&accepted_policy));
		check_closed(&dev);return 0;
	}
	assert(pen_mali_pm_abort(&kbdev,-EIO)==-EIO);
#ifdef PEN_GPU_STOCK_CONTEXT_CANCEL
	assert(pen_mali_pm_job_error(&kbdev)==-EIO);
#endif
	assert(rk_pm_callback_runtime_on(&kbdev)==-EIO);
	unsigned rate_calls=rate_writes;int expected=0;
	if (!strcmp(name,"foreign-ref")) expected=-EAGAIN;
	if (!strcmp(name,"put-fails")) { suspend_result=-EIO;expected=-EIO; }
	if (!strcmp(name,"domain-on")) { fatal_leave_domain_on=true;expected=-EAGAIN; }
	if (!strcmp(name,"domain-unstable")) { pmu_error=-EAGAIN;expected=-EAGAIN; }
	if (!strcmp(name,"domain-read-error")) { pmu_error=-EIO;expected=-EIO; }
	if (!strcmp(name,"external-disable")) { dev.power.disable_depth=1;expected=-EBUSY; }
	if (!strcmp(name,"closing")) { platform.pen_closing=true;expected=-ESHUTDOWN; }
#ifdef PEN_GPU_STOCK_CONTEXT_CANCEL
	assert(pen_mali_pm_job_error(&kbdev)==(!strcmp(name,"closing")?-ESHUTDOWN:-EIO));
#endif
	if (!strcmp(name,"no-owned-ref")) { pm_runtime_put_noidle(&dev);platform.pm_ref_held=false; }
	int result=pen_mali_pm_quiesce(&kbdev);assert(result==expected);
	assert(pm_cancel_calls==1 && pm_barrier_calls==1);
	assert(rate_writes==rate_calls && platform.pen_error==-EIO);
	assert(dev.power.usage_count.counter==(!strcmp(name,"foreign-ref")?7:
		(!strcmp(name,"external-disable") || !strcmp(name,"closing"))?1:0));
	if (!strcmp(name,"external-disable") || !strcmp(name,"closing")) {
		assert(!pm_disable_calls && !platform.pen_runtime_disabled && platform.pm_ref_held);
	} else {
		assert(pm_disable_calls==1 && platform.pen_runtime_disabled && !platform.pm_ref_held);
	}
	assert(platform.is_powered==(expected!=0));
	assert(platform.pen_wake_held==(expected!=0));
	struct pen_gpu_domain_status status;
	assert(!pen_gpu_domain_get_status(accepted_domain,&status));
	assert(status.state==PEN_GPU_DOMAIN_UNKNOWN && status.error==-EIO && status.active_clocks==4 && backing.held==1);
	if (!strcmp(name,"repeat")) {
		assert(!pen_mali_pm_quiesce(&kbdev));
		assert(pm_cancel_calls==2 && pm_barrier_calls==2 && pm_disable_calls==1 && suspend_calls==1);
	}
	/* Independent power owners remain retained, not freed by this proof. */
	drain(&kbdev);
	assert(pen_gpu_domain_put(&accepted_domain)==-EIO && !accepted_domain);
	assert(!pen_gpu_opps_put(&accepted_policy));
	assert(pen_gpu_domains_count==1 && module_refs==2 && backing.held==1);
	return 0;
#endif
}
