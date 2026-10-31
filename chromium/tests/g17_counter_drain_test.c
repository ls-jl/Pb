/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual accumulator + instr chain; locks/waits use pthreads, MMIO is a spy. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdatomic.h>
#include <pthread.h>
#include <string.h>
#include <errno.h>
typedef uint64_t u64;
struct test_lock { pthread_mutex_t mutex; pthread_t owner; bool held; };
struct test_wait { pthread_mutex_t mutex; pthread_cond_t changed; unsigned entered; };
struct kbase_device {
	void *dev; struct test_lock hwaccess_lock;
	struct { struct { bool gpu_powered; } backend; } pm;
	struct { struct { atomic_int reset_gpu; bool pen_reset_quiesced; } backend; } hwaccess;
	struct { struct test_lock lock; struct kbase_context *kctx; u64 addr, addr_bytes;
		struct { atomic_int state, triggered; struct test_wait wait; } backend; } hwcnt;
};
struct kbase_context { struct kbase_device *kbdev; };
struct kbase_hwcnt_backend { struct kbase_context *kctx; };
struct test_iface { int (*dump_request)(struct kbase_hwcnt_backend *,u64 *);
	int (*dump_wait)(struct kbase_hwcnt_backend *);
	int (*dump_get)(struct kbase_hwcnt_backend *,int *,int *,bool);
	void (*dump_disable)(struct kbase_hwcnt_backend *); };
struct kbase_hwcnt_accumulator { bool enable_map_any_enabled, accumulated;
	int state, accum_buf, enable_map; struct kbase_hwcnt_backend *backend; };
struct kbase_hwcnt_context { struct test_lock state_lock, accum_lock; bool accum_inited;
	size_t disable_count; struct kbase_hwcnt_accumulator accum; const struct test_iface *iface; };
enum { KBASE_RESET_GPU_NOT_PENDING, KBASE_RESET_GPU_FAILED };
#ifdef PEN_COUNTER_ACK_CHAIN
#include "g17_counter_drain_enum.inc"
#else
enum { KBASE_INSTR_STATE_DISABLED, KBASE_INSTR_STATE_IDLE, KBASE_INSTR_STATE_DUMPING,
	KBASE_INSTR_STATE_FAULT, KBASE_INSTR_STATE_UNRECOVERABLE_ERROR };
#endif
enum { ACCUM_STATE_DISABLED, ACCUM_STATE_ENABLED, ACCUM_STATE_ERROR };
static unsigned mmio, requests, gets, backend_disables;
static bool request_error;
#ifdef PEN_COUNTER_ACK_CHAIN
static bool ack_error;
static unsigned recovery_prepares,recovery_queues;
static bool kbase_prepare_to_reset_gpu_locked(struct kbase_device *d,unsigned flags) {
	assert(d->hwaccess_lock.held && !d->hwcnt.lock.held && !flags);++recovery_prepares;return true;
}
static void kbase_reset_gpu_locked(struct kbase_device *d) {
	assert(d->hwaccess_lock.held && !d->hwcnt.lock.held && recovery_prepares==1);++recovery_queues;
}
#endif
static void lock_init(struct test_lock *l) { assert(!pthread_mutex_init(&l->mutex,NULL)); }
static void mutex_lock(struct test_lock *l) {
	assert(!pthread_mutex_lock(&l->mutex));assert(!l->held);l->held=true;l->owner=pthread_self();
}
static void mutex_unlock(struct test_lock *l) {
	assert(l->held && pthread_equal(l->owner,pthread_self()));l->held=false;assert(!pthread_mutex_unlock(&l->mutex));
}
#define lockdep_assert_held(l) assert((l)->held && pthread_equal((l)->owner,pthread_self()))
static bool test_warn(bool failed) { assert(!failed);return failed; }
#define WARN_ON(p) test_warn(p)
#define KBASE_DEBUG_ASSERT(p) assert(p)
#define KBASE_KTRACE_ADD(...) ((void)0)
#define KBASE_EXPORT_SYMBOL(...)
#define dev_dbg(d,...) ((void)(d))
#define dev_err(d,...) ((void)(d))
#define atomic_read(p) atomic_load(p)
#define spin_lock_irqsave(l,f) do { (f)=0;mutex_lock(l); } while(0)
#define spin_unlock_irqrestore(l,f) do { (void)(f);mutex_unlock(l); } while(0)
#define wait_event(q,p) do { \
	assert(!pthread_mutex_lock(&(q).mutex));++(q).entered;assert(!pthread_cond_broadcast(&(q).changed)); \
	while(!(p))assert(!pthread_cond_wait(&(q).changed,&(q).mutex)); \
	assert(!pthread_mutex_unlock(&(q).mutex)); \
} while(0)
static void wake_up_all(struct test_wait *q) {
	assert(!pthread_mutex_lock(&q->mutex));assert(!pthread_cond_broadcast(&q->changed));
	assert(!pthread_mutex_unlock(&q->mutex));
}
#define wake_up wake_up_all
#ifdef PEN_COUNTER_ACK_CHAIN
static int kbasep_instr_hwc_disable_hw_prfcnt(struct kbase_device *d) {
#else
static void kbasep_instr_hwc_disable_hw_prfcnt(struct kbase_device *d) {
#endif
	lockdep_assert_held(&d->hwaccess_lock);lockdep_assert_held(&d->hwcnt.lock);
	assert(d->pm.backend.gpu_powered && "mmio_after_power_off");++mmio;
#ifdef PEN_COUNTER_ACK_CHAIN
	if(ack_error)return -EIO;
#endif
	d->hwcnt.kctx=NULL;d->hwcnt.addr=0;d->hwcnt.addr_bytes=0;
#ifdef PEN_COUNTER_ACK_CHAIN
	return 0;
#endif
}
#include "g17_counter_drain_instr.inc"

static int dump_request(struct kbase_hwcnt_backend *backend,u64 *timestamp) {
	struct kbase_device *d=backend->kctx->kbdev;++requests;*timestamp=1;
	if(request_error || atomic_load(&d->hwcnt.backend.state)==KBASE_INSTR_STATE_UNRECOVERABLE_ERROR)return -EIO;
	assert(d->pm.backend.gpu_powered);atomic_store(&d->hwcnt.backend.state,KBASE_INSTR_STATE_DUMPING);
	atomic_store(&d->hwcnt.backend.triggered,0);return 0;
}
static int dump_wait(struct kbase_hwcnt_backend *backend) { return kbase_instr_hwcnt_wait_for_dump(backend->kctx); }
static int dump_get(struct kbase_hwcnt_backend *b,int *out,int *map,bool accumulate) {
	(void)b;(void)out;(void)map;(void)accumulate;++gets;return 0;
}
static void dump_disable(struct kbase_hwcnt_backend *b) { assert(!kbase_instr_hwcnt_disable_internal(b->kctx));++backend_disables; }
#include "g17_counter_drain_accum.inc"
static void *disable_owner(void *hctx) { kbase_hwcnt_context_disable(hctx);return NULL; }

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];struct kbase_device d={0};struct kbase_context c={.kbdev=&d};
	struct kbase_hwcnt_backend backend={.kctx=&c};
	const struct test_iface iface={dump_request,dump_wait,dump_get,dump_disable};
	struct kbase_hwcnt_context h={.accum_inited=true,.iface=&iface,
		.accum={.state=ACCUM_STATE_ENABLED,.enable_map_any_enabled=true,.backend=&backend}};
	lock_init(&d.hwaccess_lock);lock_init(&d.hwcnt.lock);lock_init(&h.state_lock);lock_init(&h.accum_lock);
	assert(!pthread_mutex_init(&d.hwcnt.backend.wait.mutex,NULL));
	assert(!pthread_cond_init(&d.hwcnt.backend.wait.changed,NULL));
	d.pm.backend.gpu_powered=true;d.hwcnt.kctx=&c;d.hwcnt.addr=4096;d.hwcnt.addr_bytes=4096;
	atomic_store(&d.hwcnt.backend.state,KBASE_INSTR_STATE_IDLE);
	bool stalled=!strcmp(name,"stalled"), success=!strcmp(name,"success"), held=!strcmp(name,"held-accumulator");
	bool ack=false;
