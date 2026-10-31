/* SPDX-License-Identifier: GPL-2.0-only */
/* Whole production submit function; user copy, PM error and JD are boundaries. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <errno.h>
#include <string.h>
typedef uint32_t u32;
typedef uint64_t u64;
#define __user
#define BASE_JD_ATOM_COUNT 256
#define KBASE_JD_ATOM_STATE_UNUSED 0
#define BASE_JD_REQ_END_RENDERPASS 4
#define KCTX_SUBMIT_DISABLED 1
#define KBASE_EXPORT_TEST_API(...)
#define dev_dbg(d,...) ((void)(d))
#define dev_err(d,...) ((void)(d))
#define unlikely(v) (v)
#define KBASE_TLSTREAM_TL_JD_SUBMIT_ATOM_START(...) ((void)0)
#define KBASE_TLSTREAM_TL_JD_SUBMIT_ATOM_END(...) ((void)0)
struct base_jd_atom_v2 { u64 jc;char unused[200];unsigned renderpass_id; };
struct base_jd_atom {u64 jc,seq_nr;unsigned core_req,renderpass_id;unsigned char padding[8],atom_number;
	struct {unsigned char atom_id;}pre_dep[2];};
struct base_jd_fragment {unsigned data;};
struct mutex {bool held;};
struct kbase_jd_atom {int status,completed;u32 flush_id;};
struct kbase_jd_context {struct mutex lock;struct kbase_jd_atom atoms[BASE_JD_ATOM_COUNT];};
struct kbase_device {void *dev;};
struct kbase_context {struct kbase_jd_context jctx;struct kbase_device *kbdev;};
static struct kbase_context *accepted;
static int pm_error;
static unsigned copies,submitted,scheduled,flush_reads;
static unsigned error_on_copy;
static bool error_on_wait;
static void *current;
static void mutex_lock(struct mutex *m){assert(!m->held);m->held=true;}
static void mutex_unlock(struct mutex *m){assert(m->held);m->held=false;}
static bool kbase_ctx_flag(struct kbase_context *c,int flag){(void)c;assert(flag==KCTX_SUBMIT_DISABLED);return false;}
static int pen_mali_pm_job_error(struct kbase_device *d){assert(d==accepted->kbdev);return pm_error;}
static unsigned copy_from_user(void *target,const void *source,size_t size)
{
	++copies;if(error_on_copy&&copies==error_on_copy)pm_error=-EIO;
	if(!source){return 1;}memcpy(target,source,size);return 0;
}
static void *u64_to_user_ptr(u64 n){return(void *)(uintptr_t)n;}
static u32 kbase_backend_get_current_flush_id(struct kbase_device *d){(void)d;++flush_reads;return 99;}
static void kbase_js_sched_all(struct kbase_device *d){(void)d;assert(!accepted->jctx.lock.held);++scheduled;}
static bool jd_submit_atom(struct kbase_context *c,struct base_jd_atom *u,struct base_jd_fragment *f,struct kbase_jd_atom *a)
{
	(void)u;(void)f;assert(c==accepted&&c->jctx.lock.held&&!a->status);
#ifndef OLD_SUBMIT_CONTROL
	assert(!pm_error);
#endif
	++submitted;a->status=1;return true;
}
static void kbase_disjoint_event_potential(struct kbase_device *d){(void)d;}
static bool fatal_signal_pending(void *p){(void)p;return false;}
static int progress_wait(void){assert(!accepted->jctx.lock.held);if(error_on_wait)pm_error=-EIO;return 0;}
#define wait_event_killable(q,p) ((void)(q),progress_wait(),(p)?0:-EINTR)
#include "g17_submission_methods.inc"

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];struct kbase_device d={0};struct kbase_context c={.kbdev=&d};accepted=&c;
	struct base_jd_atom atoms[2]={{.atom_number=1},{.atom_number=2}};
	if(!strcmp(name,"entry-failed"))pm_error=-EIO;
	if(!strcmp(name,"copy-failed"))error_on_copy=1;
	if(!strcmp(name,"second-failed"))error_on_copy=2;
	if(!strcmp(name,"wait-failed")){c.jctx.atoms[1].status=1;c.jctx.atoms[1].flush_id=55;error_on_wait=true;}
	if(!strcmp(name,"bad-user")){
		assert(kbase_jd_submit(&c,NULL,1,sizeof(struct base_jd_atom),false)==-EFAULT);return 0;
	}
	int result=kbase_jd_submit(&c,atoms,2,sizeof(struct base_jd_atom),false);
	assert(!c.jctx.lock.held);
	if(!strcmp(name,"normal")){assert(!result&&submitted==2&&scheduled==1);return 0;}
	assert(result==-EIO);
	assert(submitted==(!strcmp(name,"second-failed")?1u:0u));
	if(!strcmp(name,"entry-failed"))assert(!copies&&!flush_reads);
	if(!strcmp(name,"wait-failed"))assert(c.jctx.atoms[1].status==1&&c.jctx.atoms[1].flush_id==55);
	return 0;
}
