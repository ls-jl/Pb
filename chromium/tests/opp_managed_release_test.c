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
#include "opp_managed_fixture.h"

struct client {
    struct device *dev;
    struct opp_table *table,*helper;
    struct dev_pm_opp *opp;
    unsigned count;
    bool enabled;
    u64 cookie;
};
static unsigned platform_bus;
static int client_helper(struct dev_pm_set_opp_data *data)
{
    struct client *client=data->dev->owner;assert(client && client->dev==data->dev);++callback_calls;
    if(!client->enabled){
        for(unsigned i=0;i<data->regulator_count;++i)assert(!regulator_enable(data->regulators[i]));
        client->enabled=true;
    }
    if(pause_callback){
        assert(!pthread_mutex_lock(&coordination));callback_entered=true;
        assert(!pthread_cond_broadcast(&condition));
        while(!release_callback)assert(!pthread_cond_wait(&condition,&coordination));
        assert(!pthread_mutex_unlock(&coordination));
    }
    data->clk->rate=data->new_opp.rate;
    return 0;
}
static struct client *new_device_client(unsigned count,const char *path)
{
    struct client *client=calloc(1,sizeof(*client));assert(client);client->count=count;
    client->dev=calloc(1,sizeof(*client->dev));assert(client->dev);
    atomic_init(&client->dev->refs,1);client->dev->owner=client;
    client->dev->name=strdup("gpu@0");client->dev->bus=&platform_bus;
    if(path){
        client->dev->of_node=calloc(1,sizeof(*client->dev->of_node));assert(client->dev->of_node);
        client->dev->of_node->full_name=strdup(path);assert(client->dev->of_node->full_name);
    }
    return client;
}
static struct client *new_client(unsigned count,const char *path)
{
    struct client *client=new_device_client(count,path);
    const char *names[]={"mali","mem","aux"};
    client->table=dev_pm_opp_set_regulators(client->dev,names,count);assert(!IS_ERR(client->table));
    client->helper=dev_pm_opp_register_set_opp_helper(client->dev,client_helper);assert(client->helper==client->table);
    assert(atomic_load(&client->table->kref.refs)==2);
    return client;
}
static void add_fixture_opp(struct client *client)
{
    /* DT/list construction and node lookups are fixtures, not driver-private memory. */
    assert(!client->opp);struct opp_table *ref=dev_pm_opp_get_opp_table(client->dev);assert(ref==client->table);
    client->opp=calloc(1,sizeof(*client->opp));assert(client->opp);
    client->opp->supplies=calloc(client->count,sizeof(*client->opp->supplies));assert(client->opp->supplies);
    client->opp->rate=200;client->opp->available=true;client->opp->opp_table=client->table;kref_init(&client->opp->kref);
    mutex_lock(&client->table->lock);list_add_tail(&client->opp->node,&client->table->opp_list);mutex_unlock(&client->table->lock);
}
static void remove_fixture_opp(struct client *client)
{
    if(!client->opp)return;
    assert(atomic_load(&client->opp->kref.refs)==1);
    mutex_lock(&client->table->lock);list_del(&client->opp->node);mutex_unlock(&client->table->lock);
    free(client->opp->supplies);free(client->opp);client->opp=NULL;dev_pm_opp_put_opp_table(client->table);
}
static void destroy_client(struct client *client)
{
    assert(!client->opp);client->dev->owner=NULL;put_device(client->dev);free(client);
}
static void cleanup_unmanaged(struct client *client)
{
    remove_fixture_opp(client);dev_pm_opp_unregister_set_opp_helper(client->helper);
    if(client->table->enabled){
        bool consumed=false;assert(!dev_pm_opp_put_regulators_safe(client->dev,client->table,&consumed) && consumed);
    }else dev_pm_opp_put_regulators(client->table);
    client->table=client->helper=NULL;destroy_client(client);
}
static void assert_closed_gates(struct device *dev,struct opp_table *table)
{
    unsigned calls=io_calls,cb=callback_calls,refs=atomic_load(&table->kref.refs);
    assert(dev_pm_opp_check_regulator_release(dev)==-EBUSY);
    assert(dev_pm_opp_set_rate(dev,300)==-EBUSY && dev_pm_opp_set_bw(dev,NULL)==-EBUSY);
    int add=dev_pm_opp_add(dev,200,900000);
    int voltage=dev_pm_opp_adjust_voltage(dev,200,900000,800000,1000000);
    int available=_opp_set_availability(dev,200,false);
    assert(add==-ESHUTDOWN || add==-EBUSY);
    assert(voltage==-ESHUTDOWN || voltage==-EBUSY);
    assert(available==-ESHUTDOWN || available==-EBUSY);
    assert(io_calls==calls && callback_calls==cb && atomic_load(&table->kref.refs)==refs);
}
struct close_call { u64 cookie; struct regulator **failed; unsigned count; int result; };
static void *close_thread(void *data)
{ struct close_call *call=data;closing_thread=true;call->result=dev_pm_opp_finish_managed_regulators(call->cookie,call->failed,call->count);return NULL; }
static void *bandwidth_thread(void *data) { assert(!dev_pm_opp_set_bw(data,NULL));return NULL; }
static void *rate_thread(void *data) { assert(!dev_pm_opp_set_rate(data,200));return NULL; }
struct manage_call { struct client *client; struct opp_table *result; };
static void *manage_thread(void *data)
{
    struct manage_call *call=data;pausing_map_thread=true;
    const char *names[]={"mali","mem","aux"};
    call->result=dev_pm_opp_manage_regulators(call->client->dev,names,call->client->count,client_helper,&call->client->cookie);
    return NULL;
}
static int other_helper(struct dev_pm_set_opp_data *data)
{ (void)data;assert(!"existing callback must not be replaced");return -EIO; }
static void frontend_case(const char *scenario,unsigned count,unsigned mask)
{
    bool existing=!strncmp(scenario,"front-existing",14);
    bool empty=!strcmp(scenario,"front-existing-empty");
    struct client *client=existing && !empty?new_client(count,"/gpu@0"):new_device_client(count,"/gpu@0");
    if(empty){client->table=dev_pm_opp_get_opp_table(client->dev);assert(!IS_ERR(client->table));}
    if(!strcmp(scenario,"front-reentrant"))supplier_reentry=true;
    if(!strcmp(scenario,"front-existing-opps") || !strcmp(scenario,"front-existing-enabled")){
        add_fixture_opp(client);
        if(!strcmp(scenario,"front-existing-enabled"))assert(!dev_pm_opp_set_rate(client->dev,200));
    }
    if(!strcmp(scenario,"front-oom"))fail_map=true;
    if(!strcmp(scenario,"front-overflow"))opp_regulator_release_cookie=U64_MAX;
    if(!strcmp(scenario,"front-shared"))fixture_shared=true;
    if(!strcmp(scenario,"front-reg0"))fail_reg_get=0;
    if(!strcmp(scenario,"front-reg1"))fail_reg_get=1;
    if(!strcmp(scenario,"front-data-oom"))
        fail_data_bytes=sizeof(struct dev_pm_set_opp_data)+2*sizeof(struct dev_pm_opp_supply)*count;
    if(!strcmp(scenario,"front-long-path")){
        free(client->dev->of_node->full_name);client->dev->of_node->full_name=malloc(DEV_PM_OPP_RELEASE_PATH_MAX+1);
        memset(client->dev->of_node->full_name,'a',DEV_PM_OPP_RELEASE_PATH_MAX);
        client->dev->of_node->full_name[DEV_PM_OPP_RELEASE_PATH_MAX]=0;
    }
    unsigned before_en=enable_calls,before_dis=disable_calls,before_put=put_calls;
    const char *names[]={"mali","mem","aux"};
    struct opp_table *result=dev_pm_opp_manage_regulators(client->dev,names,
        !strcmp(scenario,"front-zero")?0:(!strcmp(scenario,"front-huge")?UINT_MAX:count),
        !strcmp(scenario,"front-helper")?NULL:(existing?other_helper:client_helper),
        !strcmp(scenario,"front-null-cookie")?NULL:&client->cookie);
    bool success=!strcmp(scenario,"front-normal") || supplier_reentry;
    if(supplier_reentry)assert(supplier_reentry_calls==count);
    int error=IS_ERR(result)?PTR_ERR(result):0;
    assert(IS_ERR(result)==!success && enable_calls==before_en && disable_calls==before_dis);
    fail_map=false;fail_data_bytes=0;fail_reg_get=-1;fixture_shared=false;
    if(!success){
        int expected=-EINVAL;
        if(existing)expected=-EBUSY;
        else if(!strcmp(scenario,"front-oom") || !strcmp(scenario,"front-data-oom"))expected=-ENOMEM;
        else if(!strcmp(scenario,"front-reg0") || !strcmp(scenario,"front-reg1"))expected=-EPROBE_DEFER;
        else if(!strcmp(scenario,"front-overflow"))expected=-EOVERFLOW;
        else if(!strcmp(scenario,"front-long-path"))expected=-ENAMETOOLONG;
        assert(error==expected);
        assert(!client->cookie && atomic_load(&client->dev->refs)==1);
        if(existing){
            assert(error==-EBUSY && put_calls==before_put);
            if(empty){
                assert(!client->table->set_opp && !client->table->regulators);
                assert(atomic_load(&client->table->kref.refs)==1);
                dev_pm_opp_put_opp_table(client->table);destroy_client(client);
            }else{
                assert(client->table->set_opp==client_helper);
                assert(atomic_load(&client->table->kref.refs)==2u+!!client->opp);cleanup_unmanaged(client);
            }
        }else destroy_client(client);
        assert(table_frees==clock_gets && clock_gets==clock_puts && device_frees==1 && map_allocs==map_frees);
    }else{
        client->table=result;client->helper=result;assert(client->cookie && atomic_load(&result->kref.refs)==2);
        add_fixture_opp(client);assert(!dev_pm_opp_set_rate(client->dev,200));remove_fixture_opp(client);
        disable_mask=mask;int closed=dev_pm_opp_finish_managed_regulators(client->cookie,NULL,0);
        assert((closed<0)==!!mask && !active_puts);
        if(mask)assert_closed_gates(client->dev,client->table);
        destroy_client(client);assert(table_frees==!mask && device_frees==!mask);
    }
    assert(!active_puts);
    printf("{\"scenario\":\"%s\",\"supplies\":%u,\"failure_mask\":%u,\"claim_result\":%d,\"success\":%s,\"table_frees\":%u,\"device_frees\":%u}\n",
        scenario,count,mask,error,success?"true":"false",table_frees,device_frees);
}

