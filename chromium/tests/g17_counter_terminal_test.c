/* SPDX-License-Identifier: GPL-2.0-only */
/* Real counter API/owner bodies; pthread locks, allocator and hardware spies. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <pthread.h>
#include <string.h>
#include <errno.h>
typedef uint64_t u64;
struct mutex { pthread_mutex_t mutex; bool held; pthread_t owner; };
static void lock_init(struct mutex *p) { assert(!pthread_mutex_init(&p->mutex,NULL)); }
static void mutex_lock(struct mutex *p) { assert(!pthread_mutex_lock(&p->mutex));assert(!p->held);p->held=true;p->owner=pthread_self(); }
static void mutex_unlock(struct mutex *p) { assert(p->held && pthread_equal(p->owner,pthread_self()));p->held=false;assert(!pthread_mutex_unlock(&p->mutex)); }
typedef struct mutex spinlock_t;
#define spin_lock_irqsave(p,f) do {(f)=0;mutex_lock(p);}while(0)
#define spin_unlock_irqrestore(p,f) do {(void)(f);mutex_unlock(p);}while(0)
#define lockdep_assert_held(p) assert((p)->held && pthread_equal((p)->owner,pthread_self()))
#define atomic_read(p) (*(p))
static unsigned warnings, hardware_calls, init_calls, term_calls;
#define WARN_ON(p) ((p)?(++warnings,true):false)
struct kbase_hwcnt_metadata { int marker; };
struct kbase_hwcnt_enable_map { const struct kbase_hwcnt_metadata *metadata; bool enabled; };
struct kbase_hwcnt_dump_buffer { const struct kbase_hwcnt_metadata *metadata; };
struct kbase_hwcnt_backend { unsigned unused; };
struct workqueue_struct;
struct kbase_hwcnt_backend_interface {
	int (*dump_request)(struct kbase_hwcnt_backend *,u64 *);
	int (*dump_wait)(struct kbase_hwcnt_backend *);
	int (*dump_get)(struct kbase_hwcnt_backend *,struct kbase_hwcnt_dump_buffer *,const struct kbase_hwcnt_enable_map *,bool);
	void (*dump_disable)(struct kbase_hwcnt_backend *);
	int (*dump_enable_nolock)(struct kbase_hwcnt_backend *,const struct kbase_hwcnt_enable_map *);
	int (*dump_enable)(struct kbase_hwcnt_backend *,const struct kbase_hwcnt_enable_map *);
	int (*dump_clear)(struct kbase_hwcnt_backend *);
	u64 (*timestamp_ns)(struct kbase_hwcnt_backend *);
};
#include "terminal_declarations.inc"
struct kbase_device {
	spinlock_t hwaccess_lock;struct kbase_hwcnt_context *hwcnt_gpu_ctx;
	struct {struct {bool gpu_powered;}backend;}pm;
	struct {struct {int reset_gpu;bool pen_reset_quiesced,pen_counter_pending,pen_counter_disabled;}backend;}hwaccess;
};
enum {KBASE_RESET_GPU_NOT_PENDING,KBASE_RESET_GPU_FAILED};
static int request(struct kbase_hwcnt_backend *p,u64 *time) {(void)p;++hardware_calls;*time=1;return 0;}
static int simple(struct kbase_hwcnt_backend *p) {(void)p;++hardware_calls;return 0;}
static int get(struct kbase_hwcnt_backend *p,struct kbase_hwcnt_dump_buffer *b,const struct kbase_hwcnt_enable_map *m,bool a) {(void)p;(void)b;(void)m;(void)a;++hardware_calls;return 0;}
static void disable(struct kbase_hwcnt_backend *p) {(void)p;++hardware_calls;}
static int enable(struct kbase_hwcnt_backend *p,const struct kbase_hwcnt_enable_map *m) {(void)p;(void)m;++hardware_calls;return 0;}
static u64 stamp(struct kbase_hwcnt_backend *p) {(void)p;++hardware_calls;return 1;}
static const struct kbase_hwcnt_backend_interface iface={request,simple,get,disable,enable,enable,simple,stamp};
static void kbase_hwcnt_enable_map_copy(struct kbase_hwcnt_enable_map *to,const struct kbase_hwcnt_enable_map *from) {*to=*from;}
static bool kbase_hwcnt_enable_map_any_enabled(const struct kbase_hwcnt_enable_map *p) {return p->enabled;}
static void kbase_hwcnt_dump_buffer_zero(struct kbase_hwcnt_dump_buffer *b,const struct kbase_hwcnt_enable_map *m) {(void)b;(void)m;}
static void kbase_hwcnt_dump_buffer_copy(struct kbase_hwcnt_dump_buffer *to,const struct kbase_hwcnt_dump_buffer *from,const struct kbase_hwcnt_enable_map *m) {(void)to;(void)from;(void)m;}
static pthread_mutex_t gate=PTHREAD_MUTEX_INITIALIZER;
static pthread_cond_t changed=PTHREAD_COND_INITIALIZER;
static bool hold_init,init_entered,allow_init;
static int init_error;
static void kbasep_hwcnt_accumulator_term(struct kbase_hwcnt_context *h);
static int kbasep_hwcnt_accumulator_init(struct kbase_hwcnt_context *h)
{
	++init_calls;
	assert(!pthread_mutex_lock(&gate));init_entered=true;assert(!pthread_cond_broadcast(&changed));
	while(hold_init && !allow_init)assert(!pthread_cond_wait(&changed,&gate));
	assert(!pthread_mutex_unlock(&gate));
	h->accum.state=ACCUM_STATE_DISABLED;
	h->accum.enable_map_any_enabled=false;
	if(init_error)kbasep_hwcnt_accumulator_term(h);
	return init_error;
}
static void kbasep_hwcnt_accumulator_term(struct kbase_hwcnt_context *h) {++term_calls;memset(&h->accum,0,sizeof(h->accum));}
bool kbase_hwcnt_context_disable_atomic(struct kbase_hwcnt_context *h);
#include "terminal_methods.inc"
static struct kbase_hwcnt_context *async_context;
static int acquire_result;
static struct kbase_hwcnt_accumulator *acquired=(void *)1;
static void *acquire_thread(void *unused) {(void)unused;acquire_result=kbase_hwcnt_accumulator_acquire(async_context,&acquired);return NULL;}

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];
	struct kbase_hwcnt_context h={.iface=&iface,.disable_count=1,.accum_inited=true,
		.accum={.state=ACCUM_STATE_DISABLED,.enable_map_any_enabled=true}};
	struct kbase_device d={.hwcnt_gpu_ctx=&h,.hwaccess={.backend={.reset_gpu=KBASE_RESET_GPU_FAILED,
		.pen_reset_quiesced=true,.pen_counter_disabled=true}}};
	lock_init(&h.accum_lock);lock_init(&h.state_lock);lock_init(&d.hwaccess_lock);
#ifdef OLD_TERMINAL_CONTROL
	(void)name;mutex_lock(&d.hwaccess_lock);pen_mali_counter_enable(&d);mutex_unlock(&d.hwaccess_lock);
	assert(!d.hwaccess.backend.pen_counter_disabled && !h.disable_count && "fatal_disable_remains_owned");
#else
	if(!strcmp(name,"normal")) {
		d.hwaccess.backend.reset_gpu=KBASE_RESET_GPU_NOT_PENDING;
		mutex_lock(&d.hwaccess_lock);pen_mali_counter_enable(&d);mutex_unlock(&d.hwaccess_lock);
		assert(!h.failed && !h.disable_count && !d.hwaccess.backend.pen_counter_disabled && hardware_calls==1);goto done;
	}
	if(!strcmp(name,"acquire-normal") || !strcmp(name,"init-error") || !strcmp(name,"already-inited")) {
		struct kbase_hwcnt_accumulator *out=(void *)1;
		h.accum_inited=!strcmp(name,"already-inited");init_error=!strcmp(name,"init-error")?-ENOMEM:0;
		int result=kbase_hwcnt_accumulator_acquire(&h,&out);
		if(h.accum_inited && !init_error && strcmp(name,"already-inited"))assert(!result && out==&h.accum && !h.disable_count && init_calls==1);
		else {assert(result==(init_error?-ENOMEM:-EBUSY) && out==(void *)1 && h.disable_count==1);assert(term_calls==(init_error?1u:0u));}
		goto done;
	}
	if(!strcmp(name,"null")){d.hwcnt_gpu_ctx=NULL;assert(pen_mali_counter_release_failed(&d)==-EINVAL);assert(d.hwaccess.backend.pen_counter_disabled);goto done;}
	if(!strcmp(name,"pending"))d.hwaccess.backend.pen_counter_pending=true;
	if(!strcmp(name,"powered"))d.pm.backend.gpu_powered=true;
	if(!strcmp(name,"unquiesced"))d.hwaccess.backend.pen_reset_quiesced=false;
	if(!strcmp(name,"healthy"))d.hwaccess.backend.reset_gpu=KBASE_RESET_GPU_NOT_PENDING;
	if(!strcmp(name,"unowned"))d.hwaccess.backend.pen_counter_disabled=false;
	if(!strcmp(name,"pending")||!strcmp(name,"powered")||!strcmp(name,"unquiesced")||!strcmp(name,"healthy")||!strcmp(name,"unowned")) {
		bool owned=d.hwaccess.backend.pen_counter_disabled;
		assert(pen_mali_counter_release_failed(&d)==-EINVAL && h.disable_count==1 && !h.failed && owned==d.hwaccess.backend.pen_counter_disabled);goto done;
	}
	if(!strcmp(name,"bad-count")) {
		h.disable_count=0;assert(pen_mali_counter_release_failed(&d)==-EINVAL);
		assert(!h.failed && d.hwaccess.backend.pen_counter_disabled && !hardware_calls);goto done;
	}
	if(!strcmp(name,"already-terminal")) {
		h.failed=true;assert(pen_mali_counter_release_failed(&d)==-EALREADY);
		assert(h.disable_count==1 && d.hwaccess.backend.pen_counter_disabled && !hardware_calls);goto done;
	}
	if(!strcmp(name,"foreign"))h.disable_count=3;
	if(!strcmp(name,"empty")){h.accum_inited=false;h.disable_count=2;}
	bool race=!strcmp(name,"init-race");pthread_t thread;
	if(race) {
		h.accum_inited=false;h.disable_count=2;hold_init=true;async_context=&h;
		assert(!pthread_create(&thread,NULL,acquire_thread,NULL));
		assert(!pthread_mutex_lock(&gate));while(!init_entered)assert(!pthread_cond_wait(&changed,&gate));assert(!pthread_mutex_unlock(&gate));
	}
	assert(!pen_mali_counter_release_failed(&d));
	assert(h.failed && !d.hwaccess.backend.pen_counter_disabled && !hardware_calls);
	if(!strcmp(name,"empty")){assert(h.disable_count==1 && !h.accum_inited);assert(kbase_hwcnt_context_release_failed_disable(&h)==-EALREADY && h.disable_count==1);goto done;}
	if(race) {
		assert(!pthread_mutex_lock(&gate));allow_init=true;assert(!pthread_cond_broadcast(&changed));assert(!pthread_mutex_unlock(&gate));
		assert(!pthread_join(thread,NULL));assert(acquire_result==-EIO && !h.accum_inited && h.disable_count==1 && term_calls==1 && acquired==(void *)1);goto done;
	}
	if(!strcmp(name,"foreign")) {
		assert(h.disable_count==2);
		mutex_lock(&d.hwaccess_lock);
		kbase_hwcnt_context_enable(&h);kbase_hwcnt_context_enable(&h);
		mutex_unlock(&d.hwaccess_lock);
		assert(!h.disable_count && !hardware_calls);
	}else assert(!h.disable_count);
	if(!strcmp(name,"duplicate")) {
		assert(pen_mali_counter_release_failed(&d)==-EINVAL);
		assert(kbase_hwcnt_context_release_failed_disable(&h)==-EALREADY && !h.disable_count);
	}
	if(!strcmp(name,"atomic")) {
		assert(kbase_hwcnt_context_disable_atomic(&h) && h.disable_count==1);
		mutex_lock(&d.hwaccess_lock);kbase_hwcnt_context_enable(&h);mutex_unlock(&d.hwaccess_lock);assert(!h.disable_count && !hardware_calls);
	}
	if(!strcmp(name,"acquire")) {
		struct kbase_hwcnt_accumulator *out=(void *)1;
		assert(kbase_hwcnt_accumulator_acquire(&h,&out)==-EIO && out==(void *)1 && !init_calls);
	}
	if(!strcmp(name,"dump")) {
		u64 start=7,end=8;mutex_lock(&h.accum_lock);
		assert(kbasep_hwcnt_accumulator_dump(&h,&start,&end,NULL,NULL)==-EIO);
		mutex_unlock(&h.accum_lock);assert(start==7 && end==8 && !hardware_calls);
	}
	assert(!warnings && !hardware_calls);
done:
#endif
	assert(!pthread_mutex_destroy(&h.accum_lock.mutex));assert(!pthread_mutex_destroy(&h.state_lock.mutex));
	assert(!pthread_mutex_destroy(&d.hwaccess_lock.mutex));return 0;
}
