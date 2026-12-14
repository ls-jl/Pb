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
/* Real OPP functions and private structures; kernel IO/ref APIs are fixtures. */
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stddef.h>
#include <sys/types.h>

typedef uint32_t u32;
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
#define WARN_ON(value) ((value)?(assert(!(value)),1):0)
#define WARN_ON_ONCE(value) WARN_ON(value)
struct mutex { pthread_mutex_t native; };
#define DEFINE_MUTEX(name) struct mutex name={PTHREAD_MUTEX_INITIALIZER}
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
struct kref { unsigned refs; };
struct blocking_notifier_head { unsigned unused; };
struct device_node { unsigned refs; const char *full_name; };
struct device { unsigned refs; const char *name; void *bus; struct device_node *of_node; };
struct clk { unsigned long rate; };
struct regulator { unsigned id,handles,enables; };
struct dev_pm_opp_supply { unsigned long u_volt,u_volt_min,u_volt_max; };
struct dev_pm_opp_info { unsigned long rate; struct dev_pm_opp_supply *supplies; };
struct dev_pm_set_opp_data {
    struct dev_pm_opp_info old_opp,new_opp;
    struct regulator **regulators;
    unsigned regulator_count;
    struct clk *clk;
    struct device *dev;
};
struct dev_pm_opp_icc_bw { u32 avg,peak; };
#include "opp_safe_types.inc"

