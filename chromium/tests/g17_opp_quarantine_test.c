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
/* Share instrumented kernel boundaries; execute real series OPP functions. */
#include <assert.h>
#include <pthread.h>
#include <stddef.h>
#include <stdbool.h>
#include <stdlib.h>
#define G17_OPP_RETENTION_TEST 1
#define G17_TRACKED_SOURCE 1
#define GFP_KERNEL 0
#define ENOMEM 12
#define WARN_ON_ONCE(value) assert(!(value))
struct list_head { struct list_head *next,*prev; };
#define LIST_HEAD(name) struct list_head name = { &name,&name }
#define DEFINE_MUTEX(name) struct mutex name = { PTHREAD_MUTEX_INITIALIZER }
static bool retention_list_empty(struct list_head *head) { return head->next==head; }
static void list_add_tail(struct list_head *node,struct list_head *head)
{ node->next=head;node->prev=head->prev;head->prev->next=node;head->prev=node; }
static unsigned retention_allocs,retention_frees,retention_active_puts;
static bool fail_retention_alloc;
static void *kzalloc(size_t bytes,int flags)
{ (void)flags;if(fail_retention_alloc)return NULL;++retention_allocs;return calloc(1,bytes); }
#include "g17_opp_reference_test.c"

static void *retention_one_rate(void *unused)
{ (void)unused;assert(kbase_devfreq_set_opp_rate(active_gpu,500)==0);return NULL; }
static void *retention_close(void *unused)
{
    (void)unused;is_term_thread=true;power_control_term(active_gpu);
    assert(!pthread_mutex_lock(&coordination));term_done=true;
    assert(!pthread_cond_broadcast(&condition));assert(!pthread_mutex_unlock(&coordination));return NULL;
}

