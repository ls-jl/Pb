// SPDX-License-Identifier: GPL-2.0-only
/* Mali owns observer clock handles only; root owns all physical/OPP leases. */
#include <linux/clk.h>
#include <linux/of_clk.h>
#include <linux/of.h>
#include <linux/kernel.h>
#include <mali_kbase.h>
#include "pen_gpu_opps.h"
#include "pen_mali_pm.h"
#include "pen_mali_resources.h"

int pen_mali_resources_init(struct kbase_device *kbdev)
{
	static const char * const names[] = { "clk_mali", "clk_gpu", "clk_gpu_brg", "aclk_gpu" };
	struct clk *clocks[PEN_GPU_DOMAIN_CLOCKS];
	unsigned long rates[PEN_GPU_DOMAIN_CLOCKS];
	struct pen_gpu_domain *domain;
	struct pen_gpu_opps *policy;
	struct pen_gpu_domain_status status;
	struct pen_gpu_opp_snapshot snapshot;
	unsigned int i, selected;
	int index, error;

	BUILD_BUG_ON(BASE_MAX_NR_CLOCKS_REGULATORS < PEN_GPU_DOMAIN_CLOCKS);
	if (!kbdev || !kbdev->dev || !kbdev->dev->of_node)
		return -ENODEV;
	/* Never overwrite a partial or foreign initializer's references. */
	if (kbdev->nr_clocks || kbdev->nr_regulators || kbdev->opp_table)
		return -EBUSY;
	for (i = 0; i < BASE_MAX_NR_CLOCKS_REGULATORS; ++i)
		if (kbdev->clocks[i] || kbdev->regulators[i])
			return -EBUSY;
	error = kbase_pen_power_context(kbdev, &domain, &policy);
	if (error)
		return error;
	error = pen_gpu_domain_get_status(domain, &status);
	if (error)
		return error;
	if (status.state != PEN_GPU_DOMAIN_PREPARED || status.active_clocks != PEN_GPU_DOMAIN_CLOCKS)
		return -EINVAL;
	error = pen_gpu_opps_snapshot(policy, &snapshot);
	if (error)
		return error;
	if (!snapshot.count || snapshot.count > PEN_GPU_DOMAIN_MAX_OPPS)
		return -EINVAL;
	for (selected = 0; selected < snapshot.count; ++selected)
		if (snapshot.opps[selected].hz == status.pending_hz)
			break;
	if (selected == snapshot.count)
		return -EINVAL;
	for (i = 0; i < PEN_GPU_DOMAIN_CLOCKS; ++i) {
		index = of_property_match_string(kbdev->dev->of_node, "clock-names", names[i]);
		if (index < 0) {
			error = index;
			goto unwind;
		}
		clocks[i] = of_clk_get(kbdev->dev->of_node, index);
		if (IS_ERR(clocks[i])) {
			error = PTR_ERR(clocks[i]);
			goto unwind;
		}
		rates[i] = clk_get_rate(clocks[i]);
	}
	if (!status.applied_hz || clk_get_rate(clocks[0]) != status.applied_hz || rates[0] != status.applied_hz) {
		error = -EIO;
		goto unwind;
	}
	/* Publish only after every observer reference and root check succeeded. */
	for (i = 0; i < PEN_GPU_DOMAIN_CLOCKS; ++i) {
		kbdev->clocks[i] = clocks[i];
		kbdev->current_freqs[i] = rates[i];
	}
	kbdev->current_nominal_freq = status.pending_hz;
	kbdev->current_voltages[0] = max(snapshot.opps[selected].microvolt, snapshot.voltage_floor);
	kbdev->nr_clocks = PEN_GPU_DOMAIN_CLOCKS;
	return 0;
unwind:
	while (i)
		clk_put(clocks[--i]);
	return error;
}

void pen_mali_resources_term(struct kbase_device *kbdev)
{
	unsigned int i;

	/* Reverse dev_init ordering has already unregistered/drained the notifiers. */
	for (i = kbdev->nr_clocks; i > 0; --i) {
		clk_put(kbdev->clocks[i - 1]);
		kbdev->clocks[i - 1] = NULL;
		kbdev->current_freqs[i - 1] = 0;
	}
	kbdev->nr_clocks = 0;
	kbdev->current_nominal_freq = 0;
	kbdev->current_voltages[0] = 0;
}
