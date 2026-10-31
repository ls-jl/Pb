// SPDX-License-Identifier: GPL-2.0-only
/* Keep delayed devfreq release independent of the client device allocation. */
#include <linux/module.h>
#include <linux/device.h>
#include <linux/err.h>
#include <linux/errno.h>
#include <linux/slab.h>
#include <linux/mutex.h>
#include <linux/spinlock.h>
#include <linux/refcount.h>
#include <linux/rcupdate.h>
#include <linux/workqueue.h>
#include "pen_gpu_devfreq.h"

struct pen_gpu_devfreq {
	struct rcu_head core_exit;
	struct work_struct retire;
	struct mutex calls;
	refcount_t refs;
	struct device *parent;
	struct devfreq *devfreq;
	struct devfreq_dev_profile profile;
	struct devfreq_simple_ondemand_data data;
	int (*target)(struct device *, unsigned long *, u32);
	int (*status)(struct device *, struct devfreq_dev_status *);
	int (*frequency)(struct device *, unsigned long *);
	bool attached;
	bool closing;
	bool exited;
};

static DEFINE_SPINLOCK(pen_devfreq_registry_lock);
static struct pen_gpu_devfreq *pen_devfreq_registration;
static struct workqueue_struct *pen_devfreq_retire_queue;
void pen_gpu_devfreq_core_exit(struct device *parent);

static void pen_devfreq_retire(struct work_struct *work)
{
	struct pen_gpu_devfreq *owner = container_of(work, struct pen_gpu_devfreq, retire);
	unsigned long flags;

	spin_lock_irqsave(&pen_devfreq_registry_lock, flags);
	WARN_ON(pen_devfreq_registration != owner);
	pen_devfreq_registration = NULL;
	spin_unlock_irqrestore(&pen_devfreq_registry_lock, flags);
	kfree(owner->profile.freq_table);
	/* Parent device release may sleep; never do this in the RCU callback. */
	put_device(owner->parent);
	kfree(owner);
	module_put(THIS_MODULE);
}

static void pen_devfreq_put(struct pen_gpu_devfreq *owner)
{
	if (refcount_dec_and_test(&owner->refs))
		queue_work(pen_devfreq_retire_queue, &owner->retire);
}

static struct pen_gpu_devfreq *pen_devfreq_get(struct device *parent)
{
	struct pen_gpu_devfreq *owner;
	unsigned long flags;

	spin_lock_irqsave(&pen_devfreq_registry_lock, flags);
	owner = pen_devfreq_registration;
	if (!owner || owner->parent != parent || !refcount_inc_not_zero(&owner->refs))
		owner = NULL;
	spin_unlock_irqrestore(&pen_devfreq_registry_lock, flags);
	return owner;
}

static int pen_devfreq_target(struct device *parent, unsigned long *frequency, u32 flags)
{
	struct pen_gpu_devfreq *owner = pen_devfreq_get(parent);
	int error = -ENODEV;

	if (!owner)
		return error;
	mutex_lock(&owner->calls);
	if (owner->attached)
		error = owner->target(parent, frequency, flags);
	mutex_unlock(&owner->calls);
	pen_devfreq_put(owner);
	return error;
}

static int pen_devfreq_status(struct device *parent, struct devfreq_dev_status *status)
{
	struct pen_gpu_devfreq *owner = pen_devfreq_get(parent);
	int error = -ENODEV;

	if (!owner)
		return error;
	mutex_lock(&owner->calls);
	if (owner->attached)
		error = owner->status(parent, status);
	mutex_unlock(&owner->calls);
	pen_devfreq_put(owner);
	return error;
}

static int pen_devfreq_frequency(struct device *parent, unsigned long *frequency)
{
	struct pen_gpu_devfreq *owner = pen_devfreq_get(parent);
	int error = -ENODEV;

	if (!owner)
		return error;
	mutex_lock(&owner->calls);
	if (owner->attached && owner->frequency)
		error = owner->frequency(parent, frequency);
	mutex_unlock(&owner->calls);
	pen_devfreq_put(owner);
	return error;
}