static struct opp_table *registered;
static unsigned disable_calls,put_calls,active_puts,live_enables,table_frees,device_frees,node_frees,io_calls,allocations;
static unsigned disable_mask;
static int lookup_error;
static bool pause_disable,entered_disable,release_disable;
static pthread_mutex_t coordination=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t condition=PTHREAD_COND_INITIALIZER;
static struct device *current_device;
static int thread_result;
static bool thread_consumed;
static void mutex_lock(struct mutex *lock) { assert(!pthread_mutex_lock(&lock->native)); }
static void mutex_unlock(struct mutex *lock) { assert(!pthread_mutex_unlock(&lock->native)); }
static void kref_init(struct kref *ref) { ref->refs=1; }
static void *kzalloc(size_t bytes,int flags) { (void)flags;++allocations;return calloc(1,bytes); }
static void *kmalloc_array(size_t count,size_t bytes,int flags) { (void)flags;++allocations;return calloc(count,bytes); }
static void kfree(void *pointer) { free(pointer); }
static void of_node_put(struct device_node *node) { if(node){assert(node->refs);if(!--node->refs){++node_frees;free(node);}} }
static const char *of_node_full_name(struct device_node *node) { assert(node);return node->full_name; }
static ssize_t strscpy(char *target,const char *source,size_t length)
{ size_t bytes=strlen(source),copy=bytes<length?bytes:length-1;memcpy(target,source,copy);target[copy]=0;return bytes<length?(ssize_t)bytes:-E2BIG; }
static const char *dev_name(struct device *dev) { return dev->name; }
static struct device *get_device(struct device *dev) { assert(dev->refs);++dev->refs;return dev; }
static void put_device(struct device *dev) { assert(dev->refs);if(!--dev->refs){++device_frees;of_node_put(dev->of_node);free(dev);} }
static int regulator_disable(struct regulator *reg)
{
    assert(reg && reg->handles && reg->enables);++disable_calls;
    if(pause_disable){
        assert(!pthread_mutex_lock(&coordination));entered_disable=true;
        assert(!pthread_cond_broadcast(&condition));
        while(!release_disable)assert(!pthread_cond_wait(&condition,&coordination));
        assert(!pthread_mutex_unlock(&coordination));
    }
    if(disable_mask & (1u<<reg->id))return reg->id&1 ? -EBUSY : -EIO;
    --reg->enables;--live_enables;return 0;
}
static void regulator_put(struct regulator *reg)
{ if(!reg)return;assert(reg->handles==1);++put_calls;active_puts+=!!reg->enables;free(reg); }
static struct regulator *regulator_get_optional(struct device *dev,const char *name)
{ (void)dev;(void)name;++io_calls;return ERR_PTR(-ENODEV); }
static struct opp_device *_find_opp_dev(const struct device *,struct opp_table *);
static struct opp_table *_find_opp_table(struct device *dev)
{
    if(IS_ERR_OR_NULL(dev))return ERR_PTR(-EINVAL);
    if(lookup_error)return ERR_PTR(lookup_error);
    if(!registered)return ERR_PTR(-ENODEV);
    mutex_lock(&registered->lock);
    bool found=_find_opp_dev(dev,registered)!=NULL;
    if(found)++registered->kref.refs;
    mutex_unlock(&registered->lock);
    return found?registered:ERR_PTR(-ENODEV);
}
static struct opp_table *dev_pm_opp_get_opp_table(struct device *dev) { return _find_opp_table(dev); }
static void dev_pm_opp_put_opp_table(struct opp_table *table)
{
    assert(table && table->kref.refs);
    if(--table->kref.refs)return;
    assert(table==registered && !table->regulators);registered=NULL;
    while(!list_empty(&table->dev_list)){
        struct opp_device *at=container_of(table->dev_list.next,struct opp_device,node);
        list_del(&at->node);free(at);
    }
    assert(!pthread_mutex_destroy(&table->lock.native));++table_frees;free(table);
}
static unsigned long clk_get_rate(struct clk *clk) { ++io_calls;return clk->rate; }
static unsigned long clk_round_rate(struct clk *clk,unsigned long rate) { (void)clk;++io_calls;return rate; }
static int _get_opp_count(struct opp_table *table) { return list_empty(&table->opp_list)?0:1; }
static struct dev_pm_opp *_find_freq_ceil(struct opp_table *table,unsigned long *rate)
{ (void)table;(void)rate;++io_calls;return ERR_PTR(-ENODEV); }
static void dev_pm_opp_put(struct dev_pm_opp *opp) { (void)opp; }
static int _opp_set_rate_zero(struct device *dev,struct opp_table *table)
{ (void)dev;(void)table;++io_calls;return 0; }
static int _generic_set_opp_clk_only(struct device *dev,struct clk *clk,unsigned long rate)
{ (void)dev;clk->rate=rate;++io_calls;return 0; }
static int _set_required_opps(struct device *dev,struct opp_table *table,struct dev_pm_opp *opp,bool up)
{ (void)dev;(void)table;(void)opp;(void)up;++io_calls;return 0; }
static int _set_opp_custom(struct opp_table *table,struct device *dev,unsigned long old,unsigned long rate,
                          struct dev_pm_opp_supply *previous,struct dev_pm_opp_supply *next)
{ (void)table;(void)dev;(void)old;(void)rate;(void)previous;(void)next;++io_calls;return 0; }
static int _generic_set_opp_regulator(struct opp_table *table,struct device *dev,unsigned long old,unsigned long rate,
                                    struct dev_pm_opp_supply *previous,struct dev_pm_opp_supply *next)
{ return _set_opp_custom(table,dev,old,rate,previous,next); }
static int _set_opp_bw(struct opp_table *table,struct dev_pm_opp *opp,struct device *dev,bool removing)
{ (void)table;(void)opp;(void)dev;(void)removing;++io_calls;return 0; }
static int _opp_is_duplicate(struct device *dev,struct dev_pm_opp *opp,struct opp_table *table,struct list_head **head)
{ (void)dev;(void)opp;(void)table;(void)head;++io_calls;return 0; }
static void opp_debug_create_one(struct dev_pm_opp *opp,struct opp_table *table) { (void)opp;(void)table; }
static bool _opp_supported_by_regulators(struct dev_pm_opp *opp,struct opp_table *table)
{ (void)opp;(void)table;++io_calls;return true; }
static int fake_helper(struct dev_pm_set_opp_data *data) { (void)data;return 0; }

#include "opp_safe_functions.inc"

