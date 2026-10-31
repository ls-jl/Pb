/* SPDX-License-Identifier: GPL-2.0-only */
/* Real policy/init bodies; OF and provider calls are explicit boundaries. */
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define REQUIRE(condition,reason) do { if (!(condition)) { \
    fprintf(stderr,"CONTRACT: %s\n",reason);exit(42); } } while (0)
#define ERR_PTR(error) ((void *)(intptr_t)(error))
#define IS_ERR(pointer) ((uintptr_t)(pointer)>=(uintptr_t)-4095)
#define IS_ERR_OR_NULL(pointer) (!(pointer)||IS_ERR(pointer))
#define PTR_ERR(pointer) ((int)(intptr_t)(pointer))
#define MHZ 1000000UL
#define mpp_err(...) ((void)0)
#define dev_err(...) ((void)0)
#define dev_dbg(...) ((void)0)
typedef uint32_t u32;
struct clk { int unused; };
#include "mpp_encoder_types.inc"
struct device_node { unsigned references; };
struct property { int unused; };
struct device { struct device_node *of_node; };
struct mpp_grf_info { int unused; };
struct mpp_service { struct mpp_grf_info grf_infos[MPP_DRIVER_BUTT]; };
struct mpp_dev { struct device *dev;struct mpp_service *srv;struct mpp_grf_info *grf_info; };
struct opp_table { int unused; };
struct rockchip_opp_info { int unused; };
struct monitor_dev_info { int unused; };
struct monitor_dev_profile { int unused; };
struct of_device_id { int unused; };
struct reset_control { int unused; };
struct rkvenc_dev {
    struct mpp_dev mpp;
    struct mpp_clk_info aclk_info,hclk_info,core_clk_info;
    struct reset_control *rst_a,*rst_h,*rst_core;
    struct pen_mpp_idle *idle_owner;
    u32 default_max_load;
    struct rockchip_opp_info opp_info;
    struct monitor_dev_info *mdev_info;
};
#define to_rkvenc_dev(mpp) ((struct rkvenc_dev *)(mpp))
static struct device_node board,descriptor={7};
static struct property properties[3];
static struct clk clock;
static struct reset_control reset;
static struct opp_table regulator_table,clock_table;
static struct monitor_dev_info monitor;
static struct monitor_dev_profile venc_mdevp;
static const struct of_device_id rockchip_rkvenc_of_match[1];
static unsigned mask,phandle_gets,node_puts,regulator_gets,clock_gets,opp_data,opp_calls,monitor_gets;
static unsigned mandatory_clocks,mandatory_resets;
static bool invalid_descriptor,disabled_descriptor;
static int reg_error,clock_error,opp_error,monitor_error;

/* Helper internals are covered by the complete-source client fixture. */
static __attribute__((unused)) struct pen_mpp_idle *pen_mpp_idle_get(struct device *dev)
{ REQUIRE(dev,"idle boundary device");return (struct pen_mpp_idle *)1; }
static __attribute__((unused)) int pen_mpp_idle_put(struct pen_mpp_idle **owner)
{ REQUIRE(owner && *owner==(struct pen_mpp_idle *)1,"idle boundary cleanup");*owner=NULL;return 0; }

static struct property *of_find_property(struct device_node *node,const char *name,int *length)
{
    REQUIRE(node==&board && !length,"unexpected OF lookup");
    unsigned bit=!strcmp(name,"operating-points-v2")?0:!strcmp(name,"venc-supply")?1:2;
    REQUIRE(bit!=2 || !strcmp(name,"mem-supply"),"unknown policy property");
    return mask&(1U<<bit)?&properties[bit]:NULL;
}
static __attribute__((unused)) struct device_node *of_parse_phandle(struct device_node *node,const char *name,int index)
{
    REQUIRE(node==&board && !strcmp(name,"operating-points-v2") && !index,"unexpected phandle");
    ++phandle_gets;if (invalid_descriptor) return NULL;
    ++descriptor.references;return &descriptor;
}
static __attribute__((unused)) bool of_device_is_available(struct device_node *node)
{ REQUIRE(node==&descriptor,"wrong descriptor");return !disabled_descriptor; }
static __attribute__((unused)) void of_node_put(struct device_node *node)
{
    REQUIRE(node==&descriptor && descriptor.references==8,"foreign or duplicate OF put");
    --descriptor.references;++node_puts;
}
static struct opp_table *dev_pm_opp_set_regulators(struct device *dev,const char *const *names,unsigned count)
{
    REQUIRE(dev->of_node==&board && mask&1,"backend called without OPP policy");
    REQUIRE(mask&2,"implicit or dummy core regulator requested");
    REQUIRE(!invalid_descriptor && !disabled_descriptor,"invalid descriptor reached provider");
    REQUIRE(phandle_gets==1 && node_puts==1 && descriptor.references==7,"descriptor not retired before provider");
    REQUIRE(count==((mask&4)?2U:1U) && !strcmp(names[0],"venc") &&
        (count==1 || !strcmp(names[1],"mem")),"supply topology changed");
    ++regulator_gets;return reg_error?ERR_PTR(reg_error):&regulator_table;
}
static struct opp_table *dev_pm_opp_set_clkname(struct device *dev,const char *name)
{
    REQUIRE(dev->of_node==&board && !strcmp(name,"clk_core") && regulator_gets==1 && !reg_error,
        "clock registration out of order");
    ++clock_gets;return clock_error?ERR_PTR(clock_error):&clock_table;
}
static void rockchip_get_opp_data(const struct of_device_id *table,struct rockchip_opp_info *info)
{
    REQUIRE(table==rockchip_rkvenc_of_match && info && clock_gets==1 && !clock_error,"OPP data out of order");
    ++opp_data;
}
static int rockchip_init_opp_table(struct device *dev,struct rockchip_opp_info *info,char *leakage,char *supply)
{
    REQUIRE(dev->of_node==&board && info && !strcmp(leakage,"leakage") &&
        !strcmp(supply,"venc") && opp_data==1,"OPP table out of order");
    ++opp_calls;return opp_error;
}
static struct monitor_dev_info *rockchip_system_monitor_register(struct device *dev,struct monitor_dev_profile *profile)
{
    REQUIRE(dev->of_node==&board && profile==&venc_mdevp && opp_calls==1 && !opp_error,"monitor out of order");
    ++monitor_gets;return monitor_error?ERR_PTR(monitor_error):&monitor;
}
static void rockchip_system_monitor_unregister(struct monitor_dev_info *info)
{ REQUIRE(info==&monitor && mask&1,"fixed-clock mode touched monitor teardown"); }
/* The full acquisition fixture separately executes the actual clock getter. */
static int mpp_get_clk_info(struct mpp_dev *mpp,struct mpp_clk_info *info,const char *name)
{
    REQUIRE(mpp->dev->of_node==&board && name && !info->clk,"invalid chain clock acquisition");
    ++mandatory_clocks;info->clk=&clock;return 0;
}
static int mpp_set_clk_info_rate_hz(struct mpp_clk_info *info,enum MPP_CLOCK_MODE mode,unsigned long value)
{ REQUIRE(info->clk && mode==CLK_MODE_DEFAULT && value,"invalid chain metadata");return 0; }
static int of_property_read_u32(struct device_node *node,const char *name,u32 *value)
{ REQUIRE(node==&board && !strcmp(name,"rockchip,default-max-load"),"invalid chain load");*value=123;return 0; }
static struct reset_control *devm_reset_control_get(struct device *dev,const char *name)
{ REQUIRE(dev->of_node==&board && name,"invalid chain reset");++mandatory_resets;return &reset; }

