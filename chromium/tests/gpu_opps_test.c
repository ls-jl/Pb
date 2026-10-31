/* SPDX-License-Identifier: GPL-2.0-only */
#include "gpu_opps_boundary.h"
#include "../kernel-compat/pen_gpu_supply.c"
#include "../kernel-compat/pen_gpu_domain.c"
#include "../kernel-compat/pen_gpu_opps.c"

static struct pen_gpu_opps *notified_policy;
static struct pen_gpu_domain *notified_domain;
static unsigned notifications;
static unsigned long notified_request=500000000;
static void opp_adjust_notification(void)
{
	struct pen_gpu_opp_snapshot snapshot;
	assert(!pen_gpu_opps_snapshot(notified_policy,&snapshot));
	assert(!pen_gpu_domain_set_target(notified_domain,notified_request));
	if (snapshot.maximum_hz) {
		struct pen_gpu_domain_status status;
		assert(!pen_gpu_domain_get_status(notified_domain,&status));
		assert(status.pending_hz<=snapshot.maximum_hz && status.applied_hz<=snapshot.maximum_hz);
	}
	++notifications;
}
static struct test_property row_properties[33][6],properties[20];
static u32 volts[33][3],level1[]={875000,875000,1000000},level2[]={850000,850000,1000000};
static u64 rates[33];
static u32 selector[]={0,780,0,781,820,1,821,860,2,861,900,3,901,9999,4};
static u32 low=10000,hyst=5000,cold_floor=925000,mbist_volts[]={825000,900000,975000};
static u32 high=70000,hot_khz=500000,temperatures[]={60000,550000,80000,350000};
static unsigned property_count;
static void add_property(const char *name,const void *value,unsigned bytes)
{ properties[property_count++]=(struct test_property){name,value,bytes}; properties[property_count]=(struct test_property){0}; }
static void setup(unsigned count)
{
	gpu=(struct device_node){.full_name="gpu@ff320000",.references=1};
	table_node=(struct device_node){.full_name="gpu-opp-table",.references=1,.properties=properties,.child=children};
	const unsigned long ordered[]={700000000,300000000,600000000,400000000,500000000};
	for (unsigned i=0;i<count;++i) {
		rates[i]=i<5?ordered[i]:800000000+(i-5)*100000000UL;
		volts[i][0]=volts[i][1]=rates[i]>=700000000?900000:825000; volts[i][2]=1000000;
		row_properties[i][0]=(struct test_property){"opp-hz",&rates[i],8};
		row_properties[i][1]=(struct test_property){"opp-microvolt",volts[i],12};
		if (!i) {
			row_properties[i][2]=(struct test_property){"opp-microvolt-L1",level1,sizeof(level1)};
			row_properties[i][3]=(struct test_property){"opp-microvolt-L2",level2,sizeof(level2)};
		}
		children[i]=(struct device_node){.full_name="opp",.references=1,.properties=row_properties[i],
			.next=i+1<count?&children[i+1]:NULL};
	}
	if (!count) table_node.child=NULL;
	add_property("rockchip,pvtm-voltage-sel",selector,sizeof(selector));
	add_property("rockchip,pvtm-pvtpll",NULL,0);
	add_property("rockchip,low-temp",&low,4);
	add_property("rockchip,temp-hysteresis",&hyst,4);
	add_property("rockchip,low-temp-min-volt",&cold_floor,4);
	add_property("mbist-vmin",mbist_volts,sizeof(mbist_volts));
	for (unsigned i=0;i<4;++i) clocks[i]=(struct clk){i,7,2,600000000};
}
static void check_closed(struct device *dev)
{
	assert(!core.exists && !core.refs && !core.name && !cell_live && module_refs==0 && dev->references==1);
	assert(table_node.references==1 && !pen_gpu_opp_owners_count && list_empty(&pen_gpu_opp_owners));
	for (unsigned i=0;i<33;++i) if (children[i].full_name) assert(children[i].references==1);
	for (unsigned i=0;i<ARRAY_SIZE(cells);++i) assert(!cells[i].refs);
	for (unsigned i=0;i<4;++i) assert(clocks[i].references==7 && clocks[i].active==2);
}

