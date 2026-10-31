/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
struct device { struct device *parent; };
struct profile { void (*exit)(struct device *); };
struct client { unsigned long pad[8]; struct profile profile; };
struct devfreq {
	struct device dev;
	struct profile *profile;
	int node, lock, nb_max, nb_min, user_max_freq_req, user_min_freq_req;
};
static int devfreq_list_lock;
#define to_devfreq(d) ((struct devfreq *)((char *)(d)-offsetof(struct devfreq,dev)))
#define DEV_PM_QOS_MAX_FREQUENCY 1
#define DEV_PM_QOS_MIN_FREQUENCY 2
#define mutex_lock(x) ((void)(x))
#define mutex_unlock(x) ((void)(x))
#define mutex_destroy(x) ((void)(x))
#define list_del(x) ((void)(x))
#define dev_warn(...) ((void)0)
#define kfree(x) free(x)
static int dev_pm_qos_remove_notifier(struct device *d,int *notifier,int kind)
{ (void)d; (void)notifier; (void)kind; return -ENOENT; }
static bool dev_pm_qos_request_active(int *request) { (void)request; return false; }
static int dev_pm_qos_remove_request(int *request) { (void)request; assert(false); return 0; }
static void client_exit(struct device *parent) { (void)parent; }
#include "legacy_devfreq_release.inc"
int main(int argc,char **argv)
{
	assert(argc==2);
	struct device parent={0};
	struct client *client=calloc(1,sizeof(*client)); assert(client);
	struct devfreq *df=calloc(1,sizeof(*df)); assert(df);
	client->profile.exit=client_exit; df->profile=&client->profile; df->dev.parent=&parent;
	if (!strcmp(argv[1],"late")) {
		/* Simulate a held core device ref released after the client allocation. */
		free(client);
		devfreq_dev_release(&df->dev);
	} else {
		assert(!strcmp(argv[1],"synchronous"));
		devfreq_dev_release(&df->dev); free(client);
	}
	return 0;
}