static void pen_devfreq_close_locked(struct pen_gpu_devfreq *owner)
{
	owner->attached = false;
	owner->target = NULL;
	owner->status = NULL;
	owner->frequency = NULL;
}

/* Called by the ARM64 trampoline while the core still owns its profile lease.
 * Core devfreq release follows governor/monitor and QoS-notifier joins. Valid
 * external users must hold their devfreq device reference through callbacks.
 */
struct rcu_head *pen_gpu_devfreq_prepare_core_exit(struct device *parent)
{
	struct pen_gpu_devfreq *owner = pen_devfreq_get(parent);
	struct rcu_head *head = NULL;

	if (!owner)
		return NULL;
	mutex_lock(&owner->calls);
	if (!WARN_ON(owner->exited)) {
		owner->exited = true;
		pen_devfreq_close_locked(owner);
		head = &owner->core_exit;
	}
	mutex_unlock(&owner->calls);
	pen_devfreq_put(owner);
	return head;
}

void pen_gpu_devfreq_core_exit_rcu(struct rcu_head *head)
{
	struct pen_gpu_devfreq *owner = container_of(head, struct pen_gpu_devfreq, core_exit);

	pen_devfreq_put(owner);
}

struct devfreq *pen_gpu_devfreq_add(struct device *parent,
	const struct devfreq_dev_profile *profile,
	const struct devfreq_simple_ondemand_data *data)
{
	struct pen_gpu_devfreq *owner;
	struct devfreq *devfreq;
	unsigned long flags;
	unsigned int i;
	bool descending;

	if (!parent || IS_ERR(parent) || !profile || !data || profile->exit ||
	    !profile->target || !profile->get_dev_status || !profile->freq_table ||
	    !profile->max_state || profile->max_state > 256 || !pen_devfreq_retire_queue)
		return ERR_PTR(-EINVAL);
	/* Mali enumerates OPPs from highest to lowest; core devfreq supports both. */
	descending = profile->max_state > 1 && profile->freq_table[0] > profile->freq_table[1];
	for (i = 0; i < profile->max_state; i++)
		if (!profile->freq_table[i] || (i && (descending ?
		    profile->freq_table[i] >= profile->freq_table[i - 1] :
		    profile->freq_table[i] <= profile->freq_table[i - 1])))
			return ERR_PTR(-EINVAL);
	owner = kzalloc(sizeof(*owner), GFP_KERNEL);
	if (!owner)
		return ERR_PTR(-ENOMEM);
	owner->profile = *profile;
	owner->profile.freq_table = kmemdup(profile->freq_table,
		profile->max_state * sizeof(*profile->freq_table), GFP_KERNEL);
	if (!owner->profile.freq_table) {
		kfree(owner);
		return ERR_PTR(-ENOMEM);
	}
	if (!try_module_get(THIS_MODULE)) {
		kfree(owner->profile.freq_table);
		kfree(owner);
		return ERR_PTR(-ESHUTDOWN);
	}
	owner->parent = get_device(parent);
	owner->target = profile->target;
	owner->status = profile->get_dev_status;
	owner->frequency = profile->get_cur_freq;
	owner->profile.target = pen_devfreq_target;
	owner->profile.get_dev_status = pen_devfreq_status;
	owner->profile.get_cur_freq = owner->frequency ? pen_devfreq_frequency : NULL;
	owner->profile.exit = pen_gpu_devfreq_core_exit;
	owner->data = *data;
	owner->attached = true;
	mutex_init(&owner->calls);
	INIT_WORK(&owner->retire, pen_devfreq_retire);
	/* A client lease plus a possibly registered core lease. An ERR return alone
	 * cannot distinguish an early failure from delayed core device release.
	 */
	refcount_set(&owner->refs, 2);
	spin_lock_irqsave(&pen_devfreq_registry_lock, flags);
	if (pen_devfreq_registration) {
		spin_unlock_irqrestore(&pen_devfreq_registry_lock, flags);
		put_device(owner->parent);
		kfree(owner->profile.freq_table);
		kfree(owner);
		module_put(THIS_MODULE);
		return ERR_PTR(-EBUSY);
	}
	pen_devfreq_registration = owner;
	spin_unlock_irqrestore(&pen_devfreq_registry_lock, flags);
	devfreq = devfreq_add_device(parent, &owner->profile, "simple_ondemand", &owner->data);
	mutex_lock(&owner->calls);
	if (IS_ERR(devfreq))
		pen_devfreq_close_locked(owner);
	else
		owner->devfreq = devfreq;
	mutex_unlock(&owner->calls);
	if (IS_ERR(devfreq)) {
		dev_warn(parent, "pen devfreq add failed=%ld; core release may remain outstanding\n", PTR_ERR(devfreq));
		pen_devfreq_put(owner); /* Client is detached; never guess away core ownership. */
	}
	return devfreq;
}
EXPORT_SYMBOL_GPL(pen_gpu_devfreq_add);

