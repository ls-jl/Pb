/* SPDX-License-Identifier: GPL-2.0-only */
#include "mali_context_boundary.h"
#include <stdio.h>
#include <limits.h>
#define CONFIG_64BIT 1
#define KBASE_EXPORT_SYMBOL(x)
#define BASEP_CONTEXT_CREATE_KERNEL_FLAGS 255
#define KCTX_COMPAT 2
#define KCTX_FORCE_SAME_VA 4
#define KCTX_SCHEDULED 8
#define READ_ONCE(x) (x)
#define ARRAY_SIZE(a) (sizeof(a)/sizeof((a)[0]))
#define dev_err(...) ((void)0)
#define dev_warn(...) ((void)0)
typedef unsigned base_context_create_flags;
struct kbase_context_init {int (*init)(struct kbase_context *);void (*term)(struct kbase_context *);const char *err_mes;};
static unsigned allocations,flushes,idles;
static bool fail_init,pause_ctor,ctor_entered,allow_ctor,pause_flush,flush_entered,allow_flush;
static bool pause_idle,idle_entered,allow_idle,drain_wait_entered;
static bool pause_close_zero,close_zero_entered,allow_close_zero,join_attempted;
static atomic_bool drain_done;
static int drain_result;
static struct kbase_context *created;
static struct kbase_device device;
static __thread bool owns_list;
static bool fixed_tick;
static unsigned tick_reads;
static unsigned long tick_value;
static void wait_gate(bool *entered,bool *allow);
static unsigned long tick(void) {
 if(fixed_tick){unsigned long n=tick_value;tick_value+=2;++tick_reads;return n;}
 struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return (unsigned long)t.tv_sec*1000+t.tv_nsec/1000000;
}
#define jiffies tick()
#define time_before(a,b) ((long)((a)-(b))<0)
#define msecs_to_jiffies(n) ((unsigned long)(n))
#define lockdep_assert_held(m) assert((m)==&device.kctx_list_lock&&owns_list)
static void atomic_dec(atomic_t *a) {
 if(pause_close_zero&&a==&device.pen_context_closing) {
  /* Publish the hook marker with zero: a timed waiter can observe zero before
   * wake_up, and its real final lock attempt must not escape the test probe.
   */
  pthread_mutex_lock(&events);
  assert(atomic_fetch_sub(&a->value,1)>0);
  close_zero_entered=true;pthread_cond_broadcast(&event_cv);
  while(!allow_close_zero)timed_wait();
  pthread_mutex_unlock(&events);
 } else assert(atomic_fetch_sub(&a->value,1)>0);
}
static void list_add_tail(struct list_head *n,struct list_head *h) {n->next=h;n->prev=h->prev;h->prev->next=n;h->prev=n;}
#define wake_up_all(q) wake_up(q)
#define wait_event_timeout(q,p,t) ({unsigned long _left=(t),_end=tick()+_left; \
 pthread_mutex_lock(&events); \
 if(&(q)==&device.pen_context_wait){drain_wait_entered=true;pthread_cond_broadcast(&event_cv);} \
 while(!(p)&&time_before(tick(),_end)){timed_wait();} \
 _left=(p)?(time_before(tick(),_end)?_end-tick():1):0; \
 pthread_mutex_unlock(&events);_left;})
