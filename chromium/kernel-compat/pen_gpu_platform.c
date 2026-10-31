// SPDX-License-Identifier: GPL-2.0-only
/* Guard an existing stock device or create over its disabled node; no DT edit. */
#include <linux/device.h>
#include <linux/dma-mapping.h>
#include <linux/err.h>
#include <linux/errno.h>
#include <linux/ioport.h>
#include <linux/kernel.h>
#include <linux/kobject.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/sched.h>
#include <linux/slab.h>
#include <linux/string.h>

#include "pen_gpu_platform.h"

static bool admit_disabled, admit_enabled;
module_param(admit_disabled, bool, 0000);
module_param(admit_enabled, bool, 0000);
static char trial[17];
module_param_string(trial, trial, sizeof(trial), 0400);
static bool created, borrowed, stopping;
module_param(created, bool, 0444);
module_param(borrowed, bool, 0444);
static int admission_status = -EINPROGRESS;
module_param(admission_status, int, 0444);
static struct platform_device *owned;
static char guard_name[32];
static char admitted_name[32];
static char *saved_guard, *initial_override;
static u64 *initial_dma_mask;
static u64 initial_dma_value, initial_coherent_dma_mask;
static bool driver_admitted;
static struct task_struct *pen_release_owner;
module_param(driver_admitted, bool, 0444);

/* Read from the actual module ELF, then compare with stock code before loading. */
const u32 pen_gpu_platform_layout[] __used = {
	sizeof(struct device), sizeof(struct platform_device),
	offsetof(struct platform_device, dev), offsetof(struct platform_device, driver_override),
	offsetof(struct device, bus), offsetof(struct device, driver),
	offsetof(struct device, mutex), offsetof(struct device, of_node),
	offsetof(struct device, dma_mask), offsetof(struct device, coherent_dma_mask),
	sizeof(struct kobject), offsetof(struct kobject, kref),
	sizeof(struct resource), offsetof(struct resource, start),
	offsetof(struct resource, end), offsetof(struct resource, flags),
};

static bool pen_gpu_platform_guarded(struct platform_device *pdev)
{
	return !driver_admitted && !pdev->dev.driver && pdev->driver_override &&
		!strcmp(pdev->driver_override, guard_name);
}

/* The caller holds __symbol_get until after returning this device reference. */
struct platform_device *pen_gpu_platform_get_device(const char *request_trial)
{
	struct platform_device *pdev = owned;
	int error = 0;

	if (!request_trial || strcmp(request_trial, trial))
		return ERR_PTR(-ESTALE);
	if (!pdev || READ_ONCE(stopping))
		return ERR_PTR(-ENODEV);
	device_lock(&pdev->dev);
	if (READ_ONCE(stopping) || !pen_gpu_platform_guarded(pdev))
		error = -EBUSY;
	else
		get_device(&pdev->dev);
	device_unlock(&pdev->dev);
	return error ? ERR_PTR(error) : pdev;
}
EXPORT_SYMBOL_GPL(pen_gpu_platform_get_device);

static bool pen_gpu_platform_admitted_unbound(struct platform_device *pdev)
{
	return driver_admitted && !pdev->dev.driver && saved_guard &&
		pdev->driver_override && !strcmp(pdev->driver_override, admitted_name);
}

/* The caller owns device_lock and has proved this admitted device is unbound.
 * Mali widens both masks during misc_init, even in a bind-only trial. */
static int pen_gpu_platform_restore_dma(struct platform_device *pdev)
{
	if (!borrowed)
		return 0;
	if (!initial_dma_mask || pdev->dev.dma_mask != initial_dma_mask)
		return -EUCLEAN;
	*initial_dma_mask = initial_dma_value;
	pdev->dev.coherent_dma_mask = initial_coherent_dma_mask;
	return 0;
}

int pen_gpu_platform_begin_release(struct platform_device *pdev,
				  const char *request_trial)
{
	int error;

	if (!request_trial || strcmp(request_trial, trial))
		return -ESTALE;
	if (!pdev || pdev != owned || READ_ONCE(stopping))
		return -ENODEV;
	device_lock(&pdev->dev);
	error = !driver_admitted ? -EINVAL :
		pen_gpu_platform_admitted_unbound(pdev) ? 0 : -EBUSY;
	if (error)
		device_unlock(&pdev->dev);
	else
		WRITE_ONCE(pen_release_owner, current);
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_platform_begin_release);