#ifdef OPP_SAFE_SOURCE
static void assert_gates(struct device *dev)
{
    unsigned io=io_calls,alloc=allocations,disables=disable_calls,puts=put_calls;
    unsigned refs=registered->kref.refs;
    const char *identity=registered->regulator_release_path[0]?registered->regulator_release_path:NULL;
    struct device_node recreated_node={.refs=1,.full_name=identity};
    struct device replacement={.refs=1,.name=dev->name,.bus=dev->bus,.of_node=identity?&recreated_node:NULL};
    struct device *devices[]={dev,&replacement};
    for(unsigned i=0;i<2;++i){
        struct device *at=devices[i];
        assert(dev_pm_opp_check_regulator_release(at)==-EBUSY);
        assert(dev_pm_opp_set_rate(at,200)==-EBUSY && dev_pm_opp_set_rate(at,0)==-EBUSY);
        assert(dev_pm_opp_set_bw(at,NULL)==-EBUSY);
        const char *names[]={"mali"};
        assert(PTR_ERR(dev_pm_opp_set_regulators(at,names,1))==-EBUSY);
        assert(PTR_ERR(dev_pm_opp_register_set_opp_helper(at,fake_helper))==-EBUSY);
        struct dev_pm_opp candidate={0};
        assert(_opp_add(at,&candidate,registered,false)==-ESHUTDOWN);
    }
    struct device_node other_node={.refs=1,.full_name="/other-gpu"};
    struct device different={.refs=1,.name=identity?dev->name:"another-gpu",.bus=dev->bus,.of_node=identity?&other_node:NULL};
    assert(dev_pm_opp_check_regulator_release(&different)==0);
    bool consumed=true;
    assert(dev_pm_opp_put_regulators_safe(dev,registered,&consumed)==-EALREADY && !consumed);
    assert(io_calls==io && allocations==alloc && disable_calls==disables && put_calls==puts);
    assert(registered->kref.refs==refs);
}
static void *release_thread(void *unused)
{ (void)unused;thread_result=dev_pm_opp_put_regulators_safe(current_device,registered,&thread_consumed);return NULL; }
#endif

