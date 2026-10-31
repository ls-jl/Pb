/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual reset/rate functions; kernel, MMIO and provider boundaries are spies. */
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define REQUIRE(c,m) do { if (!(c)) {fprintf(stderr,"CONTRACT: %s\n",m);exit(42);} } while (0)
#define BOUNDARY static __attribute__((unused))
#define READ_ONCE(x) (x)
#define IS_ERR_OR_NULL(p) (!(p)||(uintptr_t)(p)>=(uintptr_t)-4095)
#define BIT(n) (1UL<<(n))
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
#define MHZ 1000000UL
#define MPP_REDUCE_RATE_HZ (50*MHZ)
#define IS_ENABLED(x) 0
#define mpp_debug_enter() ((void)0)
#define mpp_debug_leave() ((void)0)
#define mpp_err(...) ((void)0)
#define dev_err(...) ((void)0)
#define dev_info(...) ((void)0)
#define mpp_dbg_core(...) do { if (0) fprintf(stderr,__VA_ARGS__); } while (0)
#define mpp_debug(mask,...) do { if (0) fprintf(stderr,__VA_ARGS__); } while (0)
#define mpp_debug_unlikely(mask) 0
#define IRQ_HANDLED 1
typedef uint32_t u32;
typedef int atomic_t;
struct clk { int slot;unsigned long rate; };
struct device_node { int unused; };
struct device { struct device_node *of_node; };
struct property { int unused; };
struct reset_control { int slot;bool asserted; };
#include "mpp_backend_types.inc"
struct mpp_dev;
struct mpp_session { int unused; };
struct mpp_task { struct mpp_dev *mpp;struct mpp_session *session; };
struct rkvenc_task { struct mpp_task mpp_task;enum MPP_CLOCK_MODE clk_mode;u32 irq_status; };
struct mpp_dev;
struct mpp_hw_ops {
    int (*init)(struct mpp_dev *),(*exit)(struct mpp_dev *),(*clk_on)(struct mpp_dev *),(*clk_off)(struct mpp_dev *);
    int (*get_freq)(struct mpp_dev *,struct mpp_task *),(*set_freq)(struct mpp_dev *,struct mpp_task *);
    int (*reduce_freq)(struct mpp_dev *),(*reset)(struct mpp_dev *),(*set_grf)(struct mpp_dev *);
    void (*reset_done)(struct mpp_dev *);
};
struct mpp_taskqueue { unsigned long core_idle; };
struct mpp_grf_info { void *grf;u32 offset,val; };
struct mpp_iommu_info { bool av1d_iommu; };
struct mpp_dev {
    struct device *dev;struct mpp_hw_ops *hw_ops;struct mpp_taskqueue *queue;int core_id;
    bool skip_idle,auto_freq_en;atomic_t power_state,reset_request;struct mpp_task *power_owner;
    struct mpp_task *cur_task;u32 irq_status;
    struct mpp_grf_info *grf_info;struct mpp_iommu_info *iommu_info;void *reset_group,*reg_base;
};
struct rkvenc_hw_info { unsigned int_mask_base,int_sta_base,int_clr_base,enc_clr_base,err_mask; };
struct rkvenc_ccu { struct {u32 val;} dchs[4]; };
struct rkvenc_dev {
    struct mpp_dev mpp;struct rkvenc_hw_info *hw_info;
    struct mpp_clk_info aclk_info,hclk_info,core_clk_info;
    struct reset_control *rst_a,*rst_h,*rst_core;
    struct pen_mpp_idle *idle_owner;bool reset_idle_owned;struct rkvenc_ccu *ccu;
};
#define to_rkvenc_dev(p) ((struct rkvenc_dev *)(p))
#define to_rkvenc_task(p) ((struct rkvenc_task *)(p))
static const char *fault;static int slot,error;
static unsigned properties,sets,grfs,polls,writes,asserts,deasserts,enters,leaves,disables,enables;
static int iommu_lock,reset_lock;static bool idle_owned;
static struct rkvenc_dev *current;
static struct property property;
static struct clk clocks[3]={{0,297000000},{1,297000000},{2,297000000}};
static struct reset_control resets[3]={{0,false},{1,false},{2,false}};
BOUNDARY bool is(const char *name){return !strcmp(fault,name);}
BOUNDARY void set_bit(unsigned bit,unsigned long *word){REQUIRE(bit<4,"invalid core bit");*word|=BIT(bit);}
BOUNDARY void clear_bit(unsigned bit,unsigned long *word){REQUIRE(bit<4,"invalid core bit");*word&=~BIT(bit);}
BOUNDARY int atomic_read(atomic_t *p){return *p;}
BOUNDARY int atomic_read_acquire(atomic_t *p){return *p;}
BOUNDARY void atomic_set(atomic_t *p,int value){*p=value;}
BOUNDARY void atomic_inc(atomic_t *p){++*p;}
BOUNDARY struct property *of_find_property(struct device_node *node,const char *name,int *length){
    REQUIRE(node && !length,"policy lookup");unsigned bit=!strcmp(name,"operating-points-v2")?0:!strcmp(name,"venc-supply")?1:2;
    REQUIRE(bit!=2||!strcmp(name,"mem-supply"),"unknown policy metadata");return properties&BIT(bit)?&property:NULL;
}
BOUNDARY int clk_set_rate(struct clk *clk,unsigned long value){
    REQUIRE(!IS_ERR_OR_NULL(clk) && value,"invalid rate provider");++sets;
    if((is("rate-direct-fail")||is("rate-pair-fail")) && clk->slot==slot)return error;
    clk->rate=value;return 0;
}
BOUNDARY unsigned long clk_get_rate(struct clk *clk){return is("rate-zero")?0:clk->rate;}
BOUNDARY int regmap_write(void *map,unsigned offset,unsigned value){REQUIRE(map && offset==4 && value==8,"GRF metadata");++grfs;return is("reset-grf")?error:0;}
BOUNDARY int rockchip_pmu_idle_request(struct device *dev,bool idle){
    REQUIRE(dev && iommu_lock==1 && reset_lock==1,"idle outside reset lease");
    if(idle){++enters;idle_owned=true;return is("reset-idle-enter")?error:0;}
    ++leaves;if(is("reset-idle-exit"))return error;idle_owned=false;return 0;
}
/* Explicit API boundary for backend-only tests; the integration fixture
 * executes the real helper without this returned-error provider spy. */
