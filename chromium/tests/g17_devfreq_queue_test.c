/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#define container_of(p,t,m) ((t *)((char *)(p)-offsetof(t,m)))
#define likely(x) (x)
#define dev_dbg(...) ((void)0)
#define dev_err(...) ((void)0)
#define WARN_ON(x) ({ bool bad=!!(x); assert(!bad); bad; })
#define DEVFREQ_GOV_SUSPEND 1
#define DEVFREQ_GOV_RESUME 2
typedef struct { int value; } atomic_t;
static int suspends,resumes,governor_calls,target_calls,pm_error;
static int fail_governor,fail_target;
static int atomic_inc_return(atomic_t *a) { suspends++; return ++a->value; }
static int atomic_dec_return(atomic_t *a) { resumes++; return --a->value; }
struct devfreq;
struct governor { int (*event_handler)(struct devfreq *,int,void *); };
struct devfreq { atomic_t suspend_count; struct governor *governor; unsigned long suspend_freq,resume_freq; int lock; };
static void mutex_lock(int *lock) { assert(!(*lock)++); }
static void mutex_unlock(int *lock) { assert((*lock)--==1); }
static int event_handler(struct devfreq *df,int event,void *data)
{ (void)df; (void)event; (void)data; governor_calls++; return fail_governor; }
static int devfreq_set_target(struct devfreq *df,unsigned long frequency,int flags)
{ (void)df; (void)frequency; (void)flags; target_calls++; return fail_target; }
#include "devfreq_core_reference_methods.inc"

enum kbase_devfreq_work_type { DEVFREQ_WORK_NONE,DEVFREQ_WORK_SUSPEND,DEVFREQ_WORK_RESUME };
struct work_struct { void (*function)(struct work_struct *); };
struct workqueue_struct { bool live; };
struct kbase_devfreq_queue_info {
	struct workqueue_struct *workq;
	struct work_struct work;
	enum kbase_devfreq_work_type req_type,acted_type;
	int transition_error,detach_error;
	bool suspend_ref_held,closed,drained;
};
struct kbase_device {
	struct kbase_devfreq_queue_info devfreq_queue;
	struct devfreq *devfreq;
	int hwaccess_lock;
	void *dev;
};
static struct kbase_device *current;
static struct workqueue_struct queue;
static struct work_struct *pending;
static bool allocation_fails,close_in_core;
static int pen_mali_pm_job_error(struct kbase_device *d) { (void)d; return pm_error; }
#define spin_lock_irqsave(l,f) do { (f)=0; assert(!(*l)++); } while (0)
#define spin_unlock_irqrestore(l,f) do { (void)(f); assert((*l)--==1); } while (0)
#define INIT_WORK(w,f) ((w)->function=(f))
static struct workqueue_struct *alloc_ordered_workqueue(const char *name,int flags)
{ (void)name; (void)flags; if (allocation_fails) return NULL; assert(!queue.live); queue.live=true; return &queue; }
static bool queue_work(struct workqueue_struct *q,struct work_struct *work)
{ assert(q==&queue && q->live); pending=work; return true; }
static void run_pending(void)
{ if (pending) { struct work_struct *work=pending; pending=NULL; work->function(work); } }
static void destroy_workqueue(struct workqueue_struct *q)
{ assert(q==&queue && q->live && !current->hwaccess_lock && !current->devfreq_queue.workq); run_pending(); q->live=false; }
/* A terminal close arriving while a core operation is running must not erase
 * that operation's real count change. The core API bodies above are unchanged.
 */
static int suspend_boundary(struct devfreq *df)
{
	int error=devfreq_suspend_device(df);
	if (close_in_core) current->devfreq_queue.closed=true;
	return error;
}
static int resume_boundary(struct devfreq *df)
{
	int error=devfreq_resume_device(df);
	if (close_in_core) current->devfreq_queue.closed=true;
	return error;
}
#define devfreq_suspend_device suspend_boundary
#define devfreq_resume_device resume_boundary
#include "devfreq_queue_actual_methods.inc"
#undef devfreq_suspend_device
#undef devfreq_resume_device

