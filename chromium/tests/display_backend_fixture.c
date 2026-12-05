/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
 * Execute production display callbacks with explicit KMS/Weston boundaries.
 */
#define _GNU_SOURCE
#include "pen-kms.h"
#include "../shared/pen-display-lease.h"
#include "pen-presentation.h"
#include <xf86drm.h>
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define WP_PRESENTATION_FEEDBACK_INVALID 1
#define WL_EVENT_READABLE 1
#define WL_EVENT_ERROR 2
#define WL_EVENT_HANGUP 4
struct wl_event_source {int milliseconds;};
struct wl_event_loop {int unused;};
struct weston_compositor {void *wl_display;};
struct weston_output {struct weston_compositor *compositor;unsigned feedback_list;};
struct pen_frame {uint32_t fb;void *bo;};
struct pen_frame_timing {uint64_t atomic_begin_ns,atomic_done_ns;};
struct pen_frame_metrics {unsigned frames;};
struct pen_output {
    struct weston_output base;
    struct {int refresh;} mode;
    struct pen_frame gpu,pending;
    void *rotation;
    uint32_t geometry_epoch;
    struct pen_frame_timing *trace;
    struct pen_frame_metrics metrics;
    struct pen_presentation_clock presentation;
    struct timespec presented;
    struct wl_event_source *finish_idle,*finish_timer,*kms_source,*kms_timer;
    struct pen_frame *kms_frame;
    uint64_t kms_started;
    bool frame_invalid,renderer_initialized;
};
struct pen_input {bool permitted;unsigned cancellations;};
struct pen_backend {
    struct pen_kms kms;
    struct pen_input *input;
    struct pen_output *output;
    bool use_gl,kernel_clock,sequence_disabled,display_allowed,retain_scanout;
    int display_dir;uint32_t generation;
    struct pen_touch_lease display_lease;
    unsigned display_reason;
    struct wl_event_source *display_timer;
};
static struct pen_backend b;
static uint64_t clock_ns=1000000000;
static uint32_t physical_fb;
static int submit_result=1,failures,freed,damage;
static bool disable_failure,irq_ready,display_off,host_pending,present_off_race;
static unsigned geometry_presentations;
static bool geometry_allows=true;
static void pen_rotation_presented(void *rotation,uint32_t epoch){(void)rotation;(void)epoch;++geometry_presentations;}
static bool pen_rotation_can_present(void *rotation,uint32_t epoch){(void)rotation;(void)epoch;return geometry_allows;}
static struct pen_frame_timing *pen_trace_current(struct pen_frame_timing *t){return t;}
static void pen_trace_finish(struct pen_frame_timing *t,uint64_t ns){(void)t;(void)ns;}
static void weston_presentation_feedback_discard_list(unsigned *feedback){*feedback=0;}
static void weston_output_finish_frame(struct weston_output *o,const struct timespec *t,uint32_t flags)
{assert(t&&(!(flags&WP_PRESENTATION_FEEDBACK_INVALID)||!o->feedback_list));o->feedback_list=0;}
static uint64_t monotonic_ns(void){return clock_ns;}
static struct pen_backend *backend(struct weston_compositor *c){(void)c;return &b;}
static void pen_frame_record(struct pen_frame_metrics *m,uint64_t a,uint64_t z){assert(z>=a);++m->frames;}
static void weston_log(const char *format,...){(void)format;}
static void weston_compositor_read_presentation_clock(struct weston_compositor *c,struct timespec *t)
{(void)c;t->tv_sec=clock_ns/1000000000;t->tv_nsec=clock_ns%1000000000;}
static bool use_60hz_pacing(struct pen_output *o){(void)o;return false;}
static struct wl_event_loop *wl_display_get_event_loop(void *d){(void)d;return NULL;}
static struct wl_event_source *wl_event_loop_add_idle(struct wl_event_loop *l,void(*cb)(void*),void*d)
{(void)l;(void)cb;(void)d;abort();}
static struct wl_event_source *wl_event_loop_add_fd(struct wl_event_loop *l,int fd,uint32_t mask,
    int(*cb)(int,uint32_t,void*),void*d)
{(void)l;(void)fd;(void)mask;(void)cb;(void)d;return calloc(1,sizeof(struct wl_event_source));}
static struct wl_event_source *wl_event_loop_add_timer(struct wl_event_loop*l,int(*cb)(void*),void*d)
{(void)l;(void)cb;(void)d;return calloc(1,sizeof(struct wl_event_source));}
static int wl_event_source_timer_update(struct wl_event_source *s,int ms){assert(s);s->milliseconds=ms;return 0;}
static void wl_event_source_remove(struct wl_event_source *s){free(s);}
static void finish_frame_idle(void *d){(void)d;}
static void weston_output_damage(struct weston_output *o){(void)o;++damage;}
static void pen_input_set_display_visible(struct pen_input *i,bool v)
{if(i){if(i->permitted&&!v)++i->cancellations;i->permitted=v;}}
static void frame_free(struct pen_output *o,struct pen_frame *f)
{(void)o;if(f->bo){assert(f->fb!=physical_fb);++freed;}memset(f,0,sizeof(*f));}
static void log_kms_failure(const struct pen_kms *k,const char *operation){(void)k;(void)operation;}
static void presentation_failed(struct pen_output *o){(void)o;++failures;}
int pen_kms_present(struct pen_kms *k,uint32_t fb,int fence)
{assert(!k->pending&&fence==-1);
 if(present_off_race){k->failure_stage="crtc-inactive";errno=EAGAIN;return -1;}
 k->current_fb=fb;k->pending=submit_result==1;if(!k->pending)physical_fb=fb;return submit_result;}
