/* SPDX-License-Identifier: GPL-2.0-only */
/* Real scheduler methods; kernel PM, MMU and runpool services are boundaries. */
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#define BASE_JM_MAX_NR_SLOTS 3
#define KCTX_PRIVILEGED 128
#define KCTX_SCHEDULED 256
#define KCTX_DYING 512
#define KBASE_RESET_GPU_FAILED 5
#define READ_ONCE(x) (x)
#define KBASE_DEBUG_ASSERT(x) assert(x)
#define WARN_ON(x) ({bool _bad=!!(x);assert(!_bad);_bad;})
#define WARN(...) assert(0)
#define dev_dbg(...) ((void)0)
#define KBASE_EXPORT_TEST_API(x)
struct mutex {pthread_mutex_t native;unsigned bit;};
static __thread unsigned held_locks;
static void init_mutex(struct mutex *m,unsigned bit) {assert(!pthread_mutex_init(&m->native,NULL));m->bit=bit;}
static void mutex_lock(struct mutex *m) {assert(!(held_locks&m->bit));assert(!pthread_mutex_lock(&m->native));held_locks|=m->bit;}
static void mutex_unlock(struct mutex *m) {assert(held_locks&m->bit);held_locks&=~m->bit;assert(!pthread_mutex_unlock(&m->native));}
#define lockdep_assert_held(m) assert(held_locks&(m)->bit)
#define spin_lock_irqsave(m,f) do{(f)=0;mutex_lock(m);}while(0)
#define spin_unlock_irqrestore(m,f) do{(void)(f);mutex_unlock(m);}while(0)
typedef struct {atomic_int value;} atomic_t;
static int atomic_read(atomic_t *p) {return atomic_load(&p->value);}
struct list_head {struct list_head *next,*prev;};
#define container_of(p,t,m) ((t *)((char *)(p)-offsetof(t,m)))
#define list_for_each_entry(p,h,m) for(struct list_head *_l=(h)->next;_l!=(h)&&((p)=container_of(_l,__typeof__(*(p)),m),true);_l=_l->next)
static void init_list(struct list_head *p) {p->next=p->prev=p;}
static void add_list(struct list_head *p,struct list_head *h) {p->next=h->next;p->prev=h;h->next->prev=p;h->next=p;}
struct waitqueue {bool initialized;atomic_uint wakes;};
struct kbasep_js_device_data {struct mutex queue_mutex,runpool_mutex;};
struct kbasep_js_kctx_info {struct {struct mutex jsctx_mutex;struct waitqueue is_scheduled_wait;}ctx;};
struct kbase_as {int unused;};
struct kbase_context;
struct kbase_device {
 struct kbasep_js_device_data js_data;struct mutex hwaccess_lock,mmu_hw_mutex,kctx_list_lock;
 struct {struct kbase_context *active_kctx[3];struct {atomic_t reset_gpu;atomic_bool pen_reset_quiesced,pen_reset_ring_retired,pen_counter_pending,pen_counter_disabled;}backend;}hwaccess;
 struct {struct {atomic_bool gpu_powered;}backend;}pm;
 struct kbase_as as[4];struct list_head pen_contexts;atomic_int error;bool suspending;
};
struct kbase_context {
 struct kbase_device *kbdev;struct {struct kbasep_js_kctx_info sched_info;}jctx;
 atomic_int flags,refs;bool pen_privileged_ref_held;atomic_bool pen_privileged_revoked;
 bool pen_fatal_ready,pen_fatal_closing;struct list_head pen_context_link;
};
static struct kbase_device device;static struct kbase_context ctx;
static atomic_uint puts,assignments,sched_calls,pm_gets,pm_puts;
static atomic_int pm_active;
static bool fail_increment;static int mode;
static pthread_mutex_t events=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t event_cv=PTHREAD_COND_INITIALIZER;
static bool pause_activation,activation_entered,allow_activation,pause_pm,allow_pm;
static unsigned pm_entered;
static bool physical_wait_entered;
static int request_result;
static bool kbase_ctx_flag(struct kbase_context *c,int f) {return atomic_load(&c->flags)&f;}
static void kbase_ctx_flag_set(struct kbase_context *c,int f) {atomic_fetch_or(&c->flags,f);}
static void kbase_ctx_flag_clear(struct kbase_context *c,int f) {atomic_fetch_and(&c->flags,~f);}
static int pen_mali_pm_job_error(struct kbase_device *d) {return atomic_load(&d->error);}
static bool kbase_pm_is_suspending(struct kbase_device *d) {return d->suspending;}
static void timed_wait(void) {
 struct timespec until;clock_gettime(CLOCK_REALTIME,&until);until.tv_nsec+=1000000;
 if(until.tv_nsec>=1000000000){++until.tv_sec;until.tv_nsec-=1000000000;}
 int r=pthread_cond_timedwait(&event_cv,&events,&until);assert(!r||r==ETIMEDOUT);
}
static void gate(bool *entered,bool *allow) {
 pthread_mutex_lock(&events);*entered=true;pthread_cond_broadcast(&event_cv);
 while(!*allow)timed_wait();
 pthread_mutex_unlock(&events);
}
static void wake_up_all(struct waitqueue *q) {
 assert(q->initialized);++q->wakes;pthread_mutex_lock(&events);pthread_cond_broadcast(&event_cv);pthread_mutex_unlock(&events);
}
#define wait_event(q,p) do {assert((q).initialized);unsigned _spins=0;pthread_mutex_lock(&events); \
 while(!(p)){assert(++_spins<1500&&"wait_predicate_ignores_failure");timed_wait();} \
 pthread_mutex_unlock(&events);}while(0)
