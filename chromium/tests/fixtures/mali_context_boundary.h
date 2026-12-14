// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
#ifndef PEN_MALI_CONTEXT_BOUNDARY_H
#define PEN_MALI_CONTEXT_BOUNDARY_H
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
struct mutex { pthread_mutex_t native; };
static void mutex_init(struct mutex *m) {assert(!pthread_mutex_init(&m->native,NULL));}
static void mutex_lock(struct mutex *m) {assert(!pthread_mutex_lock(&m->native));}
static void mutex_unlock(struct mutex *m) {assert(!pthread_mutex_unlock(&m->native));}
static void mutex_destroy(struct mutex *m) {assert(!pthread_mutex_destroy(&m->native));}
struct list_head { struct list_head *next,*prev; };
#define INIT_LIST_HEAD(h) do {(h)->next=(h);(h)->prev=(h);}while(0)
static void list_add(struct list_head *n,struct list_head *h)
{n->next=h->next;n->prev=h;h->next->prev=n;h->next=n;}
static void list_del_init(struct list_head *n)
{n->next->prev=n->prev;n->prev->next=n->next;INIT_LIST_HEAD(n);}
#define container_of(p,t,m) ((t *)((char *)(p)-offsetof(t,m)))
#define list_entry(p,t,m) container_of(p,t,m)
#define list_for_each_entry(p,h,m) for(struct list_head *_n=(h)->next;_n!=(h)&&((p)=container_of(_n,__typeof__(*(p)),m),true);_n=_n->next)
#define list_for_each_safe(p,n,h) for((p)=(h)->next,(n)=(p)->next;(p)!=(h);(p)=(n),(n)=(p)->next)
typedef struct { atomic_int value; }atomic_t;
typedef struct { atomic_uint wakes; }wait_queue_head_t;
#define BASE_JD_ATOM_COUNT 4
#define KBASE_RESET_GPU_FAILED 5
#define CONFIG_DEBUG_FS 1
#define IS_ENABLED(v) (v)
#define KBASE_DEBUG_ASSERT(v) assert(v)
#define KBASE_KTRACE_ADD_JM(d,...) ((void)(d))
static bool warn_on(bool value){assert(!value);return value;}
#define WARN_ON(v) warn_on(v)
#define dev_dbg(...) ((void)0)
#define KBASE_FILE_COMPLETE 1
struct kbase_jd_atom { struct list_head queue;wait_queue_head_t completed; };
struct kbase_device {
	struct mutex kctx_list_lock,hwaccess_lock;struct list_head kctx_list;
	struct {struct {atomic_t reset_gpu;bool pen_reset_quiesced;
#ifdef PEN_GPU_STOCK_CONTEXT_DRAIN
	bool pen_reset_ring_retired;
#endif
	}backend;}hwaccess;
	struct {struct {bool gpu_powered;}backend;}pm;
#ifdef PEN_GPU_STOCK_CONTEXT_DRAIN
	struct list_head pen_contexts;wait_queue_head_t pen_context_wait;
	atomic_t pen_context_pending,pen_context_closing;bool pen_context_gate_closed;
	void *dev;
#endif
};
struct kbase_context {
	struct kbase_device *kbdev;struct list_head kctx_list_link;
	atomic_t pen_fatal_refs;wait_queue_head_t pen_fatal_wait;struct mutex pen_cancel_lock;
	bool pen_fatal_ready,pen_fatal_closing,pen_fatal_seen,pen_cancel_issued;
	struct {struct mutex lock;struct kbase_jd_atom atoms[BASE_JD_ATOM_COUNT];
#ifdef PEN_GPU_STOCK_CONTEXT_DRAIN
	atomic_int job_nr;wait_queue_head_t zero_jobs_wait;void *job_done_wq;
	struct {struct {struct mutex jsctx_mutex;wait_queue_head_t is_scheduled_wait;}ctx;}sched_info;
#endif
	}jctx;
	struct list_head waiting_soft_jobs;int soft_job_timeout;
	atomic_int jobs;unsigned zaps,soft_cancels,waits,debug_unblocks;
#ifdef PEN_GPU_STOCK_CONTEXT_DRAIN
	struct list_head pen_context_link;bool pen_context_tracked,pen_context_drained,pen_context_close_counted;
	atomic_t work_count;atomic_int flags;unsigned long api_version;void *filp;
	unsigned create_flags;int mem_pools;
#endif
};
struct file {void *private_data;};
struct kbase_file {struct file *filp;struct kbase_device *kbdev;struct kbase_context *kctx;atomic_t setup_state;};
static pthread_mutex_t events=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t event_cv=PTHREAD_COND_INITIALIZER;
static bool pause_cancel,entered_cancel,continue_cancel,pause_zero,entered_zero,continue_zero;
static bool entered_wait;
static atomic_bool close_returned;
static struct kbase_context *watched;
static int job_error=-EIO;
static unsigned debug_teardowns,devices_released;
static void atomic_set(atomic_t *p,int n) {atomic_store(&p->value,n);}
static int atomic_read(atomic_t *p) {return atomic_load(&p->value);}
static void atomic_inc(atomic_t *p) {atomic_fetch_add(&p->value,1);}
static bool atomic_dec_and_test(atomic_t *p)
{
	bool zero=atomic_fetch_sub(&p->value,1)==1;
	if (zero&&pause_zero) {
		pthread_mutex_lock(&events);entered_zero=true;pthread_cond_broadcast(&event_cv);
		while(!continue_zero)pthread_cond_wait(&event_cv,&events);
		pthread_mutex_unlock(&events);
	}
	return zero;
}
static void init_waitqueue_head(wait_queue_head_t *q) {atomic_init(&q->wakes,0);}
static void wake_up(wait_queue_head_t *q)
{
	if(watched&&q==&watched->pen_fatal_wait)assert(!atomic_load(&close_returned));
	atomic_fetch_add(&q->wakes,1);pthread_mutex_lock(&events);
	pthread_cond_broadcast(&event_cv);pthread_mutex_unlock(&events);
}
static void timed_wait(void)
{
	struct timespec until;clock_gettime(CLOCK_REALTIME,&until);until.tv_nsec+=1000000;
	if(until.tv_nsec>=1000000000){++until.tv_sec;until.tv_nsec-=1000000000;}
	int result=pthread_cond_timedwait(&event_cv,&events,&until);assert(!result||result==ETIMEDOUT);
}
#define wait_event(q,p) do{(void)(&(q));pthread_mutex_lock(&events); \
	if(watched&&&(q)==&watched->pen_fatal_wait){entered_wait=true;pthread_cond_broadcast(&event_cv);} \
	while(!(p)){timed_wait();}pthread_mutex_unlock(&events);}while(0)
