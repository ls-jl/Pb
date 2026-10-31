/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual vendor C functions; kernel providers/devres are explicit spies. */
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define EPROBE_DEFER 517
#define REQUIRE(condition,reason) do { if (!(condition)) { \
    fprintf(stderr,"CONTRACT: %s\n",reason); exit(42); } } while (0)
#define ERR_PTR(error) ((void *)(intptr_t)(error))
#define IS_ERR(pointer) ((uintptr_t)(pointer)>=(uintptr_t)-4095)
#define IS_ERR_OR_NULL(pointer) (!(pointer)||IS_ERR(pointer))
#define PTR_ERR(pointer) ((int)(intptr_t)(pointer))
#define MHZ 1000000UL
#define mpp_err(...) ((void)0)
#define dev_err(...) ((void)0)
typedef uint32_t u32;
struct device_node { int unused; };
struct device { struct device_node *of_node; };
struct clk { unsigned references; };
struct reset_control { unsigned references; };
#include "mpp_encoder_types.inc"
struct mpp_grf_info { int unused; };
struct mpp_service { struct mpp_grf_info grf_infos[MPP_DRIVER_BUTT]; };
struct mpp_dev { struct device *dev; struct mpp_service *srv; struct mpp_grf_info *grf_info; };
struct rkvenc_dev {
    struct mpp_dev mpp;
    struct mpp_clk_info aclk_info,hclk_info,core_clk_info;
    struct reset_control *rst_a,*rst_h,*rst_core;
    struct pen_mpp_idle *idle_owner;
    u32 default_max_load;
};
#define to_rkvenc_dev(mpp) ((struct rkvenc_dev *)(mpp))
static struct clk clocks[3];
static struct reset_control resets[3];
static const char *clock_names[]={"aclk_vcodec","hclk_vcodec","clk_core"};
static const char *reset_names[]={"video_a","video_h","video_core"};
static const unsigned permutation[]={2,0,1};
static struct clk *clock_refs[8];
static struct reset_control *reset_refs[8];
static unsigned clock_gets,reset_gets,clock_ref_count,reset_ref_count;
static unsigned legacy_reset_gets,policy_calls,property_reads,indexed_reads;
static int missing_name=-1,failed_clock=-1,null_clock=-1,failed_reset=-1,null_reset=-1;
static int provider_error=-EIO,policy_error;

/* Separate integration fixture executes the complete helper implementation. */
static __attribute__((unused)) struct pen_mpp_idle *pen_mpp_idle_get(struct device *dev)
{ REQUIRE(dev,"idle boundary device");return (struct pen_mpp_idle *)1; }
static __attribute__((unused)) int pen_mpp_idle_put(struct pen_mpp_idle **owner)
{ REQUIRE(owner && *owner==(struct pen_mpp_idle *)1,"idle boundary cleanup");*owner=NULL;return 0; }

static unsigned named(const char *name,const char *const *names)
{
    for (unsigned i=0;i<3;++i) if (!strcmp(name,names[i])) return i;
    REQUIRE(false,"unexpected provider name");return 0;
}
static int of_property_match_string(struct device_node *node,const char *property,const char *name)
{
    REQUIRE(node && !strcmp(property,"clock-names"),"unexpected property lookup");
    unsigned index=named(name,clock_names);++property_reads;
    return (int)index==missing_name?-EINVAL:(int)permutation[index];
}
static int of_property_read_u32_index(struct device_node *node,const char *property,int index,u32 *value)
{
    REQUIRE(node && index>=0 && index<3,"invalid optional rate index");++indexed_reads;
    REQUIRE(!strcmp(property,"rockchip,normal-rates")||!strcmp(property,"rockchip,advanced-rates"),
        "unexpected rate property");
    *value=(u32)((index+1)*100+(!strcmp(property,"rockchip,advanced-rates")?10:0));return 0;
}
static int of_property_read_u32(struct device_node *node,const char *property,u32 *value)
{
    REQUIRE(node && !strcmp(property,"rockchip,default-max-load"),"unexpected load property");
    *value=123;return 0;
}
static struct clk *devm_clk_get(struct device *dev,const char *name)
{
    REQUIRE(dev && dev->of_node,"invalid clock device");unsigned at=named(name,clock_names);++clock_gets;
    if ((int)at==failed_clock) return ERR_PTR(provider_error);
    if ((int)at==null_clock) return NULL;
    REQUIRE(clock_ref_count<8,"clock devres overflow");
    ++clocks[at].references;clock_refs[clock_ref_count++]=&clocks[at];return &clocks[at];
}
static struct reset_control *devm_reset_control_get(struct device *dev,const char *name)
{
    REQUIRE(dev && dev->of_node,"invalid reset device");unsigned at=named(name,reset_names);++reset_gets;
    if ((int)at==failed_reset) return ERR_PTR(provider_error);
    if ((int)at==null_reset) return NULL;
    REQUIRE(reset_ref_count<8,"reset devres overflow");
    ++resets[at].references;reset_refs[reset_ref_count++]=&resets[at];return &resets[at];
}
/* Only the old initializer uses this boundary; its shared/deassert body is not tested. */
static __attribute__((unused)) struct reset_control *
mpp_reset_control_get(struct mpp_dev *mpp,enum MPP_RESET_TYPE type,const char *name)
{
    REQUIRE(type<=RST_TYPE_CORE,"invalid legacy reset type");++legacy_reset_gets;
    return devm_reset_control_get(mpp->dev,name);
}
#ifdef CONFIG_PM_DEVFREQ
static int rkvenc_devfreq_init(struct mpp_dev *mpp)
{ REQUIRE(mpp && mpp->dev,"invalid policy device");++policy_calls;return policy_error; }
#endif

