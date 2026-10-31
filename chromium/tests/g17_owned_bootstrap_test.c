/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual Mali entry and production policy/domain; bus/factory are boundaries. */
#define main policy_fixture_main
#define selector fixture_selector
#include "gpu_opps_test.c"
#undef main
#undef selector
#ifdef THERMAL_TEST
#include "gpu_thermal_boundary.h"
#include "../kernel-compat/pen_gpu_thermal.c"
#define PEN_GPU_STOCK_OWNED_PM 1
#define PEN_GPU_STOCK_OWNED_RESOURCES 1
#define PEN_GPU_STOCK_OWNED_THERMAL 1
#define CONFIG_MALI_BIFROST_DEVFREQ 1
struct kbase_device { struct device *dev; };
static int devfreq_error;
static int kbase_devfreq_init(struct kbase_device *kbdev) { assert(kbdev); return devfreq_error; }
#endif

#define PEN_GPU_STOCK_PLATFORM_HANDOFF 1
#define PEN_GPU_STOCK_OWNED_BOOTSTRAP 1
#if defined(GUARDED_TEST) && !defined(CONTROL_BINDING)
#define PEN_GPU_STOCK_GUARDED_BINDING 1
#endif
#define CONFIG_OF 1
#define KERNEL_VERSION(a,b,c) (((a)<<16)|((b)<<8)|(c))
#define LINUX_VERSION_CODE KERNEL_VERSION(5,10,160)
#define PROBE_FORCE_SYNCHRONOUS 2
#ifndef READ_ONCE
#define READ_ONCE(value) __atomic_load_n(&(value),__ATOMIC_ACQUIRE)
#endif
#define EPERM 1
#define ESTALE 116
#define __init
#define __exit
#define module_param_string(...)
#define pr_info(...) do { if (0) printf(__VA_ARGS__); } while (0)
#define pr_err(...) do { ++reported_errors; if (0) printf(__VA_ARGS__); } while (0)

struct platform_device { struct device dev; };
struct platform_device_id { const char *name; unsigned long data; };
struct platform_driver {
	struct { const char *name; unsigned probe_type; const void *of_match_table; bool suppress_bind_attrs; } driver;
	const struct platform_device_id *id_table;
	bool prevent_deferred_probe;
};
static struct platform_driver kbase_platform_driver={.driver.name="mali"};
static struct mutex kbase_probe_mutex;
static struct platform_device device;
static bool missing_node, missing_factory, admitted, register_fails, probe_fails;
static bool restored_foreign, failed_drain;
static bool foreign_on_register, factory_lease;
static unsigned symbol_refs, missing_symbol, registered, unregistered, reported_errors, unregister_operations;

