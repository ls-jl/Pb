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
/* Execute actual calibration functions; devres/DT/electrical IO are fixtures. */
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#pragma GCC diagnostic ignored "-Wunused-variable"
#define OPP_FIXTURE_REAL_COUNT 1
#define dev_pm_opp_get_opp_count kernel_opp_count
#include "opp_managed_fixture.h"
#undef dev_pm_opp_get_opp_count
#pragma GCC diagnostic pop
typedef uint16_t u16;
struct clk_bulk_data { struct clk *clk; };
struct rockchip_opp_info;
#define __packed __attribute__((packed))
#include "rockchip_calibration_types.inc"
#undef dev_err
static void diagnostic_log(struct device *dev,const char *format,...)
{ (void)dev;(void)format; }
#define dev_err(...) diagnostic_log(__VA_ARGS__)
#define dev_info(device,...) ((void)(device))
#define BIT(value) (1UL << (value))
#define max(a,b) ((a)>(b)?(a):(b))
#undef abs
/* All exercised rates/deltas are within the signed 64-bit kernel abs domain. */
#define abs(value) llabs((long long)(value))
#define IS_ERR_VALUE(value) IS_ERR((void *)(uintptr_t)(value))

static const char *scenario;
static struct device *consumer;
static struct opp_table *table;
static struct dev_pm_opp *entries[4];
static unsigned entry_count, rails, node_refs, property_calls, voltage_calls, rate_calls;
static unsigned devm_allocs,devm_frees,devm_peak,fail_at;
static unsigned long voltages[3]={700000,700000,700000};
static void *devm_allocations[4];
static bool injected;
static unsigned count_calls;
static void append_entry(unsigned long rate);

