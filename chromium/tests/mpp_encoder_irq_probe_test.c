/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual encoder probes and IRQ bodies; kernel providers and MMIO are spies. */
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define REQUIRE(test,message) do { if (!(test)) { fprintf(stderr,"CONTRACT: %s\n",message);exit(42); } } while (0)
#define BOUNDARY static __attribute__((unused))
#define GFP_KERNEL 0
#define IRQF_SHARED 128
#define IRQ_NONE 0
#define IRQ_HANDLED 1
#define IRQ_WAKE_THREAD 2
#define RKVENC_SESSION_MAX_BUFFERS 40
#define INT_STA_ENC_DONE_STA 1
#define INT_STA_SLC_DONE_STA 8
#define TASK_TIMING_IRQ 0
#define TASK_STATE_HANDLE 1
#define TASK_TIMING_TO_CANCEL 2
#define TASK_STATE_IRQ 3
#define dev_err(...) ((void)0)
#define mpp_debug(...) ((void)0)
#define mpp_err(...) ((void)0)
#define mpp_debug_enter() ((void)0)
#define mpp_debug_leave() ((void)0)
typedef uint32_t u32;
typedef int irqreturn_t;
struct device_node { int unused; };
struct device { struct device_node *of_node; };
struct platform_device { struct device dev;void *data; };
struct mpp_dev;
struct mpp_hw_info { int unused; };
struct rkvenc_hw_info { struct mpp_hw_info hw;unsigned int_sta_base,int_mask_base,int_clr_base; };
struct mpp_dev_var { struct mpp_hw_info *hw_info; };
struct of_device_id { const void *data; };
struct mpp_task { long on_irq,on_cancel_timeout;unsigned long state;int timeout_work,wait; };
struct rkvenc_task { struct mpp_task mpp_task;bool task_split; };
struct mpp_service { u32 timing_en; };
struct mpp_iommu_info { int (*hdl)(void); };
struct mpp_dev_ops { int (*irq)(struct mpp_dev *); };
struct mpp_dev {
    struct mpp_dev_var *var;struct mpp_task *cur_task;struct mpp_service *srv;
    struct mpp_dev_ops *dev_ops;struct mpp_iommu_info *iommu_info;
    int irq,core_id,session_max_buffers;u32 irq_status;
};
struct rkvenc_ccu { struct mpp_dev *main_core; };
struct rkvenc_dev { struct mpp_dev mpp;struct rkvenc_hw_info *hw_info;struct rkvenc_ccu *ccu; };
#define to_rkvenc_dev(value) ((struct rkvenc_dev *)(value))
#define to_rkvenc_task(value) ((struct rkvenc_task *)(value))
#define to_rkvenc_info(value) ((struct rkvenc_hw_info *)(value))

static int rkvenc_irq(struct mpp_dev *mpp);
irqreturn_t mpp_dev_irq(int irq,void *param);
static struct rkvenc_hw_info hardware={.int_sta_base=0,.int_mask_base=4,.int_clr_base=8};
static struct mpp_dev_var variant={&hardware.hw};
static const struct of_device_id mpp_rkvenc_dt_match[]={{&variant}};
static struct mpp_dev_ops operations={rkvenc_irq};
static struct mpp_service service;
static struct mpp_iommu_info iommu;
static struct rkvenc_ccu ccu;
static struct rkvenc_dev *allocated;
static struct platform_device *device;
static const char *scenario;
static unsigned allocations,probes,attaches,rcbs,requests,early_calls,reads,writes;
static unsigned removed,registered,procfs,ccu_procfs,wakes,slices,cancelled,deactivated;
static u32 registers[3];
static irqreturn_t (*installed)(int,void *);
static void *installed_data;
static bool core;

