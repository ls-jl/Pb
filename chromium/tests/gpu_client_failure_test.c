/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef PEN_PM_RETIRED_CALLBACK_TEST
#define PEN_PM_TEST_MAIN legacy_pm_fixture_main
#include "pen_mali_pm_test.c"
#undef PEN_PM_TEST_MAIN
#endif

static void sealed(struct pen_gpu_domain *d)
{
	unsigned count=operation_count;
	assert(pen_gpu_domain_error(d)==-EIO);
	assert(pen_gpu_domain_prepare(d)==-EIO);
	assert(pen_gpu_domain_activate(d)==-EIO);
	assert(pen_gpu_domain_deactivate(d)==-EIO);
	assert(pen_gpu_domain_set_target(d,300000000)==-EIO);
	assert(pen_gpu_domain_set_floor(d,900000)==-EIO);
	assert(pen_gpu_domain_set_constraints(d,900000,500000000)==-EIO);
	assert(operation_count==count);
}

#ifdef PEN_PM_RETIRED_TEST
static int cleanup_off(struct kbase_device *kbdev)
{
	pm_retirement_acquires=pm_reset_reads=pm_powered_reads=pm_cleanup_calls=0;
	pm_cleanup_observe=true;
#ifdef PEN_PM_RETIRED_CALLBACK_TEST
	int error=retired_callback_off(kbdev);
#else
	int error=turn_off(kbdev);
#endif
	pm_cleanup_observe=false;
	return error;
}