static __attribute__((unused)) void *devm_kcalloc(struct device *dev,size_t count,size_t size,int flags)
{
    (void)flags;assert(dev==consumer);
    if(!strcmp(scenario,"allocation-fail") || (!strcmp(scenario,"retry-fail") && injected))return NULL;
    void *data=calloc(count,size);assert(data);++devm_allocs;
    for(unsigned i=0;i<4;++i)if(!devm_allocations[i]){
        devm_allocations[i]=data;unsigned live=devm_allocs-devm_frees;
        if(live>devm_peak)devm_peak=live;
        return data;
    }
    assert(!"unbounded fixture devres allocations");return NULL;
}
static void devm_kfree(struct device *dev,const void *data)
{
    assert(dev==consumer);if(!data)return;
    for(unsigned i=0;i<4;++i)if(devm_allocations[i]==data){
        devm_allocations[i]=NULL;++devm_frees;free((void *)data);return;
    }
    assert(!"not a device-owned allocation");
}
static void release_devres(void)
{ for(unsigned i=0;i<4;++i)if(devm_allocations[i])devm_kfree(consumer,devm_allocations[i]); }
static struct device_node *of_parse_phandle(struct device_node *node,const char *name,int index)
{
    assert(node && !strcmp(name,"operating-points-v2") && !index);
    if(!strcmp(scenario,"missing-node"))return NULL;
    ++node_refs;return node;
}
static __attribute__((unused)) void of_node_put(struct device_node *node)
{ assert(node && node_refs);--node_refs; }
static int of_property_read_u32(struct device_node *node,const char *name,u32 *value)
{
    assert(node);unsigned at=property_calls++;
    if(!strcmp(scenario,"property-fail") && at==fail_at)return -ENOENT;
    if(strstr(name,"max-rate"))*value=500000;
    else if(strstr(name,"margin"))*value=1;
    else *value=100000;
    return 0;
}
static int of_property_read_u32_index(struct device_node *node,const char *name,unsigned at,u32 *value)
{ assert(node && !at);*value=strstr(name,"max-volt")?1000000:0;return 0; }
static int rockchip_pvtpll_parse_dt(struct rockchip_opp_info *info)
{
    assert(info->dev==consumer);
    if(!strcmp(scenario,"parse-fail"))return -EPROBE_DEFER;
    info->pvtpll_min_rate=100000;info->pvtpll_volt_step=10000;return 0;
}
static int __attribute__((unused)) dev_pm_opp_get_opp_count(struct device *dev)
{
    assert(dev==consumer);int count=kernel_opp_count(dev);++count_calls;
    if(count>0 && !injected && !strcmp(scenario,"stale-count")){
        injected=true;append_entry(200000000);append_entry(300000000);
    }
    if(count>0 && ((!strcmp(scenario,"late-busy") && count_calls==1) ||
       (!strcmp(scenario,"late-busy-second") && count_calls==2)))
        WRITE_ONCE(table->regulator_release_pending,true);
    return count;
}
static int regulator_get_voltage(struct regulator *reg) { assert(reg && reg->id<rails);return voltages[reg->id]; }
static int regulator_get_linear_step(struct regulator *reg) { assert(reg);return 10000; }
static int regulator_set_voltage(struct regulator *reg,int target,int maximum)
{
    assert(reg && reg->id<rails && target<=maximum);unsigned at=voltage_calls++;
    if(!strcmp(scenario,"voltage-fail") && at==fail_at)return -EIO;
    voltages[reg->id]=target;return 0;
}
static int clk_set_rate(struct clk *clk,unsigned long rate)
{
    assert(clk && !IS_ERR(clk));unsigned at=rate_calls++;
    if(!strcmp(scenario,"clock-fail") && at==fail_at)return -EIO;
    clk->rate=rate;return 0;
}
static void append_entry(unsigned long rate)
{
    assert(entry_count<4);
    struct dev_pm_opp *opp=calloc(1,sizeof(*opp));assert(opp);
    opp->supplies=calloc(rails,sizeof(*opp->supplies));assert(opp->supplies);
    opp->rate=rate;opp->available=true;
    for(unsigned i=0;i<rails;++i){
        opp->supplies[i].u_volt=800000+entry_count*30000;
        opp->supplies[i].u_volt_min=opp->supplies[i].u_volt-20000;
        opp->supplies[i].u_volt_max=opp->supplies[i].u_volt+20000;
    }
    assert(dev_pm_opp_get_opp_table(consumer)==table);
    mutex_lock(&table->lock);list_add_tail(&opp->node,&table->opp_list);mutex_unlock(&table->lock);
    entries[entry_count++]=opp;
}
static unsigned long rockchip_pvtpll_get_rate(struct rockchip_opp_info *info)
{
    assert(info->dev==consumer);
    if(!injected && (!strcmp(scenario,"new-entry") || !strcmp(scenario,"reorder"))){
        injected=true;
        if(!strcmp(scenario,"new-entry"))append_entry(400000000);
        else{
            mutex_lock(&table->lock);list_del(&entries[0]->node);list_add_tail(&entries[0]->node,&table->opp_list);
            mutex_unlock(&table->lock);
        }
    }
    return !strcmp(scenario,"measurement-fail")?0:table->clk->rate;
}
static int rockchip_get_sel_table(struct device_node *node,char *name,struct sel_table **selection)
{
    assert(node && !strcmp(name,"rockchip,board-irdrop"));
    *selection=calloc(2,sizeof(**selection));assert(*selection);
    (*selection)[0]=(struct sel_table){0,1000,10000};(*selection)[1].sel=SEL_TABLE_END;return 0;
}
static int rockchip_nvmem_cell_read_common(struct device_node *node,const char *name,void *data,int length)
{
    assert(node && !strcmp(name,"opp-info") && length==(int)sizeof(struct otp_opp_info));
    *(struct otp_opp_info *)data=(struct otp_opp_info){.min_freq=100,.max_freq=500,.volt=10};return 0;
}

#include "rockchip_calibration_functions.inc"

static int snapshot(struct rockchip_opp_info *info,struct opp_table **held)
{
#ifdef RK_CALIBRATION_PATCHED
    return rockchip_init_pvtpll_info(info,held);
#else
    int result=rockchip_init_pvtpll_info(info);*held=NULL;return result?result:(int)entry_count;
#endif
}

