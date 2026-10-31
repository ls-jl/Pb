/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual adaptor and reset methods; kernel timer/work/PM boundaries below. */
#include <assert.h>
#include <errno.h>
#include <limits.h>
#include <pthread.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef uint64_t u64;
typedef uint32_t u32;
typedef uint64_t ktime_t;
#define U64_MAX UINT64_MAX
#define MIN(a,b) ((a)<(b)?(a):(b))
#define MAX(a,b) ((a)>(b)?(a):(b))
#define DUMP_INTERVAL_MIN_NS 5
#define HRTIMER_MODE_REL 0
#define KBASE_RESET_GPU_FAILED 5
static bool warn_on(bool value) { return value; }
#define WARN_ON(x) warn_on(x)
#define dev_err(...) ((void)0)
#define atomic_read(p) (*(p))
#define container_of(p,t,m) ((t *)((char *)(p)-offsetof(t,m)))
struct list_head { struct list_head *next,*prev; };
static void init_list(struct list_head *h) { h->next=h->prev=h; }
static void add_list(struct list_head *n,struct list_head *h)
{ n->next=h;n->prev=h->prev;h->prev->next=n;h->prev=n; }
#define list_for_each_entry(p,h,m) \
 for(p=container_of((h)->next,__typeof__(*p),m); &p->m!=(h); p=container_of(p->m.next,__typeof__(*p),m))
struct mutex { pthread_mutex_t native; unsigned held; };
static void mutex_init(struct mutex *m) { assert(!pthread_mutex_init(&m->native,NULL));m->held=0; }
static void mutex_lock(struct mutex *m) { assert(!pthread_mutex_lock(&m->native));assert(!m->held++); }
static void mutex_unlock(struct mutex *m) { assert(m->held==1);--m->held;assert(!pthread_mutex_unlock(&m->native)); }
#define lockdep_assert_held(m) assert((m)->held==1)
#define spin_lock_irqsave(m,f) do { (f)=0;mutex_lock(m); } while(0)
#define spin_unlock_irqrestore(m,f) do { (void)(f);mutex_unlock(m); } while(0)
struct work_struct { bool pending; unsigned queued,joined; };
struct hrtimer { bool pending; struct work_struct *work; unsigned joined; };
static bool timer_race,reschedule_at_join;
static bool concurrent_resume,join_arrived,join_released;
static pthread_mutex_t join_lock=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t join_condition=PTHREAD_COND_INITIALIZER;
static unsigned timer_serial,work_serial,serial;
static void (*join_hook)(void);
static int hrtimer_cancel(struct hrtimer *t)
{
	if(concurrent_resume) {
		assert(!pthread_mutex_lock(&join_lock));join_arrived=true;
		assert(!pthread_cond_broadcast(&join_condition));
		while(!join_released)assert(!pthread_cond_wait(&join_condition,&join_lock));
		assert(!pthread_mutex_unlock(&join_lock));
	}
	if(timer_race&&t->pending) t->work->pending=true; /* Last callback completes during join. */
	t->pending=false;++t->joined;timer_serial=++serial;return 0;
}
static bool cancel_work_sync(struct work_struct *w)
{
	if(reschedule_at_join&&join_hook)join_hook();
	w->pending=false;++w->joined;work_serial=++serial;return false;
}
static bool kbase_hwcnt_virtualizer_queue_work(void *h,struct work_struct *w)
{ (void)h;w->pending=true;++w->queued;return true; }
static u64 ns_to_ktime(u64 ns) { return ns; }
static void hrtimer_start(struct hrtimer *t,u64 ns,int mode)
{ (void)ns;(void)mode;t->pending=true; }
static u64 kbasep_vinstr_timestamp_ns(void) { return 10; }
static u64 kbasep_vinstr_next_dump_time_ns(u64 now,u64 period) { return period?now+period:0; }
static u64 kbasep_kinstr_prfcnt_timestamp_ns(void) { return 10; }
static u64 kbasep_kinstr_prfcnt_next_dump_time_ns(u64 now,u64 period) { return now+period; }
struct kbase_vinstr_context {
	struct mutex lock;size_t suspend_count;bool pen_failed;
	struct list_head clients;struct hrtimer dump_timer;struct work_struct dump_work;void *hvirt;
};
struct kbase_vinstr_client {
	struct list_head node;u64 dump_interval_ns,next_dump_time_ns;struct kbase_vinstr_context *vctx;
};
struct kbase_kinstr_prfcnt_context {
	struct mutex lock;size_t suspend_count;bool pen_failed;
	struct list_head clients;struct hrtimer dump_timer;struct work_struct dump_work;void *hvirt;
};
struct kbase_kinstr_prfcnt_client {
	struct list_head node;u64 dump_interval_ns,next_dump_time_ns;bool active;
};
struct kbase_device {
	struct mutex hwaccess_lock;
	struct { struct mutex lock;struct { bool gpu_powered; } backend; } pm;
	struct { struct { int reset_gpu;bool pen_reset_quiesced,pen_reset_ring_retired;
		bool pen_counter_pending,pen_counter_disabled,pen_instrumentation_stopped; } backend; } hwaccess;
	struct kbase_vinstr_context *vinstr_ctx;
	struct kbase_kinstr_prfcnt_context *kinstr_prfcnt_ctx;
	bool irq_reset_flush;void *dev;
};
static struct kbase_device device;
static int physical_error,counter_error;
static unsigned cancelled,drained;
static ktime_t ktime_get_raw(void) { return 0; }
static int pen_mali_pm_quiesce(struct kbase_device *d) { (void)d;return physical_error; }
static void kbase_synchronize_irqs(struct kbase_device *d) { (void)d; }
static void kbase_flush_mmu_wqs(struct kbase_device *d) { (void)d; }
static int kbase_instr_hwcnt_on_quiesced_error(struct kbase_device *d) { (void)d;return 0; }
static int pen_mali_counter_wait(struct kbase_device *d) { (void)d;return counter_error; }
static int pen_mali_counter_release_failed(struct kbase_device *d)
{ d->hwaccess.backend.pen_counter_disabled=false;return 0; }
static void wake_up_all(void *p) { (void)p; }
#define resume_wait lock
static int pen_mali_context_cancel_all(struct kbase_device *d)
{
	/* The old real quiesce method reaches here without joining these producers. */
	assert(d->hwaccess.backend.pen_instrumentation_stopped);
	assert(!d->vinstr_ctx->dump_timer.pending&&!d->vinstr_ctx->dump_work.pending);
	assert(!d->kinstr_prfcnt_ctx->dump_timer.pending&&!d->kinstr_prfcnt_ctx->dump_work.pending);
	++cancelled;return 0;
}
static int kbase_backend_fail_quiesced_jobs(struct kbase_device *d,ktime_t *t)
{ (void)d;(void)t;return 0; }
static int pen_mali_context_drain_all(struct kbase_device *d) { (void)d;++drained;return 0; }
struct kbase_hwcnt_backend { int unused; };
struct watchdog_interface { void (*disable)(void *);void *timer; };
struct backend_interface { void (*dump_disable)(struct kbase_hwcnt_backend *); };
struct watchdog_info { struct watchdog_interface *dump_watchdog_iface;struct backend_interface *jm_backend_iface; };
struct kbase_hwcnt_backend_jm_watchdog {
	struct { struct mutex watchdog_lock;bool is_enabled;int state; } locked;
	struct watchdog_info *info;struct kbase_hwcnt_backend *jm_backend;
};
#define HWCNT_JM_WD_IDLE_BUFFER_FULL 2
#define HWCNT_JM_WD_IDLE_BUFFER_EMPTY 1
static unsigned watchdog_timer_joined,watchdog_backend_disabled;
static void watchdog_disable_timer(void *timer) { (void)timer;++watchdog_timer_joined; }
static void watchdog_disable_backend(struct kbase_hwcnt_backend *backend)
{ (void)backend;assert(watchdog_timer_joined==1);++watchdog_backend_disabled; }
#include "instrumentation_methods.inc"
#ifndef OLD_INSTRUMENTATION_CONTROL
#include "instrumentation_owner.inc"
#endif
#include "instrumentation_quiesce.inc"