static void check_retired_cleanup(struct kbase_device *kbdev,const char *name)
{
	struct rk_context *p=kbdev->platform_context;
	struct pen_gpu_domain_status status;
	struct regulator *backing=kbdev->dev->source;
	bool clock_error=!strcmp(name,"cleanup-clock-error");
	if (clock_error) {
		unsigned long hz=700000000;
		rate_write_error=true;
		assert(pen_mali_pm_target(kbdev,&hz,0)==-EIO);
	}
	assert(pen_mali_pm_abort(kbdev,-EIO)==-EIO);
	bool rpm_error=!strcmp(name,"cleanup-rpm-error");
	if (rpm_error) {
		suspend_result=-ERANGE;
		assert(pen_mali_pm_quiesce(kbdev)==-ERANGE);
		suspend_result=0;
		/* Model a later suspended-core observation, not provider recovery. */
		kbdev->dev->power.runtime_status=RPM_SUSPENDED;
	}
	assert(!pen_mali_pm_quiesce(kbdev));
	assert(!p->is_powered && !p->pm_ref_held && !p->pen_wake_held);
	assert(p->pen_runtime_disabled && !pm_runtime_enabled(kbdev->dev));
	assert(pm_runtime_status_suspended(kbdev->dev));
	/* These publications belong to the reset coordinator, not the PM client. */
	kbdev->hwaccess.backend.reset_gpu.counter=KBASE_RESET_GPU_FAILED;
	kbdev->pm.backend.gpu_powered=false;
	smp_store_release(&kbdev->pen_reset_retired,true);
	unsigned long frequency=kbdev->current_freqs[0];
	bool blocked=!strncmp(name,"cleanup-guard-",14) || !strcmp(name,"cleanup-profile-disabled");
	if (!strcmp(name,"cleanup-guard-retired")) kbdev->pen_reset_retired=false;
	if (!strcmp(name,"cleanup-guard-failed")) kbdev->hwaccess.backend.reset_gpu.counter=0;
	if (!strcmp(name,"cleanup-guard-gpu")) kbdev->pm.backend.gpu_powered=true;
	if (!strcmp(name,"cleanup-guard-own-disable")) p->pen_runtime_disabled=false;
	if (!strcmp(name,"cleanup-guard-enabled")) kbdev->dev->power.disable_depth=0;
	if (!strcmp(name,"cleanup-guard-suspended")) kbdev->dev->power.runtime_status=RPM_ACTIVE;
	if (!strcmp(name,"cleanup-guard-powered")) p->is_powered=true;
	if (!strcmp(name,"cleanup-guard-pm-ref")) p->pm_ref_held=true;
	if (!strcmp(name,"cleanup-guard-wake")) p->pen_wake_held=true;
	if (!strcmp(name,"cleanup-guard-error")) p->pen_error=EIO;
	if (!strcmp(name,"cleanup-closing")) p->pen_closing=true;
	int expected=blocked || clock_error ? -EIO : 0;
	int latched=p->pen_error;
	if (!strcmp(name,"cleanup-guard-error")) expected=EIO;
	bool unknown=clock_error || rpm_error;
	if (rpm_error) expected=-ERANGE;
	if (!strcmp(name,"cleanup-provider-unknown")) {
		assert(pen_gpu_domain_abort(accepted_domain,-ERANGE)==-ERANGE);
		expected=-ERANGE;unknown=true;
	}
	if (!strcmp(name,"cleanup-pmu-on")) { pmu_off=false;expected=-EAGAIN; }
	if (!strcmp(name,"cleanup-pmu-unstable")) { pmu_error=-EAGAIN;expected=-EAGAIN; }
	if (!strcmp(name,"cleanup-pmu-error")) { pmu_error=-ERANGE;expected=-ERANGE;unknown=true; }
	if (!strcmp(name,"cleanup-vote-error")) { write_fails=true;expected=-EIO;unknown=true; }
	if (!strcmp(name,"cleanup-supply-unknown")) {
		assert(pen_gpu_supply_mark_unknown(accepted_domain->supply,-ERANGE)==-ERANGE);
		expected=-ERANGE;unknown=true;
	}
	if (!strcmp(name,"cleanup-disable-before")) { disable_error_phase=1;expected=-EIO;unknown=true; }
	if (!strcmp(name,"cleanup-disable-after")) { disable_error_phase=2;expected=-EIO;unknown=true; }
	unsigned previous=operation_count,physical=pmu_reads,rates=rate_writes;
	unsigned resumes=resume_calls,suspends=suspend_calls,wakes=wake_returned;
	unsigned barriers=pm_barrier_calls,cancels=pm_cancel_calls,disabled=pm_disable_calls;
	int usage=kbdev->dev->power.usage_count.counter,depth=kbdev->dev->power.disable_depth;
	bool retired=kbdev->pen_reset_retired,gpu_powered=kbdev->pm.backend.gpu_powered;
	bool powered=p->is_powered,pm_ref=p->pm_ref_held,wake=p->pen_wake_held;
	bool own_disable=p->pen_runtime_disabled,closing=p->pen_closing;
	int runtime_status=kbdev->dev->power.runtime_status;
	unsigned long nominal=kbdev->current_nominal_freq,voltage=kbdev->current_voltages[0];
	int reset=kbdev->hwaccess.backend.reset_gpu.counter;
	assert(cleanup_off(kbdev)==expected);
	assert(pm_cleanup_calls==(blocked?0u:1u));
	assert(p->pen_error==latched && kbdev->pen_reset_retired==retired);
	assert(p->is_powered==powered && p->pm_ref_held==pm_ref && p->pen_wake_held==wake);
	assert(p->pen_runtime_disabled==own_disable && p->pen_closing==closing);
	assert(kbdev->hwaccess.backend.reset_gpu.counter==reset && kbdev->pm.backend.gpu_powered==gpu_powered);
	assert(resume_calls==resumes && suspend_calls==suspends && wake_returned==wakes);
	assert(pm_barrier_calls==barriers && pm_cancel_calls==cancels && pm_disable_calls==disabled);
	assert(kbdev->dev->power.usage_count.counter==usage && kbdev->dev->power.disable_depth==depth);
	assert(kbdev->dev->power.runtime_status==runtime_status);
	assert(kbdev->current_nominal_freq==nominal && kbdev->current_voltages[0]==voltage);
	assert(rate_writes==rates && kbdev->current_freqs[0]==(expected?frequency:0));
	assert(!pen_gpu_domain_get_status(accepted_domain,&status));
	assert(status.error==(unknown?expected:-EIO));
	if (blocked || clock_error || rpm_error || !strcmp(name,"cleanup-provider-unknown")) {
		assert(operation_count==previous && pmu_reads==physical && status.active_clocks==4);
	} else if (expected==-EAGAIN || !strcmp(name,"cleanup-pmu-error")) {
		assert(operation_count==previous && pmu_reads==physical+1 && status.active_clocks==4);
	} else {
		unsigned released=(!strcmp(name,"cleanup-vote-error") || !strcmp(name,"cleanup-supply-unknown"))?5:6;
		if (!strcmp(name,"cleanup-supply-unknown")) released=4;
		assert(operation_count==previous+released && pmu_reads==physical+1);
		for (unsigned i=0;i<4;++i)
			assert(operations[previous+i].kind=='c' && operations[previous+i].index==3-i);
		if (released>=5) assert(operations[previous+4].kind=='V' && !operations[previous+4].value);
		if (released==6) assert(operations[previous+5].kind=='D');
		assert(!status.active_clocks);
	}
	assert(status.state==(unknown?PEN_GPU_DOMAIN_UNKNOWN:expected?PEN_GPU_DOMAIN_ACTIVE:PEN_GPU_DOMAIN_OFF));
	if (!blocked) {
		assert(!p->is_powered && !p->pm_ref_held && !p->pen_wake_held);
		assert(backing->held==(!expected || !strcmp(name,"cleanup-disable-after")?0u:1u));
		unsigned done=operation_count,proofs=pmu_reads;
		assert(cleanup_off(kbdev)==expected && operation_count==done);
		assert(pmu_reads==proofs+(expected==-EAGAIN?1u:0u));
		unsigned long hz=700000000;
		assert(turn_on(kbdev)==(p->pen_closing?-ESHUTDOWN:-EIO));
		assert(pen_mali_pm_target(kbdev,&hz,0)==(p->pen_closing?-ESHUTDOWN:-EIO));
		assert(pen_mali_pm_job_error(kbdev)==(p->pen_closing?-ESHUTDOWN:-EIO));
		assert(pen_gpu_domain_prepare(accepted_domain)==status.error);
		assert(pen_gpu_domain_activate(accepted_domain)==status.error);
		assert(operation_count==done && resume_calls==resumes && p->pen_error==-EIO);
	}
	if (!expected) {
		sealed(accepted_domain);
		drain(kbdev);
		assert(!pen_gpu_domain_put(&accepted_domain) && !pen_gpu_opps_put(&accepted_policy));
		check_closed(kbdev->dev);
	}
}
#endif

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
	struct pen_gpu_opp_snapshot snapshot;assert(!pen_gpu_opps_snapshot(accepted_policy,&snapshot));
	accepted_domain=pen_gpu_domain_get(&dev,snapshot.opps,snapshot.count,300000000,snapshot.voltage_floor);
	assert(!IS_ERR(accepted_domain));
	assert(!pen_gpu_domain_prepare(accepted_domain));assert(!pen_mali_pm_bind(&kbdev));
	bool prepared=!strcmp(name,"prepared") || !strcmp(name,"cleanup-prepared");
	if(!prepared)assert(turn_on(&kbdev)>=0);