int main(int argc,char **argv)
{
    assert(argc==5);const char *operation=argv[1];scenario=argv[2];
    rails=strtoul(argv[3],NULL,10);fail_at=strtoul(argv[4],NULL,10);assert(rails>=1 && rails<=2 && fail_at<3);
    consumer=calloc(1,sizeof(*consumer));assert(consumer);atomic_init(&consumer->refs,1);
    consumer->name=strdup("gpu@0");consumer->of_node=calloc(1,sizeof(*consumer->of_node));assert(consumer->of_node);
    consumer->of_node->full_name=strdup("/gpu@0");
    const char *names[]={"mali","mem"};
    table=dev_pm_opp_set_regulators(consumer,names,rails);assert(!IS_ERR(table));table->clk->rate=100000000;
    append_entry(100000000);
    if(strcmp(scenario,"stale-count")){append_entry(200000000);append_entry(300000000);}
    if(!strcmp(scenario,"none-available"))for(unsigned i=0;i<entry_count;++i)entries[i]->available=false;
    struct rockchip_opp_info *info=calloc(1,sizeof(*info));assert(info);
    info->dev=consumer;info->grf=(void *)1;
    bool busy=!strcmp(scenario,"busy");
    if(busy)WRITE_ONCE(table->regulator_release_pending,true);
    bool no_supplies=!strcmp(scenario,"no-supplies");
    struct dev_pm_opp_supply *saved=no_supplies?entries[1]->supplies:NULL;
    if(no_supplies)entries[1]->supplies=NULL;
    int result=0;unsigned references=atomic_load(&table->kref.refs),initial_entries=entry_count;
    if(!strcmp(operation,"snapshot")){
        struct opp_table *held=NULL;
        result=snapshot(info,&held);
        if(held){assert(held==table && atomic_load(&table->kref.refs)==references+1);dev_pm_opp_put_opp_table(held);held=NULL;}
        if(!strcmp(scenario,"repeat"))for(unsigned i=0;i<5;++i){
            result=snapshot(info,&held);if(held){dev_pm_opp_put_opp_table(held);held=NULL;}
        }
#ifdef RK_CALIBRATION_PATCHED
        if(!strcmp(scenario,"retry-fail")){
            assert(result==3 && info->opp_table);void *old=info->opp_table;injected=true;
            result=snapshot(info,&held);assert(result==-ENOMEM && !held && info->opp_table==old);
        }
        int expected=3;
        if(!strcmp(scenario,"stale-count"))expected=1;
        if(busy)expected=-EBUSY;
        else if(!strcmp(scenario,"parse-fail"))expected=-EPROBE_DEFER;
        else if(!strcmp(scenario,"allocation-fail") || !strcmp(scenario,"retry-fail"))expected=-ENOMEM;
        else if(!strcmp(scenario,"none-available"))expected=-ENODATA;
        else if(no_supplies)expected=-EINVAL;
        assert(result==expected && !held);
#endif
    }else if(!strcmp(operation,"calibrate")){
        rockchip_pvtpll_calibrate_opp(info);
        if(!strcmp(scenario,"repeat"))for(unsigned i=0;i<5;++i)rockchip_pvtpll_calibrate_opp(info);
#ifdef RK_CALIBRATION_PATCHED
        if(!strcmp(scenario,"new-entry") || !strcmp(scenario,"reorder")){
            for(unsigned i=0;i<entry_count;++i)assert(entries[i]->supplies[0].u_volt==800000+i*30000);
        }
#endif
        assert(table->clk->rate==100000000);
        for(unsigned i=0;i<rails;++i)assert(voltages[i]==700000);
    }else if(!strcmp(operation,"length")){
        struct clk *saved_clk=table->clk;
        if(!strcmp(scenario,"bad-clock"))table->clk=ERR_PTR(-ENOENT);
        rockchip_pvtpll_add_length(info);table->clk=saved_clk;
    }
    else if(!strcmp(operation,"irdrop"))result=rockchip_adjust_opp_by_irdrop(consumer,consumer->of_node,NULL,NULL);
    else if(!strcmp(operation,"otp"))rockchip_adjust_opp_by_otp(consumer,consumer->of_node);
    else assert(!"unknown operation");
    if(saved)entries[1]->supplies=saved;
    if(busy)WRITE_ONCE(table->regulator_release_pending,false);
    assert(atomic_load(&table->kref.refs)==references+entry_count-initial_entries);
#ifdef RK_CALIBRATION_PATCHED
    assert(!node_refs && devm_allocs-devm_frees<=1 && devm_peak<=2);
    if(busy)assert(!voltage_calls && !rate_calls);
    if(!strcmp(operation,"irdrop") && busy)assert(result==-EBUSY);
#endif
    unsigned misassigned=0;
    if(!strcmp(scenario,"reorder"))for(unsigned i=0;i<entry_count;++i)
        misassigned+=entries[i]->supplies[0].u_volt!=800000+i*30000;
    for(unsigned i=0;i<entry_count;++i){
        mutex_lock(&table->lock);list_del(&entries[i]->node);mutex_unlock(&table->lock);
        free(entries[i]->supplies);free(entries[i]);dev_pm_opp_put_opp_table(table);
    }
    free(info);release_devres();dev_pm_opp_put_regulators(table);put_device(consumer);
    assert(table_frees==1 && device_frees==1 && clock_gets==clock_puts && !active_puts);
    printf("{\"operation\":\"%s\",\"scenario\":\"%s\",\"rails\":%u,\"result\":%d,\"lost_arrays\":%u,"
        "\"device_arrays\":%u,\"device_frees\":%u,\"node_refs\":%u,\"voltage_calls\":%u,\"clock_calls\":%u,\"misassigned_rows\":%u,\"count_calls\":%u}\n",
        operation,scenario,rails,result,map_allocs-map_frees,devm_allocs,devm_frees,node_refs,voltage_calls,rate_calls,misassigned,count_calls);
    return 0;
}