int pen_kms_disable(struct pen_kms *k)
{if(disable_failure){errno=EIO;return -1;}k->current_fb=0;k->pending=false;physical_fb=0;return 0;}
int pen_kms_dispatch(struct pen_kms *k)
{if(irq_ready&&k->pending){k->pending=false;physical_fb=k->current_fb;return 1;}return 0;}
int pen_kms_display_active(struct pen_kms *k)
{if(display_off){k->failure_stage="crtc-inactive";errno=EAGAIN;return 0;}return 1;}
int pen_kms_resume(struct pen_kms *k){assert(!k->current_fb);
 if(host_pending){k->failure_stage="resume-host-pending";errno=EAGAIN;return -1;}return 0;}
static int display_refresh(void *);
#include "display-callbacks.inc"

static void publish(int dir,const char *session,uint32_t seq,unsigned reason)
{
    struct pen_display_lease lease={.generation=8};
    assert(pen_touch_issue(&lease.focus,session,1,seq,reason,clock_ns));
    unlinkat(dir,"display-lease",0);
    int fd=openat(dir,"display-lease",O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0600);
    assert(fd>=0&&write(fd,&lease,sizeof(lease))==(ssize_t)sizeof(lease));close(fd);
}
int main(void)
{
    char directory[]="/tmp/pb-display-callbacks-XXXXXX";assert(mkdtemp(directory));
    char session[33];memset(session,'a',32);session[32]=0;assert(!setenv("CHROMIUM_SESSION_ID",session,1));
    struct weston_compositor compositor={0};struct pen_input input={0};
    struct wl_event_source finish={0};
    struct pen_frame_timing timing={0};
    struct pen_output output={.base={.compositor=&compositor},.mode={.refresh=60000},
        .renderer_initialized=true,.finish_timer=&finish,.trace=&timing};
    b=(struct pen_backend){.kms={.fd=7,.placement=PEN_UPPER_OVERLAY},.input=&input,
        .output=&output,.use_gl=true,.generation=8,.display_reason=UINT32_MAX,
        .display_dir=open(directory,O_RDONLY|O_DIRECTORY|O_CLOEXEC)};
    assert(b.display_dir>=0);
    assert(!display_refresh(&b)&&!b.display_allowed&&!input.permitted);
    publish(b.display_dir,session,1,PEN_FOCUS_CLEAR);
    assert(!display_refresh(&b)&&b.display_allowed&&input.permitted&&damage==1);
    output.gpu=(struct pen_frame){.fb=100,.bo=&b};b.kms.current_fb=physical_fb=100;
    output.pending=(struct pen_frame){.fb=101,.bo=&b};
    assert(!present(&output,&output.pending)&&output.kms_frame&&freed==0&&!output.metrics.frames);
    assert(output.pending.bo&&output.gpu.fb==100&&!output.trace->atomic_done_ns);
    assert(!kms_ready(7,WL_EVENT_READABLE,&output)&&freed==0);
    irq_ready=true;++clock_ns;
    assert(!kms_ready(7,WL_EVENT_READABLE,&output)&&freed==1&&output.gpu.fb==101&&!output.pending.bo);
    assert(geometry_presentations==1);
    assert(!output.kms_frame&&!output.kms_source&&!output.kms_timer&&output.metrics.frames==1);
    assert(!kms_ready(7,WL_EVENT_READABLE,&output)&&freed==1);
    output.pending=(struct pen_frame){.fb=102,.bo=&b};
    assert(!present(&output,&output.pending));
    ++clock_ns;publish(b.display_dir,session,2,PEN_FOCUS_PANEL);
    assert(!display_refresh(&b)&&!b.kms.current_fb&&!physical_fb&&!b.display_allowed&&!input.permitted);
    assert(freed==2&&output.gpu.fb==102&&!output.kms_frame&&output.frame_invalid);
    output.base.feedback_list=3;
    assert(finish_frame(&output)==1&&!output.base.feedback_list);
    assert(output.metrics.frames==1&&input.cancellations==1);
    ++clock_ns;publish(b.display_dir,session,3,PEN_FOCUS_CLEAR);
    assert(!display_refresh(&b)&&b.display_allowed);
    output.pending=(struct pen_frame){.fb=109,.bo=&b};submit_result=0;
    assert(!present(&output,&output.pending)&&physical_fb==109);
    display_off=true;
    assert(!display_refresh(&b)&&!b.display_allowed&&!input.permitted&&!physical_fb&&!b.kms.current_fb);
    for(int i=0;i<20;++i)assert(!display_refresh(&b)&&!failures);
    display_off=false;host_pending=true;
    assert(!display_refresh(&b)&&!b.display_allowed&&!input.permitted);
    host_pending=false;
    assert(!display_refresh(&b)&&b.display_allowed&&input.permitted);
    present_off_race=true;output.pending=(struct pen_frame){.fb=110,.bo=&b};
    assert(!present(&output,&output.pending)&&!failures&&!b.kms.current_fb&&!b.display_allowed);
    present_off_race=false;
    assert(!display_refresh(&b)&&b.display_allowed);
    submit_result=1;
    publish(b.display_dir,session,1,PEN_FOCUS_CLEAR);
    assert(!display_refresh(&b)&&!b.display_allowed);
    ++clock_ns;publish(b.display_dir,session,4,PEN_FOCUS_CLEAR);
    assert(!display_refresh(&b)&&b.display_allowed);
    clock_ns+=PEN_TOUCH_LEASE_NS;
    assert(!display_refresh(&b)&&!b.display_allowed);
    ++clock_ns;publish(b.display_dir,session,5,PEN_FOCUS_CLEAR);
    assert(!display_refresh(&b)&&b.display_allowed);
    /* A late renewed lease must not retire a frame still in physical scanout. */
    output.pending=(struct pen_frame){.fb=103,.bo=&b};submit_result=0;
    assert(!present(&output,&output.pending)&&physical_fb==103);
    clock_ns+=PEN_TOUCH_LEASE_NS;
    publish(b.display_dir,session,6,PEN_FOCUS_CLEAR);
    output.pending=(struct pen_frame){.fb=104,.bo=&b};submit_result=1;
    assert(!present(&output,&output.pending)&&physical_fb==103&&output.kms_frame);
    disable_failure=true;++clock_ns;publish(b.display_dir,session,7,PEN_FOCUS_IME);
    int before=freed;
    assert(display_refresh(&b)<0&&failures==1&&b.retain_scanout&&freed==before);
    assert(output.gpu.fb==103&&output.pending.fb==104);
    disable_failure=false;assert(!pen_kms_disable(&b.kms));cancel_kms_sources(&output);
    frame_free(&output,&output.gpu);frame_free(&output,&output.pending);
    /* Cancellation after a completed render fence must retain the live FB. */
    output.kms_frame=NULL;b.kms.current_fb=physical_fb=200;
    output.gpu=(struct pen_frame){.fb=200,.bo=&b};
    output.pending=(struct pen_frame){.fb=201,.bo=&b};geometry_allows=false;
    unsigned presentations_before=geometry_presentations;
    assert(!present(&output,&output.pending) && physical_fb==200 && output.gpu.fb==200 && !output.pending.bo);
    assert(geometry_presentations==presentations_before && output.frame_invalid);
    assert(!pen_kms_disable(&b.kms));frame_free(&output,&output.gpu);
    unlinkat(b.display_dir,"display-lease",0);close(b.display_dir);assert(!rmdir(directory));
    puts("Actual display callbacks: bootstrap, async retirement, revoke/restore, expiry and failed withdrawal passed");
    return 0;
}