#define spin_lock_irqsave(p,f) do{(f)=0;mutex_lock(p);}while(0)
#define spin_unlock_irqrestore(p,f) do{(void)(f);mutex_unlock(p);}while(0)
void kbase_jd_cancel_context(struct kbase_context *kctx);
#ifdef PEN_GPU_STOCK_CONTEXT_DRAIN
static void assert_context_list_not_owned(struct kbase_device *d);
#endif
static int pen_mali_pm_job_error(struct kbase_device *d) {(void)d;return job_error;}
static void kbase_js_zap_context(struct kbase_context *c)
{
#ifdef PEN_GPU_STOCK_CONTEXT_DRAIN
	assert_context_list_not_owned(c->kbdev);
#else
	assert(!pthread_mutex_trylock(&c->kbdev->kctx_list_lock.native));
	pthread_mutex_unlock(&c->kbdev->kctx_list_lock.native);
#endif
	++c->zaps;
	if(pause_cancel){pthread_mutex_lock(&events);entered_cancel=true;pthread_cond_broadcast(&event_cv);
		while(!continue_cancel){pthread_cond_wait(&event_cv,&events);}pthread_mutex_unlock(&events);}
}
static void del_timer_sync(int *timer) {(void)timer;}
static void kbase_cancel_soft_job(struct kbase_jd_atom *a)
{struct kbase_context *c=container_of(a,struct kbase_context,jctx.atoms[0]);++c->soft_cancels;list_del_init(&a->queue);}
static void kbase_debug_job_fault_kctx_unblock(struct kbase_context *c) {++c->debug_unblocks;}
static void kbase_jm_wait_for_zero_jobs(struct kbase_context *c)
{++c->waits;pthread_mutex_lock(&events);while(atomic_load(&c->jobs))timed_wait();pthread_mutex_unlock(&events);}
static void kbasep_mem_profile_debugfs_remove(struct kbase_context *c)
{assert(c->pen_fatal_closing&&!atomic_read(&c->pen_fatal_refs));++debug_teardowns;}
static void kbase_context_debugfs_term(struct kbase_context *c)
{assert(c->pen_fatal_closing&&!atomic_read(&c->pen_fatal_refs));++debug_teardowns;}
static void kbase_release_device(struct kbase_device *d){assert(d);++devices_released;}
static void kfree(void *p){free(p);}
#endif
