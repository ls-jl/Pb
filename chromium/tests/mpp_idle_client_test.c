/* SPDX-License-Identifier: GPL-2.0-only */
/* Real client init/reset/exit/remove + complete independent helper. */
#define PEN_MPP_IDLE_NO_MAIN 1
#include "mpp_idle_test.c"
#undef THIS_MODULE
#define THIS_MODULE ((void *)2)
#define MHZ 1000000UL
#define ARRAY_SIZE(x) (sizeof(x)/sizeof((x)[0]))
#define READ_ONCE(x) (x)
#define mpp_debug_enter() ((void)0)
#define mpp_debug_leave() ((void)0)
#define mpp_err(...) ((void)0)
#define dev_err(...) ((void)0)
#define mpp_dbg_core(...) ((void)0)
typedef uint32_t u32;
struct clk { int unused; };
struct reset_control { unsigned slot;bool asserted; };
#include "mpp_idle_client_types.inc"
struct mpp_dev;
struct mpp_hw_ops { int (*exit)(struct mpp_dev *); };
struct mpp_grf_info { int unused; };
struct mpp_service { struct mpp_grf_info grf_infos[MPP_DRIVER_BUTT]; };
struct mpp_dev {
    struct device *dev;struct mpp_service *srv;struct mpp_grf_info *grf_info;
    struct mpp_hw_ops *hw_ops;void *iommu_info,*queue,*reg_base;
    int task_count,power_state,core_id;const void *power_owner;bool skip_idle;
};
struct rkvenc_hw_info { unsigned int_mask_base,enc_clr_base,int_sta_base,int_clr_base; };
struct rkvenc_dev {
    struct mpp_dev mpp;struct rkvenc_hw_info *hw_info;void *ccu;
    struct mpp_clk_info aclk_info,hclk_info,core_clk_info;
    struct reset_control *rst_a,*rst_h,*rst_core;
    struct pen_mpp_idle *idle_owner;bool reset_idle_owned;u32 default_max_load;
};
#define to_rkvenc_dev(p) ((struct rkvenc_dev *)(p))
static struct clk clock_stub;
static struct reset_control reset_stubs[3]={{0,false},{1,false},{2,false}};
static int policy_error,policy_inits,policy_removes,iommu_removes,queue_detaches,pm_disables;
static int reset_asserts,reset_deasserts,reset_mmio;
static struct rkvenc_dev *client;
static int mpp_get_clk_info(struct mpp_dev *m,struct mpp_clk_info *c,const char *name){REQUIRE(m->dev==&dev&&name&&!c->clk,"client clock acquisition");c->clk=&clock_stub;return 0;}
static int mpp_set_clk_info_rate_hz(struct mpp_clk_info *c,enum MPP_CLOCK_MODE mode,unsigned long hz){REQUIRE(c->clk&&mode==CLK_MODE_DEFAULT,"default rate metadata");c->default_rate_hz=hz;return 0;}
static struct reset_control *devm_reset_control_get(struct device *d,const char *name){
    REQUIRE(d==&dev,"reset device");int n=!strcmp(name,"video_a")?0:!strcmp(name,"video_h")?1:2;
    REQUIRE(n!=2||!strcmp(name,"video_core"),"reset name");return &reset_stubs[n];
}
static int rkvenc_devfreq_init(struct mpp_dev *m){REQUIRE(m->dev==&dev,"policy init");++policy_inits;return policy_error;}
static int rkvenc_devfreq_remove(struct mpp_dev *m){REQUIRE(m->dev==&dev,"policy remove");++policy_removes;return 0;}
static int reset_control_assert(struct reset_control *r){REQUIRE(pm_usage==8&&(request&BIT(7))&&(ack&BIT(7))&&(bus_idle&BIT(7)),"client asserted without confirmed owned idle");++reset_asserts;r->asserted=true;return 0;}
static int reset_control_deassert(struct reset_control *r){REQUIRE(pm_usage==8&&r->asserted,"client reset order");++reset_deasserts;r->asserted=false;return 0;}
static void udelay(unsigned n){REQUIRE(n==5,"reset delay");}
static void mpp_write(struct mpp_dev *m,unsigned off,unsigned value){(void)value;REQUIRE(m==&client->mpp&&off<=12,"client reset MMIO");++reset_mmio;}
static unsigned reset_status(void){return is("soft")?RKVENC_SCLR_DONE_STA:0;}
#define readl_relaxed_poll_timeout(a,v,c,d,t) ((void)(a),(void)(d),(void)(t),(v)=reset_status(),(c)?0:-ETIMEDOUT)
static __attribute__((unused)) int mpp_pmu_idle_request(struct mpp_dev *m,bool value){(void)m;(void)value;REQUIRE(false,"client still called vendor idle");return -EIO;}
static int mpp_iommu_remove(void *p){REQUIRE(p==(void *)1,"IOMMU teardown");++iommu_removes;return 0;}
static void mpp_detach_workqueue(struct mpp_dev *m){REQUIRE(m->queue==(void *)2,"queue detach");++queue_detaches;}
static void device_init_wakeup(struct device *d,bool v){REQUIRE(d==&dev&&!v,"wake teardown");}
static void pm_runtime_disable(struct device *d){REQUIRE(d==&dev&&pm_usage==7,"PM disabled before idle lease return");++pm_disables;}
struct file_operations { void *owner,*open,*release,*unlocked_ioctl,*compat_ioctl; };
#define mpp_dev_open ((void *)11)
#define mpp_dev_release ((void *)12)
#define mpp_dev_ioctl ((void *)13)
#include "mpp_idle_client_functions.inc"

