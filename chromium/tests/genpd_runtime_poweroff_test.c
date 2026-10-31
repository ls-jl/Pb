/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual RPM/genpd methods; driver/provider operations are explicit spies. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#define EIO 5
#define EINVAL 22
#define EBUSY 16
#define RPM_ACTIVE 0
#define RPM_SUSPENDED 1
#define IS_ERR(p) ((uintptr_t)(p)>=(uintptr_t)-4095)
#define dev_dbg(dev,...) ((void)(dev))
typedef int64_t ktime_t;
typedef int64_t s64;
struct device;
struct governor { bool (*suspend_ok)(struct device *); };
struct generic_pm_domain { struct governor *gov; bool max_off_time_changed; };
struct gpd_timing_data { s64 suspend_latency_ns; bool constraint_changed; };
struct genpd_dev_data { struct gpd_timing_data td; };
struct device { struct { unsigned disable_depth; int runtime_status; bool needs_force_resume; } power; };
static struct generic_pm_domain domain;
static struct genpd_dev_data timing;
static bool hardware_on=true,skip_provider,need_resume;
static int provider_error,driver_error;
static unsigned provider_calls,driver_calls;
static struct genpd_dev_data *dev_gpd_data(struct device *dev) { assert(dev); return &timing; }
static bool pm_runtime_enabled(struct device *dev) { return !dev->power.disable_depth; }
static void pm_runtime_disable(struct device *dev) { ++dev->power.disable_depth; }
static void pm_runtime_enable(struct device *dev) { assert(dev->power.disable_depth); --dev->power.disable_depth; }
static bool pm_runtime_status_suspended(struct device *dev) { return dev->power.runtime_status==RPM_SUSPENDED; }
static bool pm_runtime_need_not_resume(struct device *dev) { assert(dev); return !need_resume; }
static void pm_runtime_set_suspended(struct device *dev) { dev->power.runtime_status=RPM_SUSPENDED; }
static void __update_runtime_status(struct device *dev,int status) { dev->power.runtime_status=status; }
static struct generic_pm_domain *dev_to_genpd(struct device *dev) { assert(dev); return &domain; }
static int __genpd_runtime_suspend(struct device *dev) { assert(dev); ++driver_calls; return driver_error; }
static int __genpd_runtime_resume(struct device *dev) { assert(dev); return 0; }
static int genpd_stop_dev(struct generic_pm_domain *pd,struct device *dev) { assert(pd==&domain && dev); return 0; }
static bool irq_safe_dev_in_no_sleep_domain(struct device *dev,struct generic_pm_domain *pd)
{ assert(dev && pd==&domain); return skip_provider; }
static void genpd_lock(struct generic_pm_domain *pd) { assert(pd==&domain); }
static void genpd_unlock(struct generic_pm_domain *pd) { assert(pd==&domain); }
static int genpd_power_off(struct generic_pm_domain *pd,bool runtime,int depth)
{
	assert(pd==&domain && runtime && !depth); ++provider_calls;
	if (!provider_error) hardware_on=false;
	return provider_error;
}
static ktime_t ktime_get(void) { return 0; }
static ktime_t ktime_sub(ktime_t a,ktime_t b) { return a-b; }
static s64 ktime_to_ns(ktime_t value) { return value; }
static int genpd_runtime_suspend(struct device *dev);
#define RPM_GET_CALLBACK(dev,callback) ((void)(dev),genpd_runtime_suspend)
#include "genpd_runtime_methods.inc"

int main(int argc,char **argv)
{
	assert(argc==2); struct device dev={.power.runtime_status=RPM_ACTIVE};
	if (!strcmp(argv[1],"provider-fails")) provider_error=-EIO;
	else if (!strcmp(argv[1],"provider-skipped")) skip_provider=true;
	else if (!strcmp(argv[1],"driver-fails")) driver_error=-EIO;
	else if (!strcmp(argv[1],"force-resume")) { need_resume=true; provider_error=-EIO; }
	else assert(!strcmp(argv[1],"normal"));
	int result=pm_runtime_force_suspend(&dev);
	assert(driver_calls==1);
	if (driver_error) {
		assert(result==-EIO && pm_runtime_enabled(&dev) && hardware_on && !provider_calls);
	} else {
		assert(!result && pm_runtime_status_suspended(&dev) && !pm_runtime_enabled(&dev));
		assert(provider_calls==(unsigned)!skip_provider);
		assert(hardware_on==(provider_error || skip_provider));
		assert(dev.power.needs_force_resume==need_resume);
	}
	return 0;
}