int main(int argc,char **argv)
{
    assert(argc==5);const char *scenario=argv[1];unsigned count=strtoul(argv[2],NULL,10);
    disable_mask=strtoul(argv[3],NULL,10);bool enabled=atoi(argv[4]);assert(count<=3);
    static unsigned platform_bus;
    struct device *dev=calloc(1,sizeof(*dev));assert(dev);dev->refs=1;current_device=dev;
    dev->name="gpu@0";dev->bus=&platform_bus;
    if(strcmp(scenario,"non-of")){
        dev->of_node=calloc(1,sizeof(*dev->of_node));assert(dev->of_node);
        *dev->of_node=(struct device_node){.refs=1,.full_name="/gpu@0"};
    }
    registered=calloc(1,sizeof(*registered));assert(registered);registered->kref.refs=1;
    assert(!pthread_mutex_init(&registered->lock.native,NULL));
    INIT_LIST_HEAD(&registered->dev_list);INIT_LIST_HEAD(&registered->opp_list);
#ifdef OPP_SAFE_SOURCE
    INIT_LIST_HEAD(&registered->regulator_release_node);
#endif
    struct opp_device *member=calloc(1,sizeof(*member));assert(member);member->dev=dev;
    list_add_tail(&member->node,&registered->dev_list);
    registered->regulator_count=count;registered->enabled=enabled;
    if(count){ registered->regulators=calloc(count,sizeof(*registered->regulators));assert(registered->regulators); }
    for(unsigned i=0;i<count;++i){
        struct regulator *reg=calloc(1,sizeof(*reg));assert(reg);
        *reg=(struct regulator){.id=i,.handles=1,.enables=enabled};registered->regulators[i]=reg;live_enables+=enabled;
    }
    if(count){ registered->set_opp_data=calloc(1,sizeof(*registered->set_opp_data));assert(registered->set_opp_data); }
    unsigned expected=enabled ? (unsigned)__builtin_popcount(disable_mask & ((1u<<count)-1)) : 0;
    bool consumed=false;int result=0;
#ifdef OPP_SAFE_SOURCE
    char path_limit[DEV_PM_OPP_RELEASE_PATH_MAX+1];
    if(!strcmp(scenario,"long-path") || !strcmp(scenario,"boundary-path")){
        size_t bytes=DEV_PM_OPP_RELEASE_PATH_MAX-(!strcmp(scenario,"boundary-path")?1:0);
        memset(path_limit,'a',bytes);path_limit[0]='/';path_limit[bytes]=0;dev->of_node->full_name=path_limit;
    }
    assert(dev_pm_opp_check_regulator_release(dev)==0);
    assert(dev_pm_opp_check_regulator_release(NULL)==-EINVAL);
    bool invalid=true;
    assert(dev_pm_opp_put_regulators_safe(NULL,registered,&invalid)==-EINVAL && !invalid);
    invalid=true;assert(dev_pm_opp_put_regulators_safe(dev,NULL,&invalid)==-EINVAL && !invalid);
    invalid=true;assert(dev_pm_opp_put_regulators_safe(dev,ERR_PTR(-EIO),&invalid)==-EINVAL && !invalid);
    assert(!disable_calls && !put_calls && dev->refs==1);
    lookup_error=-EIO;assert(dev_pm_opp_check_regulator_release(dev)==-EIO);lookup_error=0;
    struct list_head extra;
    struct opp_device *second=NULL;
    if(!strcmp(scenario,"active-opps")){ INIT_LIST_HEAD(&extra);list_add_tail(&extra,&registered->opp_list); }
    if(!strcmp(scenario,"helper"))registered->set_opp=fake_helper;
    if(!strcmp(scenario,"declared-shared"))registered->shared_opp=OPP_TABLE_ACCESS_SHARED;
    if(!strcmp(scenario,"shared")){
        second=calloc(1,sizeof(*second));assert(second);second->dev=dev;
        list_add_tail(&second->node,&registered->dev_list);
    }
    if(!strcmp(scenario,"wrong-device")){
        struct device other={.refs=1};
        assert(dev_pm_opp_put_regulators_safe(&other,registered,&consumed)==-EINVAL && !consumed);
    }else if(!strcmp(scenario,"null-output")){
        assert(dev_pm_opp_put_regulators_safe(dev,registered,NULL)==-EINVAL);
    }else if(!strcmp(scenario,"during-disable")){
        assert(enabled && count);pause_disable=true;pthread_t thread;
        assert(!pthread_create(&thread,NULL,release_thread,NULL));
        assert(!pthread_mutex_lock(&coordination));
        while(!entered_disable)assert(!pthread_cond_wait(&condition,&coordination));
        assert(!pthread_mutex_unlock(&coordination));assert_gates(dev);
        assert(!pthread_mutex_lock(&coordination));release_disable=true;assert(!pthread_cond_broadcast(&condition));
        assert(!pthread_mutex_unlock(&coordination));assert(!pthread_join(thread,NULL));
        result=thread_result;consumed=thread_consumed;
    }else result=dev_pm_opp_put_regulators_safe(dev,registered,&consumed);
    if(strcmp(scenario,"normal") && strcmp(scenario,"during-disable") && strcmp(scenario,"non-of") && strcmp(scenario,"detached-of") && strcmp(scenario,"boundary-path")){
        assert(!consumed && !disable_calls && !put_calls && dev->refs==1 && !registered->regulator_release_pending);
        if(!strcmp(scenario,"active-opps") || !strcmp(scenario,"helper"))assert(result==-EBUSY);
        if(!strcmp(scenario,"shared") || !strcmp(scenario,"declared-shared"))assert(result==-EINVAL);
        if(!strcmp(scenario,"long-path")){
            assert(result==-ENAMETOOLONG && !registered->regulator_release_path[0]);
            dev->of_node->full_name="/gpu@0";
        }
        if(!strcmp(scenario,"active-opps"))list_del(&extra);
        if(second){ list_del(&second->node);free(second); }
        registered->set_opp=NULL;
        registered->shared_opp=OPP_TABLE_ACCESS_UNKNOWN;
        result=dev_pm_opp_put_regulators_safe(dev,registered,&consumed);
    }
    int expected_result=0;
    if(enabled)for(unsigned i=count;i>0;--i)if(disable_mask & (1u<<(i-1))){expected_result=(i-1)&1?-EBUSY:-EIO;break;}
    assert(consumed && result==expected_result && !active_puts);
    assert(live_enables==expected && put_calls==count-expected);
    assert(disable_calls==(enabled?count:0));
    if(expected){
        assert(registered && !list_empty(&opp_regulator_quarantined) && !table_frees && dev->refs==2);
        assert(registered->regulator_release_dev==dev && registered->regulator_release_pending);
        assert(registered->regulator_release_node.next==&opp_regulator_quarantined);
        for(unsigned i=0;i<count;++i){
            struct regulator *reg=registered->regulators[i];
            if(disable_mask & (1u<<i))assert(reg && reg->enables==1 && reg->handles==1);
            else assert(!reg);
        }
        if(!strcmp(scenario,"detached-of")){
            struct device_node *node=dev->of_node;dev->of_node=NULL;of_node_put(node);
            assert(!strcmp(registered->regulator_release_path,"/gpu@0"));
        }
        assert_gates(dev);
    }else{
        assert(!registered && table_frees==1 && dev->refs==1 && list_empty(&opp_regulator_quarantined));
        assert(dev_pm_opp_check_regulator_release(dev)==0);
    }
    put_device(dev); /* The caller/driver lifetime ends, independent of the OPP hold. */
    assert(!allocations); /* Failure retention uses the existing table, not fallible allocation. */
    assert(device_frees==!expected);
    assert(node_frees==(!strcmp(scenario,"non-of")?0u:(!expected || !strcmp(scenario,"detached-of")?1u:0u)));
    if(expected){ assert(registered->regulator_release_dev->refs==1);assert_gates(registered->regulator_release_dev); }
    assert(!pthread_mutex_destroy(&opp_regulator_quarantine_lock.native));
#else
    (void)scenario;(void)consumed;(void)result;(void)expected;(void)lookup_error;
    (void)get_device;(void)fake_helper;(void)kmalloc_array;(void)kzalloc;(void)list_is_singular;(void)list_add;(void)list_del_init;
    (void)of_node_full_name;(void)dev_name;(void)strscpy;
    (void)_find_opp_table;(void)dev_pm_opp_get_opp_table;(void)_opp_is_duplicate;(void)opp_debug_create_one;(void)_opp_supported_by_regulators;
    (void)kref_init;(void)clk_get_rate;(void)clk_round_rate;(void)_get_opp_count;(void)_find_freq_ceil;
    (void)dev_pm_opp_put;(void)_opp_set_rate_zero;(void)_generic_set_opp_clk_only;(void)_set_required_opps;
    (void)_generic_set_opp_regulator;(void)_set_opp_bw;(void)regulator_get_optional;
    (void)thread_result;(void)thread_consumed;
    dev_pm_opp_put_regulators(registered);put_device(dev);
    assert(active_puts==(enabled?(unsigned)__builtin_popcount(disable_mask & ((1u<<count)-1)):0));
#endif
    printf("{\"scenario\":\"%s\",\"supplies\":%u,\"enabled\":%s,\"failure_mask\":%u,"
        "\"active_puts\":%u,\"live_enables\":%u,\"disable_calls\":%u,\"put_calls\":%u,"
        "\"table_frees\":%u,\"device_frees\":%u,\"io_calls\":%u}\n",
        scenario,count,enabled?"true":"false",disable_mask,active_puts,live_enables,disable_calls,put_calls,
        table_frees,device_frees,io_calls);
    return 0;
}