int main(int argc,char **argv){
    REQUIRE(argc==2,"arguments");const char *case_name=argv[1];scenario="normal";
    struct mpp_service service={0};struct mpp_hw_ops ops={rkvenc_exit};struct rkvenc_hw_info hw={0,4,8,12};u32 regs[4]={0};
    struct rkvenc_dev enc={.mpp={.dev=&dev,.srv=&service,.hw_ops=&ops,.iommu_info=(void *)1,.queue=(void *)2,.reg_base=regs},.hw_info=&hw};client=&enc;
    if(!strcmp(case_name,"fops")){REQUIRE(rockchip_mpp_fops.owner==THIS_MODULE,"file operations do not pin client module");puts("PASS real idle client chain");return 0;}
    if(!strcmp(case_name,"get-fail"))scenario="map-error";
    if(!strcmp(case_name,"policy-fail"))policy_error=-EIO;
    int ret=rkvenc_init(&enc.mpp);
    if(!strcmp(case_name,"get-fail")||!strcmp(case_name,"policy-fail")){
        REQUIRE(ret==(!strcmp(case_name,"get-fail")?-EPROBE_DEFER:-EIO)&&!enc.idle_owner,"client init lost failure/owner");
        references_returned();puts("PASS real idle client chain");return 0;
    }
    if(!strcmp(case_name,"legacy-vendor")){
        /* Old code did not create a handle. Prepare only the diagnostic
         * boundary so its actual reset body reaches the forbidden call. */
        if(!enc.idle_owner)enc.idle_owner=pen_mpp_idle_get(&dev);
    }else REQUIRE(!ret&&enc.idle_owner&&module_refs==1&&dev.refs==8,"client did not acquire independent helper");
    int token=1,foreign=2;enc.mpp.power_owner=&token;enc.mpp.power_state=MPP_POWER_ON;
    if(!strcmp(case_name,"busy-exit")){
        REQUIRE(!pen_mpp_idle_begin(enc.idle_owner,&token),"prepare active lease");
        REQUIRE(rkvenc_exit(&enc.mpp)==-EBUSY&&enc.idle_owner&&!policy_removes,"busy exit destroyed helper/policy");
        enc.mpp.power_owner=NULL;enc.mpp.power_state=MPP_POWER_OFF;
        REQUIRE(mpp_dev_remove(&enc.mpp)==-EBUSY&&!iommu_removes&&!queue_detaches&&!pm_disables,"busy exit continued device teardown");
    }else if(strcmp(case_name,"ready-exit")){
        if(!strcmp(case_name,"timeout"))scenario="enter-timeout";
        if(!strcmp(case_name,"prefail"))power=BIT(5);
        if(!strcmp(case_name,"end-fail"))scenario="end-write-error";
        if(!strcmp(case_name,"soft"))scenario="soft";
        if(!strcmp(case_name,"foreign"))REQUIRE(!pen_mpp_idle_begin(enc.idle_owner,&foreign),"foreign diagnostic lease");
        if(!strcmp(case_name,"existing"))REQUIRE(!pen_mpp_idle_begin(enc.idle_owner,&token),"existing diagnostic lease");
        unsigned previous_writes=writes;
        ret=rkvenc_reset(&enc.mpp);
        bool fail=!strcmp(case_name,"timeout")||!strcmp(case_name,"prefail")||!strcmp(case_name,"end-fail")||!strcmp(case_name,"foreign")||!strcmp(case_name,"existing");
        REQUIRE(fail?ret<0:!ret,"client reset result");
        int held=pen_mpp_idle_owned(enc.idle_owner,&token);
        if(!strcmp(case_name,"prefail"))REQUIRE(!held&&!enc.reset_idle_owned&&writes==previous_writes,"client adopted failed preflight");
        else if(!strcmp(case_name,"foreign"))REQUIRE(held==-ESTALE&&enc.reset_idle_owned&&writes==previous_writes&&!reset_asserts&&!reset_mmio,"client consumed foreign lease");
        else if(!strcmp(case_name,"existing"))REQUIRE(held==1&&enc.reset_idle_owned&&writes==previous_writes&&!reset_asserts&&!reset_mmio,"client touched retained lease");
        else if(fail)REQUIRE(held==1&&enc.reset_idle_owned&&pm_usage==8,"client lost uncertain write ownership");
        else REQUIRE(!held&&!enc.reset_idle_owned&&pm_usage==7,"normal client reset retained idle");
        if(!fail&&strcmp(case_name,"soft"))REQUIRE(reset_asserts==3&&reset_deasserts==3&&writes==2,"client bypassed real helper/reset stages");
    }
    /* Explicit test boundary: assume independent caller-established physical
     * quiescence before retrying only the helper lease, not recovery approval. */
    healed=true;power=0;
    if(pen_mpp_idle_owned(enc.idle_owner,&token)==1)REQUIRE(!pen_mpp_idle_end(enc.idle_owner,&token),"return diagnostic owner lease");
    if(pen_mpp_idle_owned(enc.idle_owner,&foreign)==1)REQUIRE(!pen_mpp_idle_end(enc.idle_owner,&foreign),"return foreign diagnostic lease");
    enc.mpp.power_owner=NULL;enc.mpp.power_state=MPP_POWER_OFF;
    REQUIRE(!mpp_dev_remove(&enc.mpp)&&!enc.idle_owner&&iommu_removes==1&&queue_detaches==1&&pm_disables==1,"ready client teardown order");
    references_returned();puts("PASS real idle client chain");return 0;
}
