/* SPDX-License-Identifier: GPL-2.0-only */
/* Real owner/probe functions; Linux module/device lookup is a boundary fixture. */
#include "gpu_supply_proxy_boundary.h"
#include "pen_gpu_supply.c"
#include "pen_gpu_proxy.c"

struct platform_device { struct device dev; };
static struct platform_device *target;
static struct pen_gpu_supply *owner;
static struct pen_gpu_proxy *proxy;
static struct regulator *consumer;
static int voltage, identity, probe_status;
static char trial[] = "0123456789abcdef";
static struct platform_device *(*platform_get)(const char *);
static unsigned symbol_refs;
static struct platform_device *fixture_platform_get(const char *s) { (void)s; return target; }
static void fixture_symbol_put(void) { assert(!target && symbol_refs==1); --symbol_refs; }
#define symbol_put(name) fixture_symbol_put()
#include "gpu_owner_probe.inc"

int main(int argc, char **argv)
{
	assert(argc == 2);
	assert(owner_only);
	struct regulator physical = { .voltage = 825000 };
	struct device_node node = { .full_name = "/gpu@ff320000" };
	struct platform_device gpu = { .dev = { .of_node = &node, .references = 2,
		.source = &physical, .name = "ff320000.gpu" } };
	assert(!test_alias_live(&gpu.dev));
	(void)test_seed_foreign_alias;
	int expected = 0;
	if (!strcmp(argv[1], "read-failed")) { read_fails = true; expected = -EIO; }
	else if (!strcmp(argv[1], "lookup-failed")) { get_fails = true; expected = -ENODEV; }
	else if (!strcmp(argv[1], "allocation-failed")) { allocation_fails = true; expected = -ENOMEM; }
	else if (!strcmp(argv[1], "module-going")) { module_going = true; expected = -ENODEV; }
	else if (!strcmp(argv[1], "zero-voltage")) { physical.voltage = 0; expected = -EINVAL; }
	else assert(!strcmp(argv[1], "normal") || !strcmp(argv[1], "repeated") ||
		    !strcmp(argv[1], "platform-borrow"));
	unsigned rounds = !strcmp(argv[1], "repeated") ? 10 : 1;
	for (unsigned i = 0; i < rounds; ++i) {
		target = &gpu;
		if (!strcmp(argv[1], "platform-borrow")) { platform_get=fixture_platform_get; symbol_refs=1; }
		identity = 0; probe_status = -EBUSY;
		assert(pen_gpu_probe_owner() == expected);
		if (!expected) assert(identity == 1 && probe_status == 0 && voltage == 825000);
		else assert(!identity && probe_status == -EBUSY);
		assert(!pen_gpu_probe_release() && !owner && !target && !proxy && !consumer);
		assert(gpu.dev.references == 1 && !physical.references && !physical.held);
		assert(!module_refs && !pen_gpu_supplies_count && list_empty(&pen_gpu_supplies));
		assert(!platform_get && !symbol_refs);
		assert(!roots && !providers && !published_provider);
		assert(!enables && !disables && !writes);
		assert(!pen_gpu_probe_release());
		if (i + 1 < rounds) gpu.dev.references = 2;
	}
	return 0;
}