BOUNDARY int pen_mpp_idle_begin(struct pen_mpp_idle *owner,const void *task){
    REQUIRE(owner && task==current->mpp.power_owner,"idle boundary owner");
    return rockchip_pmu_idle_request(current->mpp.dev,true);
}
BOUNDARY int pen_mpp_idle_end(struct pen_mpp_idle *owner,const void *task){
    REQUIRE(owner && task==current->mpp.power_owner,"idle boundary owner");
    return rockchip_pmu_idle_request(current->mpp.dev,false);
}
BOUNDARY int pen_mpp_idle_owned(struct pen_mpp_idle *owner,const void *task){
    REQUIRE(owner && task==current->mpp.power_owner,"idle boundary query");return idle_owned;
}
BOUNDARY int reset_control_assert(struct reset_control *rst){
    REQUIRE(!IS_ERR_OR_NULL(rst) && idle_owned,"assert without idle request");++asserts;
    if(is("reset-assert") && rst->slot==slot)return error;
    rst->asserted=true;return 0;
}
BOUNDARY int reset_control_deassert(struct reset_control *rst){
    REQUIRE(!IS_ERR_OR_NULL(rst) && idle_owned,"deassert without idle request");++deasserts;
    if(is("reset-deassert") && rst->slot==slot)return error;
    rst->asserted=false;return 0;
}
BOUNDARY void udelay(unsigned n){REQUIRE(n==5,"reset delay");}
BOUNDARY void mpp_write(struct mpp_dev *m,unsigned offset,unsigned value){
    (void)value;REQUIRE(m==&current->mpp && m->power_state==MPP_POWER_ON,"unpowered reset MMIO");
    REQUIRE(offset<=12 && !(offset%4),"invalid reset register");++writes;
}
BOUNDARY u32 poll_status(void){++polls;return is("reset-soft")||is("reset-refresh-disable")||is("reset-refresh-enable")?RKVENC_SCLR_DONE_STA:0;}
#define readl_relaxed_poll_timeout(address,value,condition,delay,timeout) \
    ((void)(address),(void)(delay),(void)(timeout),(value)=poll_status(),(condition)?0:-ETIMEDOUT)
