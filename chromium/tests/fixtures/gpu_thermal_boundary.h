// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
#ifndef PEN_GPU_THERMAL_BOUNDARY_H
#define PEN_GPU_THERMAL_BOUNDARY_H
#include "gpu_opps_boundary.h"
#include "pen_gpu_thermal.h"
#define READ_ONCE(p) __atomic_load_n(&(p),__ATOMIC_ACQUIRE)
#define WRITE_ONCE(p,v) __atomic_store_n(&(p),(v),__ATOMIC_RELEASE)
#define container_of(p,t,m) entry_of(p,t,m)
#define THERMAL_NAME_LENGTH 20
#define PM_QOS_MAX_FREQUENCY_DEFAULT_VALUE INT_MAX
#define DEV_PM_QOS_MAX_FREQUENCY 1
#define SYSTEM_MONITOR_CHANGE_TEMP 0
#define NOTIFY_DONE 0
#define NOTIFY_OK 1
#define msecs_to_jiffies(ms) (ms)
struct device_node monitor_node={.references=1},second_monitor={.references=1};
static bool no_monitor,two_monitors,no_zone;
static const char *monitor_zone="soc-thermal";
static struct device_node *of_find_compatible_node(struct device_node *previous,const char *type,const char *compatible)
{
	assert(!type && !strcmp(compatible,"rockchip,system-monitor"));
	struct device_node *next=!previous?no_monitor?NULL:&monitor_node:
		previous==&monitor_node && two_monitors?&second_monitor:NULL;
	if (previous) of_node_put(previous);
	if (next) ++next->references;
	return next;
}
static bool of_device_is_available(struct device_node *node) { return !node->disabled; }
static int of_property_read_string(struct device_node *node,const char *key,const char **out)
{
	assert((node==&monitor_node || node==&second_monitor) && !strcmp(key,"rockchip,thermal-zone"));
	if (no_zone) return -ENOENT;
	*out=monitor_zone; return 0;
}
struct thermal_zone_device { int unused; };
static struct thermal_zone_device sensor;
static int sensor_temp=25000,sensor_error;
static unsigned sensor_reads,fail_sensor_at;
static bool no_sensor,pause_sensor,entered_sensor,resume_sensor;
static pthread_mutex_t sensor_mutex=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t sensor_condition=PTHREAD_COND_INITIALIZER;
static struct thermal_zone_device *thermal_zone_get_zone_by_name(const char *name)
{ assert(!strcmp(name,monitor_zone)); return no_sensor?ERR_PTR(-ENODEV):&sensor; }
static int thermal_zone_get_temp(struct thermal_zone_device *zone,int *temperature)
{
	assert(zone==&sensor); assert(!pthread_mutex_lock(&sensor_mutex));
	++sensor_reads;
	if (pause_sensor) {
		entered_sensor=true; assert(!pthread_cond_broadcast(&sensor_condition));
		while (!resume_sensor) assert(!pthread_cond_wait(&sensor_condition,&sensor_mutex));
	}
	*temperature=sensor_temp;
	int error=sensor_error || sensor_reads==fail_sensor_at?-EIO:0;
	assert(!pthread_mutex_unlock(&sensor_mutex)); return error;
}
struct work_struct { void (*function)(struct work_struct *); };
struct delayed_work { struct work_struct work; bool queued,running; unsigned delay; };
#define INIT_DELAYED_WORK(p,fn) ((p)->work.function=(fn))
#define to_delayed_work(p) container_of(p,struct delayed_work,work)
static int queue_token;
#define system_freezable_wq (&queue_token)
static pthread_mutex_t queue_mutex=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t queue_condition=PTHREAD_COND_INITIALIZER;
static unsigned queue_updates,cancellations;
static bool mod_delayed_work(void *queue,struct delayed_work *work,unsigned delay)
{
	assert(queue==system_freezable_wq); assert(!pthread_mutex_lock(&queue_mutex));
	bool pending=work->queued; work->queued=true; work->delay=delay; ++queue_updates;
	assert(!pthread_mutex_unlock(&queue_mutex)); return pending;
}
static void cancel_delayed_work_sync(struct delayed_work *work)
{
	assert(!pthread_mutex_lock(&queue_mutex)); ++cancellations;
	work->queued=false;
	while (work->running) assert(!pthread_cond_wait(&queue_condition,&queue_mutex));
	work->queued=false; assert(!pthread_mutex_unlock(&queue_mutex));
}
static void *run_thermal_work(void *argument)
{
	struct delayed_work *work=argument;
	assert(!pthread_mutex_lock(&queue_mutex)); assert(work->queued && !work->running);
	work->queued=false; work->running=true; assert(!pthread_mutex_unlock(&queue_mutex));
	work->work.function(&work->work);
	assert(!pthread_mutex_lock(&queue_mutex)); work->running=false;
	assert(!pthread_cond_broadcast(&queue_condition)); assert(!pthread_mutex_unlock(&queue_mutex)); return NULL;
}
struct notifier_block { int (*notifier_call)(struct notifier_block *,unsigned long,void *); };
static struct notifier_block *registered_notifier;
static pthread_rwlock_t notifier_lock=PTHREAD_RWLOCK_INITIALIZER;
static unsigned registrations,unregistrations;
static bool register_error;
static int rockchip_system_monitor_register_notifier(struct notifier_block *notifier)
{
	assert(!pthread_rwlock_wrlock(&notifier_lock)); assert(!registered_notifier); ++registrations;
	if (!register_error) registered_notifier=notifier;
	assert(!pthread_rwlock_unlock(&notifier_lock)); return register_error?-EIO:0;
}
static void rockchip_system_monitor_unregister_notifier(struct notifier_block *notifier)
{
	assert(!pthread_rwlock_wrlock(&notifier_lock)); assert(registered_notifier==notifier);
	registered_notifier=NULL; ++unregistrations; assert(!pthread_rwlock_unlock(&notifier_lock));
}
static void notify_temperature(unsigned long event,void *data)
{
	assert(!pthread_rwlock_rdlock(&notifier_lock));
	if (registered_notifier) registered_notifier->notifier_call(registered_notifier,event,data);
	assert(!pthread_rwlock_unlock(&notifier_lock));
}
struct freq_qos_request { bool active; };
struct dev_pm_qos_request { struct device *dev; union { struct freq_qos_request freq; } data; int value; };
static struct dev_pm_qos_request *qos_owner;
static unsigned qos_adds,qos_updates,qos_removes;
static bool qos_add_error,qos_partial_add,qos_update_error,qos_remove_error,qos_reenter;
static bool freq_qos_request_active(struct freq_qos_request *request) { return request->active; }
static int dev_pm_qos_add_request(struct device *dev,struct dev_pm_qos_request *request,int type,int value)
{
	assert(type==DEV_PM_QOS_MAX_FREQUENCY && !qos_owner && !request->data.freq.active); ++qos_adds;
	request->dev=dev;
	if (!qos_add_error || qos_partial_add) { request->data.freq.active=true; request->value=value; qos_owner=request; }
	return qos_add_error?-EIO:1;
}
static int dev_pm_qos_update_request(struct dev_pm_qos_request *request,int value)
{
	assert(request==qos_owner && request->data.freq.active); ++qos_updates;
	if (qos_update_error) return -EIO;
	request->value=value;
	if (qos_reenter) assert(!pen_gpu_domain_set_target(notified_domain,700000000));
	return 1;
}
static int dev_pm_qos_remove_request(struct dev_pm_qos_request *request)
{
	assert(request==qos_owner && request->data.freq.active); ++qos_removes;
	if (qos_remove_error) return -EIO;
	memset(request,0,sizeof(*request)); qos_owner=NULL; return 1;
}
#endif