static int pen_devfreq_remove_owned(struct device *parent, struct devfreq *devfreq,
	bool return_suspend, bool *returned)
{
	struct pen_gpu_devfreq *owner = pen_devfreq_get(parent);
	int error;

	if (!owner)
		return -ENOENT;
	mutex_lock(&owner->calls);
	if (!devfreq || IS_ERR(devfreq) || owner->devfreq != devfreq || owner->closing) {
		mutex_unlock(&owner->calls);
		pen_devfreq_put(owner);
		return -EINVAL;
	}
	owner->closing = true;
	pen_devfreq_close_locked(owner);
	mutex_unlock(&owner->calls);
	if (return_suspend) {
		/* Core decrements the real count before target/governor errors.
		 * Callbacks are sealed: this cannot re-enter the retired client.
		 * Unregister below joins any governor work that resume may rearm.
		 */
		error = devfreq_resume_device(devfreq);
		*returned = true;
		if (error)
			dev_warn(parent, "pen devfreq owned suspend returned; closed resume status=%d\n", error);
	}
	/* Core release can call back synchronously; never hold calls/registry here. */
	error = devfreq_remove_device(devfreq);
	if (error)
		dev_warn(parent, "pen devfreq remove failed=%d; detached core retained\n", error);
	pen_devfreq_put(owner); /* Original client lease. */
	pen_devfreq_put(owner); /* This remove call's lookup. */
	return error;
}

int pen_gpu_devfreq_remove(struct device *parent, struct devfreq *devfreq)
{
	return pen_devfreq_remove_owned(parent, devfreq, false, NULL);
}
EXPORT_SYMBOL_GPL(pen_gpu_devfreq_remove);

int pen_gpu_devfreq_remove_suspended(struct device *parent, struct devfreq *devfreq,
	bool *returned)
{
	if (!returned)
		return -EINVAL;
	*returned = false;
	return pen_devfreq_remove_owned(parent, devfreq, true, returned);
}
EXPORT_SYMBOL_GPL(pen_gpu_devfreq_remove_suspended);

int pen_gpu_devfreq_init(void)
{
	pen_devfreq_retire_queue = alloc_ordered_workqueue("pen_devfreq_retire", WQ_MEM_RECLAIM);
	return pen_devfreq_retire_queue ? 0 : -ENOMEM;
}

void pen_gpu_devfreq_term(void)
{
	/* The last owner drops its helper pin in retire work. Join both returning
	 * RCU callbacks and that worker before module text or queue can disappear.
	 */
	rcu_barrier();
	destroy_workqueue(pen_devfreq_retire_queue);
	pen_devfreq_retire_queue = NULL;
	WARN_ON(pen_devfreq_registration);
}
