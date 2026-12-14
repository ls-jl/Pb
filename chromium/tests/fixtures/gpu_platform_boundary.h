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
#ifndef PEN_GPU_PLATFORM_BOUNDARY_H
#define PEN_GPU_PLATFORM_BOUNDARY_H
#include <assert.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef uint32_t u32;
typedef uint64_t u64;
#define EPERM 1
#define ENODEV 19
#define EINVAL 22
#define ENOMEM 12
#define EIO 5
#define EEXIST 17
#define ESTALE 116
#define EBUSY 16
#define EINPROGRESS 115
#define EUCLEAN 117
#define GFP_KERNEL 0
#define __init
#define __exit
#define __used __attribute__((used))
#define module_param(...)
#define module_param_string(...)
#define module_init(...)
#define module_exit(...)
#define MODULE_DESCRIPTION(...)
#define MODULE_LICENSE(...)
#define MODULE_VERSION(...)
#define EXPORT_SYMBOL_GPL(...)
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
#define DMA_BIT_MASK(n) ((UINT64_C(1) << (n))-1)
#define PLATFORM_DEVID_NONE (-1)
#define IORESOURCE_MEM 1
#define IORESOURCE_IRQ 2
#define ERR_PTR(e) ((void *)(intptr_t)(e))
#define PTR_ERR(p) ((intptr_t)(p))
#define IS_ERR(p) ((uintptr_t)(p) >= (uintptr_t)-4095)
#define READ_ONCE(p) __atomic_load_n(&(p),__ATOMIC_ACQUIRE)
#define WRITE_ONCE(p,v) __atomic_store_n(&(p),(v),__ATOMIC_RELEASE)
#define current ((struct task_struct *)(uintptr_t)pthread_self())
/* Real kernel namespace; a local ownership variable must not reuse this name. */
struct task_struct;
extern void release_task(struct task_struct *task);
#define pr_info(...) do { if (0) printf(__VA_ARGS__); } while (0)
#define pr_err(...) do { ++errors; if (0) printf(__VA_ARGS__); } while (0)

