/* SPDX-License-Identifier: GPL-2.0-only */
/* Real helper + extracted Mali init/exit; registration and probe IO are boundaries. */
#include "gpu_platform_boundary.h"
#include "../kernel-compat/pen_gpu_platform.c"

#define PEN_GPU_STOCK_PLATFORM_HANDOFF 1
#define CONFIG_OF 1
#define KERNEL_VERSION(a,b,c) (((a)<<16)|((b)<<8)|(c))
#define LINUX_VERSION_CODE KERNEL_VERSION(5,10,160)
#define PROBE_FORCE_SYNCHRONOUS 2
static pthread_mutex_t kbase_probe_mutex;
static void mutex_init(pthread_mutex_t *m) { assert(!pthread_mutex_init(m,NULL)); }
struct platform_device_id { const char *name; unsigned long data; };
struct platform_driver {
	struct { const char *name; unsigned probe_type; const void *of_match_table; bool suppress_bind_attrs; } driver;
	const struct platform_device_id *id_table;
	bool prevent_deferred_probe;
};
static struct platform_driver kbase_platform_driver = { .driver.name="mali" };
static bool register_fails, probe_fails, helper_missing, expected_legacy, restore_guard_changed;
static unsigned missing_symbol, symbol_refs, driver_registers, driver_unregisters;
static bool kbase_pen_platform_target(struct platform_device *pdev);

static void *__symbol_get(const char *name)
{
	unsigned index;
	void *address;
	if (!strcmp(name,"pen_gpu_platform_get_device")) { index=1; address=pen_gpu_platform_get_device; }
	else if (!strcmp(name,"pen_gpu_platform_allow_driver")) { index=2; address=pen_gpu_platform_allow_driver; }
	else { assert(!strcmp(name,"pen_gpu_platform_restore_guard")); index=3; address=pen_gpu_platform_restore_guard; }
	if (helper_missing || missing_symbol==index) return NULL;
	++module_refs; ++symbol_refs; return address;
}
static void __symbol_put(const char *name)
{
	assert(!strcmp(name,"pen_gpu_platform_get_device") || !strcmp(name,"pen_gpu_platform_allow_driver") ||
	       !strcmp(name,"pen_gpu_platform_restore_guard"));
	assert(module_refs && symbol_refs); --module_refs; --symbol_refs;
}
static int platform_driver_register(struct platform_driver *driver)
{
	assert(driver==&kbase_platform_driver);
	++driver_registers;
	if (!expected_legacy) {
		assert(driver->driver.probe_type==PROBE_FORCE_SYNCHRONOUS);
		assert(!driver->driver.of_match_table && driver->prevent_deferred_probe && driver->driver.suppress_bind_attrs);
		assert(driver->id_table && !strcmp(driver->id_table[0].name,"ff320000.gpu") && !driver->id_table[1].name);
	}
	if (register_fails) return -EIO;
	struct platform_device *p=gpu_node.enabled?&foreign:owned;
	if (!expected_legacy) {
		struct platform_device unrelated={0};
		assert(kbase_pen_platform_target(p));
		assert(!kbase_pen_platform_target(NULL) && !kbase_pen_platform_target(&unrelated));
	}
	if (!probe_fails) {
		assert(p && !p->dev.driver);
		assert(gpu_node.enabled || (driver_admitted && !strcmp(p->driver_override,"mali")));
		p->dev.driver=&driver->driver;
	}
	return 0;
}
static void platform_driver_unregister(struct platform_driver *driver)
{
	struct platform_device *p=gpu_node.enabled?&foreign:owned;
	assert(driver==&kbase_platform_driver && p);
	assert(gpu_node.enabled || (driver_admitted && module_refs==4));
	++driver_unregisters;
	if (!probe_fails) { assert(p->dev.driver==&driver->driver); p->dev.driver=NULL; }
	if (restore_guard_changed) { free(p->driver_override); p->driver_override=strdup("foreign"); }
}
#include "g17_platform_handoff.inc"

