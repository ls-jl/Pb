/* SPDX-License-Identifier: GPL-2.0-only */
/* Real attachment/IOMMU/clock/probe functions; kernel boundaries are spies. */
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define REQUIRE(test,message) do { if (!(test)) { fprintf(stderr,"CONTRACT: %s\n",message);exit(42); } } while (0)
#define BOUNDARY static __attribute__((unused))
#define ERR_PTR(error) ((void *)(intptr_t)(error))
#define IS_ERR(p) ((uintptr_t)(p)>=(uintptr_t)-4095)
#define IS_ERR_OR_NULL(p) (!(p)||IS_ERR(p))
#define PTR_ERR(p) ((int)(intptr_t)(p))
#define WRITE_ONCE(p,v) ((p)=(v))
#define GFP_KERNEL 0
#define EPROBE_DEFER 517
#define IORESOURCE_MEM 1
#define dev_err(...) ((void)0)
#define mpp_err(...) ((void)0)
typedef uint32_t u32;
struct device_node { int references;int role; };
struct device { struct device_node *of_node;int role; };
struct platform_device { struct device dev;int references; };
struct resource { uintptr_t start;size_t size; };
struct clk { int enables;int slot; };
struct mpp_clk_info { struct clk *clk; };
struct iommu_domain { int unused; };
struct iommu_group { int references; };
struct mpp_iommu_info {
    struct device *dev;struct platform_device *pdev;struct iommu_group *group;
    struct iommu_domain *domain;void *dev_active;int irq;bool got_irq;int rw_sem,dev_lock;
};
struct mpp_taskqueue { int unused; };
struct mpp_reset_group { int unused; };
struct mpp_service { u32 taskqueue_cnt,reset_group_cnt;struct mpp_taskqueue *task_queues[3];struct mpp_reset_group *reset_groups[3]; };
struct mpp_dev;
struct mpp_hw_ops { int (*init)(struct mpp_dev *);int (*exit)(struct mpp_dev *);int (*clk_on)(struct mpp_dev *);int (*clk_off)(struct mpp_dev *); };
struct mpp_dev_ops { int unused; };
/* The additional metadata fields are the proposed contract, not stock ABI. */
struct mpp_hw_info { u32 reg_num;int reg_id;u32 hw_id,expected_hw_id,reg_space_size,reg_start,reg_end;int reg_en;void *link_info; };
struct mpp_dev_var { struct mpp_hw_info *hw_info;struct mpp_hw_ops *hw_ops;struct mpp_dev_ops *dev_ops; };
struct mpp_dev {
    struct device *dev;struct mpp_dev_var *var;struct mpp_hw_ops *hw_ops;struct mpp_dev_ops *dev_ops;
    struct mpp_service *srv;struct mpp_taskqueue *queue;struct mpp_reset_group *reset_group;
    struct mpp_iommu_info *iommu_info;void *reg_base;uintptr_t io_base;
    bool auto_freq_en,skip_idle;u32 task_capacity;int work,reset_request,session_index,task_count,task_index,irq,power_state;
    struct mpp_task *power_owner;
};
struct rkvenc_dev { struct mpp_dev mpp;struct mpp_clk_info aclk_info,hclk_info,core_clk_info; };
#define to_rkvenc_dev(mpp) ((struct rkvenc_dev *)(mpp))
static struct device_node nodes[3]={{7,0},{7,1},{7,2}};
static struct platform_device devices[3];
static struct mpp_taskqueue queues[3];static struct mpp_reset_group groups[3];
static struct mpp_service service;
static struct iommu_domain domain;static struct iommu_group group={7};
static struct mpp_iommu_info iommu_info;
static struct resource resource={0xff360000,0x6000};
static struct clk clocks[3]={{7,0},{7,1},{7,2}};
static u32 registers[0x6000/4];
static const char *fault;static int at,error;
static unsigned enable_calls,disable_calls,reads,init_calls,exit_calls,queue_refs;
static unsigned pm_gets,pm_puts,pm_noidle,map_calls,exclusive_maps;
static int pm_usage=7;static bool pm_active,pm_enabled,wakeup,initialized;
static u32 read_id=0x50603313;
BOUNDARY bool is(const char *value) { return !strcmp(fault,value); }
BOUNDARY bool device_property_read_bool(struct device *dev,const char *name) { REQUIRE(dev && name,"property");return false; }
BOUNDARY int of_property_read_u32(struct device_node *node,const char *name,u32 *value)
{
    REQUIRE(node==&nodes[0],"wrong property node");
    if (!strcmp(name,"rockchip,task-capacity")) return -EINVAL;
    if (!strcmp(name,"rockchip,taskqueue-node")) { *value=is("queue-range")?3:0;return is("queue-missing")?-EINVAL:0; }
    REQUIRE(!strcmp(name,"rockchip,resetgroup-node"),"wrong property");*value=is("resetgroup-range")?3:0;return 0;
}
BOUNDARY struct device_node *of_parse_phandle(struct device_node *node,const char *name,int index)
{
    REQUIRE(node==&nodes[0] && !index,"phandle owner");int role=!strcmp(name,"rockchip,srv")?1:2;
    REQUIRE(role==1 || !strcmp(name,"iommus"),"phandle name");
    if ((role==1 && is("service-missing"))||(role==2 && is("iommu-missing"))) return NULL;
    ++nodes[role].references;return &nodes[role];
}
BOUNDARY bool of_device_is_available(struct device_node *node)
{ return !((node==&nodes[1] && is("service-disabled"))||(node==&nodes[2] && is("iommu-disabled"))); }
BOUNDARY void of_node_put(struct device_node *node) { REQUIRE(node->references>7,"foreign OF put");--node->references; }
BOUNDARY struct platform_device *of_find_device_by_node(struct device_node *node)
{
    if ((node->role==1 && is("service-pdev"))||(node->role==2 && is("iommu-pdev"))) return NULL;
    ++devices[node->role].references;return &devices[node->role];
}
BOUNDARY void platform_device_put(struct platform_device *pdev) { REQUIRE(pdev->references>7,"foreign platform put");--pdev->references; }
BOUNDARY void *platform_get_drvdata(struct platform_device *pdev) { REQUIRE(pdev==&devices[1],"service device");return is("service-data")?NULL:&service; }
BOUNDARY void mpp_attach_workqueue(struct mpp_dev *mpp,struct mpp_taskqueue *queue)
{ REQUIRE(!queue_refs && queue==&queues[0],"duplicate queue attach");++queue_refs;mpp->queue=queue; }
BOUNDARY void mpp_detach_workqueue(struct mpp_dev *mpp) { REQUIRE(queue_refs==1,"unowned queue detach");--queue_refs;mpp->queue=NULL; }
BOUNDARY void pm_runtime_set_autosuspend_delay(struct device *dev,int delay) { REQUIRE(dev && delay==2000,"autosuspend delay"); }
BOUNDARY void pm_runtime_use_autosuspend(struct device *dev) { REQUIRE(dev,"autosuspend device"); }
BOUNDARY void pm_runtime_enable(struct device *dev) { REQUIRE(dev && !pm_enabled,"duplicate PM enable");pm_enabled=true; }
BOUNDARY void pm_runtime_disable(struct device *dev) { REQUIRE(dev && pm_enabled,"unowned PM disable");pm_enabled=false; }
BOUNDARY void device_init_wakeup(struct device *dev,bool enabled) { REQUIRE(dev,"wakeup");wakeup=enabled; }
BOUNDARY void mpp_task_worker_default(void *work) { (void)work; }
BOUNDARY void kthread_init_work(int *work,void (*function)(void *)) { REQUIRE(work && function==mpp_task_worker_default,"worker"); }
BOUNDARY void atomic_set(int *value,int initial) { *value=initial; }
BOUNDARY int platform_get_irq(struct platform_device *pdev,int index)
{ REQUIRE(!index,"IRQ index");return pdev==&devices[0]?(is("irq")?error:136):137; }
BOUNDARY struct resource *platform_get_resource(struct platform_device *pdev,int type,int index)
{ REQUIRE(pdev==&devices[0] && type==IORESOURCE_MEM && !index,"MMIO descriptor");return is("no-mmio")?NULL:&resource; }
BOUNDARY size_t resource_size(struct resource *res) { return res->size; }
BOUNDARY void *devm_ioremap(struct device *dev,uintptr_t start,size_t size)
{ REQUIRE(dev && start==resource.start && size==resource.size,"legacy map");++map_calls;return is("map-error")?NULL:registers; }
BOUNDARY void *devm_ioremap_resource(struct device *dev,struct resource *res)
{
    REQUIRE(dev && res==&resource,"exclusive map");++map_calls;
    if (is("mmio-busy")) return ERR_PTR(-EBUSY);
    if (is("map-error")) return ERR_PTR(error);
    ++exclusive_maps;return registers;
}
BOUNDARY struct iommu_group *iommu_group_get(struct device *dev)
{ REQUIRE(dev,"group device");if(is("no-group"))return NULL;++group.references;return &group; }
BOUNDARY void iommu_group_put(struct iommu_group *value) { REQUIRE(value==&group && group.references>7,"foreign group put");--group.references; }
BOUNDARY struct iommu_domain *iommu_get_domain_for_dev(struct device *dev) { REQUIRE(dev,"domain device");return is("no-domain")?NULL:&domain; }
BOUNDARY void *devm_kzalloc(struct device *dev,size_t size,int flags)
{ REQUIRE(dev && size==sizeof(iommu_info) && flags==GFP_KERNEL,"IOMMU allocation");return is("allocation")?NULL:&iommu_info; }
BOUNDARY void init_rwsem(int *lock) { *lock=0; }
BOUNDARY void spin_lock_init(int *lock) { *lock=0; }
BOUNDARY int pm_runtime_get_sync(struct device *dev)
{ REQUIRE(dev && pm_enabled,"PM get while disabled");++pm_gets;++pm_usage;if(is("pm-get"))return error;pm_active=true;return is("pm-active")?1:0; }
BOUNDARY void pm_runtime_put_noidle(struct device *dev) { REQUIRE(dev && pm_usage>7,"foreign PM noidle put");--pm_usage;++pm_noidle; }
BOUNDARY int pm_runtime_put_sync_suspend(struct device *dev)
{ REQUIRE(dev && pm_usage>7,"foreign PM suspend put");--pm_usage;++pm_puts;pm_active=false;return is("pm-put")||is("clock-and-put")?error:0; }
BOUNDARY int pm_runtime_put_sync(struct device *dev) { return pm_runtime_put_sync_suspend(dev); }
BOUNDARY int clk_prepare_enable(struct clk *clk)
{ REQUIRE(clk && !IS_ERR(clk),"invalid clock");++enable_calls;if((is("clock")||is("clock-and-put")) && clk->slot==at)return -EIO;++clk->enables;return 0; }
BOUNDARY void clk_disable_unprepare(struct clk *clk)
{ REQUIRE(clk && clk->enables>7,"foreign clock reference returned");--clk->enables;++disable_calls; }
BOUNDARY int ops_init(struct mpp_dev *mpp)
{ REQUIRE(mpp->iommu_info,"init without IOMMU");++init_calls;if(is("init"))return error;initialized=true;return 0; }
BOUNDARY int ops_exit(struct mpp_dev *mpp) { REQUIRE(mpp && initialized,"unowned exit");++exit_calls;initialized=false;return 0; }
BOUNDARY u32 mpp_read(struct mpp_dev *mpp,unsigned offset)
{
    REQUIRE(pm_active && pm_usage==8,"MMIO without owned PM activation");
    for(unsigned i=0;i<3;++i)REQUIRE(clocks[i].enables==8,"MMIO without all clocks");
    REQUIRE(mpp->iommu_info && group.references==8,"MMIO without required IOMMU");
    REQUIRE(offset<sizeof(registers),"MMIO outside resource");++reads;return read_id;
}

