/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <stdbool.h>
#include <setjmp.h>
#include <string.h>
struct mutex { unsigned held; };
typedef struct { int value; } atomic_t;
struct kbase_device { void *dev;struct { struct { int reset_wait;atomic_t reset_gpu; } backend; }hwaccess; };
struct kbase_context {
	struct kbase_device *kbdev;bool scheduled;
	struct { int job_nr,zero_jobs_wait;struct mutex lock;
		struct { struct { int is_scheduled_wait;struct mutex jsctx_mutex; }ctx; }sched_info; }jctx;
};
#define ZAP_TIMEOUT 10
#define KCTX_SCHEDULED 1
#define RESET_FLAGS_HWC_UNRECOVERABLE_ERROR 1
#define KBASE_RESET_GPU_NOT_PENDING 0
#define READ_ONCE(v) (v)
#define dev_err(d,...) ((void)(d))
#define dev_dbg(d,...) ((void)(d))
static struct kbase_device dev;
static struct kbase_context ctx;
static jmp_buf blocked;
static bool fatal,allow_jobs,allow_deschedule;
static unsigned reset_requests,job_waits,schedule_waits;
static unsigned long msecs_to_jiffies(unsigned n) { return n; }
static bool kbase_ctx_flag(struct kbase_context *c,unsigned f) { assert(f==KCTX_SCHEDULED);return c->scheduled; }
static int atomic_read(atomic_t *p) { return p->value; }
static bool kbase_prepare_to_reset_gpu(struct kbase_device *d,unsigned flags)
{ assert(d==&dev && flags==RESET_FLAGS_HWC_UNRECOVERABLE_ERROR);return !fatal; }
static void kbase_reset_gpu(struct kbase_device *d) { assert(d==&dev);++reset_requests;d->hwaccess.backend.reset_gpu.value=0; }
static void mutex_lock(struct mutex *m) { assert(!m->held++); }
static void mutex_unlock(struct mutex *m) { assert(m->held--==1); }
static void progress(int queue)
{
	assert(!ctx.jctx.lock.held && !ctx.jctx.sched_info.ctx.jsctx_mutex.held);
	if (queue==1) { ++job_waits;if (allow_jobs) ctx.jctx.job_nr=0; }
	if (queue==2) { ++schedule_waits;if (allow_deschedule) ctx.scheduled=false; }
}
#define wait_event_timeout(q,p,t) ((void)(q),(p)?(t):0)
#define wait_event(q,p) do { if (!(p)) progress(q);if (!(p)) longjmp(blocked,1); }while(0)
#include "g17_context_wait_methods.inc"

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];
	ctx.kbdev=&dev;ctx.jctx.job_nr=3;ctx.scheduled=true;
	ctx.jctx.zero_jobs_wait=1;ctx.jctx.sched_info.ctx.is_scheduled_wait=2;
	fatal=!strcmp(name,"fatal") || !strcmp(name,"hardware-pending");
	dev.hwaccess.backend.reset_gpu.value=fatal?5:0;
	allow_jobs=strcmp(name,"hardware-pending")!=0;
	allow_deschedule=strcmp(name,"schedule-pending")!=0;
	if (!strcmp(name,"already-drained")) {ctx.jctx.job_nr=0;ctx.scheduled=false;}
	if (!strcmp(name,"only-scheduled")) ctx.jctx.job_nr=0;
	if (setjmp(blocked)) {
		assert(!strcmp(name,"hardware-pending") || !strcmp(name,"schedule-pending"));
		assert(ctx.jctx.job_nr || ctx.scheduled);return 0;
	}
	kbase_jm_wait_for_zero_jobs(&ctx);
	assert(ctx.jctx.job_nr==0 && !ctx.scheduled);
	assert(!ctx.jctx.lock.held && !ctx.jctx.sched_info.ctx.jsctx_mutex.held);
	if (!strcmp(name,"already-drained")) assert(!reset_requests && !job_waits && !schedule_waits);
	else assert(schedule_waits==1);
	return 0;
}
