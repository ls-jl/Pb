/* SPDX-License-Identifier: GPL-2.0-only */
#ifndef GPU_DEVFREQ_BOUNDARY_H
#define GPU_DEVFREQ_BOUNDARY_H
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <stdio.h>
#include <errno.h>
#include <pthread.h>
#include <sched.h>
#include <stdatomic.h>
#define container_of(p,t,m) ((t *)((char *)(p)-offsetof(t,m)))
#define GFP_KERNEL 0
#define WQ_MEM_RECLAIM 1
#define THIS_MODULE ((void *)1)
#define EXPORT_SYMBOL_GPL(x)
#define ERR_PTR(x) ((void *)(intptr_t)(x))
#define PTR_ERR(x) ((long)(intptr_t)(x))
#define IS_ERR(x) ((uintptr_t)(x) >= (uintptr_t)-4095)
#define WARN_ON(x) ({ bool warn=!!(x); if (warn) abort(); warn; })
#define dev_warn(...) ((void)0)
typedef unsigned int u32;
struct device { int refs; void *data; struct device *parent; struct device_node *of_node; };
struct devfreq_dev_status { unsigned long current_frequency; };
struct devfreq_dev_profile {
	unsigned long initial_freq;
	unsigned int polling_ms;
	int timer;
	int (*target)(struct device *, unsigned long *, u32);
	int (*get_dev_status)(struct device *, struct devfreq_dev_status *);
	int (*get_cur_freq)(struct device *, unsigned long *);
	void (*exit)(struct device *);
	unsigned long *freq_table;
	unsigned int max_state;
};
struct devfreq_simple_ondemand_data { unsigned int upthreshold, downdifferential; };
struct devfreq { struct devfreq_dev_profile *profile; struct devfreq_simple_ondemand_data *data; struct device *parent; struct device dev; };
struct mutex { pthread_mutex_t lock; };
static _Atomic(struct mutex *) watched_join_mutex;
static atomic_bool joined_mutex_attempted;
static void mutex_init(struct mutex *m) {
	pthread_mutexattr_t attr;
	assert(!pthread_mutexattr_init(&attr));
	assert(!pthread_mutexattr_settype(&attr,PTHREAD_MUTEX_ERRORCHECK));
	assert(!pthread_mutex_init(&m->lock,&attr));
	assert(!pthread_mutexattr_destroy(&attr));
}
static void mutex_lock(struct mutex *m) {
	if (atomic_load(&watched_join_mutex)==m) atomic_store(&joined_mutex_attempted,true);
	assert(!pthread_mutex_lock(&m->lock));
}
static void mutex_unlock(struct mutex *m) { assert(!pthread_mutex_unlock(&m->lock)); }
#define DEFINE_SPINLOCK(n) pthread_mutex_t n=PTHREAD_MUTEX_INITIALIZER
#define spin_lock_irqsave(l,f) do { (f)=0; assert(!pthread_mutex_lock(l)); } while (0)
#define spin_unlock_irqrestore(l,f) do { (void)(f); assert(!pthread_mutex_unlock(l)); } while (0)
typedef struct { atomic_int value; } refcount_t;
static void refcount_set(refcount_t *r,int n) { atomic_store(&r->value,n); }
static bool refcount_inc_not_zero(refcount_t *r) {
	int old=atomic_load(&r->value);
	while (old && !atomic_compare_exchange_weak(&r->value,&old,old+1)) {}
	return old!=0;
}
static bool refcount_dec_and_test(refcount_t *r) { int old=atomic_fetch_sub(&r->value,1); assert(old>0); return old==1; }
struct work_struct { void (*function)(struct work_struct *); };
struct workqueue_struct { bool live; };
struct rcu_head { void (*function)(struct rcu_head *); };
static struct workqueue_struct mock_queue;
#ifdef PEN_DEVFREQ_CLIENT_TEST
static struct workqueue_struct client_queue;
static struct work_struct *client_work;
static bool client_queue_failure, client_notifier_live, client_cooling_live;
static void (*client_add_hook)(void),(*client_remove_hook)(void);
#endif
static struct work_struct *retire_work;
static struct rcu_head *rcu_work;
static int modules, allocations, allocation_at, fail_allocation_at, adds, removes, warnings;
static bool module_going, queue_failure, late_exit, add_error, add_error_exits, remove_error;
static struct devfreq registered;
#ifndef PEN_DEVFREQ_CLIENT_TEST
static int core_suspend_count,core_resume_calls,core_resume_error;
static int __attribute__((unused)) devfreq_resume_device(struct devfreq *df)
{
	unsigned long frequency=100;
	assert(df==&registered && df->profile->target(df->parent,&frequency,0)==-ENODEV);
	assert(core_suspend_count>0); core_suspend_count--; core_resume_calls++;
	return core_resume_error;
}
#endif
static void *kzalloc(size_t n,int flags) {
	(void)flags;
	if (++allocation_at==fail_allocation_at) return NULL;
	void *p=calloc(1,n); assert(p); allocations++; return p;
}
static void *kmemdup(const void *source,size_t n,int flags) {
	void *p=kzalloc(n,flags); if (p) memcpy(p,source,n); return p;
}
static void kfree(void *p) { if (p) { assert(allocations>0); allocations--; free(p); } }
static bool try_module_get(void *m) { (void)m; if (module_going) return false; modules++; return true; }
static void module_put(void *m) { (void)m; assert(modules>0); modules--; }
static struct device *get_device(struct device *d) { d->refs++; return d; }
static void put_device(struct device *d) { assert(d->refs>1); d->refs--; }
static struct workqueue_struct *alloc_ordered_workqueue(const char *name,int flags) {
	(void)name; (void)flags;
#ifdef PEN_DEVFREQ_CLIENT_TEST
	if (!strcmp(name,"devfreq_workq")) {
		if (client_queue_failure) return NULL;
		assert(!client_queue.live); client_queue.live=true; return &client_queue;
	}
#endif
	if (queue_failure) return NULL;
	assert(!mock_queue.live); mock_queue.live=true; return &mock_queue;
}
#define INIT_WORK(w,f) ((w)->function=(f))
static bool queue_work(struct workqueue_struct *q,struct work_struct *work) {
#ifdef PEN_DEVFREQ_CLIENT_TEST
	if (q==&client_queue) { assert(q->live); client_work=work; return true; }
#endif
	assert(q==&mock_queue && q->live && !retire_work); retire_work=work; return true;
}
static void run_retire(void) { if (retire_work) { struct work_struct *w=retire_work; retire_work=NULL; w->function(w); } }
static void destroy_workqueue(struct workqueue_struct *q) {
#ifdef PEN_DEVFREQ_CLIENT_TEST
	if (q==&client_queue) {
		assert(q->live); if (client_work) { struct work_struct *w=client_work; client_work=NULL; w->function(w); }
		q->live=false; return;
	}
#endif
	assert(q==&mock_queue && q->live); run_retire(); q->live=false;
}
static void call_rcu(struct rcu_head *head,void (*function)(struct rcu_head *)) {
	assert(!rcu_work); head->function=function; rcu_work=head;
}
static void rcu_barrier(void) { if (rcu_work) { struct rcu_head *head=rcu_work; rcu_work=NULL; head->function(head); } }
static void release_core(void) {
	assert(registered.profile && registered.profile->exit);
	void (*exit)(struct device *)=registered.profile->exit;
	registered.profile=NULL; registered.data=NULL;
	exit(registered.parent);
}
static struct devfreq *devfreq_add_device(struct device *parent,struct devfreq_dev_profile *profile,const char *governor,void *data) {
	assert(!strcmp(governor,"simple_ondemand")); adds++;
	registered=(struct devfreq){ .profile=profile,.data=data,.parent=parent,.dev={.parent=parent} };
#ifdef PEN_DEVFREQ_CLIENT_TEST
	if (client_add_hook) client_add_hook();
#endif
	if (add_error) {
		if (add_error_exits) release_core();
		else if (!late_exit) { registered.profile=NULL; registered.data=NULL; }
		return ERR_PTR(-EIO);
	}
	return &registered;
}
static int devfreq_remove_device(struct devfreq *d) {
	assert(d==&registered); removes++;
#ifdef PEN_DEVFREQ_CLIENT_TEST
	if (client_remove_hook) client_remove_hook();
#endif
#ifdef PEN_DEVFREQ_CLIENT_TEST
	assert(!client_queue.live && !client_notifier_live && !client_cooling_live);
#endif
#ifndef LEGACY_CLIENT_CONTROL
	unsigned long frequency=100;
	assert(d->profile->target(d->parent,&frequency,0)==-ENODEV);
#endif
	if (remove_error) return -EIO;
	if (!late_exit) release_core();
	return 0;
}
#endif
