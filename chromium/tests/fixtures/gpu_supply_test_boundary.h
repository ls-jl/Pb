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
#ifndef PEN_GPU_SUPPLY_TEST_BOUNDARY_H
#define PEN_GPU_SUPPLY_TEST_BOUNDARY_H
#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#ifndef EIO
#define EIO 5
#define ENOMEM 12
#define EBUSY 16
#define ENODEV 19
#define EINVAL 22
#define ENOSPC 28
#define EALREADY 114
#endif
#define GFP_KERNEL 0
#define ERR_PTR(value) ((void *)(intptr_t)(value))
#define PTR_ERR(value) ((long)(intptr_t)(value))
#define IS_ERR(value) ((uintptr_t)(value) >= (uintptr_t)-4095)
#define IS_ERR_OR_NULL(value) (!(value) || IS_ERR(value))
#define __init
#define __exit
#define EXPORT_SYMBOL_GPL(name)
#define MODULE_DESCRIPTION(value)
#define MODULE_LICENSE(value)
#define module_init(name) static void *const init_reference __attribute__((used)) = (void *)&name
#define module_exit(name) static void *const exit_reference __attribute__((used)) = (void *)&name
#define WARN_ON(value) assert(!(value))

struct device_node {
	const char *full_name;
#ifdef PEN_GPU_OPP_BOUNDARY
	struct test_property *properties;
	struct device_node *child, *next;
	unsigned references;
	bool disabled;
#endif
};
struct regulator;
struct device {
	struct device_node *of_node;
	unsigned references;
	struct regulator *source;
#ifdef PEN_MALI_PM_BOUNDARY
	struct { int disable_depth, runtime_status; atomic_t usage_count; } power;
#endif
#ifdef PEN_GPU_DOMAIN_BOUNDARY
	void *driver;
#endif
#ifdef PEN_SUPPLY_PROXY_BOUNDARY
	bool managed;
	struct { struct kref kref; } kobj;
	struct device *parent;
	void (*release)(struct device *);
	char name[80];
#endif
};
struct mutex { pthread_mutex_t native; };
#define DEFINE_MUTEX(name) struct mutex name = { PTHREAD_MUTEX_INITIALIZER }
static void mutex_init(struct mutex *lock) { assert(!pthread_mutex_init(&lock->native, NULL)); }
static void mutex_destroy(struct mutex *lock) { assert(!pthread_mutex_destroy(&lock->native)); }
static void mutex_lock(struct mutex *lock) { assert(!pthread_mutex_lock(&lock->native)); }
#ifdef PEN_GPU_THERMAL_RACE_BOUNDARY
static void (*boundary_after_unlock)(struct mutex *lock);
#endif
static void mutex_unlock(struct mutex *lock)
{
	assert(!pthread_mutex_unlock(&lock->native));
#ifdef PEN_GPU_THERMAL_RACE_BOUNDARY
	if (boundary_after_unlock) boundary_after_unlock(lock);
#endif
}

struct list_head { struct list_head *next, *prev; };
#define LIST_HEAD(name) struct list_head name = { &name, &name }
#define entry_of(pointer, type, field) ((type *)((char *)(pointer) - offsetof(type, field)))
#define list_for_each_entry(item, head, field) \
	for (item = entry_of((head)->next, __typeof__(*item), field); \
	     &item->field != (head); \
	     item = entry_of(item->field.next, __typeof__(*item), field))
static void list_add_tail(struct list_head *node, struct list_head *head)
{
	node->prev = head->prev; node->next = head;
	head->prev->next = node; head->prev = node;
}
static inline void list_add(struct list_head *node, struct list_head *head)
{
	node->next = head->next; node->prev = head;
	head->next->prev = node; head->next = node;
}
static void list_del(struct list_head *node)
{ node->prev->next = node->next; node->next->prev = node->prev; }
static bool list_empty(struct list_head *head) { return head->next == head; }

