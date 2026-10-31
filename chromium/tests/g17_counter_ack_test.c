/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual instr ready/disable/failure methods; MMIO and physical stop are spies. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include <errno.h>
typedef uint32_t u32;
struct kbase_device { void *dev; unsigned hwaccess_lock;
	struct { struct { bool gpu_powered; } backend; } pm;
	struct { struct { int reset_gpu; bool pen_reset_quiesced; } backend; } hwaccess;
	struct { unsigned lock; struct kbase_context *kctx; uint64_t addr, addr_bytes;
		struct { int state, triggered, wait; } backend; } hwcnt;
	int io_error; bool removed; };
struct kbase_context { struct kbase_device *kbdev; };
enum { KBASE_RESET_GPU_NOT_PENDING, KBASE_RESET_GPU_FAILED };
#include "g17_counter_ack_enum.inc"
#define GPU_CONTROL_REG(r) (r)
enum { GPU_STATUS, GPU_IRQ_MASK, PRFCNT_CONFIG };
#define KBASE_PRFCNT_ACTIVE_MAX_LOOPS 4
#define GPU_STATUS_PRFCNT_ACTIVE 4
#define PRFCNT_SAMPLE_COMPLETED 8
#define PRFCNT_CONFIG_AS_SHIFT 4
#define KBASE_EXPORT_SYMBOL(...)
#define KBASE_KTRACE_ADD(...) ((void)0)
#define KBASE_DEBUG_ASSERT(p) assert(p)
#define lockdep_assert_held(p) assert(*(p))
#define atomic_read(p) (*(p))
#define dev_err(d,...) ((void)(d))
#define dev_dbg(d,...) ((void)(d))
#define spin_lock_irqsave(l,f) do { (f)=0;assert(!(*(l))++); } while(0)
#define spin_unlock_irqrestore(l,f) do { (void)(f);assert((*(l))--==1); } while(0)
static bool pre_busy,post_busy,ignored_write,fail_on_status,fail_on_write,stop_in_wait;
static unsigned reads,writes,status_reads,config_writes,wakes,waits,stops;
static unsigned recovery_prepares,recovery_queues;
static bool existing_reset;
static bool kbase_prepare_to_reset_gpu_locked(struct kbase_device *d,unsigned flags) {
	assert(d->hwaccess_lock && !d->hwcnt.lock && !flags);++recovery_prepares;return !existing_reset;
}
static void kbase_reset_gpu_locked(struct kbase_device *d) {
	assert(d->hwaccess_lock && !d->hwcnt.lock && recovery_prepares==1);++recovery_queues;
}
static int pen_mali_pm_io_error(struct kbase_device *d) { return d->io_error?d->io_error:(!d->pm.backend.gpu_powered?-EHOSTDOWN:0); }
static bool kbase_is_gpu_removed(struct kbase_device *d) { return d->removed; }
static u32 kbase_reg_read(struct kbase_device *d,u32 reg) {
	if(pen_mali_pm_io_error(d))return 0;
	++reads;
	if(reg==GPU_STATUS){++status_reads;if(fail_on_status){d->io_error=-EIO;return 0;}
		return (config_writes?post_busy:pre_busy)?GPU_STATUS_PRFCNT_ACTIVE:0;}
	if(reg==PRFCNT_CONFIG)return ignored_write?1u:0u;
	return PRFCNT_SAMPLE_COMPLETED;
}
static void kbase_reg_write(struct kbase_device *d,u32 reg,u32 value) {
	if(pen_mali_pm_io_error(d))return;
	++writes;if(reg==PRFCNT_CONFIG){assert(value==0);++config_writes;if(fail_on_write)d->io_error=-EIO;}
}
static void wake_up(int *q) { (void)q;++wakes; }
static void wake_up_all(int *q) { (void)q;++wakes; }
int kbase_instr_hwcnt_on_quiesced_error(struct kbase_device *d);
void kbase_instr_hwcnt_sample_done(struct kbase_device *d);
static void physical_stop(struct kbase_device *d) {
	assert(stop_in_wait && !d->hwaccess_lock && !d->hwcnt.lock && !stops);
	assert(d->hwcnt.kctx && d->hwcnt.addr==4096 && !d->hwcnt.backend.triggered);
#ifndef OLD_ACK_CONTROL
	assert(d->hwcnt.backend.state==KBASE_INSTR_STATE_QUIESCE_PENDING);
	assert(recovery_prepares==1 && recovery_queues==(existing_reset?0u:1u));
	kbase_instr_hwcnt_sample_done(d);
	assert(!d->hwcnt.backend.triggered && d->hwcnt.kctx && d->hwcnt.addr==4096);
#endif
	++stops;d->pm.backend.gpu_powered=false;d->hwaccess.backend.reset_gpu=KBASE_RESET_GPU_FAILED;
	d->hwaccess.backend.pen_reset_quiesced=true;d->hwaccess_lock=1;
	assert(!kbase_instr_hwcnt_on_quiesced_error(d));d->hwaccess_lock=0;
}
#define wait_event(q,p) do { (void)(q);++waits;if(!(p))physical_stop(kbdev);assert(p); } while(0)
#include "g17_counter_ack_methods.inc"

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];struct kbase_device d={0};struct kbase_context c={.kbdev=&d};
	existing_reset=strstr(name,"active-reset")!=NULL;
	d.pm.backend.gpu_powered=true;d.hwcnt.kctx=&c;d.hwcnt.addr=4096;d.hwcnt.addr_bytes=4096;
	d.hwcnt.backend.state=KBASE_INSTR_STATE_IDLE;d.hwcnt.backend.triggered=1;
	pre_busy=strstr(name,"pre-busy")!=NULL;post_busy=strstr(name,"post-busy")!=NULL;
	ignored_write=strstr(name,"ignored")!=NULL;fail_on_status=strstr(name,"ghost")!=NULL;
	fail_on_write=strstr(name,"io-write")!=NULL;
	if(strstr(name,"io-entry"))d.io_error=-EIO;
	if(strstr(name,"removed"))d.removed=true;
	bool bad=pre_busy||post_busy||ignored_write||fail_on_status||fail_on_write||d.io_error||d.removed;
	if(!strncmp(name,"ready-",6)){
		int result=wait_prfcnt_ready(&d);assert((result<0)==bad);
	}else if(!strncmp(name,"helper-",7)){
		d.hwaccess_lock=1;d.hwcnt.lock=1;
#ifdef OLD_ACK_CONTROL
		kbasep_instr_hwc_disable_hw_prfcnt(&d);
#else
		int result=kbasep_instr_hwc_disable_hw_prfcnt(&d);assert((result<0)==bad);
#endif
		d.hwcnt.lock=0;d.hwaccess_lock=0;
		if(bad)assert(d.hwcnt.kctx==&c && d.hwcnt.addr==4096 && d.hwcnt.addr_bytes==4096);
		else assert(!d.hwcnt.kctx && !d.hwcnt.addr && !d.hwcnt.addr_bytes);
	}else if(!strncmp(name,"unrecoverable-",14)){
		bool empty=strstr(name,"empty")!=NULL;
		if(empty){d.hwcnt.backend.state=KBASE_INSTR_STATE_DISABLED;d.hwcnt.kctx=NULL;d.hwcnt.addr=0;d.hwcnt.addr_bytes=0;}
		if(strstr(name,"partial"))d.hwcnt.backend.state=KBASE_INSTR_STATE_DISABLED;
		d.hwaccess_lock=1;kbase_instr_hwcnt_on_unrecoverable_error(&d);d.hwaccess_lock=0;
		if(empty){assert(!reads && !writes && wakes==1 && d.hwcnt.backend.state==KBASE_INSTR_STATE_UNRECOVERABLE_ERROR);}
		else if(bad){
			assert(d.hwcnt.kctx==&c && d.hwcnt.addr==4096 && !wakes && !d.hwcnt.backend.triggered);
#ifndef OLD_ACK_CONTROL
			assert(d.hwcnt.backend.state==KBASE_INSTR_STATE_QUIESCE_PENDING);
			unsigned prior_reads=reads,prior_writes=writes;
			d.hwaccess_lock=1;kbase_instr_hwcnt_on_unrecoverable_error(&d);d.hwaccess_lock=0;
			kbase_instr_hwcnt_sample_done(&d);
			assert(!wakes && !d.hwcnt.backend.triggered && reads==prior_reads && writes==prior_writes);
#endif
		}else assert(wakes==1 && !d.hwcnt.kctx && d.hwcnt.backend.state==KBASE_INSTR_STATE_UNRECOVERABLE_ERROR);
	}else{
		stop_in_wait=bad;
		assert(!kbase_instr_hwcnt_disable_internal(&c));
		assert(!d.hwcnt.kctx && !d.hwcnt.addr && stops==(bad?1u:0u));
		assert(d.hwcnt.backend.state==(bad?KBASE_INSTR_STATE_UNRECOVERABLE_ERROR:KBASE_INSTR_STATE_DISABLED));
		if(bad)assert(kbase_instr_hwcnt_wait_for_dump(&c)==-EIO);
	}
	assert(!d.hwaccess_lock && !d.hwcnt.lock);return 0;
}