static void request(struct kbase_device *d,enum kbase_devfreq_work_type type)
{ kbase_devfreq_enqueue_work(d,type); run_pending(); }
int main(int argc,char **argv)
{
	assert(argc==2); const char *scenario=argv[1];
	struct governor governor={ .event_handler=event_handler };
	struct devfreq df={ .governor=&governor };
	struct kbase_device d={ .devfreq=&df }; current=&d;
	if (!strcmp(scenario,"alloc-fail")) allocation_fails=true;
	assert(kbase_devfreq_work_init(&d)==(allocation_fails?-ENOMEM:0));
	if (allocation_fails) { assert(!d.devfreq_queue.workq); return 0; }
	if (!strcmp(scenario,"suspend-error") || !strcmp(scenario,"suspend-retry") || !strcmp(scenario,"close-during-error"))
		fail_governor=-EIO;
	if (!strcmp(scenario,"target-error")) { df.suspend_freq=100; fail_target=-EIO; }
	if (!strcmp(scenario,"foreign")) df.suspend_count.value=3;
	if (!strcmp(scenario,"pm-failed")) pm_error=-EIO;
	if (!strcmp(scenario,"closed")) d.devfreq_queue.closed=true;
	if (!strncmp(scenario,"close-during",12)) close_in_core=true;
	if (!strcmp(scenario,"pending-close")) {
		kbase_devfreq_enqueue_work(&d,DEVFREQ_WORK_SUSPEND);
		assert(pending); kbase_devfreq_work_term(&d);
		assert(!suspends && !resumes); return 0;
	}
	request(&d,DEVFREQ_WORK_SUSPEND);
	if (pm_error || !strcmp(scenario,"closed")) {
		assert(!suspends && !resumes);
	} else if (fail_governor || fail_target) {
		assert(d.devfreq_queue.acted_type==DEVFREQ_WORK_RESUME);
		assert(d.devfreq_queue.transition_error==-EIO && d.devfreq_queue.suspend_ref_held);
		assert(df.suspend_count.value==1 && suspends==1);
		request(&d,DEVFREQ_WORK_RESUME); request(&d,DEVFREQ_WORK_SUSPEND);
		assert(suspends==1 && !resumes);
	} else if (close_in_core) {
		assert(d.devfreq_queue.suspend_ref_held && df.suspend_count.value==1);
		request(&d,DEVFREQ_WORK_RESUME); assert(!resumes);
	} else {
		assert(d.devfreq_queue.suspend_ref_held && d.devfreq_queue.acted_type==DEVFREQ_WORK_SUSPEND);
		request(&d,DEVFREQ_WORK_SUSPEND); assert(suspends==1);
		if (!strcmp(scenario,"resume-error")) fail_governor=-EIO;
		if (!strcmp(scenario,"resume-target-error")) { df.resume_freq=100; fail_target=-EIO; }
		request(&d,DEVFREQ_WORK_RESUME);
		assert(!d.devfreq_queue.suspend_ref_held && resumes==1);
		assert(df.suspend_count.value==(!strcmp(scenario,"foreign")?3:0));
		if (fail_governor || fail_target) {
			assert(d.devfreq_queue.transition_error==-EIO && d.devfreq_queue.acted_type==DEVFREQ_WORK_SUSPEND);
			request(&d,DEVFREQ_WORK_RESUME); assert(resumes==1);
		} else {
			assert(d.devfreq_queue.acted_type==DEVFREQ_WORK_RESUME);
			request(&d,DEVFREQ_WORK_RESUME); assert(resumes==1);
		}
	}
	kbase_devfreq_work_term(&d);
	assert(!d.devfreq_queue.workq && !pending && !queue.live && !d.hwaccess_lock);
	return 0;
}
