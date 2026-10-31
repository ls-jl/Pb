/* Execute production methods; workqueue and runtime-power services are mocks. */
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>

enum kbase_devfreq_work_type {
	DEVFREQ_WORK_NONE, DEVFREQ_WORK_SUSPEND, DEVFREQ_WORK_RESUME
};
struct work_struct { bool initialized; };
struct workqueue_struct { bool live; };
struct kbase_device;
struct device { struct kbase_device *data; };
struct kbase_devfreq_queue_info {
	struct workqueue_struct *workq;
	struct work_struct work;
	enum kbase_devfreq_work_type req_type, acted_type;
};
struct kbase_device {
	struct device *dev;
	int hwaccess_lock;
	struct kbase_devfreq_queue_info devfreq_queue;
	void *devfreq;
	struct { struct { int (*callback_power_runtime_on)(struct kbase_device *); } backend; } pm;
	bool is_runtime_resumed;
};
static struct kbase_device *current;
static struct workqueue_struct queue;
static bool alloc_fails, enqueue_on_publish;
static int power_result, calls, metrics, enqueues, destroys, locks, inits;
static enum kbase_devfreq_work_type last_request;
#define dev_dbg(...) ((void)0)
#define WARN_ON(x) assert(!(x))
#define likely(x) (x)
#define spin_lock_irqsave(l, f) do { (void)(l); (f)=0; assert(!locks++); } while (0)
static void unlock(void);
#define spin_unlock_irqrestore(l, f) do { (void)(l); (void)(f); assert(locks--==1); unlock(); } while (0)
static void kbase_devfreq_suspend_resume_worker(struct work_struct *work)
{
	assert(work->initialized);
}
static void initialize(struct work_struct *work)
{
	/* Any runtime callback may enqueue once the public pointer is non-NULL. */
	assert(current->devfreq_queue.workq==NULL);
	work->initialized=true;
	inits++;
}
#define INIT_WORK(w, fn) do { (void)(fn); initialize(w); } while (0)
static struct workqueue_struct *alloc_ordered_workqueue(const char *name, int flags)
{
	(void)name; (void)flags;
	assert(!locks);
	if (alloc_fails) return NULL;
	queue.live=true;
	return &queue;
}
static void queue_work(struct workqueue_struct *q, struct work_struct *work)
{
	assert(locks==1 && q==&queue && q->live && work->initialized);
	enqueues++;
	last_request=current->devfreq_queue.req_type;
}
static void destroy_workqueue(struct workqueue_struct *q)
{
	assert(q!=NULL);
	assert(q->live && !locks && !current->devfreq_queue.workq);
	q->live=false;
	destroys++;
}
static struct kbase_device *to_kbase_device(struct device *dev) { return dev->data; }
static void kbase_pm_metrics_start(struct kbase_device *dev) { (void)dev; metrics++; }
static int power_on(struct kbase_device *dev) { (void)dev; calls++; return power_result; }
void kbase_devfreq_enqueue_work(struct kbase_device *, enum kbase_devfreq_work_type);
#include "devfreq_publication_methods.inc"

static void unlock(void)
{
	if (enqueue_on_publish && current->devfreq_queue.workq) {
		enqueue_on_publish=false;
		kbase_devfreq_enqueue_work(current, DEVFREQ_WORK_SUSPEND);
	}
}
int main(int argc, char **argv)
{
	struct kbase_device d={0};
	struct device dev={ .data=&d };
	assert(argc==2);
	d.dev=&dev; current=&d; d.devfreq=&d;
	d.pm.backend.callback_power_runtime_on=power_on;
	if (!strcmp(argv[1], "publish") || !strcmp(argv[1], "publish-request")) {
		enqueue_on_publish=!strcmp(argv[1], "publish-request");
		assert(kbase_devfreq_work_init(&d)==0);
		assert(d.devfreq_queue.workq==&queue && inits==1);
		if (!strcmp(argv[1], "publish-request"))
			assert(enqueues==1 && last_request==DEVFREQ_WORK_SUSPEND &&
			       d.devfreq_queue.req_type==DEVFREQ_WORK_SUSPEND);
		else {
			assert(d.devfreq_queue.req_type==DEVFREQ_WORK_NONE);
			kbase_devfreq_enqueue_work(&d, DEVFREQ_WORK_SUSPEND);
			assert(enqueues==1 && last_request==DEVFREQ_WORK_SUSPEND);
		}
		kbase_devfreq_work_term(&d);
		kbase_devfreq_enqueue_work(&d, DEVFREQ_WORK_RESUME);
		assert(destroys==1 && enqueues==1 && !d.devfreq_queue.workq);
	} else if (!strcmp(argv[1], "allocation-failure")) {
		alloc_fails=true;
		assert(kbase_devfreq_work_init(&d)==-ENOMEM);
		assert(!d.devfreq_queue.workq && !enqueues);
		kbase_devfreq_enqueue_work(&d, DEVFREQ_WORK_SUSPEND);
		assert(!enqueues);
	} else if (!strcmp(argv[1], "empty-term")) {
		kbase_devfreq_work_term(&d);
		kbase_devfreq_work_term(&d);
		assert(!destroys && !locks);
	} else if (!strcmp(argv[1], "null-device")) {
		dev.data=NULL;
		assert(kbase_device_runtime_resume(&dev)==-ENODEV);
		assert(!calls && !metrics && !enqueues);
	} else if (!strcmp(argv[1], "resume-error-direct")) {
		power_result=-EIO;
		assert(kbase_device_runtime_resume(&dev)==-EIO);
		assert(!d.is_runtime_resumed);
		assert(!metrics && !enqueues && calls==1);
	} else {
		assert(kbase_devfreq_work_init(&d)==0);
		if (!strcmp(argv[1], "resume-error")) power_result=-EIO;
		else if (!strcmp(argv[1], "resume-positive")) power_result=1;
		else if (!strcmp(argv[1], "no-callback")) d.pm.backend.callback_power_runtime_on=NULL;
		else assert(!strcmp(argv[1], "resume-ok"));
		assert(kbase_device_runtime_resume(&dev)==power_result);
		if (power_result) {
			assert(!d.is_runtime_resumed);
			assert(!metrics && !enqueues && calls==1);
		} else {
			assert(d.is_runtime_resumed==(calls==1));
#ifdef CONFIG_MALI_BIFROST_DVFS
			assert(metrics==1);
#else
			assert(!metrics);
#endif
#ifdef CONFIG_MALI_BIFROST_DEVFREQ
			assert(enqueues==1 && last_request==DEVFREQ_WORK_RESUME);
#else
			assert(!enqueues);
#endif
		}
		kbase_devfreq_work_term(&d);
	}
	assert(!locks);
	return 0;
}
