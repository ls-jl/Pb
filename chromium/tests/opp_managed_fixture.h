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
/* Kernel boundaries only. Real OPP construction, lookup and destruction follow. */
#include <assert.h>
#include <errno.h>
#include <limits.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/types.h>
typedef uint8_t u8;
typedef uint32_t u32;
typedef uint64_t u64;
#define U64_MAX UINT64_MAX
#define GFP_KERNEL 0
#define EPROBE_DEFER 517
#define ERR_PTR(value) ((void *)(intptr_t)(value))
#define IS_ERR(pointer) ((uintptr_t)(pointer)>=(uintptr_t)-4095)
#define IS_ERR_OR_NULL(pointer) (!(pointer)||IS_ERR(pointer))
#define PTR_ERR(pointer) ((long)(intptr_t)(pointer))
#define READ_ONCE(value) __atomic_load_n(&(value),__ATOMIC_ACQUIRE)
#define WRITE_ONCE(value,other) __atomic_store_n(&(value),(other),__ATOMIC_RELEASE)
#define likely(value) (value)
#define unlikely(value) (value)
#define dev_err(device,...) ((void)(device))
#define dev_dbg(device,...) ((void)(device))
#define dev_warn(device,...) ((void)(device))
#define pr_err(...) ((void)0)
#define WARN_ON(value) ((value)?(assert(!(value)),1):0)
#define WARN_ON_ONCE(value) WARN_ON(value)
struct mutex { pthread_mutex_t native; };
#define DEFINE_MUTEX(name) struct mutex name={PTHREAD_MUTEX_INITIALIZER}
static void mutex_init(struct mutex *lock) { assert(!pthread_mutex_init(&lock->native,NULL)); }
static void mutex_lock(struct mutex *lock) { assert(!pthread_mutex_lock(&lock->native)); }
static void mutex_unlock(struct mutex *lock) { assert(!pthread_mutex_unlock(&lock->native)); }
static void mutex_destroy(struct mutex *lock) { assert(!pthread_mutex_destroy(&lock->native)); }
struct list_head { struct list_head *next,*prev; };
#define LIST_HEAD(name) struct list_head name={&name,&name}
#define container_of(pointer,type,member) ((type *)((char *)(pointer)-offsetof(type,member)))
static void INIT_LIST_HEAD(struct list_head *head) { head->next=head->prev=head; }
static bool list_empty(const struct list_head *head) { return head->next==head; }
static bool list_is_singular(const struct list_head *head) { return !list_empty(head)&&head->next==head->prev; }
static void list_add_tail(struct list_head *node,struct list_head *head)
{ node->prev=head->prev;node->next=head;head->prev->next=node;head->prev=node; }
static void list_add(struct list_head *node,struct list_head *head)
{ node->next=head->next;node->prev=head;head->next->prev=node;head->next=node; }
static void list_del(struct list_head *node) { node->prev->next=node->next;node->next->prev=node->prev; }
static void list_del_init(struct list_head *node) { list_del(node);INIT_LIST_HEAD(node); }
#define list_for_each_entry(pos,head,member) \
    for(struct list_head *iter=(head)->next;iter!=(head) && ((pos)=container_of(iter,__typeof__(*(pos)),member),1);iter=iter->next)
#define list_for_each_entry_safe(pos,tmp,head,member) \
    for(struct list_head *iter=(head)->next,*next;iter!=(head) && (next=iter->next,(pos)=container_of(iter,__typeof__(*(pos)),member),(tmp)=next==(head)?NULL:container_of(next,__typeof__(*(tmp)),member),1);iter=next)