#include "mpp_probe_metadata.inc"
#include "mpp_probe_functions.inc"
BOUNDARY int clock_on(struct mpp_dev *mpp) { return is("clock-positive")?1:rkvenc_clk_on(mpp); }
BOUNDARY int clock_off(struct mpp_dev *mpp) { int ret=rkvenc_clk_off(mpp);return is("clock-off")?error:ret; }

int main(int argc,char **argv)
{
    REQUIRE(argc==4,"arguments");fault=argv[1];at=atoi(argv[2]);error=atoi(argv[3]);REQUIRE(at>=0 && at<3,"clock slot");
    for(int i=0;i<3;++i){devices[i].dev=(struct device){&nodes[i],i};devices[i].references=7;service.task_queues[i]=&queues[i];service.reset_groups[i]=&groups[i];}
    service.taskqueue_cnt=service.reset_group_cnt=3;if(is("queue-null"))service.task_queues[0]=NULL;
    if(is("resetgroup-null"))service.reset_groups[0]=NULL;
    struct mpp_hw_info info=probe_metadata;
    if(is("metadata"))REQUIRE(info.expected_hw_id==0x50603313 && info.reg_space_size==0x6000,"unbound RK3562 HW metadata");
    else {info.expected_hw_id=0x50603313;info.reg_space_size=0x6000;}
    info.hw_id=0xa5a5a5a5;
    if(is("hwid"))read_id=0;
    if(is("wrong-hwid"))read_id=0x12345678;
    if(is("short-mmio"))resource.size=4;
    if(is("reg-range"))info.reg_id=0x6000/4;
    if(is("negative-reg"))info.reg_id=-1;
    if(is("no-expected-id"))info.expected_hw_id=0;
    if(is("no-reg-space"))info.reg_space_size=0;
    struct mpp_hw_ops ops={ops_init,ops_exit,clock_on,clock_off};struct mpp_dev_ops dev_ops={0};
    struct mpp_dev_var variant={&info,&ops,&dev_ops};struct rkvenc_dev enc={.mpp={.var=&variant},
        .aclk_info={&clocks[0]},.hclk_info={&clocks[1]},.core_clk_info={&clocks[2]}};
    if(is("no-clock-on"))ops.clk_on=NULL;
    if(is("no-clock-off"))ops.clk_off=NULL;
    if(is("no-init"))ops.init=NULL;
    if(is("no-exit"))ops.exit=NULL;
    if(is("null-clock")){if(at==0)enc.aclk_info.clk=NULL;else if(at==1)enc.hclk_info.clk=NULL;else enc.core_clk_info.clk=NULL;}
    if(is("error-clock")){if(at==0)enc.aclk_info.clk=ERR_PTR(-EPROBE_DEFER);else if(at==1)enc.hclk_info.clk=ERR_PTR(-EPROBE_DEFER);else enc.core_clk_info.clk=ERR_PTR(-EPROBE_DEFER);}
    int expected=0;
    if(is("pm-get")||is("map-error")||is("irq")||is("init")||is("clock-off")||is("pm-put"))expected=error;
    else if(is("clock")||is("clock-and-put")||is("clock-positive"))expected=-EIO;
    else if(is("mmio-busy"))expected=-EBUSY;
    else if(is("service-missing")||is("service-disabled")||is("queue-range")||is("resetgroup-range")||is("resetgroup-null")||is("queue-null")||is("no-mmio")||is("iommu-missing")||is("iommu-disabled")||is("hwid")||is("wrong-hwid"))expected=-ENODEV;
    else if(is("service-pdev")||is("service-data")||is("iommu-pdev"))expected=-EPROBE_DEFER;
    else if(is("queue-missing")||is("short-mmio")||is("reg-range")||is("negative-reg")||is("no-expected-id")||is("no-reg-space")||is("no-group")||is("no-domain")||is("null-clock")||is("error-clock")||is("no-clock-on")||is("no-clock-off")||is("no-init")||is("no-exit"))expected=-EINVAL;
    else if(is("allocation"))expected=-ENOMEM;
    else REQUIRE(is("normal")||is("metadata")||is("pm-active"),"unknown case");
    int result=mpp_dev_probe(&enc.mpp,&devices[0]);REQUIRE(result==expected,"probe lost failure or accepted invalid hardware");
    if(!result){
        REQUIRE(info.hw_id==read_id && exclusive_maps==1 && reads==1,"invalid HW-ID publication/map");
        struct mpp_iommu_info *saved=enc.mpp.iommu_info;
        REQUIRE(!mpp_dev_remove(&enc.mpp),"remove");REQUIRE(!mpp_iommu_remove(saved),"repeat IOMMU release");
    }else REQUIRE(info.hw_id==0xa5a5a5a5,"failed probe published HW ID");
    REQUIRE(!queue_refs && !pm_enabled && !wakeup && !initialized,"failed initialization retained local ownership");
    REQUIRE(pm_usage==7 && group.references==7,"PM/IOMMU reference imbalance");
    for(int i=0;i<3;++i)REQUIRE(nodes[i].references==7 && devices[i].references==7 && clocks[i].enables==7,"foreign or leaked reference");
    if(is("pm-get"))REQUIRE(pm_noidle==1 && !pm_puts && !enable_calls && !reads,"failed resume advanced hardware");
    if(is("clock")||is("clock-and-put"))REQUIRE(enable_calls==(unsigned)at+1 && disable_calls==(unsigned)at && !reads,"partial clocks advanced or over-returned");
    if(is("clock-off")||is("pm-put")||is("hwid")||is("wrong-hwid"))REQUIRE(reads==1,"cleanup/identity case never read hardware");
    if(expected && !is("clock-off") && !is("pm-put") && !is("hwid") && !is("wrong-hwid"))REQUIRE(!reads,"failed prerequisite read MMIO");
    /* Mapping is devm-owned; model release only after the probe/driver returns. */
    exclusive_maps=0;
    puts("PASS probe contract");return 0;
}