int main(int argc,char **argv)
{
	assert(argc==2); const char *scenario=argv[1];
	setup(!strcmp(scenario,"too-many")?33:!strcmp(scenario,"empty")?0:5);
	struct regulator source={.voltage=825000};
	struct device dev={.of_node=&gpu,.references=1,.source=&source};
	int expected=0;
	if (!strcmp(scenario,"y02")) { cells[0].bytes[0]=0x42; cells[0].bytes[1]=3; }
	else if (!strcmp(scenario,"foreign-bound")) { dev.driver=&dev; expected=-EBUSY; }
	else if (!strcmp(scenario,"existing-empty")) { existing_empty=1; expected=-EBUSY; }
	else if (!strcmp(scenario,"shared")) { add_property("opp-shared",NULL,0); expected=-EOPNOTSUPP; }
	else if (!strcmp(scenario,"unsupported")) { add_property("rockchip,leakage-voltage-sel",selector,12); expected=-EOPNOTSUPP; }
	else if (!strcmp(scenario,"missing-table")) { table_missing=true; expected=-ENOENT; }
	else if (!strcmp(scenario,"missing-cell")) { cell_get_error="pvtm"; expected=-EIO; }
	else if (!strcmp(scenario,"read-cell")) { cell_read_error="opp-info"; expected=-EIO; }
	else if (!strcmp(scenario,"short-cell")) { cell_short="pvtm"; expected=-EINVAL; }
	else if (!strcmp(scenario,"pvtm-zero")) { cells[0].bytes[0]=cells[0].bytes[1]=0; expected=-EOPNOTSUPP; }
	else if (!strcmp(scenario,"selector-malformed")) { properties[0].bytes=4; expected=-EINVAL; }
	else if (!strcmp(scenario,"mbist-raise")) cells[1].bytes[0]=2;
	else if (!strcmp(scenario,"mbist-invalid")) { cells[1].bits=8; expected=-EINVAL; }
	else if (!strcmp(scenario,"otp-delta") || !strcmp(scenario,"otp-saturate")) {
		cells[2].bytes[0]=0x2c; cells[2].bytes[1]=1; cells[2].bytes[2]=0xbc; cells[2].bytes[3]=2;
		cells[2].bytes[4]=!strcmp(scenario,"otp-delta")?50:255;
	} else if (!strcmp(scenario,"otp-length")) { cells[2].bytes[5]=1; expected=-EOPNOTSUPP; }
	else if (!strcmp(scenario,"bad-temperature")) { hyst=INT_MAX; expected=-EINVAL; }
	else if (!strcmp(scenario,"bad-voltage")) { volts[1][0]=0; expected=-EINVAL; }
	else if (!strcmp(scenario,"duplicate-frequency")) { rates[1]=rates[0]; expected=-EEXIST; }
	else if (!strcmp(scenario,"creation-fails")) { creation_fails=true; expected=-ENOMEM; }
	else if (!strcmp(scenario,"add-fails")) { add_fails=true; expected=-EINVAL; }
	else if (!strcmp(scenario,"count-mismatch")) { count_mismatch=true; expected=-EINVAL; }
	else if (!strcmp(scenario,"original-mismatch")) { original_mismatch=true; expected=-EINVAL; }
	else if (!strcmp(scenario,"adjust-fails")) { fail_adjust_at=3; expected=-EIO; }
	else if (!strcmp(scenario,"too-many")) expected=-EOPNOTSUPP;
	else if (!strcmp(scenario,"empty")) expected=-ENOENT;
	if (!strcmp(scenario,"hot-limit") || !strcmp(scenario,"low-hot-limit") || !strncmp(scenario,"thermal-ceiling",15)) {
		if (!strcmp(scenario,"low-hot-limit")) { hot_khz=100000; expected=-EOPNOTSUPP; }
		add_property("rockchip,high-temp",&high,4); add_property("rockchip,high-temp-max-freq",&hot_khz,4);
	} else if (!strcmp(scenario,"temperature-table")) add_property("rockchip,temp-freq-table",temperatures,sizeof(temperatures));
	struct pen_gpu_opps *policy=pen_gpu_opps_get(&dev);
	if (expected) { assert(IS_ERR(policy) && PTR_ERR(policy)==expected); check_closed(&dev); return 0; }
	assert(!IS_ERR_OR_NULL(policy));
	assert(!enables && !writes && !rate_writes && !cell_live);
	struct pen_gpu_opp_snapshot snapshot;
	assert(!pen_gpu_opps_snapshot(policy,&snapshot) && snapshot.count==5 && snapshot.voltage_floor==925000);
	assert(snapshot.opps[0].hz==300000000 && snapshot.opps[4].hz==700000000);
	unsigned expected_top=!strcmp(scenario,"y02")?850000:875000;
	if (!strcmp(scenario,"mbist-raise")) expected_top=900000;
	if (!strcmp(scenario,"otp-delta")) expected_top+=50000;
	if (!strcmp(scenario,"otp-saturate")) expected_top=1000000;
	assert(snapshot.opps[4].microvolt==expected_top);
	if (!strcmp(scenario,"abort") || !strcmp(scenario,"abort-invalid-error")) {
		struct pen_gpu_opps *kept=policy;
		unsigned changes=adjust_calls, deleted=removals, calls=operation_count, references=core.refs;
		dev.driver=&dev;
		int code=!strcmp(scenario,"abort")?-EBUSY:0;
		assert(pen_gpu_opps_abort(&policy,code)==(code?code:-EIO) && !policy);
		assert(core.exists && core.added && core.refs==references && module_refs==1 && !property_puts);
		assert(changes==adjust_calls && deleted==removals && calls==operation_count);
		assert(pen_gpu_opps_snapshot(kept,&snapshot)==-ESHUTDOWN && snapshot.error==(code?code:-EIO));
		assert(!pen_gpu_opps_put(&policy) && !pen_gpu_opps_abort(&policy,-EBUSY)); return 0;
	}
	if (!strcmp(scenario,"borrowed") || !strcmp(scenario,"borrowed-disabled")) {
		borrow_on_remove=true; borrowed_disabled=!strcmp(scenario,"borrowed-disabled");
		struct pen_gpu_opps *kept=policy;
		assert(pen_gpu_opps_put(&policy)==-EBUSY && !policy);
		assert(core.exists && core.refs==1 && module_refs==1 && !property_puts);
		assert(pen_gpu_opps_snapshot(kept,&snapshot)==-ESHUTDOWN); return 0;
	}
	if (!strcmp(scenario,"normal") || !strcmp(scenario,"y02") || !strcmp(scenario,"mbist-raise") ||
	    !strcmp(scenario,"otp-delta") || !strcmp(scenario,"otp-saturate")) {
		assert(!pen_gpu_opps_put(&policy) && !policy); check_closed(&dev); return 0;
	}
	if (!strcmp(scenario,"catalogue-mismatch")) {
		snapshot.opps[0].microvolt-=25000;
		struct pen_gpu_domain *wrong=pen_gpu_domain_get(&dev,snapshot.opps,snapshot.count,300000000,snapshot.voltage_floor);
		assert(!IS_ERR(wrong));
		unsigned changes=adjust_calls;
		assert(pen_gpu_opps_temperature(policy,wrong,25000,&snapshot)==-EINVAL && adjust_calls==changes);
		assert(!pen_gpu_domain_put(&wrong)); assert(!pen_gpu_opps_put(&policy)); check_closed(&dev); return 0;
	}
	struct pen_gpu_domain *domain=pen_gpu_domain_get(&dev,snapshot.opps,snapshot.count,300000000,snapshot.voltage_floor);
	assert(!IS_ERR_OR_NULL(domain));
	assert(!pen_gpu_domain_prepare(domain));
	if (!strcmp(scenario,"abort-with-domain")) {
		unsigned changes=adjust_calls, deleted=removals, calls=operation_count;
		assert(pen_gpu_domain_abort(domain,-EBUSY)==-EBUSY);
		assert(pen_gpu_domain_put(&domain)==-EBUSY && !domain);
		assert(pen_gpu_opps_abort(&policy,-EBUSY)==-EBUSY && !policy);
		assert(core.added && module_refs==3 && pen_gpu_domains_count==1 && source.held==1);
		assert(changes==adjust_calls && deleted==removals && calls==operation_count); return 0;
	}
	if (!strcmp(scenario,"prepared-temperature")) {
		unsigned calls=rate_writes;
		assert(!pen_gpu_opps_temperature(policy,domain,25000,&snapshot));
		assert(rate_writes==calls && source.voltage==925000);
	}
	assert(!pen_gpu_domain_activate(domain));
	if (!strncmp(scenario,"thermal-ceiling",15)) {
		assert(!pen_gpu_domain_set_target(domain,700000000));
		if (!strcmp(scenario,"thermal-ceiling-reentrant")) {
			notified_policy=policy; notified_domain=domain;
			notified_request=700000000; reenter_adjust=true;
		}
		assert(!pen_gpu_opps_temperature(policy,domain,71000,&snapshot));
		assert(snapshot.maximum_hz==500000000 && clocks[0].rate==500000000);
		if (reenter_adjust) assert(notifications==5);
		/* A target chosen before the temperature notification must still clamp. */
		assert(!pen_gpu_domain_set_target(domain,700000000) && clocks[0].rate==500000000);
		assert(!pen_gpu_domain_deactivate(domain) && !pen_gpu_domain_power_off(domain));
		assert(!pen_gpu_domain_put(&domain) && !pen_gpu_opps_put(&policy));
		check_closed(&dev); return 0;
	}
	if (!strcmp(scenario,"invalid-temperature")) {
		unsigned changes=adjust_calls,calls=operation_count;
		assert(pen_gpu_opps_temperature(policy,domain,THERMAL_TEMP_INVALID,&snapshot)==-EINVAL);
		assert(changes==adjust_calls && calls==operation_count);
	}
	notified_policy=policy; notified_domain=domain;
	if (!strcmp(scenario,"reentrant")) reenter_adjust=true;
	if (!strcmp(scenario,"temperature-adjust-fails")) fail_adjust_at=adjust_calls+2;
	int result=pen_gpu_opps_temperature(policy,domain,25000,&snapshot);
	if (fail_adjust_at) {
		assert(result==-EIO && snapshot.error==-EIO);
		unsigned attempts=adjust_calls;
		assert(pen_gpu_opps_temperature(policy,domain,0,&snapshot)==-EIO && adjust_calls==attempts);
	} else {
		assert(!result && !snapshot.voltage_floor);
		if (reenter_adjust) assert(notifications==5);
		assert(!pen_gpu_opps_temperature(policy,domain,5000,&snapshot) && snapshot.voltage_floor==925000);
		assert(!pen_gpu_opps_temperature(policy,domain,15000,&snapshot) && snapshot.voltage_floor==925000);
		assert(!pen_gpu_opps_temperature(policy,domain,15001,&snapshot) && !snapshot.voltage_floor);
		if (!strcmp(scenario,"hot-limit")) {
			assert(!pen_gpu_opps_temperature(policy,domain,71000,&snapshot) && snapshot.maximum_hz==500000000);
			assert(!pen_gpu_opps_temperature(policy,domain,66000,&snapshot) && snapshot.maximum_hz==500000000);
			assert(!pen_gpu_opps_temperature(policy,domain,64000,&snapshot) && !snapshot.maximum_hz);
		} else if (!strcmp(scenario,"temperature-table")) {
			assert(!pen_gpu_opps_temperature(policy,domain,60000,&snapshot) && !snapshot.maximum_hz);
			assert(!pen_gpu_opps_temperature(policy,domain,61000,&snapshot) && snapshot.maximum_hz==500000000);
			assert(!pen_gpu_opps_temperature(policy,domain,81000,&snapshot) && snapshot.maximum_hz==300000000);
		}
	}
	assert(!pen_gpu_domain_deactivate(domain) && !pen_gpu_domain_power_off(domain));
	assert(!pen_gpu_domain_put(&domain));
	assert(!pen_gpu_opps_put(&policy)); check_closed(&dev);
	return 0;
}