BOUNDARY void mpp_iommu_down_write(struct mpp_iommu_info *i){REQUIRE(i && !iommu_lock,"IOMMU write lease");++iommu_lock;}
BOUNDARY void mpp_iommu_up_write(struct mpp_iommu_info *i){REQUIRE(i && iommu_lock==1,"foreign IOMMU unlock");--iommu_lock;}
BOUNDARY void mpp_reset_down_write(void *group){(void)group;REQUIRE(iommu_lock==1 && !reset_lock,"reset lock order");++reset_lock;}
BOUNDARY void mpp_reset_up_write(void *group){(void)group;REQUIRE(reset_lock==1,"foreign reset unlock");--reset_lock;}
BOUNDARY int rockchip_iommu_disable(struct device *dev){
    REQUIRE(dev && iommu_lock==1 && reset_lock==1,"refresh without leases");
    REQUIRE(!(current->mpp.queue->core_idle&1),"available before IOMMU refresh");++disables;return is("reset-refresh-disable")?error:0;
}
BOUNDARY int rockchip_iommu_enable(struct device *dev){REQUIRE(dev && disables==1,"IOMMU enable order");++enables;return is("reset-refresh-enable")?error:0;}
BOUNDARY int mpp_av1_iommu_disable(struct device *d){(void)d;return -EOPNOTSUPP;}
BOUNDARY int mpp_av1_iommu_enable(struct device *d){(void)d;return -EOPNOTSUPP;}
BOUNDARY int mpp_time_diff(struct mpp_task *t){REQUIRE(t,"ISR task");return 0;}
BOUNDARY const char *dev_name(struct device *d){REQUIRE(d,"device name");return "private-encoder";}
BOUNDARY void mpp_task_dump_hw_reg(struct mpp_dev *m){(void)m;}
BOUNDARY void rkvenc2_update_dchs(struct rkvenc_dev *e,struct rkvenc_task *t){REQUIRE(e && t && !e->ccu,"non-CCU ISR boundary");}
BOUNDARY int mpp_task_finish(struct mpp_session *s,struct mpp_task *t){
    (void)s;REQUIRE(t && !current->mpp.cur_task,"ISR current-task retirement");
    current->mpp.power_owner=is("isr-retain")?t:NULL;
    current->mpp.power_state=is("isr-success")?MPP_POWER_OFF:MPP_POWER_FAILED;
    return 0;
}
#define rkvenc_init NULL
#define rkvenc_exit NULL
#define rkvenc_clk_on NULL
#define rkvenc_clk_off NULL
#include "mpp_backend_functions.inc"

BOUNDARY int common_reset(struct mpp_dev *m,struct mpp_task *task){
#if PEN_RESET_TASK_API
    return mpp_dev_reset(m,task);
#else
    (void)task;return mpp_dev_reset(m);
#endif
}
BOUNDARY int reduce(struct mpp_dev *m){(void)m;return error;}