#ifdef PEN_COUNTER_ACK_CHAIN
	ack=!strcmp(name,"ack-error");if(ack){request_error=true;ack_error=true;}
#endif
	if(!strcmp(name,"already-disabled")){h.disable_count=2;h.accum.state=ACCUM_STATE_DISABLED;}
	if(!strcmp(name,"no-backend"))h.accum.enable_map_any_enabled=false;
	if(!strcmp(name,"request-error"))request_error=true;
	if(held)mutex_lock(&h.accum_lock);
	pthread_t owner;assert(!pthread_create(&owner,NULL,disable_owner,&h));
	if(stalled || success || ack){
		struct test_wait *q=&d.hwcnt.backend.wait;assert(!pthread_mutex_lock(&q->mutex));
		while(!q->entered)assert(!pthread_cond_wait(&q->changed,&q->mutex));
		assert(!pthread_mutex_unlock(&q->mutex));
		assert(!h.disable_count && h.accum.state==ACCUM_STATE_ENABLED && d.hwcnt.addr==4096);
#ifdef PEN_COUNTER_ACK_CHAIN
		if(ack)assert(d.hwcnt.backend.state==KBASE_INSTR_STATE_QUIESCE_PENDING && recovery_queues==1);
#endif
	}
	if(stalled || held || ack){
		mutex_lock(&d.hwaccess_lock);d.pm.backend.gpu_powered=false;
		atomic_store(&d.hwaccess.backend.reset_gpu,KBASE_RESET_GPU_FAILED);d.hwaccess.backend.pen_reset_quiesced=true;
		assert(!kbase_instr_hwcnt_on_quiesced_error(&d));mutex_unlock(&d.hwaccess_lock);
		if(held)mutex_unlock(&h.accum_lock);
	}else if(success){
		mutex_lock(&d.hwcnt.lock);atomic_store(&d.hwcnt.backend.state,KBASE_INSTR_STATE_IDLE);
		atomic_store(&d.hwcnt.backend.triggered,1);wake_up(&d.hwcnt.backend.wait);mutex_unlock(&d.hwcnt.lock);
	}
	assert(!pthread_join(owner,NULL));
	assert(h.disable_count==(!strcmp(name,"already-disabled")?3u:1u));
	if(!strcmp(name,"already-disabled")){assert(!requests && !backend_disables);}
	else {assert(h.accum.state==ACCUM_STATE_DISABLED);
		if(!strcmp(name,"no-backend"))assert(!requests && !backend_disables);
		else assert(requests==1 && backend_disables==1);}
	assert(gets==(success?1u:0u));assert(mmio==(success || request_error?1u:0u));
	assert(!pthread_mutex_destroy(&d.hwaccess_lock.mutex));assert(!pthread_mutex_destroy(&d.hwcnt.lock.mutex));
	assert(!pthread_mutex_destroy(&h.state_lock.mutex));assert(!pthread_mutex_destroy(&h.accum_lock.mutex));
	assert(!pthread_mutex_destroy(&d.hwcnt.backend.wait.mutex));assert(!pthread_cond_destroy(&d.hwcnt.backend.wait.changed));
	return 0;
}
