/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef MALI_COUNTER_BOUNDARY_H
#define MALI_COUNTER_BOUNDARY_H
#include <assert.h>
#include <stdbool.h>
#include <pthread.h>
#include <stddef.h>
#include <string.h>
#include <errno.h>
#include <time.h>
struct work_struct { pthread_t thread; void (*fn)(struct work_struct *); bool queued, joined; };
struct completion { pthread_mutex_t lock; pthread_cond_t changed; bool done; };
struct kbase_device { unsigned hwaccess_lock; void *hwcnt_gpu_ctx;
	struct { struct { struct work_struct pen_counter_work; struct completion pen_counter_done;
		bool pen_counter_pending, pen_counter_disabled; int reset_gpu; } backend; } hwaccess; };
enum { KBASE_RESET_GPU_NOT_PENDING, KBASE_RESET_GPU_FAILED };
static pthread_mutex_t gate=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t changed=PTHREAD_COND_INITIALIZER;
static bool allow_disable, allow_tail=true, reject_queue, in_disable, flush_entered, returned;
static unsigned enables, disables, warnings, completed, waits, queues;
static void *system_unbound_wq=(void *)1;
#define container_of(p,t,m) ((t *)((char *)(p)-offsetof(t,m)))
#define INIT_WORK(w,f) do { memset((w),0,sizeof(*(w)));(w)->fn=(f); } while(0)
#define lockdep_assert_held(p) assert(*(p))
#define atomic_read(p) (*(p))
#define WARN_ON(p) ((p)?(++warnings,true):false)
static void init_completion(struct completion *c) {
	assert(!pthread_mutex_init(&c->lock,NULL));assert(!pthread_cond_init(&c->changed,NULL));c->done=false;
}
static void reinit_completion(struct completion *c) {
	assert(!pthread_mutex_lock(&c->lock));c->done=false;assert(!pthread_mutex_unlock(&c->lock));
}
static void complete(struct completion *c) {
	assert(!pthread_mutex_lock(&c->lock));c->done=true;assert(!pthread_cond_broadcast(&c->changed));
	assert(!pthread_mutex_unlock(&c->lock));
	assert(!pthread_mutex_lock(&gate));++completed;assert(!pthread_cond_broadcast(&changed));
	while(!allow_tail)assert(!pthread_cond_wait(&changed,&gate));
	assert(!pthread_mutex_unlock(&gate));
}
static unsigned msecs_to_jiffies(unsigned ms) { assert(ms==2000);return ms; }
static unsigned wait_for_completion_timeout(struct completion *c,unsigned ticks) {
	assert(ticks==2000);struct timespec deadline;assert(!clock_gettime(CLOCK_REALTIME,&deadline));
	deadline.tv_nsec+=50000000;if(deadline.tv_nsec>=1000000000){++deadline.tv_sec;deadline.tv_nsec-=1000000000;}
	assert(!pthread_mutex_lock(&c->lock));++waits;int error=0;
	while(!c->done && !error)error=pthread_cond_timedwait(&c->changed,&c->lock,&deadline);
	assert(!error || error==ETIMEDOUT);bool done=c->done;if(done)c->done=false;
	assert(!pthread_mutex_unlock(&c->lock));return done?1:0;
}
static void kbase_hwcnt_context_disable(void *p) {
	struct kbase_device *d=p;assert(!d->hwaccess_lock);
	assert(!pthread_mutex_lock(&gate));in_disable=true;assert(!pthread_cond_broadcast(&changed));
	while(!allow_disable)assert(!pthread_cond_wait(&changed,&gate));
	++disables;assert(!pthread_mutex_unlock(&gate));
}
static void kbase_hwcnt_context_enable(void *p) {
	struct kbase_device *d=p;assert(d->hwaccess_lock && disables>enables);++enables;
}
static void *run_work(void *p) { struct work_struct *w=p;w->fn(w);return NULL; }
static bool queue_work(void *q,struct work_struct *w) {
	assert(q==system_unbound_wq);++queues;if(reject_queue)return false;
	assert(!w->queued || w->joined);w->queued=true;w->joined=false;assert(!pthread_create(&w->thread,NULL,run_work,w));return true;
}
static void flush_work(struct work_struct *w) {
	assert(!pthread_mutex_lock(&gate));flush_entered=true;assert(!pthread_cond_broadcast(&changed));
	assert(!pthread_mutex_unlock(&gate));
	if(w->queued && !w->joined){assert(!pthread_join(w->thread,NULL));w->joined=true;}
}
static void cancel_work_sync(struct work_struct *w) { flush_work(w); }
#endif
