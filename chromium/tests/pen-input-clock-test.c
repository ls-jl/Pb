// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
/*
 * Actual seat/decoder/admission/gesture implementations, injectable clocks and
 * existing Weston/DRM boundaries. No independent state-machine model.
 */
#define _GNU_SOURCE
#include <time.h>
int input_test_clock(clockid_t,struct timespec *);
#define clock_gettime input_test_clock
#define main baseline_seat_main
#include "pen-input-test.c"
#undef main
#include "../platform/pen-evdev.c"
#undef clock_gettime

enum fault { GOOD, ERROR, ZERO_TIME, NEGATIVE_TIME, BAD_NSEC, NEGATIVE_NSEC, TINY_TIME, HUGE_TIME };
static enum fault fault;
static uint64_t now_ns;
static unsigned calls,fail_at;
int input_test_clock(clockid_t id,struct timespec *value)
{
    assert(id==CLOCK_MONOTONIC);++calls;
    *value=(struct timespec){now_ns/1000000000u,now_ns%1000000000u};
    if(fault==ERROR || (fail_at && calls==fail_at)){errno=EIO;return -1;}
    if(fault==ZERO_TIME)*value=(struct timespec){0};
    if(fault==NEGATIVE_TIME)value->tv_sec=-1;
    if(fault==BAD_NSEC)value->tv_nsec=1000000000L;
    if(fault==NEGATIVE_NSEC)value->tv_nsec=-1;
    if(fault==TINY_TIME)*value=(struct timespec){0,999};
    if(fault==HUGE_TIME)value->tv_sec=(time_t)(UINT64_MAX/1000000000u+1);
    return 0;
}