#include "mpp_encoder_acquire.inc"

static void release_devres(void)
{
    while (reset_ref_count) {
        struct reset_control *rst=reset_refs[--reset_ref_count];
        REQUIRE(rst->references>7,"foreign reset reference returned");--rst->references;
    }
    while (clock_ref_count) {
        struct clk *clk=clock_refs[--clock_ref_count];
        REQUIRE(clk->references>7,"foreign clock reference returned");--clk->references;
    }
    for (unsigned i=0;i<3;++i)
        REQUIRE(clocks[i].references==7 && resets[i].references==7,"unbalanced devres spy");
}

int main(int argc,char **argv)
{
    REQUIRE(argc==4,"arguments");const char *kind=argv[1];int at=atoi(argv[2]);provider_error=atoi(argv[3]);
    REQUIRE(at>=0 && at<3,"slot");
    for (unsigned i=0;i<3;++i) { clocks[i].references=7;resets[i].references=7; }
    struct device_node node={0};struct device dev={.of_node=&node};struct mpp_service srv={0};
    struct rkvenc_dev enc={.mpp={.dev=&dev,.srv=&srv}};
    if (!strncmp(kind,"helper-",7)) {
        struct mpp_clk_info info={.normal_rate_hz=777,.advanced_rate_hz=888};
        int expected;
        if (!strcmp(kind,"helper-provider")) { failed_clock=at;expected=provider_error; }
        else if (!strcmp(kind,"helper-null")) { null_clock=at;expected=-ENODEV; }
        else if (!strcmp(kind,"helper-name")) { missing_name=at;expected=-EINVAL; }
        else {
            REQUIRE(!strcmp(kind,"helper-existing"),"unknown helper case");
            info.clk=&clocks[at];expected=-EBUSY;
        }
        int result=mpp_get_clk_info(&enc.mpp,&info,clock_names[at]);
        REQUIRE(result==expected,"clock helper swallowed failure");
        REQUIRE(info.clk==(!strcmp(kind,"helper-existing")?&clocks[at]:NULL),"helper changed existing state");
        REQUIRE(info.normal_rate_hz==777 && info.advanced_rate_hz==888 && !indexed_reads,"failed clock changed rates");
        if (!strcmp(kind,"helper-existing")) REQUIRE(!property_reads && !clock_gets,"existing clock was reacquired");
        if (!strcmp(kind,"helper-name")) REQUIRE(!clock_gets,"missing name reached provider");
    } else {
        int expected=0;
        if (!strcmp(kind,"init-provider")) { failed_clock=at;expected=provider_error; }
        else if (!strcmp(kind,"init-name")) { missing_name=at;expected=-EINVAL; }
        else if (!strcmp(kind,"init-reset-provider")) { failed_reset=at;expected=provider_error; }
        else if (!strcmp(kind,"init-reset-null")) { null_reset=at;expected=-ENODEV; }
        else if (!strcmp(kind,"init-policy")) { policy_error=provider_error;expected=provider_error; }
        else REQUIRE(!strcmp(kind,"normal")||!strcmp(kind,"repeat"),"unknown initializer case");
        int result=rkvenc_init(&enc.mpp);
        REQUIRE(result==expected,"initializer swallowed acquisition failure");
        if (!strncmp(kind,"init-reset-",11)) REQUIRE(reset_gets==(unsigned)at+1 && !policy_calls,"reset failure continued initialization");
        else if (!strcmp(kind,"init-provider")||!strcmp(kind,"init-name"))
            REQUIRE(property_reads==(unsigned)at+1 && !reset_gets && !policy_calls,"clock failure continued initialization");
        else {
            REQUIRE(enc.mpp.grf_info==&srv.grf_infos[MPP_DRIVER_RKVENC2],"wrong private-service GRF slot");
            REQUIRE(!legacy_reset_gets,"preparation used shared/deassert reset helper");
            REQUIRE(clock_gets==3 && reset_gets==3,"incomplete mandatory resources");
            REQUIRE(enc.aclk_info.normal_rate_hz==300 && enc.hclk_info.normal_rate_hz==100 &&
                enc.core_clk_info.normal_rate_hz==200,"rate metadata ignored DT indices");
            REQUIRE(enc.aclk_info.default_rate_hz==300*MHZ && enc.core_clk_info.default_rate_hz==600*MHZ,
                "unrelated default metadata changed");
#ifdef CONFIG_PM_DEVFREQ
            REQUIRE(policy_calls==1,"policy not called exactly once");
#else
            REQUIRE(!policy_calls,"disabled policy called");
#endif
            if (!strcmp(kind,"repeat")) {
                unsigned gets=clock_gets;
                REQUIRE(rkvenc_init(&enc.mpp)==-EBUSY && clock_gets==gets && reset_gets==3,"duplicate acquisition");
            }
        }
    }
    release_devres();puts("PASS acquisition contract");return 0;
}