static struct device_node *of_find_node_by_path(const char *path)
{ assert(!strcmp(path,"/gpu@ff320000")); if (missing_node) return NULL; ++gpu.references; return &gpu; }
#ifndef PEN_GPU_STOCK_GUARDED_BINDING
static bool of_device_is_available(struct device_node *node)
{ assert(node==&gpu); return !gpu.disabled; }
static struct platform_device *of_find_device_by_node(struct device_node *node)
{ assert(node==&gpu); get_device(&device.dev); return &device; }
#endif
static struct platform_device *factory_get(const char *token)
{
	if (strcmp(token,"0123456789abcdef")) return ERR_PTR(-ESTALE);
	if (device.dev.driver || admitted) return ERR_PTR(-EBUSY);
	get_device(&device.dev); return &device;
}
static int factory_allow(struct platform_device *pdev,const char *token,const char *name)
{
	assert(pdev==&device && !strcmp(token,"0123456789abcdef"));
#if defined(GUARDED_TEST) && !defined(CONTROL_BINDING)
	assert(!strcmp(name,"pen-mali-0123456789abcdef"));
#else
	assert(!strcmp(name,"mali"));
#endif
	assert(!admitted && !pdev->dev.driver); admitted=true; return 0;
}
static int factory_restore(struct platform_device *pdev,const char *token)
{
	assert(pdev==&device && !strcmp(token,"0123456789abcdef") && admitted);
	if (restored_foreign || pdev->dev.driver) return -EBUSY;
	admitted=false; return 0;
}
static int factory_begin(struct platform_device *pdev,const char *token)
{
	assert(pdev==&device && !strcmp(token,"0123456789abcdef") && admitted && !factory_lease);
	device_lock(&pdev->dev);
	if (restored_foreign || pdev->dev.driver) {
		device_unlock(&pdev->dev); return -EBUSY;
	}
	factory_lease=true; return 0;
}
static int factory_end(struct platform_device *pdev,const char *token,bool release)
{
	assert(pdev==&device && !strcmp(token,"0123456789abcdef") && admitted && factory_lease);
	assert(pthread_mutex_trylock(&device_mutex)==EBUSY);
	if (release) admitted=false;
	factory_lease=false; device_unlock(&pdev->dev); return 0;
}
static void *__symbol_get(const char *name)
{
	unsigned index; void *address;
	if (!strcmp(name,"pen_gpu_platform_get_device")) { index=1; address=factory_get; }
	else if (!strcmp(name,"pen_gpu_platform_allow_driver")) { index=2; address=factory_allow; }
	else if (!strcmp(name,"pen_gpu_platform_restore_guard")) { index=3; address=factory_restore; }
	else if (!strcmp(name,"pen_gpu_platform_begin_release")) { index=4; address=factory_begin; }
	else { assert(!strcmp(name,"pen_gpu_platform_end_release")); index=5; address=factory_end; }
	if (missing_factory || missing_symbol==index) return NULL;
	++symbol_refs; return address;
}
static void __symbol_put(const char *name)
{ (void)name; assert(symbol_refs); --symbol_refs; }
static bool kbase_pen_platform_target(struct platform_device *pdev);
#ifdef THERMAL_TEST
int kbase_pen_power_context(struct kbase_device *,struct pen_gpu_domain **,struct pen_gpu_opps **);
#endif
static int platform_driver_register(struct platform_driver *driver)
{
	assert(driver==&kbase_platform_driver && kbase_pen_platform_target(&device));
	assert(driver->driver.probe_type==PROBE_FORCE_SYNCHRONOUS && !driver->driver.of_match_table);
	assert(driver->id_table && !strcmp(driver->id_table[0].name,"ff320000.gpu"));
#if defined(GUARDED_TEST) && !defined(CONTROL_BINDING)
	assert(admitted && !strcmp(driver->driver.name,"pen-mali-0123456789abcdef"));
#endif
	/* This is where the real bus can attach genpd, before the Mali probe. */
	assert(pen_gpu_domains_count==1 && pen_gpu_opp_owners_count==1);
	for (unsigned i=0;i<4;++i) assert(clocks[i].active==3);
	assert(device.dev.source->held==1);
#ifdef THERMAL_TEST
	assert(device.dev.source->voltage==825000 && registered_notifier && qos_owner);
	assert(sensor_reads>=2 && pen_gpu_thermals_count==1);
	struct kbase_device kbdev={.dev=&device.dev};
	struct pen_gpu_domain *owned_domain; struct pen_gpu_opps *owned_policy;
	assert(!kbase_pen_power_context(&kbdev,&owned_domain,&owned_policy));
#else
	assert(device.dev.source->voltage==925000);
#endif
	++registered;
	if (register_fails) return -EIO;
	if (foreign_on_register) device.dev.driver=&device;
	else if (!probe_fails) device.dev.driver=&driver->driver;
	return 0;
}
static void platform_driver_unregister(struct platform_driver *driver)
{
	assert(driver==&kbase_platform_driver && registered==1 && !unregistered);
	assert(pen_gpu_domains_count==1 && device.dev.source->held==1);
	for (unsigned i=0;i<4;++i) assert(clocks[i].active==3);
#ifdef THERMAL_TEST
	/* Stop must join thermal callbacks before beginning the real bus teardown. */
	assert(!registered_notifier && qos_owner);
#endif
	++unregistered;
	unregister_operations=operation_count;
	if (device.dev.driver==&driver->driver) device.dev.driver=NULL;
}
#include "g17_owned_bootstrap.inc"