static void assign_and_activate_kctx_addr_space(struct kbase_device *d,struct kbase_context *c,struct kbase_as *as) {
 assert(d==c->kbdev&&as==&d->as[0]);assert(!atomic_load(&d->error));++assignments;
}
static void kbase_ctx_sched_retain_ctx_refcount(struct kbase_context *c) {atomic_fetch_add(&c->refs,1);}
static bool kbase_ctx_sched_inc_refcount(struct kbase_context *c) {
 if(fail_increment)return false;
 kbase_ctx_sched_retain_ctx_refcount(c);return true;
}
static bool kbase_js_ctx_list_add_pullable_head(struct kbase_device *d,struct kbase_context *c,unsigned slot) {(void)d;(void)c;assert(!slot);return true;}
static void kbase_js_sync_timers(struct kbase_device *d) {(void)d;}
static void kbasep_js_runpool_release_ctx(struct kbase_device *d,struct kbase_context *c) {
 assert(d==c->kbdev && !(held_locks&3));
#ifndef OLD_PRIVILEGED_CONTROL
 assert(pm_active>0);
#endif
 int r=atomic_fetch_sub(&c->refs,1);assert(r>1);++puts;
 if(r==2 && kbase_ctx_flag(c,KCTX_DYING)){kbase_ctx_flag_clear(c,KCTX_SCHEDULED);wake_up_all(&c->jctx.sched_info.ctx.is_scheduled_wait);}
}
static bool kbase_pm_context_active_for_teardown(struct kbase_device *d) {
 assert(!(held_locks&3));
 pthread_mutex_lock(&events);
 while(atomic_load(&d->error)&&!d->hwaccess.backend.pen_reset_quiesced) {
  physical_wait_entered=true;pthread_cond_broadcast(&event_cv);timed_wait();
 }
 pthread_mutex_unlock(&events);++pm_gets;++pm_active;
 if(pause_pm) {
  pthread_mutex_lock(&events);++pm_entered;pthread_cond_broadcast(&event_cv);
  while(!allow_pm)timed_wait();
  pthread_mutex_unlock(&events);
 }
 return !!atomic_load(&d->error);
}
static void kbase_pm_context_idle_for_teardown(struct kbase_device *d,bool logical) {
 (void)d;(void)logical;assert(atomic_fetch_sub(&pm_active,1)>0);++pm_puts;
}
void kbase_js_sched_all(struct kbase_device *d);
#include "privileged_backend.inc"
#include "privileged_methods.inc"
#ifdef OLD_PRIVILEGED_CONTROL
static int request(struct kbase_device *d,struct kbase_context *c) {kbasep_js_schedule_privileged_ctx(d,c);return 0;}
#else
static int request(struct kbase_device *d,struct kbase_context *c) {return kbasep_js_schedule_privileged_ctx(d,c);}
#include "pen_mali_privileged.h"
#include "privileged_owner.inc"
#endif
void kbase_js_sched_all(struct kbase_device *d) {
 ++sched_calls;
 if(kbase_ctx_flag(&ctx,KCTX_DYING))return;
 if(mode==1){atomic_store(&d->error,-EIO);wake_up_all(&ctx.jctx.sched_info.ctx.is_scheduled_wait);return;}
 if(pause_activation)gate(&activation_entered,&allow_activation);
 mutex_lock(&d->js_data.queue_mutex);mutex_lock(&ctx.jctx.sched_info.ctx.jsctx_mutex);
 mutex_lock(&d->js_data.runpool_mutex);mutex_lock(&d->mmu_hw_mutex);mutex_lock(&d->hwaccess_lock);
 bool used=kbase_backend_use_ctx(d,&ctx,0);
 if(used)kbase_ctx_flag_set(&ctx,KCTX_SCHEDULED);
 mutex_unlock(&d->hwaccess_lock);mutex_unlock(&d->mmu_hw_mutex);mutex_unlock(&d->js_data.runpool_mutex);
 mutex_unlock(&ctx.jctx.sched_info.ctx.jsctx_mutex);mutex_unlock(&d->js_data.queue_mutex);
 if(mode==2)atomic_store(&d->error,-EIO);
 wake_up_all(&ctx.jctx.sched_info.ctx.is_scheduled_wait);
}
static void stopped(void) {
 atomic_store(&device.error,-EIO);atomic_store(&device.hwaccess.backend.reset_gpu.value,KBASE_RESET_GPU_FAILED);
 device.hwaccess.backend.pen_reset_quiesced=true;device.hwaccess.backend.pen_reset_ring_retired=true;
 device.pm.backend.gpu_powered=false;
 pthread_mutex_lock(&events);pthread_cond_broadcast(&event_cv);pthread_mutex_unlock(&events);
}
static void *request_thread(void *p) {(void)p;request_result=request(&device,&ctx);return NULL;}
static void *release_thread(void *p) {(void)p;kbasep_js_release_privileged_ctx(&device,&ctx);return NULL;}
static void await(bool *p) {pthread_mutex_lock(&events);while(!*p)timed_wait();pthread_mutex_unlock(&events);}
static void allow(bool *p) {pthread_mutex_lock(&events);*p=true;pthread_cond_broadcast(&event_cv);pthread_mutex_unlock(&events);}
static void fixture_init(void) {
 ctx.kbdev=&device;atomic_init(&ctx.refs,1);
 init_mutex(&device.js_data.queue_mutex,1);init_mutex(&ctx.jctx.sched_info.ctx.jsctx_mutex,2);
 init_mutex(&device.js_data.runpool_mutex,4);init_mutex(&device.hwaccess_lock,8);init_mutex(&device.mmu_hw_mutex,16);init_mutex(&device.kctx_list_lock,32);
 init_list(&device.pen_contexts);add_list(&ctx.pen_context_link,&device.pen_contexts);ctx.pen_fatal_ready=true;
 ctx.jctx.sched_info.ctx.is_scheduled_wait.initialized=true;
}
#define GFP_KERNEL 0
#define BASE_CONTEXT_SYSTEM_MONITOR_SUBMIT_DISABLED 1
struct metadata {size_t dump_buf_bytes;};
struct kbase_hwcnt_backend_jm_info {struct kbase_device *kbdev;int hwcnt_gpu_info;const struct metadata *metadata;};
struct kbase_hwcnt_backend_jm {
 const struct kbase_hwcnt_backend_jm_info *info;struct kbase_context *kctx;int phys_layout;
 unsigned long gpu_dump_va;void *cpu_dump_va,*vmap,*to_user_buf;int ccswe_shader_cores;
 struct {void (*notify)(void);}rate_listener;
};
static unsigned heap_allocs,alloc_calls,fail_alloc_at,dump_allocs,dump_frees,maps,unmaps,context_destroys;
static int client_result;static struct kbase_hwcnt_backend_jm *client;
static const struct metadata metadata={64};
static const struct kbase_hwcnt_backend_jm_info info={&device,0,&metadata};
static void *kzalloc(size_t n,int flags) {
 (void)flags;if(++alloc_calls==fail_alloc_at)return NULL;
 void *p=calloc(1,n);assert(p);++heap_allocs;return p;
}
static void kfree(void *p) {if(p){assert(heap_allocs);--heap_allocs;free(p);}}
static struct kbase_context *kbase_create_context(struct kbase_device *d,bool compat,int flags,unsigned long version,void *file) {
 assert(d==&device&&compat&&flags==1&&!version&&!file&&!atomic_load(&d->error));return &ctx;
}
static void kbase_destroy_context(struct kbase_context *c) {
 assert(c==&ctx && atomic_load(&c->refs)==1 && !kbase_ctx_flag(c,KCTX_PRIVILEGED));++context_destroys;
}
static void kbasep_hwcnt_backend_jm_init_layout(const int *a,int *b) {(void)a;(void)b;}
static int kbasep_hwcnt_backend_jm_dump_alloc(const struct kbase_hwcnt_backend_jm_info *i,struct kbase_context *c,unsigned long *va) {
 assert(i==&info&&c==&ctx&&!pen_mali_pm_job_error(c->kbdev));assert(atomic_load(&c->refs)==2);
 ++dump_allocs;*va=0x1000;return 0;
}
static void kbasep_hwcnt_backend_jm_dump_free(struct kbase_context *c,unsigned long va) {assert(c==&ctx&&va==0x1000);++dump_frees;}
static void *kbase_phy_alloc_mapping_get(struct kbase_context *c,unsigned long va,void **map) {assert(c==&ctx&&va==0x1000);++maps;*map=&ctx;return &device;}
static void kbase_phy_alloc_mapping_put(struct kbase_context *c,void *map) {assert(c==&ctx&&map==&ctx);++unmaps;}
static void kbase_ccswe_init(int *p) {*p=1;}
static void kbasep_hwcnt_backend_jm_on_freq_change(void) { }
#include "privileged_client.inc"
static void *client_thread(void *p) {(void)p;client_result=kbasep_hwcnt_backend_jm_create(&info,&client);return NULL;}
int main(int argc,char **argv) {
 assert(argc==2);const char *name=argv[1];fixture_init();
 if(!strncmp(name,"backend-",8)) {
  if(!strcmp(name,"backend-oom"))fail_alloc_at=1;
  if(!strcmp(name,"backend-buffer-oom"))fail_alloc_at=2;
  if(!strcmp(name,"backend-late-error"))mode=2;
  if(mode) {
   pthread_t t;assert(!pthread_create(&t,NULL,client_thread,NULL));await(&physical_wait_entered);
   assert(!dump_allocs&&!maps);stopped();assert(!pthread_join(t,NULL));assert(client_result==-EIO&&!client);
  } else {
   client_result=kbasep_hwcnt_backend_jm_create(&info,&client);
   if(fail_alloc_at)assert(client_result==-ENOMEM&&!client);
   else {assert(!client_result&&client);kbasep_hwcnt_backend_jm_destroy(client);client=NULL;}
  }
  assert(!heap_allocs&&dump_allocs==dump_frees&&maps==unmaps);
  assert(context_destroys==(fail_alloc_at==1?0u:1u));goto done;
 }
 if(!strcmp(name,"failed-wait"))mode=1;
 if(!strcmp(name,"late-error"))mode=2;
 if(!strcmp(name,"already-scheduled")||!strcmp(name,"increment-fails")){kbase_ctx_flag_set(&ctx,KCTX_SCHEDULED);fail_increment=!strcmp(name,"increment-fails");}
#ifndef OLD_PRIVILEGED_CONTROL
 if(!strcmp(name,"wake-scope")) {
  struct kbase_context unpublished={0},closing={0};
  add_list(&unpublished.pen_context_link,&device.pen_contexts);
  closing.pen_fatal_ready=closing.pen_fatal_closing=true;add_list(&closing.pen_context_link,&device.pen_contexts);
  pen_mali_privileged_wake_failed(&device);assert(!ctx.jctx.sched_info.ctx.is_scheduled_wait.wakes);
  atomic_store(&device.hwaccess.backend.reset_gpu.value,KBASE_RESET_GPU_FAILED);
  pen_mali_privileged_wake_failed(&device);assert(ctx.jctx.sched_info.ctx.is_scheduled_wait.wakes==1);goto done;
 }
#endif
 if(!strcmp(name,"late-activation")) {
#ifndef OLD_PRIVILEGED_CONTROL
  pause_activation=true;pthread_t t;assert(!pthread_create(&t,NULL,request_thread,NULL));await(&activation_entered);
  stopped();assert(!pen_mali_privileged_retire(&ctx));allow(&allow_activation);assert(!pthread_join(t,NULL));
  assert(request_result==-EIO && !puts && !assignments && atomic_load(&ctx.refs)==1);goto done;
#endif
 }
 int result=request(&device,&ctx);
 if(mode||fail_increment) {
  assert(result==-EIO);
  stopped();kbase_ctx_flag_set(&ctx,KCTX_DYING);kbasep_js_release_privileged_ctx(&device,&ctx);
 } else {
  assert(!result && atomic_load(&ctx.refs)==2);
#ifndef OLD_PRIVILEGED_CONTROL
  if(!strcmp(name,"duplicate-request"))assert(request(&device,&ctx)==-EALREADY && atomic_load(&ctx.refs)==2);
#endif
  kbase_ctx_flag_set(&ctx,KCTX_DYING);
#ifndef OLD_PRIVILEGED_CONTROL
  if(!strcmp(name,"healthy-release")) {
   kbasep_js_release_privileged_ctx(&device,&ctx);kbasep_js_release_privileged_ctx(&device,&ctx);
   assert(puts==1 && pm_gets==pm_puts);goto done;
  } else if(!strncmp(name,"gate-",5)) {
   stopped();
   if(!strcmp(name,"gate-counter-pending"))device.hwaccess.backend.pen_counter_pending=true;
   if(!strcmp(name,"gate-counter-owned"))device.hwaccess.backend.pen_counter_disabled=true;
   if(!strcmp(name,"gate-powered"))device.pm.backend.gpu_powered=true;
   if(!strcmp(name,"gate-rings"))device.hwaccess.backend.pen_reset_ring_retired=false;
   assert(pen_mali_privileged_retire(&ctx)==-EINVAL && !puts && ctx.pen_privileged_ref_held && !ctx.pen_privileged_revoked);
   device.hwaccess.backend.pen_counter_pending=device.hwaccess.backend.pen_counter_disabled=false;stopped();
  } else if(!strcmp(name,"unproven")) {
   assert(pen_mali_privileged_retire(&ctx)==-EINVAL && !puts);stopped();
  } else if(!strcmp(name,"release-race")) {
   stopped();pause_pm=true;pthread_t a,b;assert(!pthread_create(&a,NULL,release_thread,NULL));
   pthread_mutex_lock(&events);while(pm_entered!=1)timed_wait();pthread_mutex_unlock(&events);
   assert(!pthread_create(&b,NULL,release_thread,NULL));
   pthread_mutex_lock(&events);while(pm_entered!=2)timed_wait();pthread_mutex_unlock(&events);
   allow(&allow_pm);assert(!pthread_join(b,NULL));assert(!pthread_join(a,NULL));
   assert(puts==1 && pm_gets==pm_puts);goto done;
  } else if(!strcmp(name,"wait-physical")) {
   atomic_store(&device.error,-EIO);pthread_t a;assert(!pthread_create(&a,NULL,release_thread,NULL));await(&physical_wait_entered);
   assert(!puts);stopped();assert(!pthread_join(a,NULL));assert(puts==1);goto done;
  }
  stopped();assert(!pen_mali_privileged_retire(&ctx));assert(puts==1);
  assert(!pen_mali_privileged_retire(&ctx));
#endif
  kbasep_js_release_privileged_ctx(&device,&ctx);
  kbasep_js_release_privileged_ctx(&device,&ctx);
  assert(puts==1);
 }
 goto done;
done:
 assert(atomic_load(&ctx.refs)==1 && !pm_active && !held_locks);
 return 0;
}