#include "mpp_encoder_policy.inc"

int main(int argc,char **argv)
{
    REQUIRE(argc==4,"arguments");const char *kind=argv[1];mask=(unsigned)atoi(argv[2]);int error=atoi(argv[3]);
    bool chain=!strncmp(kind,"chain-",6);if (chain) kind+=6;
    REQUIRE(mask<8,"policy mask");
    int expected=!(mask&1)?(mask&6?-EOPNOTSUPP:0):!(mask&2)?-EINVAL:0;
    if (!strcmp(kind,"invalid")) { invalid_descriptor=true;expected=-EINVAL; }
    else if (!strcmp(kind,"disabled")) { disabled_descriptor=true;expected=-ENODEV; }
    else if (!strcmp(kind,"regulator")) { reg_error=error;expected=error; }
    else if (!strcmp(kind,"clock")) { clock_error=error;expected=error; }
    else if (!strcmp(kind,"opp")) { opp_error=error;expected=error; }
    else if (!strcmp(kind,"monitor")) { monitor_error=error;expected=0; }
    else REQUIRE(!strcmp(kind,"matrix"),"unknown policy case");
    struct device dev={.of_node=&board};struct mpp_service service={0};
    struct rkvenc_dev enc={.mpp={.dev=&dev,.srv=&service}};
    if (!chain) enc.core_clk_info.clk=&clock;
    int result=chain?rkvenc_init(&enc.mpp):rkvenc_devfreq_init(&enc.mpp);
    REQUIRE(result==expected,"optional/configured policy error conflated");
    REQUIRE(descriptor.references==7,"descriptor reference leaked");
    if (!(mask&1) || !(mask&2)) REQUIRE(!phandle_gets && !node_puts,"unconfigured policy acquired descriptor");
    else REQUIRE(phandle_gets==1 && node_puts==(!invalid_descriptor),"descriptor validation/put mismatch");
    if (!(mask&1) || !(mask&2) || invalid_descriptor || disabled_descriptor)
        REQUIRE(!regulator_gets && !clock_gets && !opp_data && !opp_calls && !monitor_gets,"metadata failure touched backend");
    else {
        REQUIRE(regulator_gets==1 && clock_gets==(!reg_error) && opp_data==(!reg_error && !clock_error) &&
            opp_calls==(!reg_error && !clock_error) && monitor_gets==(!reg_error && !clock_error && !opp_error),
            "configured failure advanced backend");
        REQUIRE(enc.mdev_info==(!reg_error && !clock_error && !opp_error && !monitor_error?&monitor:NULL),
            "optional monitor handling changed");
    }
    if (chain) REQUIRE(mandatory_clocks==3 && mandatory_resets==3 &&
        enc.mpp.grf_info==&service.grf_infos[MPP_DRIVER_RKVENC2],"real initializer bypassed acquisition");
    if (!mask) for (unsigned i=0;i<5;++i)
        REQUIRE(!rkvenc_devfreq_init(&enc.mpp) && !rkvenc_devfreq_remove(&enc.mpp) &&
            !regulator_gets && !clock_gets && !opp_calls && !monitor_gets,"fixed-clock policy accumulated resources");
    puts("PASS policy contract");return 0;
}
