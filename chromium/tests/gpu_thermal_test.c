/* SPDX-License-Identifier: GPL-2.0-only */
#define PEN_GPU_THERMAL_RACE_BOUNDARY 1
#define main policy_fixture_main
#include "gpu_opps_test.c"
#undef main
#include "gpu_thermal_boundary.h"
#include "../kernel-compat/pen_gpu_thermal.c"

static bool stop_finished;
static bool stop_entered;
static unsigned client_after_domain_unlock;
static void fail_client_after_unlock(struct mutex *lock)
{
	if (lock!=&notified_domain->lock || --client_after_domain_unlock) return;
	boundary_after_unlock=NULL;
	assert(pen_gpu_domain_fail_client(notified_domain,-EIO)==-EIO);
}

static void client_failure_case(const char *scenario,struct pen_gpu_thermal *thermal,
	struct pen_gpu_domain *domain,struct pen_gpu_opps *policy,struct device *dev)
{
	bool sensor_race=!strcmp(scenario,"client-sensor-race");
	bool provider=!strcmp(scenario,"client-provider-first") || !strcmp(scenario,"client-provider-after");
	bool metadata=!strcmp(scenario,"client-metadata-race");
	bool qos=!strcmp(scenario,"client-qos-race");
	bool real_error=sensor_race || provider || metadata || qos;
	unsigned changes=adjust_calls,updates=qos_updates;
	if (!strcmp(scenario,"gpu-client-failed") || !strcmp(scenario,"client-provider-after"))
		assert(pen_gpu_domain_fail_client(domain,-EIO)==-EIO);
	if (provider) assert(pen_gpu_domain_abort(domain,-EIO)==-EIO);
	if (!strcmp(scenario,"client-provider-first"))
		assert(pen_gpu_domain_fail_client(domain,-EIO)==-EIO);
	if (!strcmp(scenario,"client-constraints-race") || metadata || qos || !strcmp(scenario,"client-voltage-race")) {
		client_after_domain_unlock=!strcmp(scenario,"client-constraints-race")?1:2;
		boundary_after_unlock=fail_client_after_unlock;
	}
	if (metadata) { sensor_temp=0; fail_adjust_at=adjust_calls+1; }
	if (qos) qos_update_error=true;
	if (!strcmp(scenario,"client-voltage-race")) { sensor_temp=0; write_fails=true; real_error=true; }
	if (sensor_race) {
		pause_sensor=true; pthread_t worker;
		assert(!pthread_create(&worker,NULL,run_thermal_work,&thermal->work));
		assert(!pthread_mutex_lock(&sensor_mutex));
		while (!entered_sensor) assert(!pthread_cond_wait(&sensor_condition,&sensor_mutex));
		assert(pen_gpu_domain_fail_client(domain,-EIO)==-EIO);
		sensor_error=-EIO; resume_sensor=true;
		assert(!pthread_cond_broadcast(&sensor_condition));
		assert(!pthread_mutex_unlock(&sensor_mutex));
		assert(!pthread_join(worker,NULL));
	} else run_thermal_work(&thermal->work);
	assert(!boundary_after_unlock);
	struct pen_gpu_domain_status status;
	struct pen_gpu_opp_snapshot snapshot;
	assert(!pen_gpu_domain_get_status(domain,&status));
	assert(status.error==-EIO && status.state==(real_error?PEN_GPU_DOMAIN_UNKNOWN:PEN_GPU_DOMAIN_ACTIVE));
	assert(pen_gpu_thermal_error(thermal)==-EIO && !thermal->work.queued);
	int ignored=0; unsigned queued=queue_updates,reads_before=sensor_reads;
	notify_temperature(SYSTEM_MONITOR_CHANGE_TEMP,&ignored);
	assert(pen_gpu_thermal_refresh(thermal)==-EIO && queue_updates==queued && sensor_reads==reads_before);
	if (metadata || !strcmp(scenario,"client-voltage-race"))
		assert(pen_gpu_opps_snapshot(policy,&snapshot)==-EIO);
	else assert(!pen_gpu_opps_snapshot(policy,&snapshot) && !snapshot.error);
	enum pen_gpu_policy_result result=PEN_GPU_POLICY_CLIENT_STOPPED;
	assert(pen_gpu_domain_check_policy_result(domain,dev,snapshot.opps,snapshot.count,&result)==-EIO);
	assert(result==(real_error?PEN_GPU_POLICY_REGULAR:PEN_GPU_POLICY_CLIENT_STOPPED));
	result=PEN_GPU_POLICY_CLIENT_STOPPED;
	assert(pen_gpu_domain_set_constraints_result(domain,0,0,&result)==-EIO);
	assert(result==(real_error?PEN_GPU_POLICY_REGULAR:PEN_GPU_POLICY_CLIENT_STOPPED));
	if (!real_error) assert(adjust_calls==changes && qos_updates==updates);
	pen_gpu_thermal_stop(thermal);
	assert(!pen_gpu_thermal_put(&thermal) && !qos_owner && !registered_notifier);
	if (real_error) {
		unsigned calls=operation_count;
		assert(pen_gpu_domain_power_off(domain)==-EIO && operation_count==calls);
		assert(pen_gpu_domain_put(&domain)==-EIO && !domain);
		assert(!pen_gpu_opps_put(&policy));
		assert(module_refs==2 && pen_gpu_domains_count==1); return;
	}
	pmu_off=false;
	assert(pen_gpu_domain_power_off(domain)==-EAGAIN);
	assert(pen_gpu_domain_prepare(domain)==-EIO && pen_gpu_domain_set_target(domain,300000000)==-EIO);
	pmu_off=true;
	assert(!pen_gpu_domain_power_off(domain));
	assert(!pen_gpu_domain_get_status(domain,&status) && status.state==PEN_GPU_DOMAIN_OFF && status.error==-EIO);
	assert(!pen_gpu_domain_put(&domain) && !pen_gpu_opps_put(&policy));
	check_closed(dev);
}

