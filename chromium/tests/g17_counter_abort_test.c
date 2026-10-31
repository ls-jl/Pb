/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual instr abort/wait/disable bodies; MMIO and kernel locks are boundaries. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include <errno.h>
enum { KBASE_INSTR_STATE_DISABLED, KBASE_INSTR_STATE_IDLE, KBASE_INSTR_STATE_DUMPING,
	KBASE_INSTR_STATE_FAULT, KBASE_INSTR_STATE_UNRECOVERABLE_ERROR };
enum { KBASE_RESET_GPU_NOT_PENDING, KBASE_RESET_GPU_FAILED };
struct kbase_device {
	void *dev;
	unsigned hwaccess_lock;
	struct { struct { bool gpu_powered; } backend; } pm;
	struct { struct { int reset_gpu; bool pen_reset_quiesced; } backend; } hwaccess;
	struct { unsigned lock; struct kbase_context *kctx; uint64_t addr, addr_bytes;
		struct { int state, triggered, wait; } backend; } hwcnt;
};
struct kbase_context { struct kbase_device *kbdev; };
static unsigned wakes, mmio;
#define lockdep_assert_held(p) assert(*(p))
#define KBASE_DEBUG_ASSERT(p) assert(p)
#define KBASE_KTRACE_ADD(...) ((void)0)
#define KBASE_EXPORT_SYMBOL(...)
#define dev_dbg(d,...) ((void)(d))
#define atomic_read(p) (*(p))
#define spin_lock_irqsave(p,f) do { (f)=0; assert(!(*(p))++); } while(0)
#define spin_unlock_irqrestore(p,f) do { (void)(f); assert((*(p))--==1); } while(0)
#define wait_event(q,p) do { (void)(q); assert((p) && "wait_without_physical_stop"); } while(0)
static void wake_up(int *q) { (void)q; ++wakes; }
static void wake_up_all(int *q) { (void)q; ++wakes; }
static void kbasep_instr_hwc_disable_hw_prfcnt(struct kbase_device *d) {
	assert(d->hwaccess_lock && d->hwcnt.lock);
	assert(d->pm.backend.gpu_powered && "mmio_after_power_off"); ++mmio;
}
#include "g17_counter_abort_methods.inc"

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];struct kbase_device d={0};
	struct kbase_context c={.kbdev=&d};d.hwcnt.kctx=&c;d.hwcnt.addr=0x1000;d.hwcnt.addr_bytes=4096;
	d.hwcnt.backend.state=KBASE_INSTR_STATE_DUMPING;
	d.hwaccess.backend.reset_gpu=KBASE_RESET_GPU_FAILED;d.hwaccess.backend.pen_reset_quiesced=true;
	if(!strcmp(name,"idle"))d.hwcnt.backend.state=KBASE_INSTR_STATE_IDLE;
	if(!strcmp(name,"disabled"))d.hwcnt.backend.state=KBASE_INSTR_STATE_DISABLED;
	if(!strcmp(name,"fault"))d.hwcnt.backend.state=KBASE_INSTR_STATE_FAULT;
	if(!strcmp(name,"terminal"))d.hwcnt.backend.state=KBASE_INSTR_STATE_UNRECOVERABLE_ERROR;
	if(!strcmp(name,"powered"))d.pm.backend.gpu_powered=true;
	if(!strcmp(name,"undrained"))d.hwaccess.backend.pen_reset_quiesced=false;
	if(!strcmp(name,"healthy"))d.hwaccess.backend.reset_gpu=KBASE_RESET_GPU_NOT_PENDING;
	bool invalid=!strcmp(name,"powered") || !strcmp(name,"undrained") || !strcmp(name,"healthy");
	d.hwaccess_lock=1;
#ifdef OLD_COUNTER_CONTROL
	kbase_instr_hwcnt_on_unrecoverable_error(&d);
#else
	int result=kbase_instr_hwcnt_on_quiesced_error(&d);
	assert(result==(invalid?-EINVAL:0));
	if(!invalid)assert(!kbase_instr_hwcnt_on_quiesced_error(&d));
#endif
	d.hwaccess_lock=0;
	if(invalid){assert(!wakes && d.hwcnt.kctx==&c && d.hwcnt.addr==0x1000 && !d.hwcnt.backend.triggered);return 0;}
	assert(!mmio && wakes && !d.hwcnt.kctx && !d.hwcnt.addr && !d.hwcnt.addr_bytes);
	assert(d.hwcnt.backend.state==KBASE_INSTR_STATE_UNRECOVERABLE_ERROR && d.hwcnt.backend.triggered);
	assert(kbase_instr_hwcnt_wait_for_dump(&c)==-EIO);
	assert(!kbase_instr_hwcnt_disable_internal(&c));
	assert(!mmio && !d.hwcnt.lock && !d.hwaccess_lock);
	return 0;
}