struct kref { _Atomic unsigned refs; };
struct blocking_notifier_head { unsigned unused; };
#define BLOCKING_INIT_NOTIFIER_HEAD(head) ((void)(head))
struct device_node { char *full_name; };
struct device { _Atomic unsigned refs; char *name; void *bus; struct device_node *of_node; void *owner; };
struct clk { unsigned long rate; };
struct regulator { unsigned id,handles,enables; };
#include "opp_managed_types.inc"
static _Atomic unsigned table_frees,device_frees,disable_calls,put_calls,enable_calls,active_puts,io_calls,callback_calls;
static _Atomic unsigned close_lookups,map_allocs,map_frees,clock_gets,clock_puts;
static struct opp_table *observed_tables[8];
static void *observed_maps[8];
static unsigned disable_mask;
static bool fail_map,fail_bandwidth,pause_callback,callback_entered,release_callback;
static bool pause_bandwidth,bandwidth_entered,release_bandwidth;
static bool pause_map,map_entered,release_map;
static bool fixture_shared;
static bool supplier_reentry;
static unsigned supplier_reentry_calls;
static int fail_reg_get=-1;
static size_t fail_data_bytes;
static _Thread_local bool closing_thread,pausing_map_thread;
static pthread_mutex_t coordination=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t condition=PTHREAD_COND_INITIALIZER;
void dev_pm_opp_put_opp_table(struct opp_table *);
struct opp_table *dev_pm_opp_get_opp_table(struct device *);
void _get_opp_table_kref(struct opp_table *);
static void kref_init(struct kref *ref) { atomic_init(&ref->refs,1); }
static void kref_get(struct kref *ref)
{
    assert(atomic_fetch_add(&ref->refs,1));
    if(closing_thread){
        assert(!pthread_mutex_lock(&coordination));++close_lookups;
        assert(!pthread_cond_broadcast(&condition));assert(!pthread_mutex_unlock(&coordination));
    }
}
static void kref_put_mutex(struct kref *ref,void (*release)(struct kref *),struct mutex *lock)
{
    mutex_lock(lock);assert(atomic_load(&ref->refs));
    if(atomic_fetch_sub(&ref->refs,1)==1)release(ref);else mutex_unlock(lock);
}
static void *kzalloc(size_t bytes,int flags) { (void)flags;return fail_data_bytes && bytes==fail_data_bytes?NULL:calloc(1,bytes); }
static void *kmalloc_array(size_t count,size_t bytes,int flags) { (void)flags;return calloc(count,bytes); }
static void *kcalloc(size_t count,size_t bytes,int flags)
{
    (void)flags;if(fail_map)return NULL;
    if(pause_map && pausing_map_thread){
        assert(!pthread_mutex_lock(&coordination));map_entered=true;
        assert(!pthread_cond_broadcast(&condition));
        while(!release_map)assert(!pthread_cond_wait(&condition,&coordination));
        assert(!pthread_mutex_unlock(&coordination));
    }
    void *result=calloc(count,bytes);assert(result);++map_allocs;
    for(unsigned i=0;i<8;++i)if(!observed_maps[i]){observed_maps[i]=result;return result;}
    assert(!"fixture map capacity");return NULL;
}
static void kfree(const void *pointer)
{
    if(!pointer)return;
    for(unsigned i=0;i<8;++i){
        if(pointer==observed_maps[i]){observed_maps[i]=NULL;++map_frees;}
        if(pointer==observed_tables[i]){observed_tables[i]=NULL;++table_frees;}
    }
    free((void *)pointer);
}
static ssize_t strscpy(char *target,const char *source,size_t length)
{ size_t bytes=strlen(source),copy=bytes<length?bytes:length-1;memcpy(target,source,copy);target[copy]=0;return bytes<length?(ssize_t)bytes:-E2BIG; }
static const char *of_node_full_name(struct device_node *node) { assert(node);return node->full_name; }
static const char *dev_name(struct device *dev) { return dev->name; }
static struct device *get_device(struct device *dev) { assert(atomic_fetch_add(&dev->refs,1));return dev; }
static void put_device(struct device *dev)
{
    assert(atomic_load(&dev->refs));if(atomic_fetch_sub(&dev->refs,1)!=1)return;
    if(dev->of_node){free(dev->of_node->full_name);free(dev->of_node);}
    free(dev->name);++device_frees;free(dev);
}
static void _of_init_opp_table(struct opp_table *table,struct device *dev,int index)
{
    (void)dev;(void)index;
    if(fixture_shared)table->shared_opp=OPP_TABLE_ACCESS_SHARED;
    for(unsigned i=0;i<8;++i)if(!observed_tables[i]){observed_tables[i]=table;return;}
    assert(!"fixture table capacity");
}
static void _of_clear_opp_table(struct opp_table *table) { (void)table; }
static struct opp_table *_managed_opp(struct device *dev,int index) { (void)dev;(void)index;return NULL; }
#ifndef OPP_FIXTURE_CUSTOM_CLOCKS
static struct clk *clk_get(struct device *dev,const char *name)
{ (void)dev;(void)name;struct clk *clk=calloc(1,sizeof(*clk));assert(clk);clk->rate=100;++clock_gets;return clk; }
static void clk_put(struct clk *clk) { assert(clk);++clock_puts;free(clk); }
static unsigned long clk_get_rate(struct clk *clk) { ++io_calls;return clk->rate; }
static unsigned long clk_round_rate(struct clk *clk,unsigned long rate) { (void)clk;++io_calls;return rate; }
#endif
static int dev_pm_opp_of_find_icc_paths(struct device *dev,struct opp_table *table) { (void)dev;(void)table;return 0; }
static void icc_put(struct icc_path *path) { (void)path;assert(!"no paths in fixture"); }
static int dev_pm_genpd_set_performance_state(struct device *dev,unsigned value) { (void)dev;(void)value;assert(!"no genpd in fixture");return 0; }
static void opp_debug_register(struct opp_device *dev,struct opp_table *table) { (void)dev;(void)table; }
static void opp_debug_unregister(struct opp_device *dev,struct opp_table *table) { (void)dev;(void)table; }
#ifndef OPP_FIXTURE_CUSTOM_REGULATORS
static struct regulator *regulator_get_optional(struct device *dev,const char *name)
{
    if(supplier_reentry){
        assert(PTR_ERR(dev_pm_opp_get_opp_table(dev))==-EBUSY);
        ++supplier_reentry_calls;
    }
    const char *names[]={"mali","mem","aux"};
    for(unsigned i=0;i<3;++i)if(!strcmp(name,names[i])){
        if((int)i==fail_reg_get)return ERR_PTR(-EPROBE_DEFER);
        struct regulator *reg=calloc(1,sizeof(*reg));assert(reg);reg->id=i;reg->handles=1;return reg;
    }
    return ERR_PTR(-ENODEV);
}
static int regulator_enable(struct regulator *reg) { assert(reg && reg->handles && !reg->enables);++reg->enables;++enable_calls;return 0; }
static int regulator_disable(struct regulator *reg)
{
    assert(reg && reg->handles && reg->enables==1);++disable_calls;
    if(disable_mask & (1u<<reg->id))return reg->id&1?-EBUSY:-EIO;
    --reg->enables;return 0;
}
static void regulator_put(struct regulator *reg)
{ if(reg){assert(reg->handles==1);++put_calls;active_puts+=!!reg->enables;free(reg);} }
#endif
#ifndef OPP_FIXTURE_REAL_OPP_NODES
static void dev_pm_opp_get(struct dev_pm_opp *opp) { kref_get(&opp->kref); }
static void dev_pm_opp_put(struct dev_pm_opp *opp) { assert(atomic_fetch_sub(&opp->kref.refs,1)>1); }
#endif
#ifndef OPP_FIXTURE_REAL_COUNT
static unsigned _get_opp_count(struct opp_table *table) { return list_empty(&table->opp_list)?0:1; }
#endif
#ifndef OPP_FIXTURE_REAL_OPP_NODES
static struct dev_pm_opp *_find_freq_ceil(struct opp_table *table,unsigned long *rate)
{
    (void)rate;if(list_empty(&table->opp_list))return ERR_PTR(-ENODEV);
    struct dev_pm_opp *opp=container_of(table->opp_list.next,struct dev_pm_opp,node);dev_pm_opp_get(opp);return opp;
}
#endif
static int _opp_set_rate_zero(struct device *dev,struct opp_table *table) { (void)dev;(void)table;++io_calls;return 0; }
static int _generic_set_opp_clk_only(struct device *dev,struct clk *clk,unsigned long rate)
{ (void)dev;clk->rate=rate;++io_calls;return 0; }
static int _set_required_opps(struct device *dev,struct opp_table *table,struct dev_pm_opp *opp,bool up)
{ (void)dev;(void)table;(void)opp;(void)up;return 0; }
static int _opp_add_v1(struct opp_table *table,struct device *dev,unsigned long rate,long voltage,bool dynamic)
{ (void)table;(void)dev;(void)rate;(void)voltage;(void)dynamic;++io_calls;return -EIO; }
#ifndef OPP_FIXTURE_CUSTOM_NOTIFIER
static int blocking_notifier_call_chain(struct blocking_notifier_head *head,unsigned event,void *data)
{ (void)head;(void)event;(void)data;return 0; }
#endif
static int _generic_set_opp_regulator(struct opp_table *table,struct device *dev,unsigned long old,unsigned long rate,
    struct dev_pm_opp_supply *previous,struct dev_pm_opp_supply *next)
{ (void)table;(void)dev;(void)old;(void)rate;(void)previous;(void)next;assert(!"managed helper disappeared before freeze");return -EIO; }
#ifndef OPP_FIXTURE_CUSTOM_BANDWIDTH
static int _set_opp_bw(struct opp_table *table,struct dev_pm_opp *opp,struct device *dev,bool removing)
{
    (void)table;(void)opp;(void)dev;(void)removing;++io_calls;
    if(pause_bandwidth){
        assert(!pthread_mutex_lock(&coordination));bandwidth_entered=true;
        assert(!pthread_cond_broadcast(&condition));
        while(!release_bandwidth)assert(!pthread_cond_wait(&condition,&coordination));
        assert(!pthread_mutex_unlock(&coordination));
    }
    return fail_bandwidth?-EIO:0;
}
#endif

#include "opp_managed_functions.inc"