int main(int argc,char **argv){
    REQUIRE(argc==4,"arguments");fault=argv[1];slot=atoi(argv[2]);error=atoi(argv[3]);REQUIRE(slot>=0 && slot<3,"slot");
    struct device_node node={0};struct device dev={&node};struct mpp_taskqueue queue={.core_idle=8};
    struct rkvenc_hw_info hw={.int_mask_base=0,.int_sta_base=4,.int_clr_base=8,.enc_clr_base=12};struct rkvenc_ccu ccu={.dchs={{99},{88},{77},{66}}};
    struct mpp_task task={0},other={0};struct mpp_grf_info grf={(void *)1,4,8};struct mpp_iommu_info iommu={0};u32 regs[4]={0};
    struct mpp_hw_ops ops=rkvenc_hw_ops;
    struct rkvenc_dev enc={.idle_owner=(struct pen_mpp_idle *)1,.mpp={.dev=&dev,.hw_ops=&ops,.queue=&queue,.core_id=0,.auto_freq_en=true,
        .power_state=MPP_POWER_ON,.power_owner=&task,.reset_request=7,.grf_info=&grf,.iommu_info=&iommu,.reg_base=regs},
        .hw_info=&hw,.rst_a=&resets[0],.rst_h=&resets[1],.rst_core=&resets[2],.ccu=&ccu};current=&enc;
    struct mpp_clk_info *infos[3]={&enc.aclk_info,&enc.hclk_info,&enc.core_clk_info};
    for(int i=0;i<3;++i)*infos[i]=(struct mpp_clk_info){.clk=&clocks[i],.normal_rate_hz=198000000,.default_rate_hz=600000000,.used_rate_hz=11,.real_rate_hz=13};
    if(!strncmp(fault,"isr-",4)){
        struct rkvenc_task rt={.mpp_task={.mpp=&enc.mpp}};enc.ccu=NULL;enc.mpp.cur_task=&rt.mpp_task;enc.mpp.power_owner=&rt.mpp_task;
        REQUIRE(rkvenc_isr(&enc.mpp)==IRQ_HANDLED,"ISR result");
        REQUIRE(queue.core_idle==(is("isr-success")?9UL:8UL),"ISR published failed retirement as available");
    }else if(!strncmp(fault,"rate-",5)){
        properties=is("rate-fixed")?0:3;struct rkvenc_task rt={.clk_mode=CLK_MODE_NORMAL};
        int result;
        if(is("rate-pair-fail")||is("rate-fixed")||is("rate-pair"))result=ops.set_freq(&enc.mpp,&rt.mpp_task);
        else result=mpp_clk_set_rate(infos[slot],CLK_MODE_NORMAL);
        int expected=is("rate-direct-fail")||is("rate-pair-fail")?error:is("rate-zero")?-EIO:0;
        REQUIRE(result==expected,"rate provider failure became success");
        if(is("rate-fixed"))REQUIRE(!sets && infos[0]->used_rate_hz==11 && infos[2]->used_rate_hz==11,"fixed profile changed system-assigned clocks");
        if(is("rate-direct-fail")||is("rate-pair-fail")||is("rate-zero"))REQUIRE(infos[slot]->used_rate_hz==11 && infos[slot]->real_rate_hz==13,"failed rate published metadata");
        else if(!is("rate-fixed"))REQUIRE(infos[slot]->used_rate_hz==198000000 && infos[slot]->real_rate_hz==198000000,"successful rate metadata");
    }else{
        if(is("reset-unpowered"))enc.mpp.power_state=MPP_POWER_OFF;
        if(is("reset-foreign"))enc.mpp.power_owner=&other;
        if(is("reset-no-op"))ops.reset=NULL;
        if(is("reset-no-done"))ops.reset_done=NULL;
        if(is("reset-no-iommu"))enc.mpp.iommu_info=NULL;
        if(is("reset-skip"))enc.mpp.skip_idle=true;
        if(is("reset-bad-core"))enc.mpp.core_id=4;
        if(is("reset-reduce"))ops.reduce_freq=reduce;
        if(is("reset-missing-reset"))enc.rst_h=NULL;
        if(is("reset-latched")){enc.reset_idle_owned=true;idle_owned=true;}
        if(is("reset-latched-only"))enc.reset_idle_owned=true;
        int result=common_reset(&enc.mpp,&task);
        int expected=is("reset-soft")||is("reset-hard")?0:
            is("reset-unpowered")?-EHOSTDOWN:is("reset-foreign")?-ESTALE:
            is("reset-no-op")||is("reset-no-done")||is("reset-skip")?-EOPNOTSUPP:
            is("reset-no-iommu")||is("reset-bad-core")?-EINVAL:is("reset-missing-reset")?-ETIMEDOUT:
            is("reset-latched")||is("reset-latched-only")?-EIO:error;
        REQUIRE(result==expected,"reset failure became success/wrong errno");
        REQUIRE(!iommu_lock && !reset_lock,"reset returned with writer lease");
        if(!expected){REQUIRE(queue.core_idle==9 && !enc.mpp.reset_request && !ccu.dchs[0].val,"reset success not finalized");}
        else REQUIRE(queue.core_idle==8 && enc.mpp.reset_request==7 && ccu.dchs[0].val==99,"failed reset published availability");
        REQUIRE(ccu.dchs[1].val==88,"foreign core changed");
        if(is("reset-assert"))REQUIRE(asserts==3 && !deasserts && !leaves,"partial assertion resumed hardware");
        if(is("reset-deassert"))REQUIRE(asserts==3 && deasserts==(unsigned)slot+1 && !leaves,"partial deassertion resumed bus");
        if(is("reset-idle-enter"))REQUIRE(enters==1 && !asserts && !leaves,"failed idle advanced reset");
        if(is("reset-assert")||is("reset-deassert")||is("reset-idle-enter")||is("reset-idle-exit")||is("reset-latched"))REQUIRE(enc.reset_idle_owned && idle_owned,"unknown idle request was discarded");
        else if(is("reset-latched-only"))REQUIRE(enc.reset_idle_owned && !idle_owned,"retained client error was discarded");
        else REQUIRE(!enc.reset_idle_owned && !idle_owned,"successful/no-reset path retained idle");
        if(is("reset-unpowered")||is("reset-foreign")||is("reset-no-op")||is("reset-no-done")||is("reset-no-iommu")||is("reset-bad-core")||is("reset-grf")||is("reset-reduce")||is("reset-latched")||is("reset-latched-only"))REQUIRE(!writes && !polls,"failed prerequisite touched reset MMIO");
    }
    puts("PASS reset/rate backend contract");return 0;
}
