/* SPDX-License-Identifier: GPL-2.0-only */
/* Real core constraint/set-request functions; hardware balancing is a boundary. */
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <limits.h>
#define EINVAL 22
#define EPERM 1
#define EIO 5
#define PM_SUSPEND_ON 0
#define REGULATOR_CHANGE_VOLTAGE 1
#define BUG_ON(v) assert(!(v))
typedef int suspend_state_t;
struct list_head { struct list_head *next,*prev; };
#define member_of(p,t,f) ((t *)((char *)(p)-offsetof(t,f)))
#define list_for_each_entry(item,head,field) \
	for (item=member_of((head)->next,__typeof__(*item),field); &item->field!=(head); \
	     item=member_of(item->field.next,__typeof__(*item),field))
struct regulator_voltage { int min_uV,max_uV; };
struct regulation_constraints { int min_uV,max_uV; };
struct operations { void *set_voltage,*set_voltage_sel; };
struct descriptor { struct operations *ops; };
struct regulator_dev {
	struct list_head consumer_list;
	struct regulation_constraints *constraints;
	struct descriptor *desc;
};
struct regulator { struct list_head list; struct regulator_dev *rdev; struct regulator_voltage voltage[1]; unsigned enable_count; };
static int hardware_uv=825000;
static bool balance_fails;
static int regulator_check_voltage(struct regulator_dev *,int *,int *);
static int regulator_check_consumers(struct regulator_dev *,int *,int *,suspend_state_t);
static bool regulator_ops_is_valid(struct regulator_dev *rdev,int operation)
{ assert(rdev && operation==REGULATOR_CHANGE_VOLTAGE); return true; }
static int regulator_get_voltage_rdev(struct regulator_dev *rdev) { assert(rdev); return hardware_uv; }
#define rdev_err(...) do {} while (0)
static int regulator_balance_voltage(struct regulator_dev *rdev,suspend_state_t state)
{
	int low=rdev->constraints->min_uV,high=rdev->constraints->max_uV;
	int error=regulator_check_consumers(rdev,&low,&high,state);
	if (error) return error;
	hardware_uv=low;
	return balance_fails?-EIO:0;
}
#include "stock_gpu_voltage_votes.inc"
static void append(struct list_head *head,struct regulator *consumer)
{
	consumer->list.prev=head->prev; consumer->list.next=head;
	head->prev->next=&consumer->list; head->prev=&consumer->list;
}
int main(int argc,char **argv)
{
	assert(argc==2);
	struct regulation_constraints constraints={500000,1350000};
	struct operations operations={.set_voltage=(void *)1}; struct descriptor descriptor={&operations};
	struct regulator_dev rdev={.constraints=&constraints,.desc=&descriptor};
	rdev.consumer_list=(struct list_head){&rdev.consumer_list,&rdev.consumer_list};
	struct regulator cpu={.rdev=&rdev,.voltage={{825000,1150000}},.enable_count=1};
	struct regulator npu={.rdev=&rdev,.voltage={{825000,1000000}},.enable_count=1};
	struct regulator gpu={.rdev=&rdev,.voltage={{925000,INT_MAX}},.enable_count=0};
	append(&rdev.consumer_list,&cpu); append(&rdev.consumer_list,&npu); append(&rdev.consumer_list,&gpu);
	int low=500000,high=1350000;
	assert(!regulator_check_consumers(&rdev,&low,&high,0) && low==925000);
	if (!strcmp(argv[1],"higher-foreign")) cpu.voltage[0].min_uV=975000;
	else if (!strcmp(argv[1],"balance-error")) balance_fails=true;
	else assert(!strcmp(argv[1],"normal"));
	int result=regulator_set_voltage_unlocked(&gpu,0,INT_MAX,0);
	if (balance_fails) assert(result==-EIO && gpu.voltage[0].min_uV==925000);
	else {
		assert(!result && gpu.voltage[0].min_uV==constraints.min_uV);
		assert(hardware_uv==cpu.voltage[0].min_uV);
	}
	assert(cpu.enable_count==1 && npu.enable_count==1 && !gpu.enable_count);
	assert(cpu.voltage[0].max_uV==1150000 && npu.voltage[0].min_uV==825000);
	return 0;
}
