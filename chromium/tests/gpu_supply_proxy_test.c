/* SPDX-License-Identifier: GPL-2.0-only */
/* The registration model is a boundary fixture, NOT a real Linux probe test. */
#include "gpu_supply_proxy_boundary.h"
#include "pen_gpu_supply.c"
#include "pen_gpu_proxy.c"

int main(int argc, char **argv)
{
	assert(argc == 2);
	const char *scenario = argv[1];
	struct regulator physical = { .voltage = 800000 };
	struct device_node node = { .full_name = "/gpu@ff320000" };
	struct device dev = { .of_node = &node, .references = 1, .source = &physical,
		.name = "ff320000.gpu" };
	root_fails = !strcmp(scenario, "root-failed");
	register_fails = !strcmp(scenario, "register-failed");
	alias_fails = !strcmp(scenario, "alias-failed");
	enumeration_fails = !strcmp(scenario, "enumeration-failed");
	native_registration = !strcmp(scenario, "native-registration-refs");
	if (alias_fails) { foreign_alias = true; test_seed_foreign_alias(&dev); }
	struct pen_gpu_proxy *proxy = pen_gpu_proxy_attach(&dev, "mali");
	if (root_fails || register_fails || alias_fails || enumeration_fails) {
		assert(IS_ERR(proxy) && !module_refs && !roots && !providers);
		assert(dev.references == 1 && !physical.references && source_gets == source_puts);
		assert(!enables && !disables && !writes && !alias_removals);
		assert(test_alias_live(&dev) == foreign_alias);
		return 0;
	}
	assert(!IS_ERR(proxy) && roots == 1 && providers == 1 && test_alias_live(&dev));
	assert(module_refs == 1 && !enables && !writes);
	assert(PTR_ERR(pen_gpu_proxy_attach(&dev, "mali")) == -EBUSY);
	unsigned rounds = !strcmp(scenario, "repeated") ? 10 : 1;
	for (unsigned round = 0; round < rounds; ++round) {
		struct regulator *client = regulator_get_optional(&dev, "mali");
		assert(client->provider && regulator_count_voltages(client) == 3);
		assert(regulator_list_voltage(client, 1) == 900000 && regulator_get_linear_step(client) == 100000);
		struct pen_gpu_proxy_status status;
		if (native_registration) {
			assert(!pen_gpu_proxy_get_status(proxy, &status) && !status.logical_enabled);
			regulator_put(client);
			assert(pen_gpu_proxy_detach(&proxy) == -EBUSY && !proxy && !test_alias_live(&dev));
			assert(!enables && !disables && !writes && !source_puts);
			assert(roots == 1 && providers == 1 && module_refs == 1);
			assert(!list_empty(&pen_gpu_proxy_retained));
			assert(PTR_ERR(pen_gpu_proxy_attach(&dev, "mali")) == -EBUSY);
			return 0;
		}
		if (!strcmp(scenario, "idle-consumer") || !strcmp(scenario, "held-consumer")) {
			if (!strcmp(scenario, "held-consumer")) assert(!regulator_enable(client));
			assert(pen_gpu_proxy_detach(&proxy) == -EBUSY && !proxy && !test_alias_live(&dev));
			assert(fake_clock >= 1000000000ULL && fake_clock <= 1004000000ULL);
			assert(roots == 1 && providers == 1 && !source_puts);
			assert(client->provider->desc->ops->get_status(client->provider) == REGULATOR_STATUS_ERROR);
			unsigned io = enables + disables + writes + reads;
			if (client->held) assert(!regulator_disable(client));
			else assert(regulator_enable(client) == -ENODEV);
			regulator_put(client);
			assert(io == enables + disables + writes + reads && module_refs == 1);
			assert(PTR_ERR(pen_gpu_proxy_attach(&dev, "mali")) == -EBUSY);
			assert(!list_empty(&pen_gpu_proxy_retained));
			return 0;
		}
		bool fault = strcmp(scenario, "normal") && strcmp(scenario, "repeated");
		if (!strcmp(scenario, "voltage-failed") || !strcmp(scenario, "readback-failed")) {
			write_fails = !strcmp(scenario, "voltage-failed"); readback_fails = !write_fails;
			assert(regulator_set_voltage(client, 900000, 950000) == -EIO);
		} else {
			enable_error_phase = !strcmp(scenario, "enable-failed") ? 1 : 0;
			int result = regulator_enable(client);
			assert(result == (enable_error_phase ? -EIO : 0));
			if (!enable_error_phase) {
				if (!fault) {
					struct regulator *second = regulator_get_optional(&dev, "mali");
					unsigned before_enables = enables, before_disables = disables;
					assert(!regulator_enable(second) && enables == before_enables);
					assert(!regulator_disable(client) && disables == before_disables);
					regulator_put(client); client = second;
				}
				disable_error_phase = !strcmp(scenario, "disable-before") ? 1 :
					!strcmp(scenario, "disable-after") ? 2 : 0;
				assert(!regulator_disable(client));
			}
		}
		assert(!pen_gpu_proxy_get_status(proxy, &status));
		assert(status.error == (fault ? -EIO : 0) && !status.logical_enabled);
		if (fault) {
			assert(status.backing.state == PEN_GPU_SUPPLY_QUARANTINED);
			unsigned io = enables + disables + writes + reads;
			assert(regulator_enable(client) == -EIO);
			assert(regulator_set_voltage(client, 800000, 900000) == -EIO);
			assert(io == enables + disables + writes + reads);
		}
		regulator_put(client);
		u64 before_close = fake_clock;
		assert(pen_gpu_proxy_detach(&proxy) == (fault ? -EIO : 0));
		assert(fake_clock > before_close && fake_clock - before_close <= 4000000);
		assert(!proxy && !test_alias_live(&dev) && !roots && !providers);
		assert(!pen_gpu_proxy_detach(&proxy));
		if (fault) {
			assert(module_refs == 1 && !source_puts && dev.references == 2 && physical.references == 1);
			assert(PTR_ERR(pen_gpu_proxy_attach(&dev, "mali")) == -EBUSY);
			return 0;
		}
		assert(!module_refs && dev.references == 1 && !physical.references && !physical.held);
		assert(source_gets == source_puts);
		if (round + 1 < rounds) { proxy = pen_gpu_proxy_attach(&dev, "mali"); assert(!IS_ERR(proxy)); }
	}
	pen_gpu_supply_exit();
	return 0;
}