static unsigned module_refs, source_gets, source_puts, enables, disables, writes, reads, logs;
static bool module_going, allocation_fails, get_fails, read_fails, write_fails;
static int module_identity;
#define THIS_MODULE (&module_identity)
static bool try_module_get(void *module)
{ assert(module == THIS_MODULE); if (module_going) return false; ++module_refs; return true; }
static void module_put(void *module) { assert(module == THIS_MODULE && module_refs); --module_refs; }
static struct device *get_device(struct device *dev)
{
	assert(dev && dev->references); ++dev->references;
#ifdef PEN_SUPPLY_PROXY_BOUNDARY
	if (dev->managed) ++dev->kobj.kref.refs;
#endif
	return dev;
}
static void put_device(struct device *dev)
{
#ifdef PEN_SUPPLY_PROXY_BOUNDARY
	if (dev->managed) {
		assert(dev->references && dev->kobj.kref.refs == dev->references);
		--dev->kobj.kref.refs;
		if (!--dev->references) dev->release(dev);
		return;
	}
#endif
	assert(dev->references > 1); --dev->references;
}
static const char *of_node_full_name(struct device_node *node) { return node->full_name; }
static void *kzalloc(size_t size, int flags)
{ assert(flags == GFP_KERNEL); return allocation_fails ? NULL : calloc(1, size); }
#define kfree(pointer) free(pointer)
static void supply_log(struct device *dev, const char *format, ...)
{ assert(dev && format); ++logs; }
#define dev_err(...) supply_log(__VA_ARGS__)

#ifndef PEN_SUPPLY_REAL_REGULATOR
static int enable_error_phase, disable_error_phase;
struct regulator { unsigned references, held; int voltage; };
static pthread_mutex_t io_lock = PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t io_condition = PTHREAD_COND_INITIALIZER;
static bool pause_enable, entered_enable, resume_enable, pause_get, entered_get, resume_get;
static struct regulator *regulator_get_optional(struct device *dev, const char *id)
{
	assert(!strcmp(id, "mali") || !strcmp(id, "mem")); ++source_gets;
	assert(!pthread_mutex_lock(&io_lock));
	if (pause_get) {
		entered_get = true; assert(!pthread_cond_broadcast(&io_condition));
		while (!resume_get) assert(!pthread_cond_wait(&io_condition, &io_lock));
	}
	assert(!pthread_mutex_unlock(&io_lock));
	if (get_fails) return ERR_PTR(-ENODEV);
	assert(dev->source); ++dev->source->references; return dev->source;
}
static void regulator_put(struct regulator *source)
{ assert(source->references && !source->held); --source->references; ++source_puts; }
static int regulator_enable(struct regulator *source)
{
	++enables;
	assert(!pthread_mutex_lock(&io_lock));
	if (pause_enable) {
		entered_enable = true; assert(!pthread_cond_broadcast(&io_condition));
		while (!resume_enable) assert(!pthread_cond_wait(&io_condition, &io_lock));
	}
	assert(!pthread_mutex_unlock(&io_lock));
	if (enable_error_phase == 1) return -EIO;
	++source->held;
	return enable_error_phase == 2 ? -EIO : 0;
}
static int regulator_disable(struct regulator *source)
{
	++disables; assert(source->held);
	if (disable_error_phase == 1) return -EIO;
	--source->held;
	return disable_error_phase == 2 ? -EIO : 0;
}
static int regulator_set_voltage(struct regulator *source, int min_uv, int max_uv)
{ ++writes; assert(min_uv <= max_uv); source->voltage = min_uv; return write_fails ? -EIO : 0; }
static int regulator_get_voltage(struct regulator *source)
{ ++reads; return read_fails ? -EIO : source->voltage; }
static int regulator_count_voltages(struct regulator *source) { (void)source; return 3; }
static int regulator_list_voltage(struct regulator *source, unsigned int selector)
{ (void)source; return selector < 3 ? 800000 + 100000 * (int)selector : -EINVAL; }
static int regulator_get_linear_step(struct regulator *source) { (void)source; return 100000; }
#endif
#endif
