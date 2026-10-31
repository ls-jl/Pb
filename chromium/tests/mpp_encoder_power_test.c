/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual MPP power/start/wait bodies; kernel providers/queues are boundaries. */
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define REQUIRE(c,m) do { if (!(c)) { fprintf(stderr,"CONTRACT: %s\n",m);exit(42); } } while (0)
#define BOUNDARY static __attribute__((unused))
#define IS_ERR_OR_NULL(p) (!(p)||(uintptr_t)(p)>=(uintptr_t)-4095)
#define READ_ONCE(x) (x)
#define WRITE_ONCE(x,v) ((x)=(v))
#define smp_rmb() ((void)0)
#define smp_mb__before_atomic() ((void)0)
#define container_of(p,t,m) ((t *)((char *)(p)-offsetof(t,m)))
#define mpp_debug_enter() ((void)0)
#define mpp_debug_leave() ((void)0)
#define mpp_debug_func(mask,...) do { if (0) fprintf(stderr,__VA_ARGS__); } while (0)
#define mpp_dbg_slice(...) do { if (0) fprintf(stderr,__VA_ARGS__); } while (0)
#define mpp_err(...) ((void)0)
#define dev_err(...) ((void)0)
#define __user
typedef uint32_t u32;
typedef int32_t s32;
typedef int64_t s64;
typedef int atomic_t;
struct device { int unused; };
struct clk { int slot,enables; };
struct mpp_clk_info { struct clk *clk; };
struct mpp_task;struct mpp_dev;struct mpp_session;struct mpp_task_msgs;
struct kthread_work { int unused; };
struct work_struct { int unused; };
struct delayed_work { struct work_struct work; };
#define to_delayed_work(p) container_of(p,struct delayed_work,work)
struct mpp_iommu_info { bool got_irq;int irq; };
struct mpp_taskqueue { struct mpp_task *pending,*running; };
struct mpp_service { u32 timing_en; };
struct mpp_request { void *data; };
struct mpp_task_msgs { struct mpp_request *poll_req; };
struct mpp_hw_ops { int (*clk_on)(struct mpp_dev *);int (*clk_off)(struct mpp_dev *);int (*set_grf)(struct mpp_dev *);int (*set_freq)(struct mpp_dev *,struct mpp_task *); };
struct mpp_dev_ops { struct mpp_task *(*prepare)(struct mpp_dev *,struct mpp_task *);int (*run)(struct mpp_dev *,struct mpp_task *);int (*result)(struct mpp_dev *,struct mpp_task *,struct mpp_task_msgs *);int (*finish)(struct mpp_dev *,struct mpp_task *); };
struct mpp_dev {
    struct device *dev;struct mpp_hw_ops *hw_ops;struct mpp_dev_ops *dev_ops;
    struct mpp_taskqueue *queue;struct mpp_service *srv;struct mpp_task *cur_task,*power_owner;
    atomic_t power_state,task_count,reset_request;int core_id,timing_check,irq;bool auto_freq_en;struct kthread_work work;
    struct mpp_iommu_info *iommu_info;void *grf_info,*reset_group;
};
struct mpp_session { struct mpp_dev *mpp;struct mpp_service *srv;int pid,index,pending_lock;atomic_t task_count;struct mpp_task *pending_list; };
struct mpp_task {
    struct mpp_session *session;struct mpp_dev *mpp;unsigned long state;
    atomic_t abort_request;int error,wait,ref,task_id;long on_run,on_create,on_finish;
    int pending_link,queue_link,mem_region_list,mem_count;
    struct delayed_work timeout_work;
};
struct rkvenc_dev { struct mpp_dev mpp;struct mpp_clk_info aclk_info,hclk_info,core_clk_info; };
struct rkvenc_task { struct mpp_task mpp_task;int task_split,task_split_done,slice_info,slice_rd_cnt; };
#define to_rkvenc_dev(p) ((struct rkvenc_dev *)(p))
#define to_rkvenc_task(p) ((struct rkvenc_task *)(p))
static const char *fault;static int error,slot,pm_usage=7,awake,reset_refs,iommu_active;
static int gets,pm_puts,noidle,enables,disables,runs,results,wakes,queue_pops,session_pops,timeouts;
static struct clk clocks[3]={{0,7},{1,7},{2,7}};
static struct mpp_taskqueue queue;
static struct mpp_service service;
static struct device device;
static struct mpp_iommu_info iommu={true,137};
static struct mpp_task *wait_target;
BOUNDARY bool is(const char *s){return !strcmp(fault,s)||(!strncmp(fault,"worker-",7)&&!strcmp(fault+7,s));}
BOUNDARY int atomic_cmpxchg(atomic_t *p,int old,int new){int n=*p;if(n==old)*p=new;return n;}
BOUNDARY int atomic_xchg(atomic_t *p,int value){int n=*p;*p=value;return n;}
BOUNDARY int atomic_read(atomic_t *p){return *p;}
BOUNDARY void atomic_inc(atomic_t *p){++*p;}
BOUNDARY void atomic_set(atomic_t *p,int value){*p=value;}
BOUNDARY void set_bit(unsigned bit,unsigned long *p){*p|=1UL<<bit;}
BOUNDARY bool test_bit(unsigned bit,const unsigned long *p){return (*p>>bit)&1;}
BOUNDARY bool test_and_set_bit(unsigned bit,unsigned long *p){bool v=test_bit(bit,p);set_bit(bit,p);return v;}
BOUNDARY int pm_runtime_get_sync(struct device *d){REQUIRE(d==&device,"PM device");++gets;++pm_usage;return is("pm-get")?error:is("pm-active")?1:0;}
BOUNDARY void pm_runtime_put_noidle(struct device *d){REQUIRE(d==&device && pm_usage>7,"foreign PM noidle");--pm_usage;++noidle;}
BOUNDARY int pm_runtime_put_sync_suspend(struct device *d){REQUIRE(d==&device && pm_usage>7,"foreign PM put");--pm_usage;++pm_puts;return is("pm-put")||is("clock-put")?error:0;}
BOUNDARY void pm_runtime_mark_last_busy(struct device *d){REQUIRE(d==&device,"mark busy");}
BOUNDARY int pm_runtime_put_autosuspend(struct device *d){return pm_runtime_put_sync_suspend(d);}
BOUNDARY void pm_stay_awake(struct device *d){REQUIRE(d==&device && !awake,"duplicate wake owner");++awake;}
BOUNDARY void pm_relax(struct device *d){REQUIRE(d==&device && awake==1,"foreign wake owner");--awake;}
BOUNDARY int clk_prepare_enable(struct clk *c){++enables;if((is("clock")||is("clock-put")) && c->slot==slot)return -EIO;++c->enables;return 0;}
BOUNDARY void clk_disable_unprepare(struct clk *c){REQUIRE(c && c->enables>7,"foreign clock lease");--c->enables;++disables;}
BOUNDARY struct mpp_task *mpp_taskqueue_get_pending_task(struct mpp_taskqueue *q){return q->pending;}
BOUNDARY struct mpp_task *mpp_taskqueue_get_running_task(struct mpp_taskqueue *q){return q->running;}
BOUNDARY bool mpp_taskqueue_is_running(struct mpp_taskqueue *q){return q->running!=NULL;}
BOUNDARY int mpp_taskqueue_pending_to_run(struct mpp_taskqueue *q,struct mpp_task *t){REQUIRE(q->pending==t && !q->running,"queue transition");q->pending=NULL;q->running=t;return 0;}
BOUNDARY int mpp_taskqueue_pop_running(struct mpp_taskqueue *q,struct mpp_task *t){REQUIRE(q->running==t && t->ref>7,"foreign queue lease");q->running=NULL;--t->ref;++queue_pops;return 0;}
BOUNDARY void mpp_taskqueue_pop_pending(struct mpp_taskqueue *q,struct mpp_task *t){REQUIRE(q->pending==t,"pending owner");q->pending=NULL;--t->ref;}
BOUNDARY void mpp_session_cleanup_detach(struct mpp_taskqueue *q,struct kthread_work *w){REQUIRE(q==&queue && w,"worker cleanup");}
BOUNDARY struct mpp_dev *mpp_get_task_used_device(struct mpp_task *t,struct mpp_session *s){return t->mpp?t->mpp:s->mpp;}
BOUNDARY long ktime_get(void){return 100;}
BOUNDARY long ktime_us_delta(long a,long b){return a-b;}
BOUNDARY void mpp_task_dump_timing(struct mpp_task *t,long n){(void)t;(void)n;}
BOUNDARY int mpp_dev_reset(struct mpp_dev *m,...){m->reset_request=0;return is("timeout-reset-fail")||is("finish-reset-fail")?error:0;}
BOUNDARY void disable_irq(int irq){REQUIRE(irq==136||irq==137,"IRQ boundary");}
BOUNDARY void enable_irq(int irq){REQUIRE(irq==136||irq==137,"IRQ boundary");}
BOUNDARY void mpp_taskqueue_trigger_work(struct mpp_dev *m){REQUIRE(m->queue==&queue,"queue trigger");}
BOUNDARY const char *dev_name(struct device *d){REQUIRE(d==&device,"device name");return "private-encoder";}
BOUNDARY int mpp_set_grf(void *g){(void)g;return is("grf-fallback")?error:0;}
BOUNDARY int mpp_iommu_attach(void *i){(void)i;return is("attach")?error:0;}
BOUNDARY int mpp_iommu_dev_activate(void *i,struct mpp_dev *m){(void)i;(void)m;if(is("activate"))return error;REQUIRE(!iommu_active,"foreign IOMMU activation");iommu_active=1;return 0;}
BOUNDARY int mpp_iommu_dev_deactivate(void *i,struct mpp_dev *m){(void)i;(void)m;REQUIRE(iommu_active==1,"foreign IOMMU deactivation");iommu_active=0;return 0;}
BOUNDARY int mpp_reset_down_read(void *r){(void)r;REQUIRE(!reset_refs,"duplicate reset read owner");++reset_refs;return 0;}
BOUNDARY int mpp_reset_up_read(void *r){(void)r;REQUIRE(reset_refs==1,"foreign reset read owner");--reset_refs;return 0;}
BOUNDARY void wake_up(int *w){REQUIRE(w,"waiter");++wakes;}
BOUNDARY unsigned msecs_to_jiffies(unsigned n){return n;}
BOUNDARY struct mpp_task *mpp_session_get_pending_task(struct mpp_session *s){return s->pending_list;}
BOUNDARY void mpp_session_pop_pending(struct mpp_session *s,struct mpp_task *t){REQUIRE(s->pending_list==t && t->ref>7,"foreign session lease");s->pending_list=NULL;--t->ref;++session_pops;}
BOUNDARY int kref_read(int *r){return *r;}
BOUNDARY void mutex_lock(int *m){(void)m;}
BOUNDARY void mutex_unlock(int *m){(void)m;}
#define list_first_entry_or_null(p,t,m) (*(p))
#define INIT_LIST_HEAD(p) (*(p)=0)
BOUNDARY void wait_signal(void);
#define wait_event_timeout(w,c,t) ((void)(w),(void)(t),(c)?1:(wait_signal(),(c)?1:0))
#define cmpxchg(p,old,new) ({ __auto_type value=*(p);if(value==(old))*(p)=(new);value; })
#define copy_from_user(d,s,n) (memcpy((d),(s),(n)),0)
#define put_user(v,p) (*(p)=(v),0)
#define kfifo_out(q,p,n) ((void)(q),(void)(p),(void)(n),0)
#define MPP_WAIT_TIMEOUT_DELAY 2000
#define RKVENC2_WAIT_TIMEOUT_DELAY 2000
#define RKVENC2_WORK_TIMEOUT_DELAY 200

