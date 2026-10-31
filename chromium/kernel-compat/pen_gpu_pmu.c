// SPDX-License-Identifier: GPL-2.0-only
/* Read back the supplied RK3562 PMU binding; never request a transition. */
#include <linux/err.h>
#include <linux/errno.h>
#include <linux/kernel.h>
#include <linux/mfd/syscon.h>
#include <linux/of.h>
#include <linux/regmap.h>
#include <linux/string.h>
#include "pen_gpu_pmu.h"

#define PEN_GPU_PD_ID 8
#define PEN_GPU_OFF_MASK 1U
#define PEN_GPU_IDLE_MASK 2U

static int pen_gpu_pmu_sample(struct regmap *map, struct pen_gpu_pmu_status *s)
{
	int error;

	error = regmap_read(map, 0x230, &s->power_status);
	if (!error)
		error = regmap_read(map, 0x110, &s->request);
	if (!error)
		error = regmap_read(map, 0x120, &s->ack);
	if (!error)
		error = regmap_read(map, 0x128, &s->idle);
	return error;
}

int pen_gpu_pmu_read(struct device_node *gpu, struct pen_gpu_pmu_status *status)
{
	struct device_node *provider = NULL, *pmu = NULL, *root = NULL, *ancestor;
	struct pen_gpu_pmu_status before = { 0 }, after = { 0 };
	struct regmap *map;
	unsigned int value, reg[4];
	int error = -EINVAL;

	if (!status)
		return -EINVAL;
	memset(status, 0, sizeof(*status));
	if (IS_ERR_OR_NULL(gpu) || !of_machine_is_compatible("rockchip,rk3562") ||
	    !of_device_is_compatible(gpu, "arm,mali-bifrost") ||
	    of_property_count_elems_of_size(gpu, "power-domains", 4) != 2 ||
	    of_property_read_u32_index(gpu, "power-domains", 1, &value) || value != PEN_GPU_PD_ID)
		return -EINVAL;
	provider = of_parse_phandle(gpu, "power-domains", 0);
	if (!provider || !of_device_is_available(provider) ||
	    !of_device_is_compatible(provider, "rockchip,rk3562-power-controller") ||
	    of_property_read_u32(provider, "#power-domain-cells", &value) || value != 1)
		goto out;
	pmu = of_get_parent(provider);
	if (!pmu || !of_device_is_available(pmu) || !of_device_is_compatible(pmu, "rockchip,rk3562-pmu") ||
	    !of_device_is_compatible(pmu, "syscon") ||
	    of_find_property(pmu, "big-endian", NULL))
		goto out;
	if (of_find_property(pmu, "reg-io-width", NULL) &&
	    (of_property_read_u32(pmu, "reg-io-width", &value) || value != 4))
		goto out;
	root = of_get_parent(pmu);
	if (!root)
		goto out;
	ancestor = of_get_parent(root);
	if (ancestor) {
		of_node_put(ancestor);
		goto out;
	}
	/* Root bus only: do not interpret an address through unknown ranges. */
	if (of_property_read_u32(root, "#address-cells", &value) || value != 2 ||
	    of_property_read_u32(root, "#size-cells", &value) || value != 2 ||
	    of_property_count_elems_of_size(pmu, "reg", 4) != 4 ||
	    of_property_read_u32_array(pmu, "reg", reg, 4) ||
	    reg[0] || reg[1] != 0xff258000U || reg[2] || reg[3] != 0x1000U)
		goto out;
	map = syscon_node_to_regmap(pmu);
	if (IS_ERR_OR_NULL(map)) {
		error = map ? PTR_ERR(map) : -ENODEV;
		goto out;
	}
	error = pen_gpu_pmu_sample(map, &before);
	if (!error)
		error = pen_gpu_pmu_sample(map, &after);
	if (error)
		goto out;
	if (((before.power_status ^ after.power_status) & PEN_GPU_OFF_MASK) ||
	    ((before.ack ^ after.ack) & PEN_GPU_IDLE_MASK) ||
	    ((before.idle ^ after.idle) & PEN_GPU_IDLE_MASK)) {
		error = -EAGAIN;
		goto out;
	}
	/* Request is a command, not completion: boot-off GPUs may read request0. */
	after.off_and_idle = !!(after.power_status & PEN_GPU_OFF_MASK) &&
		!!(after.ack & PEN_GPU_IDLE_MASK) &&
		!!(after.idle & PEN_GPU_IDLE_MASK);
	*status = after;
out:
	of_node_put(root);
	of_node_put(pmu);
	of_node_put(provider);
	return error;
}
