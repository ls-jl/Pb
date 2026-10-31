/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual MMIO/error/removal methods; struct layouts and bus IO are boundaries. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#define EIO 5
#define EINVAL 22
#define ENODEV 19
#define EHOSTDOWN 112
#define ESHUTDOWN 108
#define IS_ERR_OR_NULL(p) (!(p)||(uintptr_t)(p)>=(uintptr_t)-4095)
#define READ_ONCE(p) __atomic_load_n(&(p),__ATOMIC_ACQUIRE)
#define smp_load_acquire(p) __atomic_load_n((p),__ATOMIC_ACQUIRE)
#define cmpxchg(p,old,value) __sync_val_compare_and_swap((p),(old),(value))
#define WARN_ON(p) assert(!(p))
#define IS_ENABLED(p) 0
#define dev_dbg(dev,...) ((void)(dev))
#define GPU_CONTROL_REG(x) (x)
#define GPU_ID 0
typedef uint32_t u32;
struct pen_gpu_domain { int error; };
struct rk_context { bool pen_bound,pen_closing; int pen_error; struct pen_gpu_domain *pen_domain; };
struct kbase_device {
	struct { struct { bool gpu_powered; } backend; } pm;
	void *dev; unsigned char *reg; struct rk_context *platform;
};
static struct rk_context *get_rk_context(struct kbase_device *kbdev) { return kbdev->platform; }
static unsigned reads,writes;
static u32 readl(void *address) { ++reads; return *(u32 *)address; }
static void writel(u32 value,void *address) { ++writes; *(u32 *)address=value; }
/* No mutex, workqueue or allocating API is declared: IRQ gate cannot sleep. */
#include "g17_mmio_methods.inc"

int main(int argc,char **argv)
{
	assert(argc==2); const char *scenario=argv[1];
	u32 memory[4]={0x12345678,0x98765432,0,0};
	struct pen_gpu_domain domain={0};
	struct rk_context platform={.pen_bound=true,.pen_domain=&domain};
	struct kbase_device kbdev={.pm.backend.gpu_powered=true,.reg=(unsigned char *)memory,.platform=&platform};
	bool healthy=!strcmp(scenario,"healthy")||!strcmp(scenario,"healthy-removed");
	if (!strcmp(scenario,"physical") || !strcmp(scenario,"unknown-zero")) domain.error=-EIO;
	else if (!strcmp(scenario,"local")) platform.pen_error=-EINVAL;
	else if (!strcmp(scenario,"closing")) platform.pen_closing=true;
	else if (!strcmp(scenario,"unbound")) platform.pen_bound=false;
	else if (!strcmp(scenario,"missing-context")) kbdev.platform=NULL;
	else if (!strcmp(scenario,"missing-domain")) platform.pen_domain=NULL;
	else if (!strcmp(scenario,"off")) kbdev.pm.backend.gpu_powered=false;
	else assert(healthy);
	if (!strcmp(scenario,"unknown-zero") || !strcmp(scenario,"healthy-removed")) memory[0]=0;
	kbase_reg_write(&kbdev,4,0xabcdef12);
	u32 observed=kbase_reg_read(&kbdev,4);
	bool removed=kbase_is_gpu_removed(&kbdev);
	if (healthy) {
		assert(writes==1 && reads==2 && observed==0xabcdef12);
		assert(removed==!strcmp(scenario,"healthy-removed"));
	} else {
		assert(!reads && !writes && !observed && memory[1]==0x98765432);
		/* Zero from a refused read is not evidence of a physically removed GPU. */
		assert(!removed);
		if (domain.error) assert(platform.pen_error==domain.error);
	}
	return 0;
}