struct bus_type { int unused; };
static struct bus_type platform_bus_type;
struct device_node { const char *path; bool enabled; unsigned references; };
struct kobject { unsigned kref; bool uevent_suppress; };
struct device {
	struct kobject kobj;
	struct bus_type *bus;
	void *driver;
	pthread_mutex_t mutex;
	struct device_node *of_node;
	uint64_t *dma_mask, coherent_dma_mask;
	char *name;
	unsigned references;
};
struct resource { uint64_t start, end; const char *name; unsigned flags; };
struct platform_device {
	const char *name;
	int id;
	struct device dev;
	char *driver_override;
	uint64_t dma;
	struct resource resources[4];
	bool registered;
};
static struct device_node gpu_node = { .path="gpu@ff320000", .references=1 };
static struct platform_device foreign;
static struct platform_device *registered_device;
static bool wrong_board, missing_node, incompatible_node, foreign_device, alloc_fails, override_fails;
static bool bad_memory, bad_irq, bad_dma, add_fails, foreign_on_add;
static unsigned allocations, releases, registrations, unregisters, errors;
static unsigned module_refs;
static bool module_going;
#define THIS_MODULE ((void *)1)
static bool try_module_get(void *module)
{ assert(module==THIS_MODULE); if (module_going) return false; __atomic_add_fetch(&module_refs,1,__ATOMIC_RELAXED); return true; }
static void module_put(void *module)
{ assert(module==THIS_MODULE); assert(__atomic_fetch_sub(&module_refs,1,__ATOMIC_RELAXED)>0); }
static void kfree(void *p) { free(p); }
static struct device *get_device(struct device *dev)
{ assert(dev && dev->references); ++dev->references; return dev; }
static void put_device(struct device *dev)
{
	assert(dev && dev->references);
	if (--dev->references) return;
	struct platform_device *pdev = (void *)((char *)dev - offsetof(struct platform_device,dev));
	assert(pdev != &foreign && !pdev->registered);
	assert(!pthread_mutex_destroy(&dev->mutex));
	assert(dev->of_node->references > 1); --dev->of_node->references;
	free(pdev->driver_override); free(dev->name); free(pdev); ++releases;
}
static bool of_machine_is_compatible(const char *s)
{ assert(!strcmp(s,"rockchip,rk3562")); return !wrong_board; }
static struct device_node *of_find_node_by_path(const char *s)
{
	assert(!strcmp(s,"/gpu@ff320000"));
	if (missing_node) return NULL;
	++gpu_node.references; return &gpu_node;
}
static bool of_device_is_compatible(struct device_node *n,const char *s)
{ assert(n==&gpu_node && !strcmp(s,"arm,mali-bifrost")); return !incompatible_node; }
static bool of_device_is_available(struct device_node *n) { return n->enabled; }
static void of_node_put(struct device_node *n) { assert(n->references > 1); --n->references; }
static struct platform_device *of_find_device_by_node(struct device_node *n)
{ assert(n==&gpu_node); if (!foreign_device) return NULL; get_device(&foreign.dev); return &foreign; }
static struct platform_device *of_device_alloc(struct device_node *n,const char *name,void *parent)
{
	assert(n==&gpu_node && !strcmp(name,"ff320000.gpu") && !parent);
	if (alloc_fails) return NULL;
	struct platform_device *p = calloc(1,sizeof(*p)); assert(p); ++allocations;
	p->dev.name=strdup(name); assert(p->dev.name); p->dev.references=1;
	p->dev.of_node=n; ++n->references; assert(!pthread_mutex_init(&p->dev.mutex,NULL));
	p->dma=p->dev.coherent_dma_mask=DMA_BIT_MASK(32); p->dev.dma_mask=&p->dma;
	if (bad_dma) p->dev.dma_mask=NULL;
	p->resources[0]=(struct resource){.start=0xff320000,.end=0xff323fff,.flags=IORESOURCE_MEM};
	static const char *names[]={"GPU","MMU","JOB"};
	for (unsigned i=0;i<3;++i) p->resources[i+1]=(struct resource){.start=100+i,.end=100+i,.name=names[i],.flags=IORESOURCE_IRQ};
	if (bad_memory) p->resources[0].end++;
	if (bad_irq) p->resources[2].name="OTHER";
	return p;
}
static struct resource *platform_get_resource(struct platform_device *p,unsigned type,unsigned index)
{
	for (unsigned i=0;i<ARRAY_SIZE(p->resources);++i)
		if (p->resources[i].flags==type && !index--) return &p->resources[i];
	return NULL;
}
static uint64_t resource_size(struct resource *r) { return r->end-r->start+1; }
static char *kstrdup(const char *s,int flags)
{ assert(flags==GFP_KERNEL); return override_fails?NULL:strdup(s); }
static const char *dev_name(struct device *d) { return d->name; }
static void dev_set_uevent_suppress(struct device *d,bool v) { d->kobj.uevent_suppress=v; }
static int device_add(struct device *d)
{
	struct platform_device *p=(void *)((char *)d - offsetof(struct platform_device,dev));
	assert(p->name==d->name && p->id==PLATFORM_DEVID_NONE && d->bus==&platform_bus_type);
	assert(p->driver_override && !strncmp(p->driver_override,"pen-gpu-hold-",13));
	assert(d->kobj.uevent_suppress);
	if (add_fails) return -EIO;
	assert(!registered_device); p->registered=true; registered_device=p; ++registrations;
	if (foreign_on_add) d->driver=&foreign;
	return 0;
}
static void platform_device_put(struct platform_device *p) { assert(!p->registered); put_device(&p->dev); }
static void platform_device_unregister(struct platform_device *p)
{
	assert(p==registered_device && !p->dev.driver && p->registered);
	p->registered=false; registered_device=NULL; ++unregisters; put_device(&p->dev);
}
static void device_lock(struct device *d) { assert(!pthread_mutex_lock(&d->mutex)); }
static void device_unlock(struct device *d) { assert(!pthread_mutex_unlock(&d->mutex)); }
#endif
