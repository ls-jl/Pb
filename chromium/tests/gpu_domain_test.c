/* SPDX-License-Identifier: GPL-2.0-only */
/* Kernel clock/regulator behavior is instrumented; both owners are production. */
#include "gpu_domain_boundary.h"
#include "../kernel-compat/pen_gpu_supply.c"
#include "../kernel-compat/pen_gpu_domain.c"

static const struct pen_gpu_domain_opp catalogue[]={
	{300000000,825000,1000000}, {500000000,850000,1000000}, {700000000,900000,1000000}
};
static unsigned operations_of(char kind)
{ unsigned n=0; for (unsigned i=0;i<operation_count;++i) n+=operations[i].kind==kind; return n; }
static void check_normal_free(struct device *device,struct regulator *source)
{
	assert(!module_refs && device->references==1 && !source->held && !source->references);
	assert(list_empty(&pen_gpu_domains) && !pen_gpu_domains_count && list_empty(&pen_gpu_supplies));
	for (unsigned i=0;i<4;++i) assert(clocks[i].references==7 && clocks[i].active==2);
}
static void check_quarantine(struct pen_gpu_domain **domain)
{
	struct pen_gpu_domain_status before,after;
	assert(!pen_gpu_domain_get_status(*domain,&before));
	assert(before.state==PEN_GPU_DOMAIN_UNKNOWN && before.error==-EIO);
	/* The failure observer must not try to reacquire the domain mutex in IRQs. */
	mutex_lock(&(*domain)->lock);
	assert(pen_gpu_domain_error(*domain)==-EIO);
	mutex_unlock(&(*domain)->lock);
	unsigned count=operation_count;
	assert(pen_gpu_domain_prepare(*domain)==-EIO);
	assert(pen_gpu_domain_activate(*domain)==-EIO);
	assert(pen_gpu_domain_deactivate(*domain)==-EIO);
	assert(pen_gpu_domain_set_target(*domain,300000000)==-EIO);
	assert(pen_gpu_domain_set_floor(*domain,925000)==-EIO);
	assert(pen_gpu_domain_set_constraints(*domain,925000,500000000)==-EIO);
	assert(pen_gpu_domain_power_off(*domain)==-EIO);
	assert(!pen_gpu_domain_get_status(*domain,&after) && after.error==-EIO);
	assert(pen_gpu_domain_put(domain)==-EIO && !*domain && operation_count==count);
	assert(module_refs==2 && pen_gpu_domains_count==1 && !list_empty(&pen_gpu_supplies));
}
static void *change_target(void *arg)
{
	struct pen_gpu_domain *domain=arg;
	for (unsigned i=0;i<60;++i) assert(!pen_gpu_domain_set_target(domain,i%2?300000000:700000000));
	return NULL;
}

static void *change_limited_target(void *arg)
{
	struct pen_gpu_domain *domain=arg;
	for (unsigned i=0;i<60;++i) {
		struct pen_gpu_domain_status status;
		assert(!pen_gpu_domain_set_target(domain,i%2?300000000:700000000));
		assert(!pen_gpu_domain_get_status(domain,&status));
		assert(status.pending_hz<=500000000 && status.applied_hz<=500000000);
	}
	return NULL;
}

