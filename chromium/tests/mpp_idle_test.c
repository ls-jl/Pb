/* SPDX-License-Identifier: GPL-2.0-only */
/* Include the complete helper; DT, PM, regmap, clock and ref APIs are spies. */
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define REQUIRE(c,m) do {if(!(c)){fprintf(stderr,"CONTRACT: %s\n",m);exit(42);}}while(0)
#define ERR_PTR(e) ((void *)(intptr_t)(e))
#define IS_ERR(p) ((uintptr_t)(p)>=(uintptr_t)-4095)
#define IS_ERR_OR_NULL(p) (!(p)||IS_ERR(p))
#define PTR_ERR(p) ((int)(intptr_t)(p))
#define BIT(n) (1U<<(n))
#define GFP_KERNEL 0
#define THIS_MODULE ((void *)1)
#define EPROBE_DEFER 517
#define EXPORT_SYMBOL_GPL(s)
#define MODULE_LICENSE(s)
#define MODULE_DESCRIPTION(s)
#define module_init(s) static __attribute__((unused)) void *init_reference=(void *)&s
#define module_exit(s) static __attribute__((unused)) void *exit_reference=(void *)&s
#define __init
#define __exit
#define DEFINE_MUTEX(name) struct mutex name={0}
#define WARN_ON_ONCE(c) REQUIRE(!(c),"unexpected module exit with owner")
typedef uint64_t u64;
struct mutex { int locked; };
struct device_node { unsigned id,refs; };
struct device { struct device_node *of_node;unsigned refs; };
struct regmap { int unused; };
static struct device_node nodes[7]={{0,7},{1,7},{2,7},{3,7},{4,7},{5,7},{6,7}};
/* encoder, provider, PMU, root, VI, VEPU, duplicate VEPU */
static struct device dev={&nodes[0],7};static struct regmap map;
static const char *scenario;static int pm_usage=7,module_refs,objects;
static unsigned reads,writes,pm_gets,pm_puts,barriers,delays;
static u64 now_ns;
static unsigned request=BIT(1)|BIT(6),ack=BIT(1)|BIT(6),bus_idle=BIT(1)|BIT(6),power;
static bool end_phase,healed;
static bool is(const char *s){return !strcmp(scenario,s);}
static bool fault(const char *s){return is(s)&&!healed;}
static void mutex_init(struct mutex *m){m->locked=0;}
static void mutex_lock(struct mutex *m){REQUIRE(!m->locked,"recursive mutex");m->locked=1;}
static void mutex_unlock(struct mutex *m){REQUIRE(m->locked,"foreign mutex unlock");m->locked=0;}
static void mutex_destroy(struct mutex *m){REQUIRE(!m->locked,"destroyed locked mutex");}
static void *kzalloc(size_t n,int flags){REQUIRE(flags==GFP_KERNEL,"allocation flags");if(is("alloc-error"))return NULL;++objects;return calloc(1,n);}
static void kfree(void *p){REQUIRE(p && objects>0,"foreign object free");--objects;free(p);}
static bool try_module_get(void *module){REQUIRE(module==THIS_MODULE,"module identity");if(is("module-error"))return false;++module_refs;return true;}
static void module_put(void *module){REQUIRE(module==THIS_MODULE && module_refs>0,"foreign module put");--module_refs;}
static struct device *get_device(struct device *d){REQUIRE(d==&dev,"device identity");++d->refs;return d;}
static void put_device(struct device *d){REQUIRE(d==&dev && d->refs>7,"foreign device put");--d->refs;}
static bool of_machine_is_compatible(const char *s){REQUIRE(!strcmp(s,"rockchip,rk3562"),"machine name");return !is("machine");}
static bool of_device_is_compatible(struct device_node *n,const char *s){
    if(n==&nodes[0]){REQUIRE(!strcmp(s,"pen,rk3562-rkvenc"),"private encoder identity");return !is("stock-device");}
    if(n==&nodes[1]){REQUIRE(!strcmp(s,"rockchip,rk3562-power-controller"),"provider identity");return !is("provider-compatible");}
    REQUIRE(n==&nodes[2],"unknown compatible node");
    if(!strcmp(s,"syscon"))return !is("not-syscon");
    REQUIRE(!strcmp(s,"rockchip,rk3562-pmu"),"PMU identity");return !is("pmu-compatible");
}
static bool of_device_is_available(struct device_node *n){return !((n==&nodes[0]&&is("encoder-disabled"))||(n==&nodes[1]&&is("provider-disabled"))||(n==&nodes[2]&&is("pmu-disabled"))||(n==&nodes[4]&&is("vi-disabled"))||(n==&nodes[5]&&is("vepu-disabled")));}
static void of_node_put(struct device_node *n){if(n){REQUIRE(n->refs>7,"foreign node put");--n->refs;}}
static struct device_node *of_node_get(struct device_node *n){if(n)++n->refs;return n;}
static struct device_node *of_parse_phandle(struct device_node *n,const char *s,int i){REQUIRE(n==&nodes[0]&&!strcmp(s,"power-domains")&&!i,"domain phandle");return is("provider-missing")?NULL:of_node_get(&nodes[1]);}
static struct device_node *of_get_parent(struct device_node *n){
    if(n==&nodes[1])return is("pmu-missing")?NULL:of_node_get(&nodes[2]);
    if(n==&nodes[2])return of_node_get(&nodes[3]);
    if(n==&nodes[0])return of_node_get(is("translated-encoder")?&nodes[4]:&nodes[3]);
    if(n==&nodes[3])return is("translated-pmu")?of_node_get(&nodes[4]):NULL;
    REQUIRE(false,"unexpected parent");return NULL;
}
static int of_property_count_elems_of_size(struct device_node *n,const char *s,int size){
    REQUIRE(size==4,"property element size");
    if(n==&nodes[0]&&!strcmp(s,"power-domains"))return is("domain-count")?3:2;
    REQUIRE(!strcmp(s,"reg"),"reg property");return n==&nodes[0]||n==&nodes[2]?4:1;
}
static int of_property_read_u32_index(struct device_node *n,const char *s,unsigned i,unsigned *v){REQUIRE(n==&nodes[0]&&!strcmp(s,"power-domains")&&i==1,"domain ID");*v=is("domain-id")?11:10;return is("domain-error")?-EIO:0;}
static int of_property_read_u32(struct device_node *n,const char *s,unsigned *v){
    if(n==&nodes[0]&&!strcmp(s,"rockchip,default-max-load")){*v=123;return 0;}
    if(!strcmp(s,"reg")){REQUIRE(n==&nodes[4]||n==&nodes[5]||n==&nodes[6],"PD reg node");*v=n==&nodes[4]?12:10;return 0;}
    if(!strcmp(s,"#power-domain-cells")){REQUIRE(n==&nodes[1],"domain cells node");*v=is("domain-cells")?2:1;}
    else if(!strcmp(s,"reg-io-width")){REQUIRE(n==&nodes[2],"IO width node");*v=is("reg-width")?2:4;}
    else if(!strcmp(s,"#address-cells"))*v=n==&nodes[3]?2:1;
    else {REQUIRE(!strcmp(s,"#size-cells"),"unknown scalar property");*v=n==&nodes[3]?2:0;}
    return is("scalar-error")?-EIO:0;
}
static void *of_find_property(struct device_node *n,const char *s,void *p){
    REQUIRE(n==&nodes[2]&&!p,"PMU format property");
    if(!strcmp(s,"big-endian"))return is("big-endian")?n:NULL;
    REQUIRE(!strcmp(s,"reg-io-width"),"unknown format property");return is("reg-width")||is("explicit-width")?n:NULL;
}
static int of_property_read_u32_array(struct device_node *n,const char *s,unsigned *v,unsigned count){
    REQUIRE(!strcmp(s,"reg")&&count==4&&(n==&nodes[0]||n==&nodes[2]),"register descriptor");
    unsigned r[4]={0,n==&nodes[0]?0xff360000:0xff258000,0,n==&nodes[0]?0x6000:0x1000};
    memcpy(v,r,sizeof(r));if(is("reg-address"))v[1]^=0x1000;if(is("reg-size"))v[3]=0x100;if(is("reg-high"))v[0]=1;
    return is("reg-error")?-EIO:0;
}
static struct device_node *of_get_next_available_child(struct device_node *p,struct device_node *previous){
    unsigned id=previous?previous->id:0;of_node_put(previous);
    if(p==&nodes[1])return !id&&!is("vi-missing")&&!is("vi-disabled")?of_node_get(&nodes[4]):NULL;
    REQUIRE(p==&nodes[4],"domain children parent");
    if(!id&&!is("vepu-missing")&&!is("vepu-disabled"))return of_node_get(&nodes[5]);
    if(id==5&&is("duplicate-vepu"))return of_node_get(&nodes[6]);
    return NULL;
}
static struct regmap *syscon_node_to_regmap(struct device_node *n){REQUIRE(n==&nodes[2],"syscon node");return is("map-error")?ERR_PTR(-EPROBE_DEFER):is("map-null")?NULL:&map;}
static int pm_runtime_get_if_in_use(struct device *d){REQUIRE(d==&dev,"conditional PM device");++pm_gets;if(fault("pm-error"))return -EINVAL;if(fault("pm-inactive"))return 0;++pm_usage;return 1;}
static void pm_runtime_put_noidle(struct device *d){REQUIRE(d==&dev&&pm_usage==8,"foreign PM lease return");--pm_usage;++pm_puts;}
static u64 ktime_get_ns(void){return now_ns;}
static void usleep_range(unsigned lo,unsigned hi){REQUIRE(lo==25&&hi==50,"poll delay");++delays;now_ns+=500000;}
static void mb(void){REQUIRE(writes>barriers,"barrier without posted command");++barriers;}
static int regmap_read(struct regmap *m,unsigned off,unsigned *v){
    REQUIRE(m==&map,"map identity");unsigned n=reads++;now_ns+=500;
    if(!strncmp(scenario,"pre-read-",9)&&n==(unsigned)atoi(scenario+9)&&!healed)return -EIO;
    if(fault("end-read-error")&&end_phase)return -EIO;
    if(fault("late-confirm")&&writes==1&&n==15)now_ns+=11000000;
    if(off==0x230)*v=power;
    else if(off==0x110)*v=request;
    else if(off==0x120)*v=ack;
    else {REQUIRE(off==0x128,"unexpected PMU read");*v=bus_idle;}
    if(is("sibling-change")&&n%2)*v^=BIT(0);
    if(fault("pre-change")&&n==4)*v|=BIT(3);
    return 0;
}
static int regmap_write(struct regmap *m,unsigned off,unsigned value){
    REQUIRE(m==&map&&off==0x110&&pm_usage==8,"write without owned PM lease");
    REQUIRE(value==(BIT(23)|BIT(7))||value==BIT(23),"write touched foreign request bits");++writes;
    bool enter=(value&BIT(7))!=0;
    if((enter&&fault("enter-write-before"))||(!enter&&fault("end-write-error")))return -EIO;
    if(enter)request|=BIT(7);else request&=~BIT(7);
    if(enter&&fault("enter-write-after"))return -EIO;
    if((enter&&fault("enter-timeout"))||(!enter&&fault("end-timeout")))return 0;
    if(enter&&fault("power-lost")){power|=BIT(3);return 0;}
    if(enter&&fault("ack-only")){ack|=BIT(7);return 0;}
    if(enter&&fault("idle-only")){bus_idle|=BIT(7);return 0;}
    if(enter&&fault("request-stuck")){request&=~BIT(7);ack|=BIT(7);bus_idle|=BIT(7);return 0;}
    ack=(ack&~BIT(7))|(request&BIT(7));bus_idle=(bus_idle&~BIT(7))|(request&BIT(7));return 0;
}

