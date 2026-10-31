/* SPDX-License-Identifier: GPL-2.0-only */
/* Real resource initializer and real core entry wrappers; providers are spies. */
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef uint32_t u32;
#define CONFIG_OF 1
#define CONFIG_REGULATOR 1
#define MALI_OPP_REFERENCE_TRACKING 0
#define BASE_MAX_NR_CLOCKS_REGULATORS 4
#define KERNEL_VERSION(a,b,c) (((a)<<16)|((b)<<8)|(c))
#define LINUX_VERSION_CODE KERNEL_VERSION(5,10,160)
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
#define BUILD_BUG_ON(value) _Static_assert(!(value),"array contract")
#define IS_ERR(p) ((uintptr_t)(p)>=(uintptr_t)-4095)
#define IS_ERR_OR_NULL(p) (!(p)||IS_ERR(p))
#define ERR_PTR(e) ((void *)(intptr_t)(e))
#define PTR_ERR(p) ((int)(intptr_t)(p))
#define max(a,b) ((a)>(b)?(a):(b))
#define dev_dbg(dev,...) ((void)(dev))
#define dev_err(...) ((void)0)
#define EPROBE_DEFER 517
struct device_node { int unused; };
struct device { struct device_node *of_node; };
struct platform_device { struct device dev; };
#define to_platform_device(dev) ((struct platform_device *)(dev))
struct clk { unsigned semantic, references; unsigned long rate; };
struct regulator { int unused; };
struct kbase_device {
	struct device *dev;
	unsigned nr_clocks,nr_regulators;
	struct clk *clocks[4]; struct regulator *regulators[4]; void *opp_table;
	unsigned long current_freqs[4],current_voltages[4],current_nominal_freq;
};
static struct clk providers[4];
#ifndef PEN_RESOURCE_CONTROL
static const char *names[]={"clk_mali","clk_gpu","clk_gpu_brg","aclk_gpu"};
#endif
static const unsigned permutation[]={2,0,3,1};
static unsigned gets,clock_puts,mutations;
static int failed_clock=-1,provider_error=-EIO;
#ifndef PEN_RESOURCE_CONTROL
static unsigned context_calls,status_calls,snapshot_calls;
static int missing_name=-1,context_error,status_error,snapshot_error;
static bool drift,late_drift;
static unsigned primary_reads;
static int of_property_match_string(struct device_node *node,const char *property,const char *name)
{
	assert(node && !strcmp(property,"clock-names"));
	for (unsigned i=0;i<4;++i) if (!strcmp(name,names[i]))
		return (int)i==missing_name?-EINVAL:(int)permutation[i];
	return -EINVAL;
}
#endif
static struct clk *of_clk_get(struct device_node *node,unsigned index)
{
	assert(node && index<4); ++gets;
	if ((int)index==failed_clock) return ERR_PTR(provider_error);
	for (unsigned i=0;i<4;++i) if (permutation[i]==index) {
		++providers[i].references; return &providers[i];
	}
	abort();
}
static void clk_put(struct clk *clk)
{ assert(clk && clk->references>7); --clk->references; ++clock_puts; }
#ifndef PEN_RESOURCE_CONTROL
static unsigned long clk_get_rate(struct clk *clk)
{
	assert(clk && clk->references>7);
	if (!clk->semantic && (drift || (late_drift && primary_reads++))) return 123;
	return clk->rate;
}
#endif
#ifdef PEN_RESOURCE_CONTROL
static struct regulator *regulator_get_optional(struct device *dev,const char *name)
{ assert(dev && name); ++mutations; return ERR_PTR(-ENODEV); }
static void regulator_put(struct regulator *reg) { assert(reg); ++mutations; }
static int clk_prepare(struct clk *clk) { assert(clk); ++mutations; return 0; }
static void clk_unprepare(struct clk *clk) { assert(clk); ++mutations; }
#else
#define PEN_GPU_STOCK_OWNED_RESOURCES 1
#include "pen_mali_resources.h"
#include "pen_mali_pm.h"
#include "pen_gpu_opps.h"
static struct pen_gpu_domain *domain=(void *)0x100;
static struct pen_gpu_opps *policy=(void *)0x200;
static struct pen_gpu_domain_status domain_status;
static struct pen_gpu_opp_snapshot metadata;
int kbase_pen_power_context(struct kbase_device *kbdev,struct pen_gpu_domain **out_domain,
	struct pen_gpu_opps **out_policy)
{
	assert(kbdev && kbdev->dev); ++context_calls;
	if (context_error) return context_error;
	*out_domain=domain; *out_policy=policy; return 0;
}
int pen_gpu_domain_get_status(struct pen_gpu_domain *arg,struct pen_gpu_domain_status *out)
{ assert(arg==domain); ++status_calls; *out=domain_status; return status_error; }
int pen_gpu_opps_snapshot(struct pen_gpu_opps *arg,struct pen_gpu_opp_snapshot *out)
{ assert(arg==policy); ++snapshot_calls; *out=metadata; return snapshot_error; }
#include "../driver-overlays/pen_mali_resources.c"
#endif
#ifdef PEN_RESOURCE_DIRECT
#define power_control_init pen_mali_resources_init
#define power_control_term pen_mali_resources_term
#else
#include "g17_resource_entries.inc"
#endif