static void check_limit_case(struct pen_gpu_domain *domain,struct device *dev,
	struct regulator *source,const char *scenario)
{
	struct pen_gpu_domain_status status;
	if (!strcmp(scenario,"limit-invalid")) {
		assert(pen_gpu_domain_set_constraints(domain,925000,400000000)==-EINVAL);
		assert(pen_gpu_domain_set_constraints(domain,1000001,500000000)==-EINVAL);
		assert(!operation_count && !pen_gpu_domain_get_status(domain,&status));
		assert(status.pending_hz==300000000 && !status.voltage_floor);
		assert(!pen_gpu_domain_put(&domain)); check_normal_free(dev,source); return;
	}
	bool off=!strcmp(scenario,"limit-off"),prepared=!strcmp(scenario,"limit-prepared");
	if (!off) {
		assert(!pen_gpu_domain_prepare(domain));
		if (!prepared) assert(!pen_gpu_domain_activate(domain));
		assert(!pen_gpu_domain_set_target(domain,700000000));
	}
	unsigned previous=operation_count,frequency_calls=rate_writes;
	if (!strcmp(scenario,"limit-voltage-fail")) write_fails=true;
	if (!strcmp(scenario,"limit-rate-fail")) rate_write_error=true;
	if (!strcmp(scenario,"limit-readback-fail")) bad_readback=true;
	int error=pen_gpu_domain_set_constraints(domain,925000,500000000);
	if (write_fails || rate_write_error || bad_readback) {
		assert(error==-EIO);
		if (write_fails) assert(rate_writes==frequency_calls);
		check_quarantine(&domain); return;
	}
	assert(!error && !pen_gpu_domain_get_status(domain,&status));
	assert(status.voltage_floor==925000 && status.pending_hz<=500000000);
	assert(!pen_gpu_domain_set_target(domain,700000000));
	assert(!pen_gpu_domain_get_status(domain,&status) && status.pending_hz==500000000);
	if (off) assert(operation_count==previous);
	if (off || prepared) {
		assert(rate_writes==frequency_calls);
		assert(!pen_gpu_domain_prepare(domain) && !pen_gpu_domain_activate(domain));
	}
	assert(clocks[0].rate==500000000 && source->voltage==925000);
	assert(!pen_gpu_domain_set_floor(domain,0));
	assert(!pen_gpu_domain_set_target(domain,700000000) && clocks[0].rate==500000000);
	if (!strcmp(scenario,"limit-serialized")) {
		pthread_t a,b;
		assert(!pthread_create(&a,NULL,change_limited_target,domain));
		assert(!pthread_create(&b,NULL,change_limited_target,domain));
		for (unsigned i=0;i<60;++i)
			assert(!pen_gpu_domain_set_constraints(domain,i%2?925000:0,i%2?300000000:500000000));
		assert(!pthread_join(a,NULL) && !pthread_join(b,NULL));
	}
	assert(!pen_gpu_domain_set_constraints(domain,0,0));
	assert(!pen_gpu_domain_set_target(domain,700000000) && clocks[0].rate==700000000);
	assert(!pen_gpu_domain_deactivate(domain) && !pen_gpu_domain_power_off(domain));
	assert(!pen_gpu_domain_put(&domain)); check_normal_free(dev,source);
}

