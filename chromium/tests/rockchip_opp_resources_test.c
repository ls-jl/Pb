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
/* Actual OPP/SOC functions; DT, devres and hardware are instrumented boundaries. */
static char *kstrdup(const char *, int);
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wunused-function"
#pragma GCC diagnostic ignored "-Wunused-variable"
#include "opp_managed_fixture.h"
#pragma GCC diagnostic pop

struct clk_bulk_data { struct clk *clk; };
struct rockchip_opp_info;
#include "rockchip_opp_types.inc"
#define MAX_PROP_NAME_LEN 6

struct action { void (*release)(void *); void *data; };
static struct action actions[8];
static unsigned action_count, action_attempts, node_refs;
static unsigned prepared, bulk_enables, calibrations, soc_gets;
static struct clk *observed_soc_clocks[3]; /* Observers, never ownership repairs. */
static struct dev_pm_opp *static_opp;
static struct opp_table *static_table;
static const char *scenario;
static unsigned clock_count, failure_at;
static bool suffix, property_oom;
static void rockchip_adjust_opp_by_mbist_vmin(struct device *,struct device_node *);

static char *kstrdup(const char *name, int flags)
{ (void)flags;return property_oom?NULL:strdup(name); }
static struct device_node *of_parse_phandle(struct device_node *node,const char *name,int index)
{
    assert(node && !strcmp(name,"operating-points-v2") && !index);
    if(!strcmp(scenario,"missing-node"))return NULL;
    ++node_refs;return node;
}
static void of_node_put(struct device_node *node)
{ assert(node && node_refs);--node_refs; }
static int of_clk_get_parent_count(struct device_node *node)
{ assert(node);return clock_count; }
static void append_action(void (*release)(void *),void *data)
{ assert(action_count<8);actions[action_count++]=(struct action){release,data}; }
static void *devm_kcalloc(struct device *dev,size_t count,size_t size,int flags)
{
    (void)dev;(void)flags;
    if(!strcmp(scenario,"array-oom"))return NULL;
    void *data=calloc(count,size);assert(data);append_action(free,data);return data;
}
static struct clk *of_clk_get(struct device_node *node,int index)
{
    assert(node && index>=0 && (unsigned)index<clock_count);++soc_gets;
    if(!strcmp(scenario,"clock-get") && (unsigned)index==failure_at)return ERR_PTR(-EPROBE_DEFER);
    struct clk *clk=clk_get(NULL,NULL);observed_soc_clocks[index]=clk;return clk;
}
static int __attribute__((unused)) devm_add_action_or_reset(struct device *dev,void (*release)(void *),void *data)
{
    (void)dev;unsigned at=action_attempts++;
    if(!strcmp(scenario,"action-oom") && at==failure_at){release(data);return -ENOMEM;}
    append_action(release,data);return 0;
}
static int clk_bulk_prepare_enable(int count,struct clk_bulk_data *clks)
{
    for(int i=0;i<count;++i){
        assert(clks[i].clk);
        if(!strcmp(scenario,"bulk-fail") && (unsigned)i==failure_at){
            prepared=bulk_enables=0;return -EIO; /* Kernel bulk API unwinds its prefix. */
        }
        ++prepared;++bulk_enables;
    }
    return 0;
}
static void clk_bulk_disable_unprepare(int count,struct clk_bulk_data *clks)
{
    assert(count>=0 && prepared==(unsigned)count && bulk_enables==(unsigned)count);
    for(int i=0;i<count;++i)assert(clks[i].clk);
    prepared=bulk_enables=0;
}
static void release_devres(void)
{ while(action_count){struct action action=actions[--action_count];action.release(action.data);} }
static void *syscon_regmap_lookup_by_phandle(struct device_node *node,const char *name)
{ (void)node;(void)name;return ERR_PTR(-ENOENT); }
static int rockchip_get_volt_rm_table(struct device *dev,struct device_node *node,char *name,struct volt_rm_table **table)
{ (void)dev;(void)node;(void)name;*table=NULL;return -ENOENT; }
static int of_property_read_u32(struct device_node *node,const char *name,u32 *value)
{ (void)node;(void)name;*value=20;return 0; }
static int rockchip_nvmem_cell_read_u8(struct device_node *node,const char *name,u8 *value)
{ assert(node && !strcmp(name,"mbist-vmin"));*value=1;return 0; }
static int of_property_read_u32_index(struct device_node *node,const char *name,unsigned index,u32 *value)
{ assert(node && !strcmp(name,"mbist-vmin") && !index);*value=900000;return 0; }
static int rockchip_init_read_margin(struct device *dev,struct rockchip_opp_info *info,char *name)
{ (void)dev;(void)info;(void)name;return 0; }
static void rockchip_get_scale_volt_sel(struct device *dev,char *leakage,char *reg,int bin,int process,int *scale,int *volt)
{ (void)dev;(void)leakage;(void)reg;(void)bin;(void)process;*scale=0;*volt=suffix?0:-EINVAL; }
static int rockchip_adjust_power_scale(struct device *dev,int scale)
{
    (void)scale;
    if(!strncmp(scenario,"mbist",5)){
        assert(static_table && static_opp && static_opp->supplies);
        bool busy=!strcmp(scenario,"mbist-busy");
        if(busy)WRITE_ONCE(static_table->regulator_release_pending,true);
        rockchip_adjust_opp_by_mbist_vmin(dev,dev->of_node);
        if(busy)WRITE_ONCE(static_table->regulator_release_pending,false);
        assert(static_opp->supplies->u_volt==(busy?1000:900000));
    }
    return 0;
}
static void rockchip_pvtpll_calibrate_opp(struct rockchip_opp_info *info)
{ (void)info;++calibrations; }
static void rockchip_pvtpll_add_length(struct rockchip_opp_info *info)
{ (void)info; }
static int dev_pm_opp_of_add_table(struct device *dev)
{
    assert(!static_opp && !static_table);
    struct opp_table *table=dev_pm_opp_get_opp_table(dev);assert(!IS_ERR(table));
    if(!strcmp(scenario,"opp-fail")){dev_pm_opp_put_opp_table(table);return -EINVAL;}
    static_opp=calloc(1,sizeof(*static_opp));assert(static_opp);static_table=table;
    static_opp->supplies=calloc(1,sizeof(*static_opp->supplies));assert(static_opp->supplies);
    static_opp->supplies->u_volt=1000;static_opp->available=true;
    mutex_lock(&table->lock);list_add(&static_opp->node,&table->opp_list);mutex_unlock(&table->lock);
    return 0;
}
static void remove_static_table(void)
{
    if(!static_table)return;
    struct opp_table *table=static_table;static_table=NULL;
    mutex_lock(&table->lock);list_del(&static_opp->node);mutex_unlock(&table->lock);
    free(static_opp->supplies);free(static_opp);static_opp=NULL;dev_pm_opp_put_opp_table(table);
}