int pen_gpu_platform_end_release(struct platform_device *pdev,
				const char *request_trial, bool release_guard)
{
	char *override = NULL;
	int error = 0;

	if (!request_trial || strcmp(request_trial, trial))
		return -ESTALE;
	if (!pdev || pdev != owned || READ_ONCE(pen_release_owner) != current)
		return -EPERM;
	/* Same task still owns device_lock from begin_release. No callback pointer. */
	if (release_guard) {
		if (!pen_gpu_platform_admitted_unbound(pdev)) {
			error = -EBUSY;
		} else if ((error = pen_gpu_platform_restore_dma(pdev))) {
			/* Keep the admission/pin when backing identity cannot be proved. */
		} else {
			override = pdev->driver_override;
			pdev->driver_override = saved_guard;
			saved_guard = NULL;
			driver_admitted = false;
			admitted_name[0] = '\0';
		}
	}
	WRITE_ONCE(pen_release_owner, NULL);
	device_unlock(&pdev->dev);
	if (override) {
		kfree(override);
		put_device(&pdev->dev);
		module_put(THIS_MODULE);
	}
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_platform_end_release);

int pen_gpu_platform_allow_driver(struct platform_device *pdev,
				 const char *request_trial, const char *name)
{
	char *override;
	char expected_name[32];
	int error = 0;

	if (!request_trial || strcmp(request_trial, trial))
		return -ESTALE;
	if (!pdev || pdev != owned || READ_ONCE(stopping))
		return -ENODEV;
	snprintf(expected_name, sizeof(expected_name), "%s%s", PEN_GPU_PLATFORM_DRIVER_PREFIX, trial);
	if (!name || (strcmp(name, "mali") && strcmp(name, expected_name)))
		return -EPERM;
	if (!try_module_get(THIS_MODULE))
		return -ENODEV;
	override = kstrdup(name, GFP_KERNEL);
	if (!override) {
		module_put(THIS_MODULE);
		return -ENOMEM;
	}
	device_lock(&pdev->dev);
	if (READ_ONCE(stopping) || !pen_gpu_platform_guarded(pdev)) {
		error = -EBUSY;
	} else {
		/* No allocation is needed to restore the guard after driver removal. */
		saved_guard = pdev->driver_override;
		snprintf(admitted_name, sizeof(admitted_name), "%s", name);
		pdev->driver_override = override;
		get_device(&pdev->dev);
		driver_admitted = true;
	}
	device_unlock(&pdev->dev);
	if (error) {
		kfree(override);
		module_put(THIS_MODULE);
	}
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_platform_allow_driver);

int pen_gpu_platform_restore_guard(struct platform_device *pdev,
				  const char *request_trial)
{
	char *override = NULL;
	int error = 0;

	if (!request_trial || strcmp(request_trial, trial))
		return -ESTALE;
	if (!pdev || pdev != owned || READ_ONCE(stopping))
		return -ENODEV;
	device_lock(&pdev->dev);
	if (!driver_admitted) {
		error = -EINVAL;
	} else if (!pen_gpu_platform_admitted_unbound(pdev)) {
		/* Unknown/active ownership retains the device and helper-module pin. */
		error = -EBUSY;
	} else if ((error = pen_gpu_platform_restore_dma(pdev))) {
		/* A changed DMA backing is not permission to write through it. */
	} else {
		override = pdev->driver_override;
		pdev->driver_override = saved_guard;
		saved_guard = NULL;
		driver_admitted = false;
		admitted_name[0] = '\0';
	}
	device_unlock(&pdev->dev);
	if (!error) {
		kfree(override);
		put_device(&pdev->dev);
		module_put(THIS_MODULE);
	}
	return error;
}
EXPORT_SYMBOL_GPL(pen_gpu_platform_restore_guard);