int main(int argc,char **argv)
{
	assert(argc==2); const char *s=argv[1];
	struct device_node node={"gpu@ff320000"};
	struct regulator source={.voltage=825000};
	struct device dev={.of_node=&node,.references=1,.source=&source};
	for (unsigned i=0;i<4;++i) clocks[i]=(struct clk){i,7,2,600000000};
	struct pen_gpu_domain_opp entries[3]; memcpy(entries,catalogue,sizeof(entries));
	unsigned floor=0; int expected=0;
	unsigned long initial_hz=300000000;
	if (!strcmp(s,"bad-opps")) { entries[1].hz=entries[0].hz; expected=-EINVAL; }
	else if (!strcmp(s,"bad-floor")) { floor=1000001; expected=-EINVAL; }
	else if (!strcmp(s,"wrong-device")) { wrong_device=true; expected=-ENODEV; }
	else if (!strcmp(s,"foreign-bound")) { dev.driver=&dev; expected=-EBUSY; }
	else if (!strcmp(s,"two-rails")) { two_rails=true; expected=-EINVAL; }
	else if (!strcmp(s,"bad-clock-names")) { bad_clock_names=true; expected=-EINVAL; }
	else if (!strcmp(s,"module-going")) { module_going=true; expected=-ENODEV; }
	else if (!strcmp(s,"allocation-fail")) { allocation_fails=true; expected=-ENOMEM; }
	else if (!strcmp(s,"source-get-failed")) { get_fails=true; expected=-ENODEV; }
	else if (!strcmp(s,"invalid-initial")) { initial_hz=400000000; expected=-EINVAL; }
	else if (!strncmp(s,"clock-get-",10)) { clock_get_error=strtol(s+10,NULL,10); expected=-ENODEV; }
	struct pen_gpu_domain *d=pen_gpu_domain_get(&dev,entries,3,initial_hz,floor);
	if (expected) { assert(IS_ERR(d) && PTR_ERR(d)==expected); check_normal_free(&dev,&source); return 0; }
	assert(!IS_ERR_OR_NULL(d) && !operation_count);
	mutex_lock(&d->lock); assert(!pen_gpu_domain_error(d)); mutex_unlock(&d->lock);
	if (!strncmp(s,"limit-",6)) { check_limit_case(d,&dev,&source,s); return 0; }
	if (!strcmp(s,"duplicate") || !strcmp(s,"recreated")) {
		struct device replacement={.of_node=&node,.references=1,.source=&source};
		struct pen_gpu_domain *second=pen_gpu_domain_get(!strcmp(s,"duplicate")?&dev:&replacement,entries,3,300000000,0);
		assert(IS_ERR(second) && PTR_ERR(second)==-EBUSY && replacement.references==1);
	} else if (!strcmp(s,"bad-target")) {
		assert(pen_gpu_domain_set_target(d,400000000)==-EINVAL);
		assert(pen_gpu_domain_set_floor(d,1000001)==-EINVAL);
		assert(!operation_count);
	}
	if (!strcmp(s,"rate-zero")) clocks[0].rate=0;
	if (!strcmp(s,"rate-too-high")) clocks[0].rate=800000000;
	if (!strcmp(s,"prepared-target")) clocks[0].rate=300000000;
	if (!strcmp(s,"rate-zero") || !strcmp(s,"rate-too-high")) {
		assert(pen_gpu_domain_prepare(d)==-EINVAL && !operation_count);
		assert(!pen_gpu_domain_put(&d)); check_normal_free(&dev,&source); return 0;
	}
	if (!strcmp(s,"prepare-voltage")) write_fails=true;
	if (!strcmp(s,"prepare-enable")) enable_error_phase=2;
	if (!strcmp(s,"prepare-rate-drift")) prepare_rate_drift=true;
	if (!strcmp(s,"prepare-read-fails")) read_fails=true;
	if (!strcmp(s,"prepare-low-voltage")) voltage_read_override=800000;
	if (!strncmp(s,"prepare-clock-",14)) clock_prepare_error=strtol(s+14,NULL,10);
	int error=pen_gpu_domain_prepare(d);
	if (write_fails || enable_error_phase || clock_prepare_error>=0 || prepare_rate_drift || read_fails || voltage_read_override>=0) {
		assert(error==-EIO);
		check_quarantine(&d); return 0;
	}
	assert(!error && !rate_writes);
	struct pen_gpu_domain *retained=d;
	assert(pen_gpu_domain_put(&d)==-EBUSY && d==retained);
	assert(operations[0].kind=='V' && operations[0].value==(!strcmp(s,"prepared-target")?825000:900000));
	assert(operations[1].kind=='E');
	for (unsigned i=0;i<4;++i) assert(operations[i+2].kind=='C' && operations[i+2].index==i);
	if (!strcmp(s,"prepared-floor")) {
		assert(!pen_gpu_domain_set_floor(d,925000) && source.voltage==925000 && !rate_writes);
		assert(!pen_gpu_domain_set_floor(d,0) && source.voltage==925000 && !rate_writes);
	} else if (!strcmp(s,"prepared-target")) {
		assert(!pen_gpu_domain_set_target(d,700000000) && source.voltage==900000 && !rate_writes);
		assert(!pen_gpu_domain_set_target(d,300000000) && source.voltage==900000 && !rate_writes);
	} else if (!strcmp(s,"prepared-rate-changed")) {
		clocks[0].rate=500000000;
		assert(pen_gpu_domain_activate(d)==-EIO && !rate_writes);
		check_quarantine(&d); return 0;
	}
	unsigned before_activation=operation_count;
	if (!strcmp(s,"activate-clock")) rate_write_error=true;
	if (!strcmp(s,"activate-readback")) bad_readback=true;
	if (!strcmp(s,"activate-lower-voltage")) write_fails=true;
	error=pen_gpu_domain_activate(d);
	if (rate_write_error || bad_readback || write_fails) {
		assert(error==-EIO); assert(operations_of('F')==1); check_quarantine(&d); return 0;
	}
	assert(!error && clocks[0].rate==300000000 && source.voltage==825000);
	assert(pen_gpu_domain_put(&d)==-EBUSY && d==retained);
	if (before_activation==6) assert(operations[6].kind=='F' && operations[7].kind=='V');
	if (!strcmp(s,"normal") || !strcmp(s,"repeated")) {
		unsigned rounds=!strcmp(s,"repeated")?10:1;
		for (unsigned i=0;i<rounds;++i) {
			operation_count=0;
			assert(!pen_gpu_domain_set_target(d,700000000));
			assert(operations[0].kind=='V' && operations[1].kind=='F' && operation_count==2);
			operation_count=0;
			assert(!pen_gpu_domain_set_target(d,300000000));
			assert(operations[0].kind=='F' && operations[1].kind=='V' && operation_count==2);
		}
	} else if (!strncmp(s,"up-",3) || !strncmp(s,"down-",5)) {
		bool down=!strncmp(s,"down-",5);
		if (down) assert(!pen_gpu_domain_set_target(d,700000000));
		operation_count=0;
		if (strstr(s,"voltage")) write_fails=true; else rate_write_error=true;
		assert(pen_gpu_domain_set_target(d,down?300000000:700000000)==-EIO);
		if (!strcmp(s,"up-voltage")) assert(!operations_of('F'));
		else assert(operations_of('F')==1);
		if (!strcmp(s,"down-clock")) assert(!operations_of('V'));
		check_quarantine(&d); return 0;
	} else if (!strcmp(s,"floor-up") || !strcmp(s,"floor-down")) {
		assert(!pen_gpu_domain_set_floor(d,925000) && source.voltage==925000);
		assert(clocks[0].rate==300000000);
		if (!strcmp(s,"floor-down")) assert(!pen_gpu_domain_set_floor(d,0) && source.voltage==825000);
	} else if (!strcmp(s,"serialized")) {
		pthread_t a,b;
		assert(!pthread_create(&a,NULL,change_target,d)); assert(!pthread_create(&b,NULL,change_target,d));
		assert(!pthread_join(a,NULL) && !pthread_join(b,NULL));
	} else if (!strcmp(s,"floor-fail")) {
		write_fails=true; unsigned calls=rate_writes;
		assert(pen_gpu_domain_set_floor(d,925000)==-EIO && rate_writes==calls);
		check_quarantine(&d); return 0;
	} else if (!strcmp(s,"caller-pm-failed")) {
		unsigned count=operation_count;
		assert(pen_gpu_domain_abort(d,-EIO)==-EIO && operation_count==count);
		check_quarantine(&d); return 0;
	}
	if (!strcmp(s,"off-disable")) disable_error_phase=2;
	if (!strcmp(s,"foreign-voltage")) foreign_min_uv=1100000;
	unsigned unchanged=operation_count;
	assert(pen_gpu_domain_power_off(d)==-EBUSY && operation_count==unchanged);
	if (!strcmp(s,"standby-clock")) rate_write_error=true;
	if (!strcmp(s,"standby-readback")) bad_readback=true;
	if (rate_write_error || bad_readback) {
		assert(pen_gpu_domain_deactivate(d)==-EIO);
		check_quarantine(&d); return 0;
	}
	assert(!pen_gpu_domain_deactivate(d) && clocks[0].rate==200000000);
	if (!strcmp(s,"standby-caches")) {
		unsigned frequency_calls=rate_writes;
		assert(!pen_gpu_domain_set_target(d,700000000) && !pen_gpu_domain_set_floor(d,925000));
		assert(clocks[0].rate==200000000 && rate_writes==frequency_calls);
		assert(!pen_gpu_domain_activate(d) && clocks[0].rate==700000000);
		assert(!pen_gpu_domain_deactivate(d));
	}
	operation_count=0;
	if (!strncmp(s,"off-pmu-",8)) {
		int expected=-EAGAIN;
		if (!strcmp(s,"off-pmu-read-error")) { pmu_error=-EIO; expected=-EIO; }
		else if (!strcmp(s,"off-pmu-unstable")) pmu_error=-EAGAIN;
		else pmu_off=false;
		unsigned before=operation_count;
		assert(pen_gpu_domain_power_off(d)==expected && operation_count==before);
		if (expected==-EIO) { check_quarantine(&d); return 0; }
		struct pen_gpu_domain_status kept;
		assert(!pen_gpu_domain_get_status(d,&kept));
		assert(kept.state==PEN_GPU_DOMAIN_PREPARED && !kept.error && kept.active_clocks==4);
		pmu_error=0; pmu_off=true;
	}
	if (!strcmp(s,"off-vote-fails")) write_fails=true;
	error=pen_gpu_domain_power_off(d);
	for (unsigned i=0;i<4;++i) assert(operations[i].kind=='c' && operations[i].index==3-i);
	assert(operations[4].kind=='V' && operations[4].value==0);
	if (write_fails) {
		assert(error==-EIO && operation_count==5);
		check_quarantine(&d); return 0;
	}
	assert(operations[5].kind=='D' && operation_count==6);
	assert(source.voltage==foreign_min_uv);
	if (disable_error_phase) { assert(error==-EIO); check_quarantine(&d); return 0; }
	assert(!error);
	operation_count=0;
	assert(!pen_gpu_domain_set_target(d,700000000) && !pen_gpu_domain_set_floor(d,925000));
	assert(!operation_count);
	if (!strcmp(s,"repeated")) {
		for (unsigned i=0;i<10;++i) {
			assert(!pen_gpu_domain_prepare(d) && !pen_gpu_domain_activate(d));
			assert(!pen_gpu_domain_set_target(d,300000000) && !pen_gpu_domain_deactivate(d));
			assert(!pen_gpu_domain_power_off(d));
			for (unsigned j=0;j<4;++j) assert(clocks[j].active==2);
		}
	}
	assert(!pen_gpu_domain_put(&d) && !d);
	check_normal_free(&dev,&source);
	return 0;
}