#include "rockchip_opp_functions.inc"

int main(int argc,char **argv)
{
    assert(argc==5);scenario=argv[1];clock_count=strtoul(argv[2],NULL,10);
    failure_at=strtoul(argv[3],NULL,10);suffix=strtoul(argv[4],NULL,10);
    assert(clock_count<=3 && failure_at<3);
    struct device *dev=calloc(1,sizeof(*dev));assert(dev);atomic_init(&dev->refs,1);
    dev->name=strdup("gpu@0");dev->of_node=calloc(1,sizeof(*dev->of_node));assert(dev->of_node);
    dev->of_node->full_name=strdup("/gpu@0");assert(dev->of_node->full_name);
    struct rockchip_opp_info *info=calloc(1,sizeof(*info));assert(info);
    struct opp_table *external=NULL,*borrowed=NULL;
    if(!strcmp(scenario,"external-name")){
        external=dev_pm_opp_set_prop_name(dev,"EXTERNAL");assert(!IS_ERR(external));
    }
    if(!strcmp(scenario,"explicit-put")){
        struct opp_table *table=dev_pm_opp_set_prop_name(dev,"EXPLICIT");assert(!IS_ERR(table));
        dev_pm_opp_put_prop_name(table);free(info);put_device(dev);
        assert(table_frees==1 && clock_gets==clock_puts && device_frees==1);
        printf("{\"scenario\":\"explicit-put\",\"leaked_tables\":0,\"leaked_clocks\":0}\n");return 0;
    }
    property_oom=!strcmp(scenario,"property-oom");
    int result=rockchip_init_opp_table(dev,!strcmp(scenario,"no-info")?NULL:info,"gpu_leakage","mali");
    unsigned parsed=!!static_table;
    if(!strcmp(scenario,"borrowed-tail") && !result){
        borrowed=dev_pm_opp_get_opp_table(dev);assert(!IS_ERR(borrowed));
    }
#ifdef RK_OPP_RESOURCES_PATCHED
    int expected=0;
    if(!strcmp(scenario,"missing-node"))expected=-ENOENT;
    else if(!strcmp(scenario,"clock-get"))expected=-EPROBE_DEFER;
    else if(!strcmp(scenario,"array-oom") || !strcmp(scenario,"action-oom") || !strcmp(scenario,"property-oom"))expected=-ENOMEM;
    else if(!strcmp(scenario,"bulk-fail"))expected=-EIO;
    else if(!strcmp(scenario,"opp-fail"))expected=-EINVAL;
    assert(result==expected);
    if(suffix && !result){
        struct opp_table *table=dev_pm_opp_get_opp_table(dev);assert(!IS_ERR(table));
        assert(table->prop_name && !strcmp(table->prop_name,external?"EXTERNAL":"L0"));
        dev_pm_opp_put_opp_table(table);
    }
#endif
    assert(!node_refs && !prepared && !bulk_enables);
    remove_static_table();
    if(external)dev_pm_opp_put_prop_name(external);
    free(info); /* Clock release actions must not reference this owner. */
    release_devres();
    if(borrowed){
        assert(borrowed->prop_name && !strcmp(borrowed->prop_name,"L0"));
        dev_pm_opp_put_opp_table(borrowed);
    }
    unsigned leaked_tables=0;struct opp_table *table;
    list_for_each_entry(table,&opp_tables,node)++leaked_tables;
    unsigned leaked_clocks=clock_gets-clock_puts;
#ifdef RK_OPP_RESOURCES_PATCHED
    assert(!leaked_tables && !leaked_clocks && !action_count);
    put_device(dev);assert(device_frees==1);
#else
    /* Preserve observed leaks as reachable controls, never silently repair them. */
    if(!leaked_tables)put_device(dev);
#endif
    printf("{\"scenario\":\"%s\",\"clocks\":%u,\"failure_at\":%u,\"suffix\":%s,\"result\":%d,"
        "\"parsed\":%u,\"calibrations\":%u,\"soc_gets\":%u,\"leaked_tables\":%u,\"leaked_clocks\":%u}\n",
        scenario,clock_count,failure_at,suffix?"true":"false",result,parsed,calibrations,soc_gets,leaked_tables,leaked_clocks);
    return 0;
}