static int __init pen_gpu_platform_init(void)
{
	static const char * const irq_names[] = { "GPU", "MMU", "JOB" };
	struct device_node *node;
	struct platform_device *existing;
	struct resource *res;
	char *override;
	unsigned int i;
	int error;

	if (admit_disabled == admit_enabled || strlen(trial) != 16 || strspn(trial, "0123456789abcdef") != 16)
		return -EPERM;
	if (!of_machine_is_compatible("rockchip,rk3562"))
		return -ENODEV;
	node = of_find_node_by_path("/gpu@ff320000");
	if (!node)
		return -ENODEV;
	if (!of_device_is_compatible(node, "arm,mali-bifrost")) {
		error = -ENODEV;
		goto put_node;
	}
	if (of_device_is_available(node) != admit_enabled) {
		error = -EEXIST;
		goto put_node;
	}
	existing = of_find_device_by_node(node);
	if (admit_enabled) {
		if (!existing) {
			error = -ENODEV;
			goto put_node;
		}
		owned = existing;
		borrowed = true;
	} else if (existing) {
		put_device(&existing->dev);
		error = -EEXIST;
		goto put_node;
	} else {
		owned = of_device_alloc(node, "ff320000.gpu", NULL);
		if (!owned) {
			error = -ENOMEM;
			goto put_node;
		}
	}
	res = platform_get_resource(owned, IORESOURCE_MEM, 0);
	if (!res || res->start != 0xff320000ULL || resource_size(res) != 0x4000 ||
	    platform_get_resource(owned, IORESOURCE_MEM, 1)) {
		error = -EINVAL;
		goto put_device;
	}
	for (i = 0; i < ARRAY_SIZE(irq_names); ++i) {
		res = platform_get_resource(owned, IORESOURCE_IRQ, i);
		if (!res || !res->start || res->start != res->end || !res->name ||
		    strcmp(res->name, irq_names[i])) {
			error = -EINVAL;
			goto put_device;
		}
	}
	if (platform_get_resource(owned, IORESOURCE_IRQ, ARRAY_SIZE(irq_names))) {
		error = -EINVAL;
		goto put_device;
	}
	if (!owned->dev.dma_mask || *owned->dev.dma_mask != DMA_BIT_MASK(32) ||
	    owned->dev.coherent_dma_mask != DMA_BIT_MASK(32)) {
		pr_err("pen_gpu_platform trial=%s rejected_dma=%llx coherent=%llx\n",
			trial, (unsigned long long)(owned->dev.dma_mask ? *owned->dev.dma_mask : 0),
			(unsigned long long)owned->dev.coherent_dma_mask);
		error = -EINVAL;
		goto put_device;
	}
	snprintf(guard_name, sizeof(guard_name), "pen-gpu-hold-%s", trial);
	override = kstrdup(guard_name, GFP_KERNEL);
	if (!override) {
		error = -ENOMEM;
		goto put_device;
	}
	if (borrowed) {
		device_lock(&owned->dev);
		if (owned->dev.bus != &platform_bus_type || owned->dev.of_node != node ||
		    strcmp(dev_name(&owned->dev), "ff320000.gpu")) {
			error = -EINVAL;
		} else if (owned->dev.driver ||
			   (owned->driver_override && *owned->driver_override)) {
			error = -EBUSY;
		} else {
			initial_dma_mask = owned->dev.dma_mask;
			initial_dma_value = *initial_dma_mask;
			initial_coherent_dma_mask = owned->dev.coherent_dma_mask;
			initial_override = owned->driver_override;
			owned->driver_override = override;
			error = 0;
		}
		device_unlock(&owned->dev);
		if (error) {
			kfree(override);
			goto put_device;
		}
		admission_status = 0;
		pr_info("pen_gpu_platform trial=%s borrowed=1 dt_unchanged=1 guarded=1\n", trial);
		of_node_put(node);
		return 0;
	}
	owned->driver_override = override;
	/* Mirror of_device_add: device_add must not rename/free this name alias. */
	owned->name = dev_name(&owned->dev);
	owned->id = PLATFORM_DEVID_NONE;
	owned->dev.bus = &platform_bus_type;
	dev_set_uevent_suppress(&owned->dev, true);
	error = device_add(&owned->dev);
	if (error)
		goto put_device;
	created = true;
	if (!pen_gpu_platform_guarded(owned)) {
		/* No helper callbacks live in this kernel-allocated retained object. */
		pr_err("pen_gpu_platform trial=%s unexpected binding; device retained\n", trial);
		error = -EUCLEAN;
		goto put_node;
	}
	admission_status = 0;
	pr_info("pen_gpu_platform trial=%s created=1 dt_unchanged=1 guarded=1\n", trial);
	of_node_put(node);
	return 0;
put_device:
	if (borrowed)
		put_device(&owned->dev);
	else
		platform_device_put(owned);
	owned = NULL;
	borrowed = false;
put_node:
	of_node_put(node);
	admission_status = error;
	return error;
}

static void __exit pen_gpu_platform_exit(void)
{
	struct platform_device *pdev = owned;
	char *override = NULL;
	bool guarded;

	WRITE_ONCE(stopping, true);
	if (!pdev)
		return;
	device_lock(&pdev->dev);
	guarded = pen_gpu_platform_guarded(pdev);
	if (guarded && borrowed) {
		override = pdev->driver_override;
		pdev->driver_override = initial_override;
		initial_override = NULL;
		initial_dma_mask = NULL;
	}
	device_unlock(&pdev->dev);
	if (!guarded) {
		pr_err("pen_gpu_platform trial=%s ownership changed; device retained\n", trial);
		return;
	}
	/* All borrowers return the device before dropping their symbol/module pin. */
	if (borrowed) {
		kfree(override);
		put_device(&pdev->dev);
	} else {
		platform_device_unregister(pdev);
	}
	owned = NULL;
	if (borrowed)
		pr_info("pen_gpu_platform trial=%s returned=1 dt_unchanged=1\n", trial);
	else
		pr_info("pen_gpu_platform trial=%s removed=1 dt_unchanged=1\n", trial);
	borrowed = false;
	created = false;
}

module_init(pen_gpu_platform_init);
module_exit(pen_gpu_platform_exit);
MODULE_DESCRIPTION("Guarded stock GPU platform device, no GPU driver or DT rewrite");
MODULE_LICENSE("GPL v2");
MODULE_VERSION("guarded-platform-4");
