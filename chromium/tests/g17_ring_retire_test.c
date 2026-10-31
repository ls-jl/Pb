/* SPDX-License-Identifier: GPL-2.0-only */
/* Real ring/release/complete methods; kernel, PM and JD callbacks are spies. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <errno.h>
#include <string.h>
typedef uint32_t u32;
typedef int8_t s8;
typedef long long ktime_t;
typedef struct { int value; } atomic_t;
#include "g17_ring_enums.inc"
#define SLOT_RB_SIZE 2
#define SLOT_RB_MASK 1
#define SLOT_RB_EMPTY(r) ((r)->write_idx==(r)->read_idx)
#define SLOT_RB_ENTRIES(r) ((int)(s8)((r)->write_idx-(r)->read_idx))
#define SLOT_RB_NULL_TAG_VAL 0
#define KBASE_RESET_GPU_FAILED 5
#define BASE_JD_EVENT_JOB_CANCELLED 7
#define BASE_JD_REQ_PERMON 1
#define BASE_JD_REQ_START_RENDERPASS 2
#define BASE_JD_REQ_END_RENDERPASS 4
#define KBASE_KATOM_FLAG_HOLDING_L2_REF_PROT 1
#define BASE_HW_ISSUE_TGOX_R1_1234 1
#define KCTX_DYING 1
#define fallthrough __attribute__((fallthrough))
#define WARN_ON(v) assert(!(v))
#define WARN(v,...) assert(!(v))
#define dev_dbg(...) ((void)0)
#define KBASE_TLSTREAM_TL_NRET_ATOM_LPU(...) ((void)0)
#define KBASE_TLSTREAM_TL_NRET_ATOM_AS(d,a,as) ((void)(as))
#define KBASE_TLSTREAM_TL_NRET_CTX_LPU(...) ((void)0)
#define KBASE_TLSTREAM_AUX_PROTECTED_LEAVE_END(...) ((void)0)
struct mutex { bool held; };
struct kbase_context { int as_nr;bool dying; };
struct kbase_jd_atom {
	struct kbase_context *kctx;int gpu_rb_state,slot_nr,event_code,will_fail_event_code;
	unsigned core_req,atom_flags,id;bool secure;
	struct { int enter,exit; }protected_state;
};
struct slot_rb { unsigned char read_idx,write_idx;uintptr_t last_kctx_tagged;
	struct { struct kbase_jd_atom *katom; }entries[2]; };
struct kbase_device {
	unsigned hwaccess_lock;struct { struct mutex lock;struct { bool gpu_powered; }backend; }pm;
	struct { struct { atomic_t reset_gpu;bool pen_reset_quiesced,pen_reset_ring_retired;
		struct slot_rb slot_rb[3]; }backend; }hwaccess;
	struct { unsigned num_job_slots; }gpu_props;
	bool protected_mode_hwcnt_desired,protected_mode_hwcnt_disabled,protected_mode_transition;
	void *hwcnt_gpu_ctx;
	int as[3];
};
#define lockdep_assert_held(p) assert(*(unsigned char *)(p))
static bool dma_live;
static unsigned hwcnt_enables,queued,hw_releases,cycle_returns,l2_returns;
static bool seen[6];
static int atomic_read(atomic_t *a) { return a->value; }
static bool kbase_jd_katom_is_protected(struct kbase_jd_atom *a) {return a->secure;}
static bool kbase_ctx_flag(struct kbase_context *c,unsigned flag) {assert(flag==KCTX_DYING);return c->dying;}
static bool kbase_gpu_in_protected_mode(struct kbase_device *d) {(void)d;return false;}
static void kbase_kinstr_jm_atom_hw_release(struct kbase_jd_atom *a) {(void)a;assert(!dma_live);++hw_releases;}
static void kbase_pm_metrics_update(struct kbase_device *d,ktime_t *t) {(void)d;(void)t;}
static void kbasep_platform_event_atom_complete(struct kbase_jd_atom *a) {(void)a;}
static void kbase_pm_release_gpu_cycle_counter_nolock(struct kbase_device *d) {(void)d;++cycle_returns;}
static void kbase_pm_protected_override_disable(struct kbase_device *d) {(void)d;}
static void kbase_pm_update_cores_state_nolock(struct kbase_device *d) {(void)d;}
static void kbase_pm_protected_entry_override_disable(struct kbase_device *d) {(void)d;}
static void kbase_hwcnt_context_enable(void *p) {(void)p;++hwcnt_enables;}
static bool kbase_hw_has_issue(struct kbase_device *d,unsigned n) {(void)d;(void)n;return true;}
static void kbase_pm_protected_l2_override(struct kbase_device *d,bool on) {(void)d;assert(!on);++l2_returns;}
static struct kbase_jd_atom *kbase_js_complete_atom(struct kbase_jd_atom *a,ktime_t *t)
{
	(void)t;assert(!dma_live && a->event_code==BASE_JD_EVENT_JOB_CANCELLED);
#ifndef OLD_RING_CONTROL
	assert(a->will_fail_event_code==BASE_JD_EVENT_JOB_CANCELLED);
#endif
	assert(a->id<6 && !seen[a->id]);seen[a->id]=true;++queued;return NULL;
}
#include "g17_ring_methods.inc"

int main(int argc,char **argv)
{
	assert(argc==2);const char *name=argv[1];struct kbase_context context={0};
	struct kbase_device d={.hwaccess_lock=1,.pm.lock.held=true,.gpu_props.num_job_slots=3};
	d.hwaccess.backend.reset_gpu.value=5;d.hwaccess.backend.pen_reset_quiesced=true;
	d.protected_mode_hwcnt_disabled=true;d.protected_mode_hwcnt_desired=false;
	struct kbase_jd_atom atoms[6]={0};unsigned n=0;
	for (unsigned js=0;js<3;++js)for (unsigned i=0;i<2;++i) {
		struct kbase_jd_atom *a=&atoms[n];a->id=n++;a->kctx=&context;a->slot_nr=js;
		a->gpu_rb_state=KBASE_ATOM_GPU_RB_SUBMITTED;a->core_req=BASE_JD_REQ_PERMON;
		a->will_fail_event_code=99;d.hwaccess.backend.slot_rb[js].entries[i].katom=a;
		++d.hwaccess.backend.slot_rb[js].write_idx;
	}
	if (!strcmp(name,"software"))for (unsigned i=0;i<6;++i)atoms[i].gpu_rb_state=KBASE_ATOM_GPU_RB_WAITING_BLOCKED;
	if (!strcmp(name,"wrapped"))for (unsigned js=0;js<3;++js) {
		d.hwaccess.backend.slot_rb[js].read_idx=254;d.hwaccess.backend.slot_rb[js].write_idx=0;
	}
	if (!strcmp(name,"ready"))for (unsigned i=0;i<6;++i)atoms[i].gpu_rb_state=KBASE_ATOM_GPU_RB_READY;
	if (!strcmp(name,"protected-prev"))for (unsigned i=0;i<6;++i)atoms[i].gpu_rb_state=KBASE_ATOM_GPU_RB_WAITING_PROTECTED_MODE_PREV;
	if (!strcmp(name,"core-wait"))for (unsigned i=0;i<6;++i)atoms[i].gpu_rb_state=KBASE_ATOM_GPU_RB_WAITING_FOR_CORE_AVAILABLE;
	if (!strcmp(name,"return-to-js"))for (unsigned i=0;i<6;++i)atoms[i].gpu_rb_state=KBASE_ATOM_GPU_RB_RETURN_TO_JS;
	if (!strcmp(name,"protected-hwcnt") || !strcmp(name,"protected-idle"))for (unsigned i=0;i<6;++i) {
		atoms[i].gpu_rb_state=KBASE_ATOM_GPU_RB_WAITING_PROTECTED_MODE_TRANSITION;
		atoms[i].secure=true;atoms[i].protected_state.enter=!strcmp(name,"protected-hwcnt")?
			KBASE_ATOM_ENTER_PROTECTED_HWCNT:KBASE_ATOM_ENTER_PROTECTED_IDLE_L2;
		atoms[i].atom_flags=KBASE_KATOM_FLAG_HOLDING_L2_REF_PROT;
	}
	int expected=0;
	if (!strcmp(name,"no-proof")) {d.hwaccess.backend.pen_reset_quiesced=false;expected=-EINVAL;}
	if (!strcmp(name,"powered")) {d.pm.backend.gpu_powered=true;expected=-EINVAL;dma_live=true;}
	if (!strcmp(name,"wrong-phase")) {d.hwaccess.backend.reset_gpu.value=3;expected=-EINVAL;}
	if (!strcmp(name,"already-retired")) {d.hwaccess.backend.pen_reset_ring_retired=true;expected=-EINVAL;}
	if (!strcmp(name,"counter-desired")) {d.protected_mode_hwcnt_desired=true;expected=-EINVAL;}
	if (!strcmp(name,"bad-count")) {d.hwaccess.backend.slot_rb[2].write_idx=3;expected=-EUCLEAN;}
	if (!strcmp(name,"bad-state")) {atoms[5].gpu_rb_state=KBASE_ATOM_GPU_RB_NOT_IN_SLOT_RB;expected=-EUCLEAN;}
	if (!strcmp(name,"unexpected-renderpass")) {atoms[5].core_req|=BASE_JD_REQ_END_RENDERPASS;expected=-EOPNOTSUPP;}
	if (!strcmp(name,"null-atom")) {d.hwaccess.backend.slot_rb[2].entries[1].katom=NULL;expected=-EOPNOTSUPP;}
	ktime_t timestamp=1;
	unsigned submitted=0;for (unsigned i=0;i<6;++i)submitted+=atoms[i].gpu_rb_state==KBASE_ATOM_GPU_RB_SUBMITTED;
#ifdef OLD_RING_CONTROL
	(void)expected;
	kbase_backend_reset(&d,&timestamp);
#else
	int result=kbase_backend_fail_quiesced_jobs(&d,&timestamp);assert(result==expected);
	if (expected) {assert(!queued && !hw_releases && !hwcnt_enables);return 0;}
#endif
	for (unsigned js=0;js<3;++js)assert(SLOT_RB_EMPTY(&d.hwaccess.backend.slot_rb[js]));
	assert(queued==6 && !hwcnt_enables);
	assert(hw_releases==submitted && cycle_returns==submitted);
	assert(d.protected_mode_hwcnt_disabled && !d.protected_mode_hwcnt_desired);
	if (!strncmp(name,"protected-",10) && strcmp(name,"protected-prev"))assert(l2_returns==6);
	for (unsigned i=0;i<6;++i)assert(atoms[i].gpu_rb_state==KBASE_ATOM_GPU_RB_NOT_IN_SLOT_RB);
	return 0;
}
