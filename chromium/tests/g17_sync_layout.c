// SPDX-License-Identifier: GPL-2.0-only
/* Compile-only layout constants; never link or load this file as a module. */
#include <linux/device.h>
#include <linux/mutex.h>
#include <linux/pm_qos.h>
#include <linux/sched.h>
#include <linux/timer.h>

#define FIELD(name, type, member) \
	const u32 pen_abi_##name __used = offsetof(struct type, member)
#define SIZE(name, type) const u32 pen_size_##name __used = sizeof(struct type)

FIELD(mutex__owner, mutex, owner);
FIELD(mutex__wait_lock, mutex, wait_lock);
#ifdef CONFIG_MUTEX_SPIN_ON_OWNER
FIELD(mutex__osq, mutex, osq);
#endif
FIELD(mutex__wait_list_next, mutex, wait_list.next);
FIELD(mutex__wait_list_prev, mutex, wait_list.prev);
FIELD(timer_list__entry_pprev, timer_list, entry.pprev);
FIELD(timer_list__function, timer_list, function);
FIELD(timer_list__flags, timer_list, flags);
FIELD(dev_pm_qos_request__type, dev_pm_qos_request, type);
FIELD(dev_pm_qos_request__data, dev_pm_qos_request, data);
FIELD(dev_pm_qos_request__dev, dev_pm_qos_request, dev);
FIELD(device__power_qos, device, power.qos);
FIELD(freq_qos_request__type, freq_qos_request, type);
FIELD(freq_qos_request__qos, freq_qos_request, qos);
FIELD(task_struct__stack_canary, task_struct, stack_canary);

SIZE(mutex, mutex);
SIZE(timer_list, timer_list);
SIZE(dev_pm_qos_request, dev_pm_qos_request);
SIZE(freq_qos_request, freq_qos_request);
