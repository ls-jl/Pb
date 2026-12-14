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
 * Real seat/decoder/gesture and private authority files. Only Weston, pixel
 * inspection and the monotonic clock are mocked; no independent gate model.
 */
#define _GNU_SOURCE
#include <time.h>
#include <stdint.h>
static uint64_t fixture_now_us;
static void (*after_clock_sample)(void);
static int authority_clock(clockid_t id,struct timespec *stamp);
#define clock_gettime authority_clock
#define main baseline_seat_main
#include "pen-input-test.c"
#undef main
#undef clock_gettime
static int authority_clock(clockid_t id,struct timespec *stamp)
{
    assert(id==CLOCK_MONOTONIC);*stamp=(struct timespec){fixture_now_us/1000000,(fixture_now_us%1000000)*1000};
    if(after_clock_sample){void (*hook)(void)=after_clock_sample;after_clock_sample=NULL;hook();}
    return 0;
}
struct fixture {
    struct pen_input input;
    struct weston_compositor compositor;
    struct weston_touch state;
    struct weston_view view;
    struct wl_list resource;
    struct pen_kms kms;
    struct pen_host_scene scene;
    char directory[64],gate[128],scene_path[128],policy[128];
    int fd,writer;
};
static struct fixture *active;
static const char *action;
static void publish_scene(struct fixture *f)
{
    char temporary[160];assert(snprintf(temporary,sizeof(temporary),"%s.next",f->scene_path)>0);
    int fd=open(temporary,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0600);
    assert(fd>=0 && write(fd,&f->scene,sizeof(f->scene))==sizeof(f->scene));close(fd);
    assert(!rename(temporary,f->scene_path));
}
static void publish_gate(struct fixture *f,const char *value)
{
    assert(!unlink(f->gate) || errno==ENOENT);
    int fd=open(f->gate,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0600);
    assert(fd>=0 && write(fd,value,strlen(value))==(ssize_t)strlen(value));close(fd);
}
static void setup(struct fixture *f)
{
    memset(f,0,sizeof(*f));fixture_now_us=10000000;visible=PEN_VISIBLE_CLEAR;visibility_hook=NULL;after_clock_sample=NULL;
    f->compositor.idle_inhibit=3;
    struct pen_input *i=&f->input;i->device=(void *)(uintptr_t)1;i->seat.compositor=&f->compositor;
    i->display_visible=true; /* Display presentation is an explicit test boundary. */
    i->seat.touch_state=&f->state;i->seat.keyboard_state=(void *)(uintptr_t)1;
    f->state.seat=&i->seat;touch=&f->state;f->view.surface=&focused_surface;f->state.focus=&f->view;
    f->state.focus_resource_list.next=f->state.focus_resource_list.prev=&f->resource;
    f->resource.next=f->resource.prev=&f->state.focus_resource_list;
    struct pen_touch_config cfg={.slots=2,.width=960,.height=266,.rotation=270,.xmin=113,.xmax=378,.ymin=0,.ymax=960};
    assert(pen_evdev_init(&i->decoder,&cfg,emit,i));i->decoder.monotonic=true;i->output_rotation=270;
    i->decoder.filter=point_allowed;i->decoder.filter_data=i;
    i->gesture=pen_gesture_create(deliver,toggle,i);i->admission=pen_admission_create(feed_gesture,i);
    i->edge=pen_system_edge_create(emit_admitted,point_region,edge_clock,i);assert(i->gesture && i->admission && i->edge);
    i->gesture_timer=(void *)(uintptr_t)1;
    i->timer=observed_gate_timer=(void *)(uintptr_t)2;last_gate_timer_delay=0;
    strcpy(f->directory,"/tmp/pen-authority-XXXXXX");assert(mkdtemp(f->directory));
    assert(snprintf(f->gate,sizeof(f->gate),"%s/input-enabled",f->directory)>0);
    assert(snprintf(f->scene_path,sizeof(f->scene_path),"%s/host-scene",f->directory)>0);
    assert(snprintf(f->policy,sizeof(f->policy),"%s/toolbar-gesture.enabled",f->directory)>0);
    publish_gate(f,"1");int events[2];assert(!pipe2(events,O_NONBLOCK|O_CLOEXEC));
    f->fd=events[0];f->writer=events[1];i->fd=f->fd;i->gate=f->gate;
    int fd=open(f->policy,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0600);assert(fd>=0 && write(fd,"1",1)==1);close(fd);
    assert(!setenv("CHROMIUM_VAR_DIR",f->directory,1));
    f->kms.mode.hdisplay=266;f->kms.mode.vdisplay=960;i->kms=&f->kms;i->scene_path=f->scene_path;
    i->scene_required=true;i->session="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
    f->scene=(struct pen_host_scene){.magic=PEN_HOST_SCENE_MAGIC,.version=1,.state=PEN_HOST_CLEAR,
        .width=266,.height=960,.observed_us=fixture_now_us};memcpy(f->scene.session,i->session,32);publish_scene(f);
}
static void finish(struct fixture *f)
{
    visibility_hook=NULL;after_clock_sample=NULL;struct timespec stamp={fixture_now_us/1000000,(fixture_now_us%1000000)*1000};
    cancel_input(&f->input,&stamp);pen_evdev_cancel(&f->input.decoder,&stamp);
    assert(!f->state.num_tp && f->compositor.idle_inhibit==3);
    pen_system_edge_destroy(f->input.edge);pen_admission_destroy(f->input.admission);pen_gesture_destroy(f->input.gesture);
    close(f->fd);close(f->writer);assert(!unlink(f->gate) || errno==ENOENT);assert(!unlink(f->scene_path) || errno==ENOENT);
    assert(!unlink(f->policy) && !rmdir(f->directory) && !unsetenv("CHROMIUM_VAR_DIR"));
}
static void raw(struct fixture *f,int type,int code,int value)
{
    struct input_event e={.time={fixture_now_us/1000000,fixture_now_us%1000000},.type=type,.code=code,.value=value};
    assert(!pen_evdev_feed(&f->input.decoder,&e,f->input.allowed || f->input.pending));
}
static void contact(struct fixture *f,int id)
{
    raw(f,EV_ABS,ABS_MT_SLOT,0);raw(f,EV_ABS,ABS_MT_TRACKING_ID,id);
    if(id>=0){raw(f,EV_ABS,ABS_MT_POSITION_X,200);raw(f,EV_ABS,ABS_MT_POSITION_Y,400);}
    raw(f,EV_SYN,SYN_REPORT,0);
}
static void admit(struct fixture *f)
{
    assert(!read_gate(&f->input,PEN_GATE_TIMER) && f->input.pending);
    fixture_now_us+=50000;assert(read_gate(&f->input,PEN_GATE_TIMER));
}
static void quiet_gesture(struct fixture *f)
{
    for(int n=0;n<3;++n){
        fixture_now_us+=60000;
        for(int slot=0;slot<2;++slot){
            raw(f,EV_ABS,ABS_MT_SLOT,slot);raw(f,EV_ABS,ABS_MT_TRACKING_ID,10+slot);
            raw(f,EV_ABS,ABS_MT_POSITION_X,200+slot*20);raw(f,EV_ABS,ABS_MT_POSITION_Y,400+slot*100);
        }
        raw(f,EV_SYN,SYN_REPORT,0);fixture_now_us+=20000;
        for(int slot=0;slot<2;++slot){raw(f,EV_ABS,ABS_MT_SLOT,slot);raw(f,EV_ABS,ABS_MT_TRACKING_ID,-1);}
        raw(f,EV_SYN,SYN_REPORT,0);
    }
    assert(!f->state.num_tp && f->input.motion_deadline);
}
static void publish_late_heartbeat(void)
{
    fixture_now_us+=1000;active->scene.observed_us=fixture_now_us;publish_scene(active);
}
static void change_authority(void)
{
    struct fixture *f=active;fixture_now_us+=20000;
    if(!strcmp(action,"gate_off"))publish_gate(f,"0");
    else if(!strcmp(action,"gate_renew"))publish_gate(f,"1");
    else if(!strcmp(action,"gate_missing"))assert(!unlink(f->gate));
    else if(!strcmp(action,"gate_mode"))assert(!chmod(f->gate,0644));
    else if(!strcmp(action,"gate_size"))publish_gate(f,"11");
    else if(!strcmp(action,"gate_symlink")){assert(!unlink(f->gate));assert(!symlink(f->policy,f->gate));}
    else if(!strcmp(action,"gate_fifo")){assert(!unlink(f->gate));assert(!mkfifo(f->gate,0600));}
    else if(!strcmp(action,"late_heartbeat"))after_clock_sample=publish_late_heartbeat;
    else if(!strcmp(action,"scene_missing") || !strcmp(action,"optional_missing")){assert(!unlink(f->scene_path));return;}
    else {
        if(!strcmp(action,"scene_blocked"))f->scene.state=PEN_HOST_BLOCKED;
        else if(!strcmp(action,"scene_unsupported"))f->scene.state=PEN_HOST_UNSUPPORTED;
        else if(!strcmp(action,"scene_expired"))fixture_now_us+=600000;
        else if(!strcmp(action,"scene_geometry")){f->scene.count=1;f->scene.reserved[0]=(struct pen_host_rect){1,1,10,10};}
        else if(!strcmp(action,"scene_opacity")){f->scene.count=f->scene.opacity_count=1;f->scene.reserved[0]=(struct pen_host_rect){1,1,10,10};}
        else if(!strcmp(action,"mask_shift"))++f->scene.reserved[0].x;
        else if(!strcmp(action,"input_mask_shift"))++f->scene.reserved[1].height;
        else if(!strcmp(action,"scene_session"))f->scene.session[0]='b';
        else if(!strcmp(action,"scene_old"))f->scene.observed_us-=1;
        else if(!strcmp(action,"scene_future"))f->scene.observed_us=fixture_now_us+1;
        else if(!strcmp(action,"scene_corrupt"))f->scene.magic=0;
        else {assert(!strcmp(action,"heartbeat") || !strcmp(action,"optional_appears"));f->scene.observed_us=fixture_now_us;}
        publish_scene(f);
    }
}
static bool denied(const struct fixture *f)
{
    return !f->input.allowed && !f->input.pending && !f->input.clear_since_us && !f->input.motion_deadline &&
        !f->state.num_tp && f->compositor.idle_inhibit==3 && !pen_admission_count(f->input.admission) &&
        f->input.decoder.blocked && f->input.decoder.delivered[0].tracking<0;
}
static void admission_schedule(void)
{
    struct fixture f;setup(&f);
    /* Keep admitted input's periodic cadence: the coalescing experiment
     * failed the actual hardware input-tail comparison. */
    admit(&f);contact(&f,10);
    unsigned reads=visibility_reads;
    last_gate_timer_delay=7;
    receive_events(&f.input,0,PEN_GATE_EVDEV);
    assert(visibility_reads==reads+1 && last_gate_timer_delay==7);
    fixture_now_us+=50000;publish_gate(&f,"0");gate_tick(&f.input);
    assert(denied(&f) && last_gate_timer_delay==50);
    finish(&f);

    for(unsigned source=PEN_GATE_EVDEV;source<=PEN_GATE_GESTURE;++source){
        setup(&f);admit(&f);contact(&f,10);
        wl_event_source_timer_update(f.input.timer,50);
        receive_events(&f.input,0,PEN_GATE_EVDEV);
        fixture_now_us+=10000;publish_gate(&f,"0");
        receive_events(&f.input,0,(enum pen_gate_source)source);
        assert(denied(&f) && last_gate_timer_delay==50);
        finish(&f);
    }

    setup(&f);admit(&f);contact(&f,10);
    wl_event_source_timer_update(f.input.timer,50);
    receive_events(&f.input,0,PEN_GATE_EVDEV);
    fixture_now_us+=10000;publish_gate(&f,"0");
    gesture_tick(&f.input);
    assert(denied(&f) && last_gate_timer_delay==50);
    finish(&f);

    setup(&f);
    receive_events(&f.input,0,PEN_GATE_EVDEV);
    assert(f.input.pending && last_gate_timer_delay==50);
    fixture_now_us+=40000;contact(&f,10);
    assert(!f.state.num_tp && pen_admission_count(f.input.admission));
    receive_events(&f.input,0,PEN_GATE_EVDEV);
    assert(f.input.pending && last_gate_timer_delay==10);
    fixture_now_us+=10000;gate_tick(&f.input);
    assert(f.input.allowed && !f.input.pending && f.state.num_tp==1 && last_gate_timer_delay==50);
    contact(&f,-1);
    finish(&f);
}
static void scene_rejection_evidence(void)
{
    for(int kind=0;kind<4;++kind){
        struct fixture f;setup(&f);admit(&f);contact(&f,10);
        assert(!setenv("CHROMIUM_PEN_DIAGNOSTICS","1",1));
        trace_log_size=0;trace_log[0]=0;
        if(kind==0)fixture_now_us+=500001;
        if(kind==1)assert(!unlink(f.scene_path));
        if(kind==2){f.scene.width=960;publish_scene(&f);}
        if(kind==3){f.scene.observed_us=fixture_now_us+1;publish_scene(&f);}
        assert(!read_gate(&f.input,PEN_GATE_EVDEV) && denied(&f));
        assert(strstr(trace_log,"Pen host scene rejected: transport="));
        assert(strstr(trace_log,"expected=266x960"));
        if(kind==0)assert(strstr(trace_log,"now_us=10550001 observed_us=10000000"));
        if(kind==1)assert(strstr(trace_log,"transport=0"));
        if(kind==2)assert(strstr(trace_log,"actual=960x960"));
        if(kind==3)assert(strstr(trace_log,"now_us=10050000 observed_us=10050001"));
        size_t once=trace_log_size;
        assert(!read_gate(&f.input,PEN_GATE_TIMER) && denied(&f));
        assert(trace_log_size==once); /* No stale-heartbeat log storm. */
        assert(!unsetenv("CHROMIUM_PEN_DIAGNOSTICS"));
        finish(&f);
    }
    struct fixture f;setup(&f);admit(&f);contact(&f,10);
    trace_log_size=0;trace_log[0]=0;fixture_now_us+=500001;
    assert(!read_gate(&f.input,PEN_GATE_EVDEV) && denied(&f));
    assert(!strstr(trace_log,"Pen host scene rejected:"));
    finish(&f);
}
static void store_lease(const char *path,const struct pen_touch_lease *lease)
{
    int fd=open(path,O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC,0600);
    assert(fd>=0 && write(fd,lease,sizeof(*lease))==sizeof(*lease) && !close(fd));
}
static void foreground_lease(void)
{
    struct fixture f;setup(&f);
    struct pen_input *i=&f.input;
    pen_system_edge_destroy(i->edge);i->edge=NULL;i->decoder.filter=NULL;
    i->lease_path=f.scene_path;
    int policy=open(f.policy,O_WRONLY|O_TRUNC);assert(policy>=0 && write(policy,"0",1)==1 && !close(policy));
    struct pen_touch_lease lease={0};
    assert(pen_focus_reason_for(true,false,-1,-1,false)==PEN_FOCUS_UNKNOWN);
    assert(pen_focus_reason_for(true,false,0,0,false)==PEN_FOCUS_LOST);
    assert(pen_focus_reason_for(true,false,1,1,false)==PEN_FOCUS_PANEL);
    assert(pen_focus_reason_for(true,true,1,0,false)==PEN_FOCUS_IME);
    assert(pen_focus_reason_for(true,false,1,0,true)==PEN_FOCUS_POWER);
    assert(pen_touch_issue(&lease,i->session,2,1,pen_focus_reason_for(true,false,1,-1,false),fixture_now_us*1000));
    store_lease(i->lease_path,&lease);assert(read_gate(i,PEN_GATE_TIMER));
    contact(&f,1);assert(f.state.num_tp==1);
    raw(&f,EV_ABS,ABS_MT_SLOT,1);raw(&f,EV_ABS,ABS_MT_TRACKING_ID,2);
    raw(&f,EV_ABS,ABS_MT_POSITION_X,210);raw(&f,EV_ABS,ABS_MT_POSITION_Y,410);
    raw(&f,EV_SYN,SYN_REPORT,0);assert(f.state.num_tp==2);
    unsigned old=wire_cancelled;
    assert(pen_touch_issue(&lease,i->session,2,2,PEN_FOCUS_PANEL,++fixture_now_us*1000));
    store_lease(i->lease_path,&lease);assert(!read_gate(i,PEN_GATE_EVDEV));
    assert(!read_gate(i,PEN_GATE_TIMER) && !f.state.num_tp && wire_cancelled==old+1);
    assert(pen_touch_issue(&lease,i->session,2,3,PEN_FOCUS_CLEAR,++fixture_now_us*1000));
    assert(!pen_touch_issue(&lease,i->session,1,999,PEN_FOCUS_CLEAR,fixture_now_us*1000));
    store_lease(i->lease_path,&lease);assert(read_gate(i,PEN_GATE_TIMER));
    contact(&f,-1);raw(&f,EV_ABS,ABS_MT_SLOT,1);raw(&f,EV_ABS,ABS_MT_TRACKING_ID,-1);raw(&f,EV_SYN,SYN_REPORT,0);
    contact(&f,3);assert(f.state.num_tp==1);
    // A quick hide/show was missed by the reader. The grant boundary survives.
    assert(pen_touch_issue(&lease,i->session,2,4,PEN_FOCUS_HIDDEN,++fixture_now_us*1000));
    assert(pen_touch_issue(&lease,i->session,2,5,PEN_FOCUS_CLEAR,++fixture_now_us*1000));
    store_lease(i->lease_path,&lease);assert(read_gate(i,PEN_GATE_TIMER) && !f.state.num_tp);
    contact(&f,-1);
    raw(&f,EV_ABS,ABS_MT_TRACKING_ID,4);raw(&f,EV_ABS,ABS_MT_POSITION_X,113);raw(&f,EV_SYN,SYN_REPORT,0);
    assert(!f.state.num_tp);
    raw(&f,EV_ABS,ABS_MT_POSITION_X,210);raw(&f,EV_SYN,SYN_REPORT,0);assert(!f.state.num_tp);
    contact(&f,-1);contact(&f,5);assert(f.state.num_tp==1);
    raw(&f,EV_ABS,ABS_MT_POSITION_X,113);raw(&f,EV_SYN,SYN_REPORT,0);assert(f.state.num_tp==1);
    contact(&f,-1);
    const int xy[][2]={{200,0},{378,400},{200,960},{113,400}};
    for(int turn=0;turn<4;++turn){
        i->decoder.config.rotation=90*turn;
        raw(&f,EV_ABS,ABS_MT_TRACKING_ID,6+turn);
        raw(&f,EV_ABS,ABS_MT_POSITION_X,xy[turn][0]);raw(&f,EV_ABS,ABS_MT_POSITION_Y,xy[turn][1]);
        raw(&f,EV_SYN,SYN_REPORT,0);assert(i->system_owned && !f.state.num_tp);
        contact(&f,-1);contact(&f,16+turn);assert(f.state.num_tp==1);contact(&f,-1);
    }
    // A host-edge group stays outside Weston even when it moves into the
    // browser's inner tool strip. It cannot generate a late browser DOWN.
    i->decoder.config.rotation=180;
    i->tools_right_inset=pen_tools_host_right_inset(270,180,266,20);
    raw(&f,EV_ABS,ABS_MT_TRACKING_ID,24);
    raw(&f,EV_ABS,ABS_MT_POSITION_X,113);raw(&f,EV_ABS,ABS_MT_POSITION_Y,400);
    raw(&f,EV_SYN,SYN_REPORT,0);assert(i->system_owned && !f.state.num_tp);
    raw(&f,EV_ABS,ABS_MT_POSITION_X,145);raw(&f,EV_SYN,SYN_REPORT,0);
    assert(i->system_owned && !f.state.num_tp);
    contact(&f,-1);assert(!i->system_owned);
    contact(&f,25);assert(f.state.num_tp==1);contact(&f,-1);
    fixture_now_us+=300000;assert(!read_gate(i,PEN_GATE_EVDEV) && i->gate_reason==PEN_LEASE_EXPIRED);
    finish(&f);
}
int main(int argc,char **argv)
{
    const char *cases[]={"gate_off","gate_missing","gate_mode","gate_size","gate_symlink","gate_fifo",
        "scene_missing","scene_blocked","scene_unsupported","scene_expired","scene_geometry","scene_opacity",
        "scene_session","scene_old","scene_future","scene_corrupt","mask_shift","input_mask_shift",
        "optional_missing","optional_appears","heartbeat","gate_renew","late_heartbeat"};
    unsigned failures=0,executed=0;
    if(argc==1 || !strcmp(argv[1],"foreground_lease")){foreground_lease();++executed;}
    if(argc==1 || !strcmp(argv[1],"scene_rejection_evidence")){scene_rejection_evidence();++executed;}
    if(argc==1 || !strcmp(argv[1],"admission_schedule")){admission_schedule();++executed;}
    for(unsigned n=0;n<sizeof(cases)/sizeof(cases[0]);++n)for(int mode=0;mode<3;++mode){
        if(argc==2 && strcmp(argv[1],cases[n]))continue;
        struct fixture f;setup(&f);active=&f;action=cases[n];
        if(!strcmp(action,"mask_shift") || !strcmp(action,"input_mask_shift")){
            f.scene.count=f.scene.opacity_count=1;f.scene.reserved[0]=(struct pen_host_rect){1,1,10,10};
            if(!strcmp(action,"input_mask_shift")){
                f.scene.count=3;f.scene.reserved[1]=(struct pen_host_rect){0,0,266,1};f.scene.reserved[2]=(struct pen_host_rect){0,959,266,1};
            }
            publish_scene(&f);
        }
        if(!strncmp(action,"optional_",9)){f.input.scene_required=false;if(!strcmp(action,"optional_appears"))assert(!unlink(f.scene_path));}
        if(mode==1){assert(!read_gate(&f.input,PEN_GATE_TIMER) && f.input.pending);contact(&f,10);contact(&f,-1);
            assert(pen_admission_count(f.input.admission)>=4);fixture_now_us+=50000;}
        else {admit(&f);if(mode==2)quiet_gesture(&f);else{contact(&f,10);assert(f.state.num_tp==1);}}
        unsigned keys=posted_keys;visibility_hook=change_authority;
        bool accepted=read_gate(&f.input,PEN_GATE_EVDEV),positive=!strcmp(action,"heartbeat") || !strcmp(action,"gate_renew") || !strcmp(action,"late_heartbeat");
        bool passed=positive?accepted:( !accepted && denied(&f) && posted_keys==keys );
        if(!passed){++failures;fprintf(stderr,"Authority changed during actual visibility read: case=%s mode=%d accepted=%d\n",action,mode,accepted);}
        if(passed && positive && mode==2){
            fixture_now_us+=600000;f.scene.observed_us=fixture_now_us;publish_scene(&f);
            assert(read_gate(&f.input,PEN_GATE_GESTURE));arm_gesture(&f.input);assert(posted_keys==keys+2);
        }
        if(passed && !positive){
            publish_gate(&f,"1");f.scene.state=PEN_HOST_CLEAR;f.scene.count=f.scene.opacity_count=0;
            memset(f.scene.reserved,0,sizeof(f.scene.reserved));memcpy(f.scene.session,f.input.session,32);
            f.scene.magic=PEN_HOST_SCENE_MAGIC;fixture_now_us+=1000000;f.scene.observed_us=fixture_now_us;publish_scene(&f);
            admit(&f);raw(&f,EV_ABS,ABS_MT_POSITION_Y,450);raw(&f,EV_SYN,SYN_REPORT,0);
            assert(!f.state.num_tp);contact(&f,-1);contact(&f,11);assert(f.state.num_tp==1);
            contact(&f,-1);assert(posted_keys==keys);
        }
        finish(&f);++executed;
    }
    if(argc==1 || !strcmp(argv[1],"initial_unsupported")){
        struct fixture f;setup(&f);f.scene.state=PEN_HOST_UNSUPPORTED;publish_scene(&f);
        unsigned reads=visibility_reads;f.input.clear_since_us=1;
        bool accepted=read_gate(&f.input,PEN_GATE_TIMER);
        if(accepted || f.input.pending || visibility_reads!=reads){++failures;fputs("Unsupported initial scene was not denied before pixel IO\n",stderr);}
        finish(&f);++executed;
    }
    assert(executed);
    printf("Actual input authority completion: cases=%u failures=%u; same-scene heartbeat is not revocation\n",executed,failures);
    return failures?1:0;
}