static void *stop_worker(void *argument)
{
	assert(!pthread_mutex_lock(&sensor_mutex)); stop_entered=true;
	assert(!pthread_cond_broadcast(&sensor_condition)); assert(!pthread_mutex_unlock(&sensor_mutex));
	pen_gpu_thermal_stop(argument); __atomic_store_n(&stop_finished,true,__ATOMIC_RELEASE); return NULL;
}

int main(int argc,char **argv)
{
	assert(argc==2); const char *scenario=argv[1]; setup(5);
	add_property("rockchip,high-temp",&high,4); add_property("rockchip,high-temp-max-freq",&hot_khz,4);
	struct regulator source={.voltage=825000};
	struct device dev={.of_node=&gpu,.source=&source,.references=1};
	struct pen_gpu_opps *policy=pen_gpu_opps_get(&dev); assert(!IS_ERR(policy));
	struct pen_gpu_opp_snapshot snapshot; assert(!pen_gpu_opps_snapshot(policy,&snapshot));
	if (!strcmp(scenario,"catalogue-mismatch")) snapshot.opps[0].microvolt-=1000;
	struct pen_gpu_domain *domain=pen_gpu_domain_get(&dev,snapshot.opps,snapshot.count,300000000,snapshot.voltage_floor);
	assert(!IS_ERR(domain)); notified_policy=policy; notified_domain=domain;
	int expected=0;
	if (!strcmp(scenario,"no-monitor")) { no_monitor=true; expected=-ENODEV; }
	else if (!strcmp(scenario,"disabled-monitor")) { monitor_node.disabled=true; expected=-ENODEV; }
	else if (!strcmp(scenario,"two-monitors")) { two_monitors=true; expected=-EINVAL; }
	else if (!strcmp(scenario,"no-zone")) { no_zone=true; expected=-ENOENT; }
	else if (!strcmp(scenario,"empty-zone")) { monitor_zone=""; expected=-EINVAL; }
	else if (!strcmp(scenario,"long-zone")) { monitor_zone="sensor-name-that-exceeds-the-public-name-boundary"; expected=-7; }
	else if (!strcmp(scenario,"no-sensor")) { no_sensor=true; expected=-ENODEV; }
	else if (!strcmp(scenario,"initial-read-fails")) { fail_sensor_at=1; expected=-EIO; }
	else if (!strcmp(scenario,"second-read-fails")) { fail_sensor_at=2; expected=-EIO; }
	else if (!strcmp(scenario,"initial-invalid")) { sensor_temp=THERMAL_TEMP_INVALID; expected=-EINVAL; }
	else if (!strcmp(scenario,"cold")) sensor_temp=0;
	else if (!strcmp(scenario,"hot")) sensor_temp=80000;
	else if (!strcmp(scenario,"allocation-fails")) { allocation_fails=true; expected=-ENOMEM; }
	else if (!strcmp(scenario,"module-going")) { module_going=true; expected=-ENODEV; }
	else if (!strcmp(scenario,"register-fails")) { register_error=true; expected=-EIO; }
	else if (!strcmp(scenario,"qos-add-fails")) { qos_add_error=true; expected=-EIO; }
	else if (!strcmp(scenario,"qos-partial-add")) { qos_add_error=qos_partial_add=true; expected=-EIO; }
	else if (!strcmp(scenario,"qos-initial-update-fails")) { qos_update_error=true; expected=-EIO; }
	else if (!strcmp(scenario,"catalogue-mismatch")) expected=-EINVAL;
	else if (!strcmp(scenario,"active-domain")) {
		assert(!pen_gpu_domain_prepare(domain) && !pen_gpu_domain_activate(domain)); expected=-EBUSY;
	}
	unsigned before_io=operation_count,before_rates=rate_writes;
	struct pen_gpu_thermal *thermal=pen_gpu_thermal_get(&dev,domain,policy);
	if (expected) {
		assert(IS_ERR(thermal) && PTR_ERR(thermal)==expected && !qos_owner && !registered_notifier);
		assert(!pen_gpu_thermals_count && monitor_node.references==1 && second_monitor.references==1);
		if (!strcmp(scenario,"active-domain")) assert(!pen_gpu_domain_deactivate(domain) && !pen_gpu_domain_power_off(domain));
		assert(!pen_gpu_domain_put(&domain) && !pen_gpu_opps_put(&policy)); check_closed(&dev); return 0;
	}
	assert(!IS_ERR(thermal) && !pen_gpu_thermal_error(thermal));
	assert(sensor_reads==2 && registrations==1 && qos_owner && thermal->work.queued);
	assert(thermal->work.delay==2000 && rate_writes==before_rates && !source.held);
	/* Warm initial sampling can adjust OPP metadata, never physical power. */
	for (unsigned i=before_io;i<operation_count;++i) assert(operations[i].kind=='M');
	assert(!pen_gpu_opps_snapshot(policy,&snapshot));
	assert(snapshot.voltage_floor==(!strcmp(scenario,"cold")?925000:0));
	assert(qos_owner->value==(!strcmp(scenario,"hot")?500000:INT_MAX));
	if (!strcmp(scenario,"duplicate")) {
		unsigned count=sensor_reads;
		struct pen_gpu_thermal *other=pen_gpu_thermal_get(&dev,domain,policy);
		assert(IS_ERR(other) && PTR_ERR(other)==-EBUSY && count==sensor_reads);
	}
	assert(!pen_gpu_domain_prepare(domain) && !pen_gpu_domain_activate(domain));
	assert(!pen_gpu_domain_set_target(domain,700000000));
	if (!strcmp(scenario,"gpu-client-failed") || !strncmp(scenario,"client-",7)) {
		client_failure_case(scenario,thermal,domain,policy,&dev); return 0;
	}
	if (!strcmp(scenario,"worker-read-fails") || !strcmp(scenario,"refresh-read-fails")) sensor_error=-EIO;
	if (!strcmp(scenario,"worker-invalid")) sensor_temp=THERMAL_TEMP_INVALID;
	if (!strcmp(scenario,"worker-qos-fails")) qos_update_error=true;
	bool failure=sensor_error || sensor_temp==THERMAL_TEMP_INVALID || qos_update_error;
	if (!failure && strcmp(scenario,"cold")) sensor_temp=80000;
	if (!strcmp(scenario,"resume-cold")) sensor_temp=0;
	qos_reenter=!strcmp(scenario,"reentrant");
	if (!strcmp(scenario,"coalesced")) {
		unsigned count=sensor_reads; int ignored=0;
		for (unsigned i=0;i<30;++i) notify_temperature(SYSTEM_MONITOR_CHANGE_TEMP,&ignored);
		assert(sensor_reads==count && thermal->work.queued && !thermal->work.delay);
		notify_temperature(99,&ignored); notify_temperature(SYSTEM_MONITOR_CHANGE_TEMP,NULL);
		assert(sensor_reads==count);
	}
	if (!strcmp(scenario,"stop-during-sample")) {
		pause_sensor=true; pthread_t worker,stopper;
		assert(!pthread_create(&worker,NULL,run_thermal_work,&thermal->work));
		assert(!pthread_mutex_lock(&sensor_mutex));
		while (!entered_sensor) assert(!pthread_cond_wait(&sensor_condition,&sensor_mutex));
		assert(!pthread_create(&stopper,NULL,stop_worker,thermal));
		while (!stop_entered) assert(!pthread_cond_wait(&sensor_condition,&sensor_mutex));
		assert(!__atomic_load_n(&stop_finished,__ATOMIC_ACQUIRE));
		resume_sensor=true; assert(!pthread_cond_broadcast(&sensor_condition));
		assert(!pthread_mutex_unlock(&sensor_mutex));
		assert(!pthread_join(worker,NULL) && !pthread_join(stopper,NULL));
		assert(stop_finished && !registered_notifier && !thermal->work.queued);
	} else if (!strncmp(scenario,"refresh",7) || !strcmp(scenario,"resume-cold")) {
		assert(pen_gpu_thermal_refresh(thermal)==(failure?-EIO:0));
	} else run_thermal_work(&thermal->work);
	if (failure) {
		assert(pen_gpu_thermal_error(thermal)<0 && !thermal->work.queued);
		struct pen_gpu_domain_status status; assert(!pen_gpu_domain_get_status(domain,&status));
		assert(status.state==PEN_GPU_DOMAIN_UNKNOWN);
	} else {
		assert(!pen_gpu_thermal_error(thermal) && !pen_gpu_opps_snapshot(policy,&snapshot));
		if (sensor_temp==0) assert(snapshot.voltage_floor==925000);
		else assert(snapshot.maximum_hz==500000000 && clocks[0].rate==500000000);
	}
	if (!strcmp(scenario,"concurrent-stop")) {
		pthread_t a,b; assert(!pthread_create(&a,NULL,stop_worker,thermal));
		assert(!pthread_create(&b,NULL,stop_worker,thermal));
		assert(!pthread_join(a,NULL) && !pthread_join(b,NULL) && cancellations==1);
	}
	pen_gpu_thermal_stop(thermal); pen_gpu_thermal_stop(thermal);
	unsigned count=sensor_reads,queues=queue_updates; int ignored=0;
	thermal->notifier.notifier_call(&thermal->notifier,SYSTEM_MONITOR_CHANGE_TEMP,&ignored);
	notify_temperature(SYSTEM_MONITOR_CHANGE_TEMP,&ignored);
	assert(sensor_reads==count && queue_updates==queues && !thermal->work.queued && qos_owner);
	assert(pen_gpu_thermal_refresh(thermal)==-ESHUTDOWN && sensor_reads==count);
	if (!failure) assert(!pen_gpu_domain_deactivate(domain) && !pen_gpu_domain_power_off(domain));
	struct pen_gpu_thermal *held=thermal;
	bool retain=!strcmp(scenario,"abort") || !strcmp(scenario,"abort-zero") || !strcmp(scenario,"qos-remove-fails");
	if (!strcmp(scenario,"qos-remove-fails")) qos_remove_error=true;
	if (!strncmp(scenario,"abort",5)) assert(pen_gpu_thermal_abort(&thermal,!strcmp(scenario,"abort")?-EBUSY:0)<0);
	else assert(pen_gpu_thermal_put(&thermal)==(!strcmp(scenario,"qos-remove-fails")?-EIO:0));
	assert(!thermal && !pen_gpu_thermal_put(&thermal) && !pen_gpu_thermal_abort(&thermal,-EIO));
	if (failure) {
		assert(pen_gpu_domain_put(&domain)<0 && !pen_gpu_opps_put(&policy));
		assert(module_refs==2 && pen_gpu_domains_count==1 && !qos_owner); return 0;
	}
	assert(!pen_gpu_domain_put(&domain) && !pen_gpu_opps_put(&policy));
	if (retain) {
		assert(held->retained && !held->domain && !held->policy && held->stopped);
		assert(qos_owner==&held->qos && qos_owner->dev==&dev && dev.references==2 && module_refs==1);
		assert(!core.exists && !source.held && pen_gpu_thermals_count==1); return 0;
	}
	assert(!qos_owner && !registered_notifier && registrations==unregistrations && !pen_gpu_thermals_count);
	assert(monitor_node.references==1 && second_monitor.references==1); check_closed(&dev);
	return 0;
}