#include "mpp_power_types.inc"
BOUNDARY void wait_signal(void){if(!strncmp(fault,"wait-late",9)){wait_target->error=error;set_bit(TASK_STATE_DONE,&wait_target->state);}}
BOUNDARY void rkvenc2_task_pop_pending(struct mpp_task *t){mpp_session_pop_pending(t->session,t);}
BOUNDARY void rkvenc2_task_timeout_process(struct mpp_session *s,struct mpp_task *t){++timeouts;mpp_session_pop_pending(s,t);}
#include "mpp_power_functions.inc"
BOUNDARY int power_on(struct mpp_dev *m,struct mpp_task *t){
#if PEN_TASK_POWER_API
    return mpp_power_on(m,t);
#else
    (void)t;return mpp_power_on(m);
#endif
}
BOUNDARY int power_off(struct mpp_dev *m,struct mpp_task *t){
#if PEN_TASK_POWER_API
    return mpp_power_off(m,t);
#else
    (void)t;return mpp_power_off(m);
#endif
}
BOUNDARY int clock_off(struct mpp_dev *m){return is("run-and-clock-off")||is("timeout-clock-off")?error:rkvenc_clk_off(m);}
BOUNDARY int set_grf(struct mpp_dev *m){(void)m;return is("grf")?error:0;}
BOUNDARY int set_freq(struct mpp_dev *m,struct mpp_task *t){(void)m;(void)t;return is("frequency")?error:0;}
BOUNDARY int run(struct mpp_dev *m,struct mpp_task *t){
    REQUIRE(pm_usage==8 && awake==1 && reset_refs==1 && iommu_active==1,"run without owned prerequisites");
    for(unsigned i=0;i<3;++i)REQUIRE(clocks[i].enables==8,"run with missing clock");
    ++runs;if(is("run")||is("run-and-clock-off"))return error;m->cur_task=t;set_bit(TASK_STATE_START,&t->state);return is("run-started-error")?error:0;
}
BOUNDARY int result(struct mpp_dev *m,struct mpp_task *t,struct mpp_task_msgs *msgs){(void)m;(void)t;(void)msgs;++results;return 0;}
BOUNDARY int finish(struct mpp_dev *m,struct mpp_task *t){(void)m;(void)t;return is("finish-error")?error:0;}
BOUNDARY void balanced(void){REQUIRE(pm_usage==7 && !awake && !reset_refs && !iommu_active,"leaked prerequisite");for(unsigned i=0;i<3;++i)REQUIRE(clocks[i].enables==7,"clock reference imbalance");}