int main(int argc,char **argv)
{
    assert(argc==4);const char *scenario=argv[1];unsigned count=strtoul(argv[2],NULL,10);
    unsigned mask=strtoul(argv[3],NULL,10);assert(count>=1 && count<=3);
    if(!strncmp(scenario,"front-",6)){frontend_case(scenario,count,mask);return 0;}
    struct client *client=!strncmp(scenario,"raw-",4)?new_client(count,"/gpu@0"):
        new_device_client(count,!strcmp(scenario,"non-of")?NULL:"/gpu@0");
    if(!strncmp(scenario,"raw-",4)){
        bool inactive=!strcmp(scenario,"raw-inactive"),hold=!strcmp(scenario,"raw-borrowed");
        if(!inactive){add_fixture_opp(client);assert(!dev_pm_opp_set_rate(client->dev,200));remove_fixture_opp(client);}
        dev_pm_opp_unregister_set_opp_helper(client->helper);
        struct opp_table *borrow=hold?dev_pm_opp_get_opp_table(client->dev):NULL;
        disable_mask=mask;bool consumed=false;
        int result=dev_pm_opp_put_regulators_safe(client->dev,client->table,&consumed);
        bool retained=!inactive && mask;
        assert(consumed && ((result<0)==retained) && !active_puts);
        if(retained){assert_closed_gates(client->dev,client->table);assert(!table_frees);}
        else assert(table_frees==!hold);
        struct device *dev=client->dev;destroy_client(client);
        if(hold || retained)assert(!device_frees && atomic_load(&dev->refs)==1);
        if(borrow)dev_pm_opp_put_opp_table(borrow);
        assert(table_frees==!retained && device_frees==!retained);
        assert(!map_allocs && !map_frees);
        printf("{\"scenario\":\"%s\",\"supplies\":%u,\"failure_mask\":%u,\"result\":%d,\"retained\":%s}\n",
            scenario,count,mask,result,retained?"true":"false");return 0;
    }
    if(!strcmp(scenario,"claim-race")){
        struct client *other=new_device_client(count,"/gpu@0");
        pause_map=true;struct manage_call call={.client=client};pthread_t thread;
        assert(!pthread_create(&thread,NULL,manage_thread,&call));
        assert(!pthread_mutex_lock(&coordination));while(!map_entered)assert(!pthread_cond_wait(&condition,&coordination));
        assert(!pthread_mutex_unlock(&coordination));
        struct opp_table *claiming=NULL;
        for(unsigned i=0;i<8;++i)if(observed_tables[i]){assert(!claiming);claiming=observed_tables[i];}
        assert(claiming && !client->cookie && !claiming->regulator_release_ready);
        assert(PTR_ERR(dev_pm_opp_get_opp_table(client->dev))==-EBUSY);
        assert(dev_pm_opp_finish_managed_regulators(claiming->regulator_release_cookie,NULL,0)==-ESTALE);
        const char *names[]={"mali","mem","aux"};
        assert(PTR_ERR(dev_pm_opp_manage_regulators(other->dev,names,count,client_helper,&other->cookie))==-EBUSY && !other->cookie);
        assert(!pthread_mutex_lock(&coordination));release_map=true;assert(!pthread_cond_broadcast(&condition));
        assert(!pthread_mutex_unlock(&coordination));assert(!pthread_join(thread,NULL));
        assert(!IS_ERR(call.result) && client->cookie);client->table=call.result;
        assert(!dev_pm_opp_finish_managed_regulators(client->cookie,NULL,0));destroy_client(client);destroy_client(other);
        assert(table_frees==1 && device_frees==2 && map_allocs==map_frees && !active_puts);
        printf("{\"scenario\":\"claim-race\",\"result\":0,\"released\":true}\n");return 0;
    }
    const char *supply_names[]={"mali","mem","aux"};
    client->table=dev_pm_opp_manage_regulators(client->dev,supply_names,count,client_helper,&client->cookie);
    assert(!IS_ERR(client->table) && client->cookie && atomic_load(&client->table->kref.refs)==2);
    assert(atomic_load(&client->dev->refs)==2 && !dev_pm_opp_check_regulator_release(client->dev));
    const char *names[]={"mali"};
    assert(PTR_ERR(dev_pm_opp_set_regulators(client->dev,names,1))==-EBUSY);
    assert(PTR_ERR(dev_pm_opp_register_set_opp_helper(client->dev,client_helper))==-EBUSY);
    assert(dev_pm_opp_add(client->dev,200,900000)==-ESHUTDOWN && client->table->regulator_count==(int)count);
    unsigned before_zero=io_calls;
    assert(dev_pm_opp_set_rate(client->dev,0)==-EOPNOTSUPP && io_calls==before_zero);
    u64 duplicate=123;assert(PTR_ERR(dev_pm_opp_manage_regulators(client->dev,supply_names,count,client_helper,&duplicate))==-EBUSY && !duplicate);
    bool consumed=true;assert(dev_pm_opp_put_regulators_safe(client->dev,client->table,&consumed)==-EALREADY && !consumed);
    u64 cookie=client->cookie;
    struct regulator foreign={0};
    struct regulator *failed[4]={0};unsigned failed_count=0;
    bool rollback=!strcmp(scenario,"rollback");
    bool malformed=!strncmp(scenario,"bad-",4);
    bool leave_opp=!strcmp(scenario,"remaining-opps") || !strcmp(scenario,"drain-helper");
    bool hold=!strcmp(scenario,"borrowed-tail");
    if(strcmp(scenario,"inactive")){
        add_fixture_opp(client);
        if(rollback || (malformed && strcmp(scenario,"bad-committed")))fail_bandwidth=true;
        if(!strcmp(scenario,"drain-helper")){
            pause_callback=true;pthread_t producer,closer;struct close_call close={.cookie=cookie};
            assert(!pthread_create(&producer,NULL,rate_thread,client->dev));
            assert(!pthread_mutex_lock(&coordination));while(!callback_entered)assert(!pthread_cond_wait(&condition,&coordination));
            assert(!pthread_mutex_unlock(&coordination));
            assert(!pthread_create(&closer,NULL,close_thread,&close));
            assert(!pthread_mutex_lock(&coordination));while(close_lookups<1)assert(!pthread_cond_wait(&condition,&coordination));
            assert(!client->table->regulator_release_finished && client->table->set_opp);
            release_callback=true;assert(!pthread_cond_broadcast(&condition));assert(!pthread_mutex_unlock(&coordination));
            assert(!pthread_join(producer,NULL) && !pthread_join(closer,NULL));assert(close.result==-EINVAL);
        }else{
            int rate=dev_pm_opp_set_rate(client->dev,200);assert(rate==(fail_bandwidth?-EIO:0));
        }
        fail_bandwidth=false;
        if(!leave_opp)remove_fixture_opp(client);
        if(rollback){
            disable_mask=mask;
            for(unsigned i=0;i<count;++i)if(regulator_disable(client->table->regulators[i]))failed[failed_count++]=client->table->regulators[i];
        }
    }
    disable_mask=mask;
    if(malformed){
        failed_count=1;failed[0]=client->table->regulators[0];
        if(!strcmp(scenario,"bad-null"))failed[0]=NULL;
        if(!strcmp(scenario,"bad-foreign"))failed[0]=&foreign;
        if(!strcmp(scenario,"bad-count"))failed_count=count+1;
        if(!strcmp(scenario,"bad-duplicate")){assert(count>=2);failed[1]=failed[0];failed_count=2;}
        if(!strcmp(scenario,"bad-active")){kfree(client->table->regulator_release_active);client->table->regulator_release_active=NULL;}
    }
    struct opp_table *borrow=NULL;
    if(hold){borrow=dev_pm_opp_get_opp_table(client->dev);assert(borrow==client->table);}
    int result;
    unsigned before_close_disable=disable_calls;
    if(!strcmp(scenario,"two-close")){
        pause_bandwidth=true;pthread_t producer,a,b;struct close_call first={.cookie=cookie},second={.cookie=cookie};
        assert(!pthread_create(&producer,NULL,bandwidth_thread,client->dev));
        assert(!pthread_mutex_lock(&coordination));while(!bandwidth_entered)assert(!pthread_cond_wait(&condition,&coordination));
        assert(!pthread_mutex_unlock(&coordination));
        assert(!pthread_create(&a,NULL,close_thread,&first));assert(!pthread_create(&b,NULL,close_thread,&second));
        assert(!pthread_mutex_lock(&coordination));while(close_lookups<2)assert(!pthread_cond_wait(&condition,&coordination));
        release_bandwidth=true;assert(!pthread_cond_broadcast(&condition));assert(!pthread_mutex_unlock(&coordination));
        assert(!pthread_join(producer,NULL) && !pthread_join(a,NULL) && !pthread_join(b,NULL));
        assert(first.result==second.result);result=first.result;
    }else result=dev_pm_opp_finish_managed_regulators(cookie,failed,failed_count);
    bool retained=leave_opp || malformed || (mask && strcmp(scenario,"inactive"));
    if(malformed)assert(disable_calls==before_close_disable);
    assert((result<0)==retained && !active_puts);
    if(retained){
        assert(client->table->regulator_release_finished && !client->table->set_opp);
        assert(!client->table->regulator_release_helper_owned);
        unsigned before=disable_calls;
        assert(dev_pm_opp_finish_managed_regulators(cookie,failed,failed_count)==result && disable_calls==before);
        assert_closed_gates(client->dev,client->table);
        remove_fixture_opp(client);
        assert(!list_empty(&opp_regulator_quarantined) && atomic_load(&client->table->kref.refs)==1u+hold);
    }else if(hold){
        assert(!table_frees && borrow->regulator_release_dev==client->dev && atomic_load(&borrow->kref.refs)==1);
        assert_closed_gates(client->dev,borrow);
    }else assert(table_frees==1 && list_empty(&opp_regulator_quarantined));
    struct device *dev=client->dev;destroy_client(client); /* The driver state is really freed. */
    if(retained || hold)assert(!device_frees && atomic_load(&dev->refs)==1);
    if(hold){dev_pm_opp_put_opp_table(borrow);assert(table_frees==!retained && device_frees==!retained);}
    if(!retained)assert(table_frees==1 && device_frees==1 && clock_gets==clock_puts && map_allocs==map_frees);
    if(!retained){
        assert(dev_pm_opp_finish_managed_regulators(cookie,NULL,0)==-ESTALE);
        struct client *next=new_device_client(count,"/gpu@0");
        next->table=dev_pm_opp_manage_regulators(next->dev,supply_names,count,client_helper,&next->cookie);
        assert(!IS_ERR(next->table) && next->cookie>cookie);
        assert(dev_pm_opp_finish_managed_regulators(cookie,NULL,0)==-ESTALE && next->table->set_opp);
        assert(!dev_pm_opp_finish_managed_regulators(next->cookie,NULL,0));destroy_client(next);
    }
    assert(!active_puts);
    printf("{\"scenario\":\"%s\",\"supplies\":%u,\"failure_mask\":%u,\"result\":%d,"
        "\"retained\":%s,\"table_frees\":%u,\"device_frees\":%u,\"enables\":%u,\"disables\":%u,"
        "\"active_puts\":%u,\"map_allocs\":%u,\"map_frees\":%u,\"close_lookups\":%u}\n",
        scenario,count,mask,result,retained?"true":"false",table_frees,device_frees,enable_calls,disable_calls,
        active_puts,map_allocs,map_frees,close_lookups);
    return 0;
}
