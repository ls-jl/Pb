/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual OEM monitor functions; allocation/OPP/IO boundaries are fixtures. */
#include <assert.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#define ENOMEM 12
#define EINVAL 22
#define GFP_KERNEL 0
#define ERR_PTR(v) ((void *)(intptr_t)(v))
#define PTR_ERR(v) ((long)(intptr_t)(v))
#define IS_ERR(v) ((uintptr_t)(v)>=(uintptr_t)-4095)
#define MONITOR_TPYE_CPU 0
struct device { int unused; };
struct clk { int unused; };
struct regulator { int unused; };
struct dev_pm_opp_supply { unsigned long u_volt; };
struct dev_pm_set_opp_data {
	struct device *dev;
	struct regulator **regulators;
	unsigned regulator_count;
	struct clk *clk;
	struct { unsigned long rate; struct dev_pm_opp_supply *supplies; } old_opp,new_opp;
};
struct monitor_dev_profile { int type; bool is_checked; int (*set_opp)(struct dev_pm_set_opp_data *); };
struct monitor_dev_info {
	struct device *dev;
	struct monitor_dev_profile *devp;
	int volt_adjust_mutex,node;
	struct clk *clk;
	struct regulator **regulators;
	unsigned regulator_count;
	struct dev_pm_set_opp_data *set_opp_data;
	int max_temp_freq_req,min_sta_freq_req,max_sta_freq_req,dev_max_freq_req;
	void *low_temp_adjust_table,*opp_table;
};
struct opp_table { struct clk *clk; struct regulator **regulators; unsigned regulator_count; };
static struct clk clock;
static struct regulator backing,*regulators[]={&backing};
static struct opp_table table={&clock,regulators,1};
static unsigned references=1,allocation_calls,fail_at,allocated,freed,callbacks;
static void *system_monitor=(void *)1;
static int mdev_list_sem,monitor_dev_list;
static void mutex_init(int *lock) { *lock=0; }
static void *kzalloc(size_t bytes,int flags)
{ assert(flags==GFP_KERNEL); if (++allocation_calls==fail_at) return NULL; ++allocated; return calloc(1,bytes); }
static void kfree(void *pointer) { if (pointer) { ++freed; free(pointer); } }
static struct opp_table *dev_pm_opp_get_opp_table(struct device *dev)
{ assert(dev); ++references; return &table; }
static void dev_pm_opp_put_opp_table(struct opp_table *t)
{ assert(t==&table && references>1); --references; }
static void down_write(int *sem) { assert(!*sem); ++*sem; }
static void up_write(int *sem) { assert(*sem==1); --*sem; }
static void list_add(int *node,int *head) { assert(head==&monitor_dev_list && !*node); *node=1; }
static void list_del(int *node) { assert(*node==1); *node=0; }
static bool freq_qos_request_active(int *request) { return *request; }
static bool dev_pm_qos_request_active(int *request) { return *request; }
static void freq_qos_remove_request(int *request) { *request=0; }
static void dev_pm_qos_remove_request(int *request) { *request=0; }
static int monitor_device_parse_dt(struct device *dev,struct monitor_dev_info *info)
{ assert(dev==info->dev); return 0; }
static void rockchip_system_monitor_early_regulator_init(struct monitor_dev_info *info) { assert(info); }
static void rockchip_system_monitor_wide_temp_init(struct monitor_dev_info *info) { assert(info); }
static int rockchip_system_monitor_freq_qos_requset(struct monitor_dev_info *info) { assert(info); return 0; }
static int rockchip_monitor_set_opp(struct monitor_dev_info *,unsigned long,unsigned long,
				  struct dev_pm_opp_supply *,struct dev_pm_opp_supply *);
static int rockchip_monitor_check_rate_volt(struct monitor_dev_info *info)
{
	struct dev_pm_opp_supply next={825000};
	return rockchip_monitor_set_opp(info,500000000,300000000,NULL,&next);
}
static int callback(struct dev_pm_set_opp_data *data)
{ assert(data && data->regulator_count==1 && data->new_opp.supplies[0].u_volt==825000); ++callbacks; return 0; }
#include "g17_monitor_allocation.inc"

int main(int argc,char **argv)
{
	assert(argc==2);
	struct device dev={0};
	struct monitor_dev_profile profile={.type=1,.set_opp=callback};
	if (!strcmp(argv[1],"parse-oom")) {
		struct monitor_dev_info info={.dev=&dev,.devp=&profile};
		fail_at=1;
		assert(rockchip_system_monitor_parse_supplies(&dev,&info)==-ENOMEM);
		assert(!info.set_opp_data && references==2 && !allocated && !freed);
		puts("table_reference_leaked=1"); return 0;
	}
	if (!strcmp(argv[1],"register-oom")) fail_at=2;
	else assert(!strcmp(argv[1],"normal"));
	struct monitor_dev_info *info=rockchip_system_monitor_register(&dev,&profile);
	assert(!IS_ERR(info) && references==1 && callbacks==1 && profile.is_checked);
	rockchip_system_monitor_unregister(info);
	assert(allocated==freed && allocated==2);
	return 0;
}