int main(int argc,char **argv){
    REQUIRE(argc==4,"arguments");fault=argv[1];slot=atoi(argv[2]);error=atoi(argv[3]);
    REQUIRE(slot>=0 && slot<3,"clock slot");
    struct mpp_hw_ops hw={rkvenc_clk_on,clock_off,set_grf,set_freq};
    struct mpp_dev_ops ops={.run=run,.result=result,.finish=finish};
    struct rkvenc_dev enc={.mpp={.dev=&device,.hw_ops=&hw,.dev_ops=&ops,.queue=&queue,.srv=&service,.auto_freq_en=true,.iommu_info=&iommu,.irq=136},
        .aclk_info={&clocks[0]},.hclk_info={&clocks[1]},.core_clk_info={&clocks[2]}};
    struct mpp_dev *m=&enc.mpp;struct mpp_session session={.mpp=m,.srv=&service};
    struct rkvenc_task enc_task={.mpp_task={.session=&session,.ref=9}};
    struct mpp_task *task=&enc_task.mpp_task,foreign={0};wait_target=task;
    struct mpp_task_msgs msgs={0};
    bool worker_case=!strncmp(fault,"worker-",7);
    if(is("reuse-init")){
        task->state=~0UL;task->error=-EIO;task->mem_count=7;
        REQUIRE(!mpp_task_init(&session,task) && !task->state && !task->error && !task->mem_count,"reused task retained terminal error");
    }else if(!strncmp(fault,"wait-",5)){
        bool late=!strncmp(fault,"wait-late",9),active=is("wait-active-error");
        task->error=late?0:error;if(!late && !active)set_bit(TASK_STATE_DONE,&task->state);task->ref=8;session.pending_list=task;
        enc_task.task_split=active||strstr(fault,"slice")||strstr(fault,"poll");
        struct rkvenc_poll_slice_cfg cfg={.count_max=1};struct mpp_request req={&cfg};
        if(strstr(fault,"poll"))msgs.poll_req=&req;
        int ret=strstr(fault,"default")?mpp_wait_result_default(&session,&msgs):rkvenc2_wait_result(&session,&msgs);
        if(active)REQUIRE(!ret && timeouts==1 && !results,"nonterminal error released active task");
        else REQUIRE(ret==error && !results && !timeouts,"failed task became result/timeout");
        REQUIRE(task->ref==7 && session_pops==1,"wait reference imbalance");
    }else if(!worker_case && is("owner-reuse")){
        REQUIRE(!power_on(m,task) && !power_off(m,task) && !power_on(m,&foreign),"owner handoff failed");
        int n=disables;REQUIRE(power_off(m,task)==-ESTALE && disables==n && pm_usage==8,"previous task consumed new generation lease");
        REQUIRE(!power_off(m,&foreign),"new owner release failed");
    }else if(!worker_case && (is("duplicate")||is("foreign")||is("pm-put")||is("pm-active")||is("normal"))){
        REQUIRE(!power_on(m,task),"valid activation failed");
        if(is("duplicate")){int n=gets;REQUIRE(power_on(m,task)==-EBUSY && gets==n,"duplicate activation acquired foreign lease");}
        if(is("foreign")){int n=disables;REQUIRE(power_off(m,&foreign)==-ESTALE && disables==n && pm_usage==8,"stale task returned current lease");}
        int ret=power_off(m,task);REQUIRE(ret==(is("pm-put")?error:0),"power-off lost provider error");
        REQUIRE(m->power_owner==NULL,"retained completed owner");
        if(is("pm-put")){int n=gets;REQUIRE(power_on(m,task)==-EIO && gets==n,"failed cleanup reused device");}
        if(is("duplicate")){int n=disables;REQUIRE(power_off(m,task)==-EALREADY && disables==n,"duplicate off returned foreign lease");}
    }else if(!worker_case && (is("pm-get")||is("clock")||is("clock-put"))){
        int expected=is("pm-get")?error:-EIO;REQUIRE(power_on(m,task)==expected,"activation swallowed failure");
        REQUIRE(!awake && !m->power_owner,"failed activation published owner");
        if(is("pm-get"))REQUIRE(noidle==1 && !enables && !pm_puts,"failed PM advanced clocks");
        else REQUIRE(enables==slot+1 && disables==slot && pm_puts==1,"partial clock lease was not returned");
        if(is("clock-put")){int n=gets;REQUIRE(power_on(m,task)==-EIO && gets==n,"failed unwind reopened provider");}
    }else if(is("run-and-clock-off")){
        queue.pending=task;session.pending_list=task;mpp_task_worker_default(&m->work);
        REQUIRE(test_bit(TASK_STATE_DONE,&task->state) && task->error==error && wakes==1,"cleanup fault lost terminal error");
        REQUIRE(queue.running==task && !queue_pops && task->ref==9 && m->power_owner==task,"unknown clock retirement freed queue/PM owner");
        REQUIRE(pm_usage==8 && awake==1 && !reset_refs && !iommu_active,"cleanup quarantine accounting");
        for(unsigned i=0;i<3;++i)REQUIRE(clocks[i].enables==8,"quarantine returned unknown clock");
        REQUIRE(power_on(m,&foreign)==-EIO,"quarantine accepted a new task");
        REQUIRE(mpp_wait_result_default(&session,&msgs)==error && task->ref==8 && queue.running==task,"GET freed quarantined task");
        /* Deliberately retained, not a cleanup/recovery or unload pass. */
        puts("PASS task power/start/wait contract");return 0;
    }else if(is("timeout-normal")||is("timeout-reset-fail")||is("timeout-clock-off")||is("finish-reset-fail")){
        queue.pending=task;session.pending_list=task;mpp_task_worker_default(&m->work);
        if(is("finish-reset-fail")){
            m->cur_task=NULL;m->reset_request=1;mpp_iommu_dev_deactivate(m->iommu_info,m);
            REQUIRE(!mpp_task_finish(&session,task),"finish entry");
        }else mpp_task_timeout_work(&task->timeout_work.work);
        bool retained=!is("timeout-normal");
        int expected=is("timeout-reset-fail")||is("finish-reset-fail")?error:-ETIMEDOUT;
        REQUIRE(test_bit(TASK_STATE_DONE,&task->state) && task->error==expected && wakes==1,"timeout/reset lost terminal failure");
        REQUIRE(queue.running==(retained?task:NULL) && queue_pops==!retained,"timeout freed unknown retirement");
        if(is("timeout-normal"))REQUIRE(!m->cur_task,"timeout retained freed task pointer");
        REQUIRE(mpp_wait_result_default(&session,&msgs)==expected && !results && task->ref==(retained?8:7),"timeout GET ownership");
        if(retained){
            REQUIRE(m->power_owner==task && pm_usage==8 && awake==1,"failed retirement lost physical lease");
            REQUIRE(power_on(m,&foreign)==-EIO,"retained owner accepted new work");
            puts("PASS task power/start/wait contract");return 0;
        }
    }else if(is("worker-normal")||is("run-started-error")||is("finish-error")){
        queue.pending=task;session.pending_list=task;mpp_task_worker_default(&m->work);
        REQUIRE(queue.running==task && !test_bit(TASK_STATE_DONE,&task->state) && pm_usage==8 && awake==1,"started task was retired before hardware completion");
        REQUIRE(!is("run-started-error")||task->error==error,"started callback failure lost");
        /* Explicit hardware-completion boundary, not a physical DMA/IRQ test. */
        mpp_iommu_dev_deactivate(m->iommu_info,m);
        m->cur_task=NULL;
        REQUIRE(!mpp_task_finish(&session,task),"normal finish entry");
        REQUIRE(!queue.running && queue_pops==1 && task->ref==8,"completion queue reference");
        int expected=is("worker-normal")?0:error;
        REQUIRE(mpp_wait_result_default(&session,&msgs)==expected && results==!expected && task->ref==7,"finish lost terminal error");
    }else{
        queue.pending=task;session.pending_list=task;
        if(is("no-run"))ops.run=NULL;
        if(is("grf-fallback"))hw.set_grf=NULL;
        mpp_task_worker_default(&m->work);
        int expected=is("no-run")?-EOPNOTSUPP:error;
        REQUIRE(test_bit(TASK_STATE_DONE,&task->state) && task->error==expected && wakes==1,"start failure did not publish one terminal error");
        REQUIRE(!queue.running && !queue.pending && queue_pops==1 && task->ref==8,"failed start retained or over-returned queue lease");
        REQUIRE(!m->cur_task,"failed start published hardware task");
        REQUIRE(mpp_wait_result_default(&session,&msgs)==expected && !results && task->ref==7,"wait lost worker error");
    }
    balanced();REQUIRE(!m->power_owner,"retained power owner");puts("PASS task power/start/wait contract");return 0;
}
