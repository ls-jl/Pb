/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual init-hardware method; register and protected-reset operations are spies. */
#include <assert.h>
#include <stdbool.h>
#include <string.h>
#include <errno.h>
#define KBASE_DEBUG_ASSERT(p) assert(p)
#define lockdep_assert_held(p) ((void)(p))
#define KBASE_KTRACE_ADD(...) ((void)0)
#define spin_lock_irqsave(p,f) do { (void)(p);(f)=0; } while(0)
#define spin_unlock_irqrestore(p,f) do { (void)(p);(void)(f); } while(0)
#define WARN_ON(p) assert(!(p))
#define KBASE_SHADERS_OFF_CORESTACK_OFF 0
#define PM_HW_ISSUES_DETECT 1
#define PM_ENABLE_IRQS 2
#define GPU_CONTROL_REG(r) (r)
#define GPU_STATUS 0
#define GPU_STATUS_PROTECTED_MODE_ACTIVE 1
#define GPU_COMMAND 4
#define GPU_COMMAND_CYCLE_COUNT_START 1
struct protected_ops { int (*protected_mode_disable)(void *); };
struct kbase_device {
#ifdef PEN_GPU_STOCK_RESET_FAULT
	struct { struct { int reset_gpu; } backend; } hwaccess;
	int pen_reset_fault;
#endif
	struct { unsigned lock; struct { bool gpu_powered,reset_done,protected_entry_transition_override;
		int (*callback_power_on)(struct kbase_device *);
		unsigned shaders_state,gpu_cycle_counter_requests,gpu_cycle_counter_requests_lock;
	} backend; } pm;
	unsigned hwaccess_lock,system_coherency;
	bool protected_mode;
	struct protected_ops *protected_ops;
	void *protected_dev;
};
#ifdef PEN_GPU_STOCK_RESET_FAULT
#define KBASE_RESET_GPU_HAPPENING 3
static int atomic_read(int *value) { return *value; }
static int atomic_cmpxchg(int *value,int old,int next) {
	int seen=*value;if(seen==old)*value=next;return seen;
}
#include "g17_reset_fault_consume.inc"
#endif
static int reset_result,power_result;
static unsigned reenables,resets,irq_enables;
static int reset(void *p) { (void)p;++resets;return reset_result; }
static int power(struct kbase_device *d) { (void)d;return power_result; }
static void kbase_pm_disable_interrupts(struct kbase_device *d) { (void)d; }
static void kbase_pm_cache_snoop_disable(struct kbase_device *d) { (void)d; }
static int kbase_pm_hw_issues_detect(struct kbase_device *d) { (void)d;return 0; }
static void kbase_pm_hw_issues_apply(struct kbase_device *d) { (void)d; }
static void kbase_cache_set_coherency_mode(struct kbase_device *d,unsigned m) { (void)d;(void)m; }
static unsigned kbase_reg_read(struct kbase_device *d,unsigned r) { (void)d;(void)r;return 0; }
static void kbase_reg_write(struct kbase_device *d,unsigned r,unsigned v) { (void)d;(void)r;(void)v; }
static void kbase_pm_enable_interrupts(struct kbase_device *d) { (void)d;++irq_enables; }
static void reenable_protected_mode_hwcnt(struct kbase_device *d) { (void)d;++reenables; }
#include "g17_reset_init_method.inc"

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];
	struct protected_ops ops={reset};
	struct kbase_device d={.pm.backend.gpu_powered=true,.protected_ops=&ops};
#ifdef PEN_GPU_STOCK_RESET_FAULT
	if (!strncmp(name,"fault-",6)) {
		d.hwaccess.backend.reset_gpu=!strcmp(name,"fault-idle")?0:KBASE_RESET_GPU_HAPPENING;
		d.pen_reset_fault=!strcmp(name,"fault-unarmed")?0:(!strcmp(name,"fault-consumed")?2:(!strcmp(name,"fault-cancelled")?3:1));
		int result=kbase_pm_init_hw(&d,0);
		if(!strcmp(name,"fault-armed")) {
			assert(result==-EIO && d.pen_reset_fault==2 && !resets && !reenables && !irq_enables);
			assert(!kbase_pm_init_hw(&d,0) && resets==1 && d.pen_reset_fault==2);
		} else assert(!result && resets==1 && d.pen_reset_fault==(!strcmp(name,"fault-unarmed")?0:(!strcmp(name,"fault-consumed")?2:(!strcmp(name,"fault-cancelled")?3:1))));
		return 0;
	}
#endif
	if (!strcmp(name,"reset-error")) reset_result=-EIO;
	if (!strcmp(name,"power-error")) { d.pm.backend.gpu_powered=false;d.pm.backend.callback_power_on=power;power_result=-EIO; }
	if (!strcmp(name,"override")) d.pm.backend.protected_entry_transition_override=true;
	int result=kbase_pm_init_hw(&d,0);
	if (power_result) assert(result==-EIO && !resets && !reenables && !irq_enables);
	else if (reset_result) assert(result==-EIO && resets==1 && reenables==0 && !irq_enables);
	else assert(!result && resets==1 && reenables==(!strcmp(name,"override")?0u:1u));
	return 0;
}
