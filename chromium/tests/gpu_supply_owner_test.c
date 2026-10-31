/* SPDX-License-Identifier: GPL-2.0-only */
/* Compile the unmodified production helper; only Linux boundaries are mocked. */
#include "gpu_supply_test_boundary.h"
#include <stdio.h>
#include "pen_gpu_supply.c"

static void *enable_thread(void *owner)
{ assert(!pen_gpu_supply_enable(owner)); return NULL; }
static void *open_thread(void *dev) { return pen_gpu_supply_get(dev, "mali"); }

int main(int argc, char **argv)
{
	assert(argc == 2);
	const char *scenario = argv[1];
	struct regulator physical = { .voltage = 800000 };
	struct device_node node = { .full_name = "/gpu@ff320000" };
	struct device dev = { .of_node = &node, .references = 1, .source = &physical };
	struct pen_gpu_supply *owner;
	struct pen_gpu_supply_status status;
	assert(!pen_gpu_supply_init());
	if (!strcmp(scenario, "oom")) {
		allocation_fails = true;
		assert(PTR_ERR(pen_gpu_supply_get(&dev, "mali")) == -ENOMEM);
		assert(!module_refs && !source_gets && !source_puts && dev.references == 1);
		return 0;
	}
	if (!strcmp(scenario, "opening-duplicate")) {
		pthread_t thread;
		void *result;
		pause_get = true;
		assert(!pthread_create(&thread, NULL, open_thread, &dev));
		assert(!pthread_mutex_lock(&io_lock));
		while (!entered_get) assert(!pthread_cond_wait(&io_condition, &io_lock));
		assert(PTR_ERR(pen_gpu_supply_get(&dev, "mali")) == -EBUSY);
		assert(source_gets == 1 && module_refs == 1);
		resume_get = true; assert(!pthread_cond_broadcast(&io_condition));
		assert(!pthread_mutex_unlock(&io_lock));
		assert(!pthread_join(thread, &result));
		owner = result; assert(!IS_ERR(owner));
		assert(!pen_gpu_supply_put(&owner) && !module_refs && source_gets == source_puts);
		return 0;
	}

	if (!strcmp(scenario, "invalid")) {
		char long_path[PEN_GPU_SUPPLY_PATH_MAX + 1];
		memset(long_path, 'a', sizeof(long_path)); long_path[sizeof(long_path) - 1] = 0;
		assert(PTR_ERR(pen_gpu_supply_get(NULL, "mali")) == -EINVAL);
		assert(PTR_ERR(pen_gpu_supply_get(&dev, "wrong")) == -EINVAL);
		node.full_name = long_path;
		assert(PTR_ERR(pen_gpu_supply_get(&dev, "mali")) == -EINVAL);
		assert(pen_gpu_supply_enable(NULL) == -EINVAL);
		assert(pen_gpu_supply_disable(ERR_PTR(-EIO)) == -EINVAL);
		assert(pen_gpu_supply_set_voltage(NULL, 0, 1) == -EINVAL);
		assert(pen_gpu_supply_get_voltage(NULL) == -EINVAL);
		assert(pen_gpu_supply_get_status(NULL, &status) == -EINVAL);
		assert(pen_gpu_supply_put(NULL) == -EINVAL);
		assert(!module_refs && !source_gets && !source_puts && dev.references == 1);
		return 0;
	}
	if (!strcmp(scenario, "module-going") || !strcmp(scenario, "get-failed")) {
		module_going = !strcmp(scenario, "module-going"); get_fails = !module_going;
		owner = pen_gpu_supply_get(&dev, "mali");
		assert(PTR_ERR(owner) == -ENODEV && !module_refs && dev.references == 1);
		assert(!pen_gpu_supplies_count && !source_puts);
		assert(source_gets == (get_fails ? 1u : 0u));
		return 0;
	}
	if (!strcmp(scenario, "capacity")) {
		struct pen_gpu_supply *owners[PEN_GPU_SUPPLY_MAX_OWNERS];
		struct device_node nodes[PEN_GPU_SUPPLY_MAX_OWNERS + 1];
		struct device devices[PEN_GPU_SUPPLY_MAX_OWNERS + 1];
		char paths[PEN_GPU_SUPPLY_MAX_OWNERS + 1][32];
		for (unsigned i = 0; i <= PEN_GPU_SUPPLY_MAX_OWNERS; ++i) {
			snprintf(paths[i], sizeof(paths[i]), "/gpu@%u", i);
			nodes[i].full_name = paths[i];
			devices[i] = (struct device){ .of_node = &nodes[i], .references = 1, .source = &physical };
			owner = pen_gpu_supply_get(&devices[i], "mali");
			if (i == PEN_GPU_SUPPLY_MAX_OWNERS) assert(PTR_ERR(owner) == -ENOSPC);
			else { assert(!IS_ERR(owner)); owners[i] = owner; }
		}
		for (unsigned i = 0; i < PEN_GPU_SUPPLY_MAX_OWNERS; ++i) assert(!pen_gpu_supply_put(&owners[i]));
		assert(!module_refs && source_gets == source_puts && !physical.references);
		pen_gpu_supply_exit();
		return 0;
	}
	owner = pen_gpu_supply_get(&dev, "mali");
	assert(!IS_ERR(owner) && module_refs == 1 && physical.references == 1 && dev.references == 2);
	assert(!pen_gpu_supply_get_status(owner, &status) && status.state == PEN_GPU_SUPPLY_IDLE);
	assert(pen_gpu_supply_disable(owner) == -EALREADY && !disables);
	assert(pen_gpu_supply_set_voltage(owner, 900000, 800000) == -EINVAL && !writes);
	if (!strcmp(scenario, "two-rails")) {
		struct regulator memory = { .voltage = 800000 };
		dev.source = &memory;
		struct pen_gpu_supply *mem_owner = pen_gpu_supply_get(&dev, "mem");
		assert(!IS_ERR(mem_owner) && module_refs == 2 && dev.references == 3);
		assert(!pen_gpu_supply_enable(owner) && !pen_gpu_supply_enable(mem_owner));
		disable_error_phase = 2;
		assert(pen_gpu_supply_disable(owner) == -EIO);
		disable_error_phase = 0;
		unsigned before = disables;
		assert(pen_gpu_supply_disable(owner) == -EIO && disables == before);
		assert(!pen_gpu_supply_put(&mem_owner) && !memory.references && !memory.held);
		assert(pen_gpu_supply_put(&owner) == -EIO && !owner);
		assert(module_refs == 1 && dev.references == 2 && pen_gpu_supplies_count == 1);
		assert(source_puts == 1 && physical.references == 1 && !physical.held);
		return 0;
	}
	if (!strcmp(scenario, "put-active-failed")) {
		assert(!pen_gpu_supply_enable(owner));
		disable_error_phase = 2;
		assert(pen_gpu_supply_put(&owner) == -EIO && !owner);
		assert(!pen_gpu_supply_put(&owner));
		assert(disables == 1 && !source_puts && module_refs == 1 && dev.references == 2);
		return 0;
	}
	if (!strcmp(scenario, "repeated")) {
		for (unsigned i = 0; i < 100; ++i) {
			assert(!pen_gpu_supply_enable(owner));
			assert(!pen_gpu_supply_put(&owner));
			assert(!module_refs && !pen_gpu_supplies_count && dev.references == 1);
			owner = pen_gpu_supply_get(&dev, "mali"); assert(!IS_ERR(owner));
		}
		assert(!pen_gpu_supply_put(&owner));
		assert(!physical.references && !physical.held && source_gets == source_puts);
		return 0;
	}
	if (!strcmp(scenario, "duplicate") || !strcmp(scenario, "recreated")) {
		struct device copy = dev;
		copy.references = 1;
		assert(PTR_ERR(pen_gpu_supply_get(!strcmp(scenario, "duplicate") ? &dev : &copy, "mali")) == -EBUSY);
		assert(source_gets == 1 && module_refs == 1 && copy.references == 1);
	} else if (!strcmp(scenario, "serialized")) {
		pthread_t thread;
		pause_enable = true;
		assert(!pthread_create(&thread, NULL, enable_thread, owner));
		assert(!pthread_mutex_lock(&io_lock));
		while (!entered_enable) assert(!pthread_cond_wait(&io_condition, &io_lock));
		assert(pthread_mutex_trylock(&owner->lock.native) == EBUSY);
		resume_enable = true; assert(!pthread_cond_broadcast(&io_condition));
		assert(!pthread_mutex_unlock(&io_lock));
		assert(!pthread_join(thread, NULL));
	} else if (!strcmp(scenario, "read-failed")) {
		read_fails = true;
		assert(pen_gpu_supply_get_voltage(owner) == -EIO);
		assert(!pen_gpu_supply_get_status(owner, &status) && status.state == PEN_GPU_SUPPLY_IDLE);
	} else if (!strncmp(scenario, "enable-", 7) || !strncmp(scenario, "disable-", 8) ||
		   !strcmp(scenario, "voltage-failed")) {
		bool enabling = !strncmp(scenario, "enable-", 7);
		if (enabling) {
			enable_error_phase = !strcmp(scenario, "enable-before") ? 1 : 2;
			assert(pen_gpu_supply_enable(owner) == -EIO);
		} else if (!strcmp(scenario, "voltage-failed")) {
			write_fails = true;
			assert(pen_gpu_supply_set_voltage(owner, 900000, 950000) == -EIO);
		} else {
			assert(!pen_gpu_supply_enable(owner));
			disable_error_phase = !strcmp(scenario, "disable-before") ? 1 : 2;
			assert(pen_gpu_supply_disable(owner) == -EIO);
		}
		unsigned before[] = { enables, disables, writes, reads };
		assert(!pen_gpu_supply_get_status(owner, &status));
		assert(status.state == PEN_GPU_SUPPLY_QUARANTINED && status.error == -EIO && logs == 1);
		assert(pen_gpu_supply_enable(owner) == -EIO);
		assert(pen_gpu_supply_disable(owner) == -EIO);
		assert(pen_gpu_supply_set_voltage(owner, 800000, 950000) == -EIO);
		assert(pen_gpu_supply_get_voltage(owner) == -EIO);
		assert(pen_gpu_supply_put(&owner) == -EIO && !owner);
		assert(!pen_gpu_supply_put(&owner));
		assert(before[0] == enables && before[1] == disables && before[2] == writes && before[3] == reads);
		assert(!source_puts && module_refs == 1 && dev.references == 2 && physical.references == 1);
		assert(PTR_ERR(pen_gpu_supply_get(&dev, "mali")) == -EBUSY && source_gets == 1);
		assert(pen_gpu_supplies_count == 1);
		return 0;
	} else {
		assert(!strcmp(scenario, "normal"));
		assert(!pen_gpu_supply_set_voltage(owner, 900000, 950000));
		assert(pen_gpu_supply_get_voltage(owner) == 900000);
		assert(!pen_gpu_supply_enable(owner)); assert(!pen_gpu_supply_enable(owner));
		assert(enables == 1 && physical.held == 1);
		assert(!pen_gpu_supply_disable(owner) && !physical.held);
		assert(!pen_gpu_supply_enable(owner));
	}
	assert(!pen_gpu_supply_put(&owner) && !owner && !module_refs);
	assert(!pen_gpu_supply_put(&owner));
	assert(dev.references == 1 && source_gets == source_puts && !physical.references && !physical.held);
	assert(!pen_gpu_supplies_count);
	owner = pen_gpu_supply_get(&dev, "mali");
	assert(!IS_ERR(owner)); assert(!pen_gpu_supply_put(&owner));
	pen_gpu_supply_exit();
	return 0;
}