int main(int argc,char **argv)
{
	assert(argc==2);
	const char *scenario=argv[1];
	admit_disabled=true; strcpy(trial,"0123456789abcdef");
	foreign.dev.references=1;
	if (!strcmp(scenario,"legacy-probe-failed")) {
		(void)&kbase_pen_platform_prepare;
		expected_legacy=probe_fails=true;
		assert(kbase_driver_init()==0 && driver_registers==1 && !driver_unregisters);
		assert(!pthread_mutex_destroy(&kbase_probe_mutex));
		return 0;
	}
	strcpy(pen_platform_trial,trial);
	bool enabled=!strncmp(scenario,"enabled-",8);
	bool factory=!enabled && strcmp(scenario,"helper-missing");
	if (enabled) {
		gpu_node.enabled=true; foreign_device=true;
		foreign.dev.of_node=&gpu_node;
		assert(!pthread_mutex_init(&foreign.dev.mutex,NULL));
	} else if (factory) assert(pen_gpu_platform_init()==0);
	else helper_missing=true;
	int expected=0;
	if (!strcmp(scenario,"bad-token")) { pen_platform_trial[0]='X'; expected=-EPERM; }
	else if (!strcmp(scenario,"stale-token")) { pen_platform_trial[0]='f'; expected=-ESTALE; }
	else if (!strcmp(scenario,"helper-missing")) expected=-ENODEV;
	else if (!strncmp(scenario,"symbol-",7)) { missing_symbol=strtoul(scenario+7,NULL,10); expected=-ENODEV; }
	else if (!strcmp(scenario,"register-failed") || !strcmp(scenario,"enabled-register-failed")) {
		register_fails=true; expected=-EIO;
	} else if (!strcmp(scenario,"probe-failed") || !strcmp(scenario,"enabled-probe-failed")) {
		probe_fails=true; expected=-ENODEV;
	} else if (!strcmp(scenario,"enabled-foreign-bound")) {
		foreign.dev.driver=&foreign; expected=-EBUSY;
	} else if (!strcmp(scenario,"restore-guard-changed")) {
		restore_guard_changed=true;
	} else assert(!strcmp(scenario,"normal") || !strcmp(scenario,"enabled-normal"));
	assert(kbase_driver_init()==expected);
	if (!expected) {
		assert(kbase_pen_platform_bound());
		assert(enabled || (driver_admitted && module_refs==4 && owned->dev.references==3));
		kbase_driver_exit();
		assert(driver_registers==1 && driver_unregisters==1);
	}
	assert(!pen_platform_device && !pen_platform_get && !pen_platform_allow && !pen_platform_restore);
	assert(!pen_platform_admitted && !symbol_refs);
	if (restore_guard_changed) {
		/* The client is gone; only independent helper-owned storage stays live. */
		assert(driver_admitted && module_refs==1 && owned->dev.references==2);
		assert(registered_device==owned && !unregisters && errors==1);
		assert(!pthread_mutex_destroy(&kbase_probe_mutex));
		return 0;
	}
	assert(!driver_admitted && !module_refs);
	if (probe_fails) assert(driver_registers==1 && driver_unregisters==1);
	if (register_fails) assert(driver_registers==1 && !driver_unregisters);
	if (expected && !probe_fails && !register_fails) assert(!driver_registers && !driver_unregisters);
	if (factory) {
		assert(pen_gpu_platform_guarded(owned));
		pen_gpu_platform_exit();
		assert(allocations==releases && !registered_device && gpu_node.references==1);
	}
	if (enabled) {
		assert(foreign.dev.references==1 && !allocations && !unregisters);
		assert(!pthread_mutex_destroy(&foreign.dev.mutex));
	}
	assert(!pthread_mutex_destroy(&kbase_probe_mutex));
	return 0;
}