struct harness {
    struct pen_input input;
    struct weston_compositor compositor;
    struct weston_touch state;
    struct weston_view view;
    struct wl_list resource;
    char gate[64],directory[64],policy[128];
    int fd,events[2];
};
static void setup(struct harness *h,bool gestures)
{
    memset(h,0,sizeof(*h));fault=GOOD;now_ns=10000000000u;fail_at=calls=0;
    h->compositor.idle_inhibit=3;
    struct pen_input *input=&h->input;input->device=(void *)(uintptr_t)1;
    input->display_visible=true; /* This fixture starts with a presented output. */
    input->seat.compositor=&h->compositor;input->seat.touch_state=&h->state;
    input->seat.keyboard_state=(void *)(uintptr_t)1;
    h->state.seat=&input->seat;touch=&h->state;
    h->view.surface=&focused_surface;h->state.focus=&h->view;
    h->state.focus_resource_list.next=h->state.focus_resource_list.prev=&h->resource;
    h->resource.next=h->resource.prev=&h->state.focus_resource_list;
    struct pen_touch_config cfg={.slots=2,.width=960,.height=266,.rotation=270,
        .xmin=113,.xmax=378,.ymin=0,.ymax=960};
    assert(pen_evdev_init(&input->decoder,&cfg,emit,input));input->decoder.monotonic=true;
    input->gesture=pen_gesture_create(deliver,toggle,input);
    input->admission=pen_admission_create(feed_gesture,input);
    input->edge=pen_system_edge_create(emit_admitted,point_region,edge_clock,input);
    assert(input->gesture && input->admission && input->edge);
    input->gesture_timer=(void *)(uintptr_t)1;
    strcpy(h->gate,"/tmp/pen-clock-gate-XXXXXX");h->fd=mkstemp(h->gate);
    assert(h->fd>=0 && write(h->fd,"1",1)==1);
    assert(!pipe2(h->events,O_NONBLOCK|O_CLOEXEC));input->fd=h->events[0];input->gate=h->gate;
    strcpy(h->directory,"/tmp/pen-clock-policy-XXXXXX");assert(mkdtemp(h->directory));
    assert(snprintf(h->policy,sizeof(h->policy),"%s/toolbar-gesture.enabled",h->directory)>0);
    int policy=open(h->policy,O_WRONLY|O_CREAT|O_EXCL,0600);
    assert(policy>=0 && write(policy,gestures?"1":"0",1)==1);close(policy);
    assert(!setenv("CHROMIUM_VAR_DIR",h->directory,1));
    visible=PEN_VISIBLE_CLEAR;
}
static struct timespec stamp(void)
{ return (struct timespec){now_ns/1000000000u,now_ns%1000000000u}; }
static void finish(struct harness *h)
{
    fault=GOOD;fail_at=0;now_ns+=1000000000u;struct timespec time=stamp();
    cancel_input(&h->input,&time);pen_evdev_cancel(&h->input.decoder,&time);
    assert(!h->state.num_tp && h->compositor.idle_inhibit==3);
    pen_system_edge_destroy(h->input.edge);pen_admission_destroy(h->input.admission);
    pen_gesture_destroy(h->input.gesture);free(h->input.trace);
    close(h->events[0]);close(h->events[1]);close(h->fd);
    assert(!unlink(h->gate) && !unlink(h->policy) && !rmdir(h->directory));
    assert(!unsetenv("CHROMIUM_VAR_DIR"));
}
static void admit(struct harness *h)
{
    assert(!read_gate(&h->input,PEN_GATE_TIMER) && h->input.pending);
    now_ns+=50000000u;assert(read_gate(&h->input,PEN_GATE_TIMER));
}
static void raw(struct harness *h,int type,int code,int value)
{
    struct input_event event={.time={now_ns/1000000000u,(now_ns%1000000000u)/1000},.type=type,.code=code,.value=value};
    assert(!pen_evdev_feed(&h->input.decoder,&event,h->input.allowed || h->input.pending));
}
static void contact(struct harness *h,int slot,int id)
{
    raw(h,EV_ABS,ABS_MT_SLOT,slot);raw(h,EV_ABS,ABS_MT_TRACKING_ID,id);
    if(id>=0){raw(h,EV_ABS,ABS_MT_POSITION_X,200+slot*40);raw(h,EV_ABS,ABS_MT_POSITION_Y,400);}
}
static void report(struct harness *h) {raw(h,EV_SYN,SYN_REPORT,0);}
static void blocked(struct harness *h)
{
    assert(!h->input.allowed && !h->input.pending && !h->input.clear_since_us && !h->input.motion_deadline);
    assert(!h->input.scene_loaded && h->input.decoder.blocked);
    assert(!h->state.num_tp && !pen_admission_count(h->input.admission));
    assert(h->compositor.idle_inhibit==3);
    for(int i=0;i<2;++i)assert(h->input.decoder.delivered[i].tracking<0);
}
static void gate_faults(void)
{
    for(int kind=ERROR;kind<=HUGE_TIME+1;++kind) {
        struct harness h;setup(&h,false);admit(&h);contact(&h,0,10);report(&h);
        assert(h.state.num_tp==1);unsigned reads=visibility_reads,keys=keyboard_focus;
        if(kind==HUGE_TIME+1)now_ns-=1000000000u;else{fault=(enum fault)kind;now_ns+=1000000000u;}
        assert(!read_gate(&h.input,PEN_GATE_TIMER));blocked(&h);assert(visibility_reads==reads);
        fault=GOOD;now_ns=13000000000u;admit(&h);
        raw(&h,EV_ABS,ABS_MT_POSITION_Y,450);report(&h);assert(!h.state.num_tp && keyboard_focus==keys);
        contact(&h,0,-1);report(&h);contact(&h,0,11);report(&h);
        assert(h.state.num_tp==1 && keyboard_focus==keys+1);contact(&h,0,-1);report(&h);finish(&h);
    }
}
static void pending_fault(void)
{
    struct harness h;setup(&h,false);
    assert(!read_gate(&h.input,PEN_GATE_TIMER) && h.input.pending);
    contact(&h,0,10);report(&h);contact(&h,0,-1);report(&h);
    assert(pen_admission_count(h.input.admission)>=4 && !h.state.num_tp);
    fault=ERROR;assert(!read_gate(&h.input,PEN_GATE_TIMER));blocked(&h);
    fault=GOOD;now_ns+=1000000000u;admit(&h);unsigned keys=keyboard_focus;
    arm_gesture(&h.input);assert(keyboard_focus==keys && !h.state.num_tp);finish(&h);
}
static void gesture_point(struct harness *h,enum pen_touch_event kind,int id,double x)
{
    struct timespec time=stamp();pen_gesture_feed(h->input.gesture,kind,id,x,120,&time,true);
}
static void quiet_fault(void)
{
    struct harness h;setup(&h,true);admit(&h);unsigned keys=posted_keys;
    for(int i=0;i<3;++i) {
        now_ns=10100000000u+(uint64_t)i*400000000u;
        gesture_point(&h,PEN_TOUCH_DOWN,1+i*2,300);gesture_point(&h,PEN_TOUCH_DOWN,2+i*2,360);
        gesture_point(&h,PEN_TOUCH_FRAME,0,0);now_ns+=100000000u;
        gesture_point(&h,PEN_TOUCH_UP,1+i*2,300);gesture_point(&h,PEN_TOUCH_UP,2+i*2,360);
        gesture_point(&h,PEN_TOUCH_FRAME,0,0);
    }
    arm_gesture(&h.input);assert(h.input.motion_deadline && posted_keys==keys);
    now_ns+=600000000u;fault=ERROR;arm_gesture(&h.input);blocked(&h);assert(posted_keys==keys);
    fault=GOOD;now_ns+=1000000000u;admit(&h);arm_gesture(&h.input);assert(posted_keys==keys);finish(&h);
}
static void replay_fault(void)
{
    struct harness h;setup(&h,true);admit(&h);now_ns=10100000000u;
    gesture_point(&h,PEN_TOUCH_DOWN,1,300);gesture_point(&h,PEN_TOUCH_DOWN,2,360);gesture_point(&h,PEN_TOUCH_FRAME,0,0);
    now_ns+=50000000u;gesture_point(&h,PEN_TOUCH_MOVE,1,350);gesture_point(&h,PEN_TOUCH_FRAME,0,0);
    assert(h.state.num_tp==2);arm_gesture(&h.input);assert(h.input.motion_deadline);
    fault=ERROR;assert(edge_clock(&h.input)==0);blocked(&h);unsigned old_frames=frames,keys=keyboard_focus;
    fault=GOOD;now_ns+=1000000000u;admit(&h);arm_gesture(&h.input);
    assert(frames==old_frames && keyboard_focus==keys && !h.state.num_tp);finish(&h);
}
static void fallback_fault(void)
{
    struct harness h;setup(&h,false);admit(&h);contact(&h,0,10);report(&h);assert(h.state.num_tp==1);
    unsigned keys=keyboard_focus;int pipefd[2];assert(!pipe2(pipefd,O_NONBLOCK|O_CLOEXEC));
    h.input.fd=pipefd[0];h.input.decoder.monotonic=false;
    struct input_event events[]={
        {.type=EV_ABS,.code=ABS_MT_SLOT,.value=0},{.type=EV_ABS,.code=ABS_MT_TRACKING_ID,.value=-1},
        {.type=EV_SYN,.code=SYN_REPORT},{.type=EV_ABS,.code=ABS_MT_TRACKING_ID,.value=11},
        {.type=EV_ABS,.code=ABS_MT_POSITION_X,.value=200},{.type=EV_ABS,.code=ABS_MT_POSITION_Y,.value=400},
        {.type=EV_SYN,.code=SYN_REPORT}};
    /* Three checked authority samples precede the first legacy decoder sample. */
    assert(write(pipefd[1],events,sizeof(events))==sizeof(events));fail_at=calls+4;
    assert(!receive(pipefd[0],WL_EVENT_READABLE,&h.input));blocked(&h);
    assert(keyboard_focus==keys && h.input.decoder.current[0].tracking==11);
    fail_at=0;now_ns+=1000000000u;admit(&h);
    report(&h);assert(!h.state.num_tp);contact(&h,0,-1);report(&h);contact(&h,0,12);report(&h);
    assert(h.state.num_tp==1 && keyboard_focus==keys+1);contact(&h,0,-1);report(&h);
    close(pipefd[0]);close(pipefd[1]);h.input.fd=h.events[0];finish(&h);
}
static void dispatch_fault(void)
{
    struct harness h;setup(&h,false);admit(&h);unsigned keys=keyboard_focus;
    contact(&h,0,10);contact(&h,1,11);fail_at=calls+1;report(&h);blocked(&h);
    assert(keyboard_focus==keys);
    fail_at=0;now_ns+=1000000000u;admit(&h);report(&h);assert(!h.state.num_tp);
    contact(&h,0,-1);contact(&h,1,-1);report(&h);contact(&h,0,12);report(&h);
    assert(h.state.num_tp==1 && keyboard_focus==keys+1);contact(&h,0,-1);report(&h);finish(&h);
}
static void kernel_faults(void)
{
    const struct timeval invalid[]={
        {10,-1},{10,1000000},{-1,0},{(time_t)(UINT64_MAX/1000000000u+1),0},{9,0},{0,0}};
    for(unsigned i=0;i<sizeof(invalid)/sizeof(invalid[0]);++i) {
        struct harness h;setup(&h,false);admit(&h);contact(&h,0,10);report(&h);
        unsigned keys=keyboard_focus;int pipefd[2];assert(!pipe2(pipefd,O_NONBLOCK|O_CLOEXEC));h.input.fd=pipefd[0];
        struct input_event events[]={
            {.time=invalid[i],.type=EV_ABS,.code=ABS_MT_POSITION_Y,.value=450},
            {.time={11,0},.type=EV_ABS,.code=ABS_MT_TRACKING_ID,.value=-1},
            {.time={11,0},.type=EV_SYN,.code=SYN_REPORT},
            {.time={11,0},.type=EV_ABS,.code=ABS_MT_TRACKING_ID,.value=11},
            {.time={11,0},.type=EV_SYN,.code=SYN_REPORT}};
        assert(write(pipefd[1],events,sizeof(events))==sizeof(events));
        assert(!receive(pipefd[0],WL_EVENT_READABLE,&h.input));blocked(&h);assert(keyboard_focus==keys);
        now_ns=12000000000u;admit(&h);report(&h);assert(!h.state.num_tp);
        contact(&h,0,-1);report(&h);contact(&h,0,12);report(&h);
        assert(h.state.num_tp==1 && keyboard_focus==keys+1);contact(&h,0,-1);report(&h);
        close(pipefd[0]);close(pipefd[1]);h.input.fd=h.events[0];finish(&h);
    }
}
static void initial_fault(void)
{
    struct harness h;setup(&h,false);unsigned reads=visibility_reads;
    fault=ERROR;assert(!read_gate(&h.input,PEN_GATE_TIMER));blocked(&h);assert(visibility_reads==reads);
    fault=GOOD;admit(&h);contact(&h,0,10);report(&h);assert(h.state.num_tp==1);
    contact(&h,0,-1);report(&h);finish(&h);
}
int main(int argc,char **argv)
{
    const char *test=argc==2?argv[1]:"all";
    if(!strcmp(test,"gate") || !strcmp(test,"all"))gate_faults();
    if(!strcmp(test,"pending") || !strcmp(test,"all"))pending_fault();
    if(!strcmp(test,"quiet") || !strcmp(test,"all"))quiet_fault();
    if(!strcmp(test,"replay") || !strcmp(test,"all"))replay_fault();
    if(!strcmp(test,"fallback") || !strcmp(test,"all"))fallback_fault();
    if(!strcmp(test,"dispatch") || !strcmp(test,"all"))dispatch_fault();
    if(!strcmp(test,"kernel") || !strcmp(test,"all"))kernel_faults();
    if(!strcmp(test,"initial") || !strcmp(test,"all"))initial_fault();
    puts("Production input clock failures: revoke, cancel, no stale replay/toggle and fresh recovery passed");
}