static void joined_mutex_lock(struct mutex *m) {
 pthread_mutex_lock(&events);
 if(pause_close_zero&&close_zero_entered&&m==&device.kctx_list_lock) {
  join_attempted=true;pthread_cond_broadcast(&event_cv);
 }
 pthread_mutex_unlock(&events);
 mutex_lock(m);
 if(m==&device.kctx_list_lock){assert(!owns_list);owns_list=true;}
}
static void joined_mutex_unlock(struct mutex *m) {
 if(m==&device.kctx_list_lock){assert(owns_list);owns_list=false;}
 mutex_unlock(m);
}
static void assert_context_list_not_owned(struct kbase_device *d) {assert(d==&device&&!owns_list);}
#define mutex_lock joined_mutex_lock
#define mutex_unlock joined_mutex_unlock
static bool kbase_ctx_flag(struct kbase_context *c,int f) {return atomic_load(&c->flags)&f;}
static void kbase_ctx_flag_set(struct kbase_context *c,int f) {atomic_fetch_or(&c->flags,f);}
static void *vzalloc(size_t size) {void *p=calloc(1,size);assert(p);++allocations;return p;}
static void vfree(void *p) {assert(p&&allocations);--allocations;free(p);}
static void kbase_timeline_post_kbase_context_create(struct kbase_context *c) {(void)c;}
static void kbase_timeline_pre_kbase_context_destroy(struct kbase_context *c) {(void)c;}
static void kbase_timeline_post_kbase_context_destroy(struct kbase_context *c) {(void)c;}
static void kbase_mem_pool_group_mark_dying(int *p) {(void)p;}
static void wait_gate(bool *entered,bool *allow) {
 pthread_mutex_lock(&events);*entered=true;pthread_cond_broadcast(&event_cv);
 while(!*allow)timed_wait();
 pthread_mutex_unlock(&events);
}
static void flush_workqueue(void *w) {
 assert(w);++flushes;
 assert_context_list_not_owned(&device);
 if(pause_flush)wait_gate(&flush_entered,&allow_flush);
}
static bool kbase_pm_context_active_for_teardown(struct kbase_device *d) {assert(d==&device);return true;}
static void kbase_pm_context_idle_for_teardown(struct kbase_device *d,bool token) {
 assert(d==&device&&token);++idles;
 if(pause_idle)wait_gate(&idle_entered,&allow_idle);
}
static int common_init(struct kbase_context *c) {
 mutex_init(&c->jctx.lock);mutex_init(&c->jctx.sched_info.ctx.jsctx_mutex);
 init_waitqueue_head(&c->jctx.zero_jobs_wait);init_waitqueue_head(&c->jctx.sched_info.ctx.is_scheduled_wait);
 INIT_LIST_HEAD(&c->waiting_soft_jobs);INIT_LIST_HEAD(&c->kctx_list_link);
 for(unsigned i=0;i<BASE_JD_ATOM_COUNT;i++){INIT_LIST_HEAD(&c->jctx.atoms[i].queue);init_waitqueue_head(&c->jctx.atoms[i].completed);}
 return 0;
}
static void common_term(struct kbase_context *c) {mutex_destroy(&c->jctx.lock);mutex_destroy(&c->jctx.sched_info.ctx.jsctx_mutex);}
static int pool_init(struct kbase_context *c) {(void)c;return fail_init?-ENOMEM:0;}
static int noop_init(struct kbase_context *c) {(void)c;return 0;}
static void noop_term(struct kbase_context *c) {(void)c;}
static int job_init(struct kbase_context *c) {c->jctx.job_done_wq=c;return 0;}
static void job_term(struct kbase_context *c) {assert(c->jctx.job_done_wq);c->jctx.job_done_wq=NULL;}
static int platform_init(struct kbase_context *c) {(void)c;if(pause_ctor)wait_gate(&ctor_entered,&allow_ctor);return 0;}
#define kbase_context_common_init common_init
#define kbase_context_common_term common_term
#define kbase_context_mem_pool_group_init pool_init
#define kbase_context_mem_pool_group_term noop_term
#define kbase_mem_evictable_init noop_init
#define kbase_mem_evictable_deinit noop_term
#define kbase_context_mmu_init noop_init
#define kbase_context_mmu_term noop_term
#define kbase_context_mem_alloc_page noop_init
#define kbase_context_mem_pool_free noop_term
#define kbase_region_tracker_init noop_init
#define kbase_region_tracker_term noop_term
#define kbase_sticky_resource_init noop_init
#define kbase_context_sticky_resource_term noop_term
#define kbase_jit_init noop_init
#define kbase_jit_term noop_term
#define kbase_context_kbase_kinstr_jm_init noop_init
#define kbase_context_kbase_kinstr_jm_term noop_term
#define kbase_context_kbase_timer_setup noop_init
#define kbase_event_init noop_init
#define kbase_event_cleanup noop_term
#define kbasep_js_kctx_init noop_init
#define kbasep_js_kctx_term noop_term
#define kbase_jd_init job_init
#define kbase_jd_exit job_term
#define kbase_context_submit_check noop_init
#define kbase_debug_job_fault_context_init noop_init
#define kbase_debug_job_fault_context_term noop_term
#define kbasep_platform_context_init platform_init
#define kbasep_platform_context_term noop_term
void kbase_destroy_context(struct kbase_context *);
#include "pen_mali_context.h"
#include "pen_mali_context_drain.h"
#include "context_lifetime.inc"
#include "context_cancel.inc"
#include "context_jd.inc"
#include "context_list.inc"
#include "context_constructor.inc"
static void stopped(void) {atomic_set(&device.hwaccess.backend.reset_gpu,KBASE_RESET_GPU_FAILED);device.hwaccess.backend.pen_reset_quiesced=true;device.hwaccess.backend.pen_reset_ring_retired=true;}
static void *construct(void *p) {(void)p;created=kbase_create_context(&device,false,0,0,NULL);return NULL;}
static void *destroy(void *p) {kbase_destroy_context(p);return NULL;}
static void *drain(void *p) {(void)p;drain_result=pen_mali_context_drain_all(&device);atomic_store(&drain_done,true);pthread_mutex_lock(&events);pthread_cond_broadcast(&event_cv);pthread_mutex_unlock(&events);return NULL;}
static void await(bool *entered) {pthread_mutex_lock(&events);while(!*entered)timed_wait();pthread_mutex_unlock(&events);}
static void release(bool *allow) {pthread_mutex_lock(&events);*allow=true;pthread_cond_broadcast(&event_cv);pthread_mutex_unlock(&events);}
int main(int argc,char **argv) {
 assert(argc==2);const char *name=argv[1];mutex_init(&device.kctx_list_lock);mutex_init(&device.hwaccess_lock);
 INIT_LIST_HEAD(&device.kctx_list);pen_mali_context_device_init(&device);
 pthread_t ctor,closing,draining;
 if(!strncmp(name,"clock-",6)) {
  fixed_tick=true;tick_value=100;unsigned long deadline=101,expected=1;
  if(!strcmp(name,"clock-expired")){deadline=100;expected=0;}
  if(!strcmp(name,"clock-wrap")){tick_value=ULONG_MAX;deadline=1;expected=2;}
  assert(pen_mali_context_remaining(deadline)==expected && tick_reads==1);
 } else if(!strcmp(name,"late-constructor")) {
  pause_ctor=true;assert(!pthread_create(&ctor,NULL,construct,NULL));await(&ctor_entered);
  assert(atomic_read(&device.pen_context_pending)==1);
  stopped();assert(!pthread_create(&draining,NULL,drain,NULL));await(&drain_wait_entered);
  assert(!atomic_load(&drain_done));release(&allow_ctor);
  assert(!pthread_join(ctor,NULL));assert(!created);assert(!pthread_join(draining,NULL));assert(!drain_result);
 } else if(!strcmp(name,"init-failure")) {
  fail_init=true;assert(!kbase_create_context(&device,false,0,0,NULL));assert(!allocations);
 } else if(!strcmp(name,"reject-failed")) {
  stopped();assert(!kbase_create_context(&device,false,0,0,NULL));assert(!allocations);
 } else {
  struct kbase_context *c=kbase_create_context(&device,false,0,0,NULL);assert(c);
  assert(atomic_read(&device.pen_context_pending)==1);
  if(!strcmp(name,"live-close")) {
   stopped();pause_flush=true;watched=c;
   assert(!pthread_create(&draining,NULL,drain,NULL));await(&flush_entered);
   assert(atomic_read(&c->pen_fatal_refs)==1);
   assert(!pthread_create(&closing,NULL,destroy,c));await(&entered_wait);
   assert(!atomic_load(&drain_done) && atomic_read(&device.pen_context_closing)==1);
   release(&allow_flush);
   assert(!pthread_join(closing,NULL));assert(!pthread_join(draining,NULL));assert(!drain_result);watched=NULL;
  } else if(!strcmp(name,"closing") || !strcmp(name,"last-close-wake")) {
   /* File close and full context close can both enter this hook. */
   pen_mali_context_begin_destroy(c);pen_mali_context_begin_destroy(c);
   assert(atomic_read(&device.pen_context_closing)==1);
   pause_close_zero=!strcmp(name,"last-close-wake");
   pause_flush=pause_idle=true;stopped();assert(!pthread_create(&closing,NULL,destroy,c));await(&flush_entered);
   assert(device.kctx_list.next==&device.kctx_list && atomic_read(&device.pen_context_pending)==1);
   assert(!pthread_create(&draining,NULL,drain,NULL));await(&drain_wait_entered);assert(!atomic_load(&drain_done));
   release(&allow_flush);await(&idle_entered);
   assert(!allocations && !atomic_read(&device.pen_context_pending) && atomic_read(&device.pen_context_closing)==1);
   assert(!atomic_load(&drain_done));release(&allow_idle);
   if(pause_close_zero) {
    await(&close_zero_entered);
    pthread_mutex_lock(&events);
    while(!join_attempted&&!atomic_load(&drain_done))timed_wait();
    assert(join_attempted&&!atomic_load(&drain_done));pthread_mutex_unlock(&events);
    release(&allow_close_zero);
   }
   assert(!pthread_join(closing,NULL));assert(!pthread_join(draining,NULL));assert(!drain_result);
  } else {
   stopped();int expected=0;
   if(!strcmp(name,"jobs-timeout")){atomic_store(&c->jctx.job_nr,1);expected=-ETIMEDOUT;}
   if(!strcmp(name,"scheduled-timeout")){kbase_ctx_flag_set(c,KCTX_SCHEDULED);expected=-ETIMEDOUT;}
   if(!strcmp(name,"work-busy")){atomic_set(&c->work_count,1);expected=-EBUSY;}
   if(!strcmp(name,"powered")){device.pm.backend.gpu_powered=true;expected=-EINVAL;}
   if(!strcmp(name,"rings-live")){device.hwaccess.backend.pen_reset_ring_retired=false;expected=-EINVAL;}
   assert(pen_mali_context_drain_all(&device)==expected);
   assert(!atomic_read(&c->pen_fatal_refs));
   if(!expected) {
    assert(c->pen_context_drained && !atomic_read(&device.pen_context_pending) && flushes==1);
    assert(!pen_mali_context_drain_all(&device));assert(flushes==1);
    assert(!kbase_create_context(&device,false,0,0,NULL));
   } else assert(!c->pen_context_drained && atomic_read(&device.pen_context_pending)==1);
   atomic_store(&c->jctx.job_nr,0);atomic_store(&c->flags,0);atomic_set(&c->work_count,0);
   kbase_destroy_context(c);
  }
 }
 assert(!allocations && !atomic_read(&device.pen_context_pending) && !atomic_read(&device.pen_context_closing));
 assert(device.pen_contexts.next==&device.pen_contexts && device.kctx_list.next==&device.kctx_list);
 mutex_destroy(&device.kctx_list_lock);mutex_destroy(&device.hwaccess_lock);return 0;
}
