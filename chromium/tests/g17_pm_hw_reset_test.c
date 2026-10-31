/* SPDX-License-Identifier: GPL-2.0-only */
/* Actual reset wait/do_reset bodies; IRQ and stack timer services are spies. */
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <string.h>
#include <errno.h>
struct hrtimer { bool running;void *function; };
struct kbase_device { void *dev;struct { int lock;struct { bool reset_done;
	int reset_done_wait;int (*callback_soft_reset)(struct kbase_device *); } backend; } pm; };
struct kbasep_reset_timeout_data { struct hrtimer timer;bool timed_out;struct kbase_device *kbdev; };
#define container_of(p,t,m) ((t *)((char *)(p)-offsetof(t,m)))
#define KBASE_KTRACE_ADD(...)
#define KBASE_TLSTREAM_JD_GPU_SOFT_RESET(...)
#define GPU_CONTROL_REG(x) (x)
#define GPU_COMMAND 1
#define GPU_IRQ_MASK 2
#define GPU_IRQ_RAWSTAT 3
#define GPU_COMMAND_SOFT_RESET 1
#define GPU_COMMAND_HARD_RESET 2
#define RESET_COMPLETED 4
#define RESET_TIMEOUT 500
#define HRTIMER_MODE_REL 0
#define CLOCK_MONOTONIC 1
#define HR_TIMER_DELAY_MSEC(x) (x)
#define dev_err(...)
#define dev_dbg(...)
#define lockdep_assert_held(p) assert(*(p)==1)
#define wait_event(q,p) do { (void)(q);assert((p)&&"unhandled_failure_wait"); } while(0)
static unsigned starts,cancels,destroys,writes,reads;
static int error_latch;
static const char *scenario;
static int pen_mali_pm_job_error(struct kbase_device *d) { (void)d;return error_latch; }
static void hrtimer_init_on_stack(struct hrtimer *t,int clock,int mode)
{ (void)clock;(void)mode;t->running=false; }
static void *kbasep_reset_timeout;
static void hrtimer_start(struct hrtimer *t,int timeout,int mode)
{
	(void)timeout;(void)mode;assert(!t->running);++starts;t->running=true;
	struct kbasep_reset_timeout_data *r=container_of(t,struct kbasep_reset_timeout_data,timer);
	bool hard=!strncmp(scenario,"hard",4)||!strcmp(scenario,"timeout");
	bool fail=(!strcmp(scenario,"soft-error")&&starts==1)||(!strcmp(scenario,"hard-error")&&starts==2);
	if(fail){error_latch=-EIO;return;}
	if((hard&&starts==1)||!strcmp(scenario,"timeout")){r->timed_out=true;t->running=false;}
	r->kbdev->pm.backend.reset_done=true;
}
static void hrtimer_cancel(struct hrtimer *t) { t->running=false;++cancels; }
static void destroy_hrtimer_on_stack(struct hrtimer *t) { assert(!t->running);++destroys; }
static void kbase_reg_write(struct kbase_device *d,int reg,int value)
{ (void)d;(void)reg;(void)value;assert(!error_latch);++writes; }
static int kbase_reg_read(struct kbase_device *d,int reg)
{ (void)d;(void)reg;assert(!error_latch);++reads;return 0; }
static bool kbase_is_gpu_removed(struct kbase_device *d) { (void)d;return false; }
static int callback(struct kbase_device *d)
{ (void)d;if(!strcmp(scenario,"callback-error"))error_latch=-EIO;return 1; }
#include "pm_hw_reset_methods.inc"
int main(int argc,char **argv)
{
	assert(argc==2);scenario=argv[1];struct kbase_device d={0};d.pm.lock=1;
	if(!strncmp(scenario,"callback",8))d.pm.backend.callback_soft_reset=callback;
	if(!strcmp(scenario,"initial-error"))error_latch=-EIO;
	int result=kbase_pm_do_reset(&d);
	if(error_latch)assert(result==-EIO);
	else if(!strcmp(scenario,"timeout"))assert(result==-EINVAL);
	else assert(!result);
	if(!strncmp(scenario,"callback",8)||!strcmp(scenario,"initial-error")) {
		assert(!starts&&!cancels&&!destroys&&!writes&&!reads);return 0;
	}
	assert(starts==((!strncmp(scenario,"hard",4)||!strcmp(scenario,"timeout"))?2u:1u));
	assert(destroys==1&&cancels==(!strcmp(scenario,"timeout")?0u:1u));
	assert(!d.pm.backend.reset_done);return 0;
}