int main(int argc,char **argv)
{
    assert(argc==4);const char *scenario=argv[1];unsigned count=strtoul(argv[2],NULL,10);
    bool recover=atoi(argv[3]);assert(count==1 || count==2);
    struct regulator regs[2]={{.id=0,.gets=1,.opp=true},{.id=1,.gets=1,.opp=true}};
    struct regulator *handles[]={&regs[0],&regs[1]};
    struct clk clocks[2]={{.gets=1,.prepared=1,.rate=100},{.gets=1,.prepared=1,.rate=100}};
    struct device dev={.holds=1};
    struct kbase_device *gpu=calloc(1,sizeof(*gpu));assert(gpu);
    gpu->dev=&dev;gpu->nr_clocks=count;gpu->opp_table=&table;gpu->current_nominal_freq=100;
    assert(!pthread_mutex_init(&gpu->opp_ref_state.lock.native,NULL));gpu->opp_ref_state.initialized=true;
    for(unsigned i=0;i<count;++i)gpu->clocks[i]=&clocks[i];
    active_gpu=gpu;dev.driver=gpu;
    struct dev_pm_opp_supply old_supply[2]={{0}},new_supply[2]={{0}};
    struct dev_pm_set_opp_data data={.old_opp.supplies=old_supply,.new_opp.supplies=new_supply};
    void *paths[]={&dev};
    table=(struct opp_table){.helper=true,.regulators=handles,.regulator_count=(int)count,.clk=&clocks[0],
        .set_opp=kbase_devfreq_opp_helper,.set_opp_data=&data,.paths=paths,.path_count=1,.opp_list=1};references=3;
    for(unsigned i=0;i<count;++i){ old_opp.supplies[i].u_volt=800000;new_opp.supplies[i].u_volt=900000; }
    fail_bandwidth=!strcmp(scenario,"bandwidth") || !strncmp(scenario,"rollback",8);
    if(!strncmp(scenario,"rollback",8))fail_disable_mask=(1u<<count)-1;
    if(!strncmp(scenario,"oom",3))fail_retention_alloc=true;
    if(!strcmp(scenario,"going"))module_going=true;
    if(!strcmp(scenario,"no-state"))gpu->opp_ref_state.initialized=false;
    if(!strcmp(scenario,"enable0"))fail_enable=0;
    if(!strcmp(scenario,"enable1"))fail_enable=1;
    inject_nested=!strcmp(scenario,"nested");inject_foreign=!strcmp(scenario,"foreign");
    int result=kbase_devfreq_set_opp_rate(gpu,200);
    unsigned allocations_at_first=retention_allocs;
    unsigned lookup_at_first=lookups;
#ifdef G17_OPP_QUARANTINE_SOURCE
    if(!strncmp(scenario,"oom",3))assert(result==-ENOMEM && !lookups && !enable_calls && !module_refs);
#endif
    if(!strcmp(scenario,"oom-retry")){
        fail_retention_alloc=false;
        assert(kbase_devfreq_set_opp_rate(gpu,200)==0);
    }
    if(!strcmp(scenario,"going"))assert(result==-ENODEV && !lookups && !enable_calls);
    if(!strcmp(scenario,"no-state"))assert(result==-EINVAL && !lookups && !enable_calls);
    gpu->opp_ref_state.initialized=true;
    unsigned retained_before=gpu->opp_ref_state.retained_count;
    if(retained_before){
        unsigned before=lookups;
        for(unsigned i=0;i<8;++i)assert(kbase_devfreq_set_opp_rate(gpu,300)==-ENODEV);
        assert(lookups==before && module_refs==1 && !gpu->opp_ref_state.regulators_committed);
    }else if(result==0){
        unsigned before=enable_calls;
        for(unsigned i=0;i<32;++i)assert(kbase_devfreq_set_opp_rate(gpu,300)==0);
        assert(enable_calls==before && !module_refs && max_live_calls==1);
#ifdef G17_OPP_QUARANTINE_SOURCE
        assert(retention_allocs==1);
#endif
        if(!strncmp(scenario,"late-",5)){
            fail_voltage=!strcmp(scenario,"late-voltage");fail_clock=!strcmp(scenario,"late-clock");
            fail_bandwidth=!strcmp(scenario,"late-bandwidth");
            assert(kbase_devfreq_set_opp_rate(gpu,400)<0 && gpu->opp_ref_state.regulators_committed);
            assert(enable_calls==before && !gpu->opp_ref_state.retained_count && !module_refs);
            fail_voltage=fail_clock=fail_bandwidth=false;
            assert(kbase_devfreq_set_opp_rate(gpu,500)==0);
        }
    }
    module_going=false;fail_retention_alloc=false;fail_enable=-1;fail_bandwidth=false;
    if(recover)fail_disable_mask=0;
    if(!strcmp(scenario,"rollback-partial0"))fail_disable_mask=recover?0:1;
    if(!strcmp(scenario,"rollback-partial1"))fail_disable_mask=recover?0:2;
    if(!strcmp(scenario,"committed-disable"))fail_disable_mask=(1u<<count)-1;
    if(!strcmp(scenario,"concurrent-close")){
        pthread_t rate_thread,term_thread;pause_icc=true;
        assert(!pthread_create(&rate_thread,NULL,retention_one_rate,NULL));
        assert(!pthread_mutex_lock(&coordination));
        while(!icc_entered)assert(!pthread_cond_wait(&condition,&coordination));
        assert(!pthread_mutex_unlock(&coordination));
        assert(!pthread_create(&term_thread,NULL,retention_close,NULL));
        assert(!pthread_mutex_lock(&coordination));
        while(!term_entered)assert(!pthread_cond_wait(&condition,&coordination));
        assert(!term_done && references==4 && table.helper);
        release_icc=true;assert(!pthread_cond_broadcast(&condition));assert(!pthread_mutex_unlock(&coordination));
        assert(!pthread_join(rate_thread,NULL) && !pthread_join(term_thread,NULL) && term_done);
    }else power_control_term(gpu);
    power_control_term(gpu);
    unsigned after=lookups;
    assert(kbase_devfreq_set_opp_rate(gpu,400)==-ENODEV && lookups==after);
    assert(!table.helper && !table.set_opp && !table.opp_list && !bulk_depth);
    unsigned state_left=gpu->opp_ref_state.retained_count;
    bool table_left=gpu->opp_table!=NULL;
    assert(!pthread_mutex_destroy(&gpu->opp_ref_state.lock.native));
    free(gpu);active_gpu=NULL;dev.driver=NULL;
    unsigned anchors=0,held=0;
#ifdef G17_OPP_QUARANTINE_SOURCE
    for(struct list_head *node=kbase_opp_quarantined.next;node!=&kbase_opp_quarantined;node=node->next){
        struct kbase_opp_quarantine *hold=(struct kbase_opp_quarantine *)((char *)node - offsetof(struct kbase_opp_quarantine,node));
        ++anchors;held+=hold->count;assert(hold->dev==&dev && hold->table==&table && hold->module_pinned);
        for(unsigned i=0;i<hold->count;++i)assert(hold->retained[i]->gets==1 && hold->retained[i]->enables==1);
    }
    assert(anchors<=1 && !state_left && !table_left && retention_allocs==retention_frees+anchors);
    assert(module_refs==anchors && dev.holds==1+anchors && references==anchors);
    assert(kbase_opp_quarantine_active()==!!anchors);
    if(anchors){
        struct kbase_device peer={.dev=&dev};assert(!pthread_mutex_init(&peer.opp_ref_state.lock.native,NULL));
        peer.opp_ref_state.initialized=true;
        unsigned before=retention_allocs,lookup=lookups;
        for(unsigned i=0;i<16;++i)assert(kbase_devfreq_set_opp_rate(&peer,400)==-ENODEV);
        assert(!peer.opp_ref_state.quarantine && retention_allocs==before && lookups==lookup);
        assert(!pthread_mutex_destroy(&peer.opp_ref_state.lock.native));
    }
    assert(!pthread_mutex_destroy(&kbase_opp_quarantine_lock.native));
#else
    assert(!retention_allocs && !retention_frees);
    assert(module_refs==!!state_left && dev.holds==1+!!state_left && references==!!state_left);
    assert(table_left==!!state_left);
    (void)kzalloc;(void)list_add_tail;(void)retention_list_empty;
#endif
    if(!strcmp(scenario,"committed-disable"))assert(retention_active_puts==count);
    else assert(!retention_active_puts);
    for(unsigned i=0;i<count;++i){
        /* A retained table owns all its handles, even ones already disabled. */
        assert(regs[i].gets==(references?1u:0u) && !regs[i].invalid_disables);
        if(strcmp(scenario,"committed-disable"))
            assert(regs[i].enables==((references && (fail_disable_mask & (1u<<i)))?1u:0u));
    }
    if(recover)assert(!anchors && !state_left);
    printf("{\"scenario\":\"%s\",\"supplies\":%u,\"recover\":%s,\"result\":%d,"
        "\"retained_before_term\":%u,\"embedded_state_lost\":%u,\"lost_table_pointer\":%s,"
        "\"anchors\":%u,\"held\":%u,\"active_puts\":%u,\"module_refs\":%u,\"device_refs\":%u,"
        "\"allocations_at_first\":%u,\"lookup_at_first\":%u,\"close_overlap\":%s}\n",
        scenario,count,recover?"true":"false",result,retained_before,state_left,table_left?"true":"false",
        anchors,held,retention_active_puts,module_refs,dev.holds,allocations_at_first,lookup_at_first,term_done?"true":"false");
    (void)fail_voltage;(void)fail_clock;(void)fail_required;
    return 0;
}