BOUNDARY bool is(const char *value) { return !strcmp(scenario,value); }
BOUNDARY void *devm_kzalloc(struct device *dev,size_t size,int flags)
{
    REQUIRE(dev==&device->dev && size==sizeof(*allocated) && flags==GFP_KERNEL,"allocation arguments");
    ++allocations;if(is("allocation"))return NULL;
    REQUIRE(!allocated,"duplicate allocation");allocated=calloc(1,size);REQUIRE(allocated,"host allocation");return allocated;
}
BOUNDARY void platform_set_drvdata(struct platform_device *pdev,void *data)
{ REQUIRE(pdev==device && data==&allocated->mpp,"driver data");pdev->data=data; }
BOUNDARY const struct of_device_id *of_match_node(const struct of_device_id *matches,struct device_node *node)
{ REQUIRE(matches==mpp_rkvenc_dt_match && node==device->dev.of_node,"OF match");return matches; }
BOUNDARY int of_alias_get_id(struct device_node *node,const char *name)
{ REQUIRE(node==device->dev.of_node && !strcmp(name,"rkvenc"),"core alias");return 0; }
BOUNDARY int mpp_dev_probe(struct mpp_dev *mpp,struct platform_device *pdev)
{
    REQUIRE(pdev==device && mpp==&allocated->mpp && mpp->var==&variant,"common probe boundary");
    ++probes;if(is("probe"))return -EIO;
    mpp->srv=&service;mpp->dev_ops=&operations;mpp->irq=136;mpp->iommu_info=&iommu;return 0;
}
BOUNDARY int rkvenc_attach_ccu(struct device *dev,struct rkvenc_dev *enc)
{
    REQUIRE(core && dev==&device->dev && enc==allocated,"CCU attach");++attaches;
    if(is("attach"))return -EIO;
    enc->ccu=&ccu;ccu.main_core=is("secondary")?NULL:&enc->mpp;return 0;
}
BOUNDARY void rkvenc2_alloc_rcbbuf(struct platform_device *pdev,struct rkvenc_dev *enc)
{ REQUIRE(pdev==device && enc==allocated,"RCB boundary");++rcbs; }
BOUNDARY int mpp_dev_isr_sched(int irq,void *data) { REQUIRE(irq==136 && data==&allocated->mpp,"thread identity");return IRQ_HANDLED; }
BOUNDARY const char *dev_name(struct device *dev) { REQUIRE(dev==&device->dev,"device name");return "fake-encoder"; }
BOUNDARY int devm_request_threaded_irq(struct device *dev,int irq,irqreturn_t (*handler)(int,void *),
                                      irqreturn_t (*thread)(int,void *),unsigned flags,const char *name,void *data)
{
    REQUIRE(dev==&device->dev && irq==136 && handler==mpp_dev_irq && thread==mpp_dev_isr_sched &&
            flags==IRQF_SHARED && !strcmp(name,"fake-encoder") && data==&allocated->mpp,"IRQ registration arguments");
    ++requests;
    /* Fail deterministically before the old top-half could dereference NULL. */
    REQUIRE(allocated->hw_info==&hardware,"IRQ metadata must precede publication");
    if(is("irq"))return -EBUSY;
    if(is("irq-defer"))return -517;
    installed=handler;installed_data=data;++early_calls;
    REQUIRE(!registered && !procfs,"early interrupt was not before request return");
    REQUIRE(handler(irq,data)==IRQ_NONE,"early shared IRQ result");return 0;
}
BOUNDARY int mpp_dev_remove(struct mpp_dev *mpp)
{ REQUIRE(mpp==&allocated->mpp && !removed,"remove boundary");++removed;return 0; }
BOUNDARY void rkvenc_procfs_init(struct mpp_dev *mpp) { REQUIRE(mpp==&allocated->mpp,"procfs");++procfs; }
BOUNDARY void rkvenc_procfs_ccu_init(struct mpp_dev *mpp) { REQUIRE(core && mpp==&allocated->mpp,"CCU procfs");++ccu_procfs; }
BOUNDARY void mpp_dev_register_srv(struct mpp_dev *mpp,struct mpp_service *srv)
{ REQUIRE(mpp==&allocated->mpp && srv==&service,"service publication");++registered; }
BOUNDARY int rkvenc2_iommu_fault_handle(void) { return 0; }
BOUNDARY u32 mpp_read(struct mpp_dev *mpp,unsigned offset)
{ REQUIRE(mpp==&allocated->mpp && offset==hardware.int_sta_base && offset<sizeof(registers) && !(offset%4),"read outside fake MMIO");++reads;return registers[offset/4]; }
BOUNDARY void mpp_write(struct mpp_dev *mpp,unsigned offset,u32 value)
{
    REQUIRE(mpp==&allocated->mpp && offset<sizeof(registers) && !(offset%4),"write outside fake MMIO");
    REQUIRE(offset==hardware.int_sta_base || offset==hardware.int_mask_base || offset==hardware.int_clr_base,"unknown fake register");
    ++writes;registers[offset/4]=value;
}
BOUNDARY void wake_up(int *wait) { REQUIRE(wait,"wake wait");++wakes; }
BOUNDARY void rkvenc2_read_slice_len(struct mpp_dev *mpp,struct rkvenc_task *task)
{ REQUIRE(mpp==&allocated->mpp && &task->mpp_task==mpp->cur_task,"slice task");++slices; }
BOUNDARY void mpp_time_part_diff(struct mpp_task *task) { REQUIRE(task==allocated->mpp.cur_task,"slice timing"); }
BOUNDARY long ktime_get(void) { return 123; }
BOUNDARY void set_bit(int bit,unsigned long *state) { *state|=1UL<<bit; }
BOUNDARY bool test_and_set_bit(int bit,unsigned long *state) { bool previous=(*state&(1UL<<bit))!=0;set_bit(bit,state);return previous; }
BOUNDARY void cancel_delayed_work(int *work) { REQUIRE(work==&allocated->mpp.cur_task->timeout_work,"timeout task");++cancelled; }
BOUNDARY void mpp_iommu_dev_deactivate(struct mpp_iommu_info *info,struct mpp_dev *mpp)
{ REQUIRE(info==&iommu && mpp==&allocated->mpp,"IOMMU deactivate");++deactivated; }
BOUNDARY void udelay(int delay) { REQUIRE(delay==5,"IRQ delay"); }

