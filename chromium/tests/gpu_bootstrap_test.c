/* SPDX-License-Identifier: GPL-2.0-only */
/* Reuse the joint production stack; platform lookup/module loading are seams. */
#define main policy_control_main
#define selector fixture_selector
#include "gpu_opps_test.c"
#undef selector
#undef main
#undef module_init
#undef module_exit
#define module_init(...)
#define module_exit(...)
#define module_param(...)
#define module_param_string(...)
#define MODULE_VERSION(...)
#define EINPROGRESS 115
#define EPERM 1
#define ESTALE 116
#define pr_info(...) do { if (0) printf(__VA_ARGS__); } while (0)
#define pr_err(...) do { if (0) printf(__VA_ARGS__); } while (0)
struct platform_device { struct device dev; };
static struct platform_device device;
static bool missing_node,missing_factory,foreign_name;
static unsigned factory_refs;
static struct platform_device *target;
static struct device_node *of_find_node_by_path(const char *path)
{ assert(!strcmp(path,"/gpu@ff320000")); if (missing_node) return NULL; ++gpu.references; return &gpu; }
static bool of_device_is_available(struct device_node *node) { assert(node==&gpu); return !node->disabled; }
static struct platform_device *of_find_device_by_node(struct device_node *node)
{ assert(node==&gpu); get_device(&device.dev); return &device; }
static const char *dev_name(struct device *dev)
{ assert(dev==&device.dev); return foreign_name?"foreign":"ff320000.gpu"; }
static struct platform_device *factory_get(const char *token)
{
	if (strcmp(token,"0123456789abcdef")) return ERR_PTR(-ESTALE);
	get_device(&device.dev); return &device;
}
static typeof(factory_get) *bootstrap_symbol_get(void)
{ if (missing_factory) return NULL; ++factory_refs; return factory_get; }
static void bootstrap_symbol_put(void)
{ assert(factory_refs==1 && !target); --factory_refs; }
#define symbol_get(name) bootstrap_symbol_get()
#define symbol_put(name) bootstrap_symbol_put()
#include "../kernel-compat/pen_gpu_bootstrap.c"

int main(int argc,char **argv)
{
	assert(argc==2); const char *scenario=argv[1];
	setup(5);
	struct regulator backing={.voltage=825000};
	device.dev=(struct device){.of_node=&gpu,.source=&backing,.references=1};
	prepare_probe=true; strcpy(trial,"0123456789abcdef");
	int expected=0;
	if (!strcmp(scenario,"not-admitted")) { prepare_probe=false; expected=-EPERM; }
	else if (!strcmp(scenario,"bad-token")) { trial[0]='X'; expected=-EPERM; }
	else if (!strcmp(scenario,"missing-node")) { missing_node=true; expected=-ENODEV; }
	else if (!strcmp(scenario,"foreign-name")) { foreign_name=true; expected=-EBUSY; }
	else if (!strcmp(scenario,"foreign-driver")) { device.dev.driver=&device; expected=-EBUSY; }
	else if (!strcmp(scenario,"missing-factory")) { gpu.disabled=true; missing_factory=true; expected=-ENODEV; }
	else if (!strcmp(scenario,"stale-factory")) { gpu.disabled=true; trial[0]='f'; expected=-ESTALE; }
	else if (!strcmp(scenario,"factory")) gpu.disabled=true;
	else if (!strcmp(scenario,"metadata-fails")) { creation_fails=true; expected=-ENOMEM; }
	else if (!strcmp(scenario,"clock-get-fails")) { clock_get_error=2; expected=-ENODEV; }
	else if (!strcmp(scenario,"prepare-clock-fails")) { clock_prepare_error=2; expected=-EIO; }
	else assert(!strcmp(scenario,"normal") || !strcmp(scenario,"metadata-borrowed"));
	assert(pen_gpu_bootstrap_init()==expected);
	if (!expected) {
		assert(probe_status==0 && selector==1 && opp_count==5 && active_clocks==4 && floor_uv==925000);
		assert(!rate_writes && backing.held==1 && backing.voltage==925000);
		if (!strcmp(scenario,"metadata-borrowed")) borrow_on_remove=true;
		pen_gpu_bootstrap_exit();
	}
	assert(!target && !platform_get && !policy && !domain && !factory_refs && gpu.references==1);
	if (!strcmp(scenario,"prepare-clock-fails")) {
		assert(module_refs==2 && pen_gpu_domains_count==1 && !core.exists);
		assert(device.dev.references==3 && backing.held==1); return 0;
	}
	if (borrow_on_remove) {
		assert(module_refs==1 && core.exists && device.dev.references==2 && !backing.held);
		assert(backing.voltage==825000); return 0;
	}
	check_closed(&device.dev);
	assert(!pen_gpu_domains_count && !backing.held && !backing.references);
	assert(backing.voltage==825000);
	return 0;
}