#include "../mpp-driver-patches/idle-helper/pen_mpp_idle.c"

static __attribute__((unused)) void references_returned(void){
    REQUIRE(!objects&&!module_refs&&dev.refs==7&&pm_usage==7,"resource reference imbalance");
    for(unsigned i=0;i<7;++i)REQUIRE(nodes[i].refs==7,"OF reference imbalance");
}
#ifndef PEN_MPP_IDLE_NO_MAIN
int main(int argc,char **argv){
    REQUIRE(argc==3,"arguments");scenario=argv[1];REQUIRE(!pen_mpp_idle_module_init(),"module init");
    struct pen_mpp_idle *ctx=pen_mpp_idle_get(&dev);int token=1,foreign=2;
    REQUIRE(IS_ERR(ctx)==!strcmp(argv[2],"reject"),"constructor admission differs from contract");
    if(IS_ERR(ctx)){
        REQUIRE(!reads&&!writes&&!pm_gets,"constructor touched hardware");references_returned();puts("PASS idle owner contract");return 0;
    }
    REQUIRE(!reads&&!writes&&module_refs==1&&dev.refs==8,"constructor ownership");
    REQUIRE(pen_mpp_idle_owned(ctx,&token)==0,"constructor adopted a request");
    REQUIRE(pen_mpp_idle_owned(NULL,&token)==-EINVAL&&pen_mpp_idle_owned(ctx,NULL)==-EINVAL,
        "invalid ownership query accepted");
    REQUIRE(!reads&&!writes&&!pm_gets,"ownership query touched hardware");
    if(is("duplicate-get")){struct pen_mpp_idle *other=pen_mpp_idle_get(&dev);REQUIRE(IS_ERR(other)&&PTR_ERR(other)==-EBUSY,"duplicate physical owner accepted");}
    if(is("parent-off"))power|=BIT(5);
    if(is("encoder-off"))power|=BIT(3);
    if(is("foreign-request"))request|=BIT(7);
    if(is("foreign-idle")){request|=BIT(7);ack|=BIT(7);bus_idle|=BIT(7);}
    int ret=pen_mpp_idle_begin(ctx,&token);
    bool prefailed=is("pm-error")||is("pm-inactive")||is("parent-off")||is("encoder-off")||is("foreign-request")||is("foreign-idle")||is("pre-change")||!strncmp(scenario,"pre-read-",9);
    bool posted_failed=is("enter-write-before")||is("enter-write-after")||is("enter-timeout")||is("power-lost")||is("ack-only")||is("idle-only")||is("request-stuck")||is("late-confirm");
    if(prefailed){REQUIRE(ret<0&&!writes&&pm_usage==7,"failed preflight adopted hardware/reference");}
    else{
        REQUIRE((posted_failed?ret<0:ret==0)&&pm_usage==8,"begin lease/commit status");
        int saved_error=ctx->error;
        REQUIRE(pen_mpp_idle_owned(ctx,&token)==1&&pen_mpp_idle_owned(ctx,&foreign)==-ESTALE,"owner query changed token identity");
        unsigned old_reads=reads,old_writes=writes;
        REQUIRE(pen_mpp_idle_begin(ctx,&foreign)<0&&reads==old_reads&&writes==old_writes,"duplicate begin changed owner");
        REQUIRE(pen_mpp_idle_end(ctx,&foreign)==-ESTALE&&reads==old_reads&&writes==old_writes,"stale owner returned lease");
        REQUIRE(ctx->error==saved_error,"stale caller overwrote current error");
        struct pen_mpp_idle *saved=ctx;REQUIRE(pen_mpp_idle_put(&ctx)==-EBUSY&&ctx==saved&&module_refs==1,"active/unknown owner freed");
        end_phase=true;
        if(is("end-read-error")||is("end-write-error")||is("end-timeout")){
            REQUIRE(pen_mpp_idle_end(ctx,&token)<0&&pm_usage==8,"failed end dropped PM owner");
        }
        /* Lease retry assumes caller-established quiescence, not real DMA proof. */
        healed=true;power=0;
        REQUIRE(!pen_mpp_idle_end(ctx,&token)&&pm_usage==7,"owned lease recovery failed");
        REQUIRE(!pen_mpp_idle_owned(ctx,&token),"completed lease still owned");
        REQUIRE(pen_mpp_idle_end(ctx,&token)==-EALREADY&&pm_usage==7,"duplicate end returned foreign PM use");
        if(is("repeat"))for(unsigned i=0;i<4;++i){REQUIRE(!pen_mpp_idle_begin(ctx,&token)&&pm_usage==8,"repeat begin");REQUIRE(!pen_mpp_idle_end(ctx,&token)&&pm_usage==7,"repeat end");}
    }
    REQUIRE(!pen_mpp_idle_put(&ctx)&&!ctx,"ready owner not returned");
    REQUIRE((request&~BIT(7))==(BIT(1)|BIT(6))&&now_ns<25000000&&writes==barriers,"foreign bits changed, barrier missing or polling unbounded");
    references_returned();pen_mpp_idle_module_exit();puts("PASS idle owner contract");return 0;
}
#endif