#include "mpp_irq_probe_functions.inc"

int main(int argc,char **argv)
{
    REQUIRE(argc==3,"arguments");core=!strcmp(argv[1],"core");
    REQUIRE(core || !strcmp(argv[1],"default"),"probe path");scenario=argv[2];
    REQUIRE(is("normal") || is("secondary") || is("allocation") || is("probe") || is("attach") ||
            is("irq") || is("irq-defer") || is("done") || is("slice") || is("handled"),"scenario");
    REQUIRE(core || (!is("attach") && !is("secondary")),"core-only scenario");
    struct device_node node={0};struct platform_device pdev={.dev={&node}};device=&pdev;
    int result=core?rkvenc_core_probe(&pdev):rkvenc_probe_default(&pdev);
    int expected=is("allocation")?-ENOMEM:(is("probe")||is("attach"))?-EIO:
        (is("irq")||is("irq-defer"))?(core?-EINVAL:is("irq")?-EBUSY:-517):0;
    REQUIRE(result==expected,"probe return changed");
    REQUIRE(allocations==1,"allocation count");
    REQUIRE(probes==(!is("allocation")),"probe boundary count");
    bool reached=!is("allocation") && !is("probe");
    REQUIRE(attaches==(unsigned)(core && reached),"attach count");
    reached=reached && !is("attach");
    REQUIRE(rcbs==(unsigned)reached && requests==(unsigned)reached,"IRQ prerequisites");
    REQUIRE(removed==(unsigned)(!core && (is("irq")||is("irq-defer"))),"existing failure unwind changed");
    if(!result) {
        REQUIRE(early_calls==1 && reads==1 && !writes,"early handler did not execute bounded MMIO");
        REQUIRE(procfs==1 && ccu_procfs==(unsigned)core && registered==(unsigned)!is("secondary"),"publication count");
        REQUIRE(allocated->mpp.session_max_buffers==40 && allocated->hw_info==&hardware,"published metadata");
        REQUIRE(!core || iommu.hdl==rkvenc2_iommu_fault_handle,"fault callback publication");
        struct rkvenc_task task={.task_split=true};
        bool active=is("done")||is("slice")||is("handled");
        if(active){allocated->mpp.cur_task=&task.mpp_task;service.timing_en=1;}
        if(is("handled"))set_bit(TASK_STATE_HANDLE,&task.mpp_task.state);
        registers[0]=is("slice")?INT_STA_SLC_DONE_STA:active?INT_STA_ENC_DONE_STA:0;
        irqreturn_t irq_result=installed(136,installed_data);
        REQUIRE(irq_result==(is("handled")?IRQ_HANDLED:is("done")?IRQ_WAKE_THREAD:IRQ_NONE),"normal IRQ result");
        REQUIRE(reads==2 && writes==(is("slice")?1U:active?3U:0U),"normal MMIO count");
        REQUIRE(wakes==(unsigned)active,"completion wake");
        REQUIRE(slices==(unsigned)active,"slice boundary");
        REQUIRE(cancelled==(unsigned)is("done") && deactivated==(unsigned)is("done"),"IRQ task completion");
        if(active)REQUIRE(task.mpp_task.on_irq==123,"actual timing path not executed");
    } else REQUIRE(!early_calls && !reads && !writes && !registered && !procfs && !ccu_procfs,"failed probe advanced IRQ/publication");
    free(allocated);puts("PASS IRQ publication contract");return 0;
}