int main(int argc,char **argv)
{
	assert(argc==3); const char *kind=argv[1]; unsigned at=atoi(argv[2]); assert(at<4);
	struct device_node node={0}; struct platform_device pdev={.dev={.of_node=&node}};
	struct kbase_device gpu={.dev=&pdev.dev,.current_nominal_freq=99};
	for (unsigned i=0;i<4;++i) {
		providers[i]=(struct clk){i,7,200000000};
		gpu.current_freqs[i]=99; gpu.current_voltages[i]=99;
	}
#ifndef PEN_RESOURCE_CONTROL
	domain_status=(struct pen_gpu_domain_status){.state=PEN_GPU_DOMAIN_PREPARED,
		.active_clocks=4,.pending_hz=300000000,.applied_hz=200000000};
	metadata=(struct pen_gpu_opp_snapshot){.count=1,.voltage_floor=850000,
		.opps={{.hz=300000000,.microvolt=800000}}};
	if (!strcmp(kind,"context")) context_error=-ENODEV;
	else if (!strcmp(kind,"status")) status_error=-EIO;
	else if (!strcmp(kind,"snapshot")) snapshot_error=-EIO;
	else if (!strcmp(kind,"off")) domain_status.state=PEN_GPU_DOMAIN_OFF;
	else if (!strcmp(kind,"active")) domain_status.state=PEN_GPU_DOMAIN_ACTIVE;
	else if (!strcmp(kind,"partial-clocks")) domain_status.active_clocks=3;
	else if (!strcmp(kind,"empty-opps")) metadata.count=0;
	else if (!strcmp(kind,"oversize-opps")) metadata.count=PEN_GPU_DOMAIN_MAX_OPPS+1;
	else if (!strcmp(kind,"pending-missing")) domain_status.pending_hz=123;
	else if (!strcmp(kind,"no-applied-rate")) domain_status.applied_hz=0;
	else if (!strcmp(kind,"name")) missing_name=at;
	else if (!strcmp(kind,"clock") || !strcmp(kind,"defer")) {
		failed_clock=permutation[at]; provider_error=!strcmp(kind,"defer")?-EPROBE_DEFER:-EIO;
	} else if (!strcmp(kind,"drift")) drift=true;
	else if (!strcmp(kind,"late-drift")) late_drift=true;
	else if (!strcmp(kind,"preexisting")) gpu.opp_table=(void *)0x300;
	else if (!strcmp(kind,"foreign-clock")) gpu.clocks[at]=&providers[at];
	else if (!strcmp(kind,"foreign-regulator")) gpu.regulators[at]=(void *)0x400;
	else if (!strcmp(kind,"foreign-clock-count")) gpu.nr_clocks=1;
	else if (!strcmp(kind,"foreign-regulator-count")) gpu.nr_regulators=1;
	else if (!strcmp(kind,"null-device")) gpu.dev=NULL;
	else if (!strcmp(kind,"null-node")) pdev.dev.of_node=NULL;
	else assert(!strcmp(kind,"normal") || !strcmp(kind,"repeat"));
	struct kbase_device before=gpu;
#endif
	int result=power_control_init(&gpu);
	assert(!mutations); /* Old real initializer violates this before any GPU work. */
#ifndef PEN_RESOURCE_CONTROL
	if (!strcmp(kind,"normal") || !strcmp(kind,"repeat")) {
		assert(!result && gpu.nr_clocks==4 && !gpu.nr_regulators && !gpu.opp_table);
		assert(gpu.current_nominal_freq==300000000 && gpu.current_voltages[0]==850000);
		for (unsigned i=0;i<4;++i) assert(gpu.clocks[i]==&providers[i] && providers[i].references==8);
		unsigned before=gets;
		assert(power_control_init(&gpu)==-EBUSY && gets==before);
		power_control_term(&gpu); power_control_term(&gpu);
		if (!strcmp(kind,"repeat")) for (unsigned i=0;i<9;++i) {
			assert(!power_control_init(&gpu)); power_control_term(&gpu);
		}
		assert(!gpu.nr_clocks && !gpu.current_nominal_freq);
	} else {
		bool foreign=!strcmp(kind,"preexisting") || !strncmp(kind,"foreign-",8);
		assert(result<0 && gpu.nr_clocks==before.nr_clocks && gpu.nr_regulators==before.nr_regulators);
		assert(gpu.current_nominal_freq==99 && gpu.opp_table==before.opp_table);
		assert(result==(!strcmp(kind,"defer")?-EPROBE_DEFER:
			!strcmp(kind,"context")||!strncmp(kind,"null-",5)?-ENODEV:foreign?-EBUSY:
			!strcmp(kind,"clock")||!strcmp(kind,"status")||!strcmp(kind,"snapshot")||
			!strcmp(kind,"drift")||!strcmp(kind,"late-drift")||!strcmp(kind,"no-applied-rate")?-EIO:-EINVAL));
		for (unsigned i=0;i<4;++i) assert(gpu.clocks[i]==before.clocks[i] &&
			gpu.regulators[i]==before.regulators[i] && gpu.current_freqs[i]==99 && gpu.current_voltages[i]==99);
		if (foreign || !strncmp(kind,"null-",5)) assert(!context_calls && !status_calls && !snapshot_calls && !gets);
	}
	for (unsigned i=0;i<4;++i) assert(providers[i].references==7);
	assert(clock_puts==gets-((failed_clock>=0)?1:0));
	if (!strcmp(kind,"preexisting")) assert(!context_calls && !status_calls && !snapshot_calls && !gets);
#else
	(void)result; (void)kind;
#endif
	return 0;
}