#ifdef PEN_PM_RETIRED_TEST
	if (!strncmp(name,"cleanup-",8)) { check_retired_cleanup(&kbdev,name);return 0; }
#endif
	struct pen_gpu_domain_status before,after;
	assert(!pen_gpu_domain_get_status(accepted_domain,&before));
	if(!strcmp(name,"invalid-api")) {
#ifdef PEN_GPU_STOCK_CLIENT_FAILURE
		unsigned unchanged=operation_count;
		assert(pen_gpu_domain_fail_client(NULL,-EIO)==-EINVAL);
		assert(pen_gpu_domain_fail_client(accepted_domain,0)==-EINVAL);
		assert(pen_gpu_domain_fail_client(accepted_domain,1)==-EINVAL);
		assert(operation_count==unchanged&&!pen_gpu_domain_error(accepted_domain));
#endif
	}
	if(!strcmp(name,"provider-first")) {
		rate_write_error=true;
		assert(pen_gpu_domain_set_target(accepted_domain,700000000)==-EIO);
		unsigned count=operation_count;
		assert(pen_mali_pm_abort(&kbdev,-EINVAL)==-EINVAL);
		assert(!pen_gpu_domain_get_status(accepted_domain,&after));
		assert(after.state==PEN_GPU_DOMAIN_UNKNOWN&&after.error==-EIO);
		assert(pen_gpu_domain_power_off(accepted_domain)==-EIO&&operation_count==count);
		assert(pen_gpu_domain_put(&accepted_domain)==-EIO&&!accepted_domain);return 0;
	}
	unsigned count=operation_count;
	if(!strcmp(name,"direct-client-status")) {
#ifdef PEN_GPU_STOCK_CLIENT_FAILURE
		assert(!platform.pen_error);
		assert(pen_gpu_domain_fail_client(accepted_domain,-EIO)==-EIO);
		assert(pen_mali_pm_error(&kbdev)==-EIO&&platform.pen_error==-EIO);
#endif
	}
	assert(pen_mali_pm_abort(&kbdev,-EIO)==-EIO);
	assert(pen_mali_pm_abort(&kbdev,-EINVAL)==-EIO);
	assert(operation_count==count);
	assert(!pen_gpu_domain_get_status(accepted_domain,&after));
	/* A GPU error seals transitions, but does not invent supply uncertainty. */
	assert(after.state==before.state&&after.error==-EIO&&after.active_clocks==4);
	sealed(accepted_domain);
	if(!strcmp(name,"external-pm-after-client")) {
		unsigned unchanged=operation_count;
		assert(pen_gpu_domain_abort(accepted_domain,-EINVAL)==-EINVAL);
		assert(!pen_gpu_domain_get_status(accepted_domain,&after));
		assert(after.state==PEN_GPU_DOMAIN_UNKNOWN&&after.error==-EINVAL);
		assert(pen_gpu_domain_power_off(accepted_domain)==-EINVAL&&operation_count==unchanged);
		assert(pen_gpu_domain_put(&accepted_domain)==-EINVAL&&!accepted_domain);return 0;
	}
	struct pen_gpu_domain *same=accepted_domain;
	assert(pen_gpu_domain_put(&accepted_domain)==-EBUSY&&accepted_domain==same);
	if(!strcmp(name,"quiesce-rpm-error")) {
		suspend_result=-EIO;
		assert(pen_mali_pm_quiesce(&kbdev)==-EIO);
		assert(!pen_gpu_domain_get_status(accepted_domain,&after));
		assert(after.state==PEN_GPU_DOMAIN_UNKNOWN&&after.error==-EIO);
		unsigned unchanged=operation_count;
		pmu_off=true;
		assert(pen_gpu_domain_power_off(accepted_domain)==-EIO&&operation_count==unchanged);
		assert(pen_gpu_domain_put(&accepted_domain)==-EIO&&!accepted_domain);return 0;
	}
	if(!strcmp(name,"pmu-on")){fatal_leave_domain_on=true;pmu_off=false;}
	if(!strcmp(name,"pmu-unstable"))pmu_error=-EAGAIN;
	if(!strcmp(name,"pmu-read-error"))pmu_error=-EIO;
	int stopped=pen_mali_pm_quiesce(&kbdev);
	if(stopped) {
		unsigned unchanged=operation_count;
		assert(pen_gpu_domain_power_off(accepted_domain)==stopped);
		assert(operation_count==unchanged&&backing.held==1);
		if(stopped==-EIO) {
			assert(!pen_gpu_domain_get_status(accepted_domain,&after)&&after.state==PEN_GPU_DOMAIN_UNKNOWN);
			assert(pen_gpu_domain_put(&accepted_domain)==-EIO&&!accepted_domain);return 0;
		}
		pmu_error=0;pmu_off=true;assert(!pen_mali_pm_quiesce(&kbdev));
	}
	assert(platform.pen_runtime_disabled&&pm_runtime_status_suspended(&dev));
	if(!strcmp(name,"release-vote-error"))write_fails=true;
	if(!strcmp(name,"release-disable-error"))disable_error_phase=2;
	unsigned previous=operation_count;
	int error=pen_gpu_domain_power_off(accepted_domain);
	if(write_fails||disable_error_phase) {
		assert(error==-EIO);
		assert(!pen_gpu_domain_get_status(accepted_domain,&after)&&after.state==PEN_GPU_DOMAIN_UNKNOWN);
#ifdef PEN_GPU_STOCK_CLIENT_FAILURE
		assert(pen_gpu_domain_fail_client(accepted_domain,-EINVAL)==-EIO);
#endif
		unsigned failed=operation_count;
		assert(pen_gpu_domain_power_off(accepted_domain)==-EIO&&operation_count==failed);
		assert(pen_gpu_domain_put(&accepted_domain)==-EIO&&!accepted_domain);return 0;
	}
	assert(!error&&operation_count==previous+6);
	for(unsigned i=0;i<4;i++)assert(operations[previous+i].kind=='c'&&operations[previous+i].index==3-i);
	assert(operations[previous+4].kind=='V'&&!operations[previous+4].value);
	assert(operations[previous+5].kind=='D');
	assert(!pen_gpu_domain_get_status(accepted_domain,&after));
	assert(after.state==PEN_GPU_DOMAIN_OFF&&after.error==-EIO&&!after.active_clocks);
	sealed(accepted_domain);
	unsigned done=operation_count;assert(!pen_gpu_domain_power_off(accepted_domain)&&operation_count==done);
	drain(&kbdev);assert(!pen_gpu_domain_put(&accepted_domain));assert(!pen_gpu_opps_put(&accepted_policy));
	check_closed(&dev);
	for(unsigned i=0;i<4;i++)assert(clocks[i].references==7&&clocks[i].active==2);
	return 0;
}