int main(int argc,char **argv)
{
	assert(argc==2); const char *scenario=argv[1];
	setup(5);
	struct regulator backing={.voltage=825000};
	device.dev=(struct device){.of_node=&gpu,.source=&backing,.references=1};
	strcpy(pen_platform_trial,"0123456789abcdef");
	int expected=0;
	if (!strcmp(scenario,"disabled-normal") || !strcmp(scenario,"stale-token") ||
	    !strcmp(scenario,"missing-factory") || !strncmp(scenario,"symbol-",7) ||
	    !strcmp(scenario,"restore-foreign") || !strcmp(scenario,"foreign-on-register")) gpu.disabled=true;
	if (!strcmp(scenario,"bad-token")) { pen_platform_trial[0]='X'; expected=-EPERM; }
	else if (!strcmp(scenario,"stale-token")) { pen_platform_trial[0]='f'; expected=-ESTALE; }
	else if (!strcmp(scenario,"missing-node")) { missing_node=true; expected=-ENODEV; }
	else if (!strcmp(scenario,"missing-factory")) { missing_factory=true; expected=-ENODEV; }
	else if (!strcmp(scenario,"enabled-missing-factory")) { missing_factory=true; expected=-ENODEV; }
	else if (!strncmp(scenario,"symbol-",7)) { missing_symbol=strtoul(scenario+7,NULL,10); expected=-ENODEV; }
	else if (!strcmp(scenario,"foreign-driver")) { device.dev.driver=&device; expected=-EBUSY; }
	else if (!strcmp(scenario,"existing-table")) { existing_empty=1; expected=-EBUSY; }
	else if (!strcmp(scenario,"calibration-fails")) { cell_read_error="pvtm"; expected=-EIO; }
	else if (!strcmp(scenario,"clock-get-fails")) { clock_get_error=2; expected=-ENODEV; }
	else if (!strcmp(scenario,"prepare-clock-fails")) { clock_prepare_error=2; expected=-EIO; }
	else if (!strcmp(scenario,"prepare-voltage-fails")) { voltage_read_override=800000; expected=-EIO; }
	else if (!strcmp(scenario,"unknown-rate")) { clocks[0].rate=900000000; expected=-EINVAL; }
	else if (!strcmp(scenario,"register-fails")) { register_fails=true; expected=-EIO; }
	else if (!strcmp(scenario,"probe-fails")) { probe_fails=true; expected=-ENODEV; }
	else if (!strcmp(scenario,"foreign-on-register")) { foreign_on_register=true; expected=-ENODEV; }
	else if (!strcmp(scenario,"restore-foreign")) restored_foreign=true;
	else if (!strcmp(scenario,"failed-drain")) failed_drain=true;
#ifdef THERMAL_TEST
	else if (!strcmp(scenario,"initial-temperature-fails")) { sensor_error=-EIO; expected=-EIO; }
	else if (!strcmp(scenario,"initial-qos-fails")) { qos_add_error=true; expected=-EIO; }
	else if (!strcmp(scenario,"thermal-live") || !strcmp(scenario,"thermal-worker-fails")) {}
#endif
	else assert(!strcmp(scenario,"normal") || !strcmp(scenario,"disabled-normal") || !strcmp(scenario,"release-lock-held") ||
		    !strcmp(scenario,"metadata-borrowed") || !strcmp(scenario,"off-vote-fails"));
	unsigned retained_operations=0;
	assert(kbase_driver_init()==expected);
#ifdef THERMAL_TEST
	struct kbase_device wrapper_device={.dev=&device.dev};
	devfreq_error=-EIO; assert(kbase_backend_devfreq_init(&wrapper_device)==-EIO);
	devfreq_error=0; assert(!kbase_backend_devfreq_init(&wrapper_device));
#endif
	if (!expected) {
		assert(kbase_pen_platform_bound());
#ifdef THERMAL_TEST
		assert(!kbase_pen_thermal_refresh(&wrapper_device));
#endif
#ifndef CONTROL
		if (failed_drain) assert(!pen_gpu_domain_activate(pen_power_domain));
#endif
		if (!strcmp(scenario,"metadata-borrowed")) borrow_on_remove=true;
		if (!strcmp(scenario,"off-vote-fails")) write_fails=true;
#ifdef THERMAL_TEST
		if (!strncmp(scenario,"thermal-",8)) {
			if (!strcmp(scenario,"thermal-worker-fails")) sensor_error=-EIO;
			else sensor_temp=80000;
			int payload=0; notify_temperature(SYSTEM_MONITOR_CHANGE_TEMP,&payload);
			run_thermal_work(&pen_power_thermal->work);
			if (sensor_error) {
				assert(pen_gpu_thermal_error(pen_power_thermal)==-EIO);
				struct pen_gpu_domain *d;struct pen_gpu_opps *p;
				assert(kbase_pen_power_context(&wrapper_device,&d,&p)==-EIO);
				assert(kbase_pen_thermal_refresh(&wrapper_device)==-EIO);
			}
		}
#endif
		retained_operations=operation_count;
		kbase_driver_exit();
	}
	assert(!symbol_refs && !pen_platform_device && !pen_platform_get && !pen_platform_allow && !pen_platform_restore);
#ifndef CONTROL
	assert(!pen_power_domain && !pen_power_policy);
#endif
	assert(gpu.references==1);
#ifdef THERMAL_TEST
	assert(!pen_power_thermal && !registered_notifier);
#endif
#if defined(GUARDED_TEST)
	if (foreign_on_register || restored_foreign) {
		unsigned held_modules=3,held_devices=4;
#ifdef THERMAL_TEST
		++held_modules; ++held_devices;
		assert(qos_owner && pen_gpu_thermals_count==1);
#endif
		assert(core.added && module_refs==held_modules && device.dev.references==held_devices && pen_gpu_domains_count==1);
		assert(backing.held==1 && admitted && !factory_lease && reported_errors);
		assert(operation_count==unregister_operations);
		if (restored_foreign) assert(operation_count==retained_operations);
		return 0;
	}
#else
	(void)retained_operations;
#endif
	if (!strcmp(scenario,"prepare-clock-fails") || !strcmp(scenario,"prepare-voltage-fails") ||
	    failed_drain || !strcmp(scenario,"off-vote-fails") || !strcmp(scenario,"thermal-worker-fails")) {
		assert(pen_gpu_domains_count==1 && module_refs==2 && device.dev.references==3 && !core.exists);
		assert(backing.held==1 && reported_errors);
#if defined(GUARDED_TEST)
		assert(admitted && !factory_lease);
#endif
		return 0;
	}
	if (borrow_on_remove) {
		assert(!pen_gpu_domains_count && module_refs==1 && device.dev.references==2 && core.exists);
		assert(!backing.held && backing.voltage==825000 && reported_errors);
#if defined(GUARDED_TEST)
		assert(admitted && !factory_lease);
#endif
		return 0;
	}
	check_closed(&device.dev);
	assert(!pen_gpu_domains_count && !backing.held && !backing.references && backing.voltage==825000);
	assert(registered==(!expected || register_fails || probe_fails));
	assert(unregistered==(!expected || probe_fails));
	assert(admitted==restored_foreign);
	assert(reported_errors==(unsigned)restored_foreign);
	mutex_destroy(&kbase_probe_mutex);
	return 0;
}