static struct kbase_vinstr_context vinstr;
static struct kbase_kinstr_prfcnt_context kinstr;
static struct kbase_vinstr_client vcli;
static struct kbase_kinstr_prfcnt_client kcli;
static bool use_kinstr;
static void reschedule(void)
{
	if(use_kinstr){mutex_lock(&kinstr.lock);kbasep_kinstr_prfcnt_reschedule_worker(&kinstr);mutex_unlock(&kinstr.lock);}
	else {mutex_lock(&vinstr.lock);kbasep_vinstr_reschedule_worker(&vinstr);mutex_unlock(&vinstr.lock);}
}
static void resume(void)
{ if(use_kinstr)kbase_kinstr_prfcnt_resume(&kinstr);else kbase_vinstr_resume(&vinstr); }
static int fail(void)
{
#ifdef OLD_INSTRUMENTATION_CONTROL
	return -ENOSYS;
#else
	return use_kinstr?kbase_kinstr_prfcnt_fail(&kinstr):kbase_vinstr_fail(&vinstr);
#endif
}
static void *fail_thread(void *unused)
{ (void)unused;assert(!fail());return NULL; }
int main(int argc,char **argv)
{
	assert(argc==3);use_kinstr=!strcmp(argv[1],"kinstr");const char *name=argv[2];
	mutex_init(&vinstr.lock);mutex_init(&kinstr.lock);mutex_init(&device.hwaccess_lock);mutex_init(&device.pm.lock);
	init_list(&vinstr.clients);init_list(&kinstr.clients);
	vcli.vctx=&vinstr;vcli.dump_interval_ns=100;add_list(&vcli.node,&vinstr.clients);
	kcli.active=true;kcli.dump_interval_ns=100;add_list(&kcli.node,&kinstr.clients);
	vinstr.dump_timer.work=&vinstr.dump_work;kinstr.dump_timer.work=&kinstr.dump_work;
	device.vinstr_ctx=&vinstr;device.kinstr_prfcnt_ctx=&kinstr;
	device.hwaccess.backend.reset_gpu=KBASE_RESET_GPU_FAILED;
	struct work_struct *w=use_kinstr?&kinstr.dump_work:&vinstr.dump_work;
	struct hrtimer *t=use_kinstr?&kinstr.dump_timer:&vinstr.dump_timer;
	size_t *count=use_kinstr?&kinstr.suspend_count:&vinstr.suspend_count;
	if(!strcmp(name,"watchdog")) {
		struct watchdog_interface timer={.disable=watchdog_disable_timer};
		struct backend_interface backend={.dump_disable=watchdog_disable_backend};
		struct watchdog_info info={.dump_watchdog_iface=&timer,.jm_backend_iface=&backend};
		struct kbase_hwcnt_backend_jm_watchdog wd={.info=&info};mutex_init(&wd.locked.watchdog_lock);
		wd.locked.is_enabled=true;wd.locked.state=HWCNT_JM_WD_IDLE_BUFFER_FULL;
		kbasep_hwcnt_backend_jm_watchdog_dump_disable((void *)&wd);
		assert(!wd.locked.is_enabled&&wd.locked.state==HWCNT_JM_WD_IDLE_BUFFER_EMPTY);
		kbasep_hwcnt_backend_jm_watchdog_dump_disable((void *)&wd);
		assert(watchdog_timer_joined==1&&watchdog_backend_disabled==1);return 0;
	}
	if(!strcmp(name,"quiesce")||!strcmp(name,"physical-error")||!strcmp(name,"counter-error")) {
		vinstr.dump_timer.pending=kinstr.dump_timer.pending=true;
		vinstr.dump_work.pending=kinstr.dump_work.pending=true;
		if(!strcmp(name,"physical-error"))physical_error=-EIO;
		if(!strcmp(name,"counter-error"))counter_error=-ETIMEDOUT;
		kbasep_reset_quiesce(&device);
		if(physical_error||counter_error) {
			assert(!cancelled&&!drained&&!device.hwaccess.backend.pen_instrumentation_stopped);
			assert(vinstr.dump_timer.pending&&kinstr.dump_timer.pending);
		} else assert(cancelled==1&&drained==1);
		return 0;
	}
	if(!strcmp(name,"healthy")) {
		*count=1;resume();assert(!*count&&w->queued==1);w->pending=false;
		reschedule();assert(t->pending);return 0;
	}
	if(!strcmp(name,"concurrent-resume")) {
		*count=1;t->pending=w->pending=true;concurrent_resume=true;
		pthread_t worker;assert(!pthread_create(&worker,NULL,fail_thread,NULL));
		assert(!pthread_mutex_lock(&join_lock));
		while(!join_arrived)assert(!pthread_cond_wait(&join_condition,&join_lock));
		resume();assert(!*count&&!w->queued);
		join_released=true;assert(!pthread_cond_broadcast(&join_condition));
		assert(!pthread_mutex_unlock(&join_lock));assert(!pthread_join(worker,NULL));
		concurrent_resume=false;
		assert(!t->pending&&!w->pending);reschedule();assert(!t->pending);return 0;
	}
#ifndef OLD_INSTRUMENTATION_CONTROL
	if(!strcmp(name,"invalid")) {
		assert(kbase_vinstr_fail(NULL)==-EINVAL&&kbase_kinstr_prfcnt_fail(NULL)==-EINVAL);return 0;
	}
	if(!strcmp(name,"unproven")) {
		assert(pen_mali_instrumentation_stop(&device)==-EINVAL);
		assert(!vinstr.pen_failed&&!kinstr.pen_failed);return 0;
	}
#endif
	*count=!strcmp(name,"maximum")?SIZE_MAX:2;
	size_t owned=*count;t->pending=w->pending=true;
	timer_race=!strcmp(name,"timer-race");
	reschedule_at_join=!strcmp(name,"worker-race");join_hook=reschedule;
	assert(!fail());assert(*count==owned);
	assert(!t->pending&&!w->pending&&timer_serial<work_serial);
	assert(!fail()&&*count==owned); /* Idempotent and does not steal normal suspend. */
	*count=1;unsigned queued=w->queued;resume();assert(!*count&&w->queued==queued);
	reschedule();assert(!t->pending);
	if(!use_kinstr) {
		assert(!kbasep_vinstr_hwcnt_reader_ioctl_set_interval(&vcli,100));
		assert(w->queued==queued&&!w->pending);
	}
	return 0;
}
