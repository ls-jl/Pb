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
 * Production seat/decoder/admission on a real Wayland event loop. Only pixels,
 * Weston seat notifications and a failing-clock boundary are fixtures. */
#define _GNU_SOURCE
#include <time.h>
static int seat_clock(clockid_t,struct timespec *);
#define clock_gettime seat_clock
#include "../platform/pen-input.c"
#undef clock_gettime
#include <assert.h>
#include <stdarg.h>
#include <sys/socket.h>

struct pen_visibility {int pipe[2];bool pending,automatic,synchronous,expire_next,fail_submit;
    enum pen_visibility_state terminal;uint64_t serial,deadline;};
struct fixture {
    struct pen_input *input;
    struct weston_compositor compositor;
    struct weston_touch touch;
    struct weston_view view;
    struct weston_surface surface;
    struct pen_kms kms;
    struct pen_host_scene scene;
    struct pen_visibility visibility;
    struct wl_event_source *observer;
    char directory[64],gate[128],scene_path[128];
    int writer;
    unsigned independent_ticks,down,up,motion,cancel,frames,exits,toggles;
    uint64_t down_ns,up_ns,motion_ns;
};
static struct fixture *active;
static bool bad_clock;
static bool revoke_before_submit;
bool pen_visibility_prepare_gpu(struct pen_visibility *guard){(void)guard;return true;}
static uint64_t test_clock_ns;
static uint64_t real_ns(void)
{struct timespec t;assert(!clock_gettime(CLOCK_MONOTONIC,&t));return (uint64_t)t.tv_sec*1000000000u+t.tv_nsec;}
static int seat_clock(clockid_t id,struct timespec *stamp)
{
    if(bad_clock){errno=EIO;return -1;}
    if(test_clock_ns){assert(id==CLOCK_MONOTONIC);*stamp=pen_time_stamp(test_clock_ns);return 0;}
    return clock_gettime(id,stamp);
}
static void publish(const char *path,const void *bytes,size_t size)
{
    char stage[160];assert(snprintf(stage,sizeof(stage),"%s.next",path)>0);
    int fd=open(stage,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0600);
    assert(fd>=0 && write(fd,bytes,size)==(ssize_t)size);close(fd);assert(!rename(stage,path));
}
static void heartbeat(struct fixture *f)
{f->scene.observed_us=(test_clock_ns?test_clock_ns:real_ns())/1000;publish(f->scene_path,&f->scene,sizeof(f->scene));}
static void reply(struct fixture *f,uint64_t serial)
{assert(write(f->visibility.pipe[1],&serial,sizeof(serial))==sizeof(serial));}
bool pen_visibility_readiness(const struct pen_visibility *guard)
{
    assert(guard==&active->visibility);
    if(revoke_before_submit){revoke_before_submit=false;publish(active->gate,"0",1);}
    return !guard->synchronous;
}
struct pen_visibility_result pen_visibility_submit(struct pen_visibility *guard,const struct pen_host_scene *scene,struct pen_visibility_profile *profile)
{
    assert(guard==&active->visibility && scene && scene->state==PEN_HOST_CLEAR && !guard->pending);
    if(profile)memset(profile,0,sizeof(*profile));
    if(guard->fail_submit)return (struct pen_visibility_result){.state=PEN_VISIBLE_UNSUPPORTED};
    guard->pending=true;++guard->serial;guard->deadline=(test_clock_ns?test_clock_ns:real_ns())+100000000;
    if(guard->automatic)reply(active,guard->serial);
    return (struct pen_visibility_result){.state=PEN_VISIBLE_PENDING};
}
struct pen_visibility_result pen_visibility_complete(struct pen_visibility *guard,struct pen_visibility_profile *profile)
{
    assert(guard==&active->visibility && guard->pending);
    if(profile)memset(profile,0,sizeof(*profile));
    uint64_t serial;ssize_t bytes=read(guard->pipe[0],&serial,sizeof(serial));
    if(bytes<0 && errno==EAGAIN && real_ns()<guard->deadline)return (struct pen_visibility_result){.state=PEN_VISIBLE_PENDING};
    guard->pending=false;
    if(bytes==sizeof(serial) && serial==guard->serial && guard->expire_next){
        guard->expire_next=false;
        return (struct pen_visibility_result){.state=PEN_VISIBLE_IO_ERROR,.recheck=true};
    }
    if(bytes==sizeof(serial) && serial==guard->serial && guard->terminal)
        return (struct pen_visibility_result){.state=guard->terminal};
    return (struct pen_visibility_result){.state=bytes==sizeof(serial) && serial==guard->serial?PEN_VISIBLE_CLEAR:PEN_VISIBLE_IO_ERROR};
}
int pen_visibility_fd(const struct pen_visibility *guard){return guard->pending?guard->pipe[0]:-1;}
uint64_t pen_visibility_deadline_ns(const struct pen_visibility *guard){return guard->pending?guard->deadline:0;}
struct pen_visibility_result pen_visibility_read(struct pen_visibility *guard)
{assert(guard==&active->visibility && guard->synchronous);return (struct pen_visibility_result){.state=PEN_VISIBLE_CLEAR};}
struct pen_visibility_result pen_visibility_read_scene(struct pen_visibility *guard,const struct pen_host_scene *scene)
{(void)scene;return pen_visibility_read(guard);}
struct pen_visibility_result pen_visibility_read_profiled(struct pen_visibility *guard,const struct pen_host_scene *scene,struct pen_visibility_profile *profile)
{(void)profile;return pen_visibility_read_scene(guard,scene);}
void pen_visibility_destroy(struct pen_visibility *guard){assert(guard==&active->visibility);guard->pending=false;}
const char *pen_visibility_name(enum pen_visibility_state state){(void)state;return "fixture";}
int weston_log(const char *format,...){(void)format;return 0;}
void weston_compositor_exit_with_code(struct weston_compositor *c,int code)
{assert(c==&active->compositor && code==93);++active->exits;}
void weston_compositor_wake(struct weston_compositor *c){assert(c==&active->compositor);}
void weston_touch_set_focus(struct weston_touch *touch,struct weston_view *view)
{assert(touch==&active->touch && !view);touch->focus=NULL;}
void notify_touch_cancel(struct weston_touch_device *device){assert(device==active->input->device);++active->cancel;}
void notify_touch_frame(struct weston_touch_device *device){assert(device==active->input->device);++active->frames;}
void notify_touch_normalized(struct weston_touch_device *device,const struct timespec *time,int id,double x,double y,
    const struct weston_point2d_device_normalized *norm,int type)
{
    assert(device==active->input->device && id>0 && x>=0 && y>=0 && !norm);
    uint64_t ns=(uint64_t)time->tv_sec*1000000000u+time->tv_nsec;
    if(type==WL_TOUCH_DOWN){++active->down;++active->touch.num_tp;++active->compositor.idle_inhibit;active->down_ns=ns;}
    if(type==WL_TOUCH_MOTION){++active->motion;active->motion_ns=ns;}
    if(type==WL_TOUCH_UP){assert(active->touch.num_tp);++active->up;--active->touch.num_tp;--active->compositor.idle_inhibit;active->up_ns=ns;}
}
struct weston_surface *weston_surface_get_main_surface(struct weston_surface *surface){return surface;}
void weston_seat_set_keyboard_focus(struct weston_seat *seat,struct weston_surface *surface){(void)seat;(void)surface;}
struct weston_view *weston_compositor_pick_view(struct weston_compositor *comp,wl_fixed_t x,wl_fixed_t y,
    wl_fixed_t *sx,wl_fixed_t *sy)
{ (void)comp;(void)x;(void)y;(void)sx;(void)sy;return NULL; }
void notify_key(struct weston_seat *seat,const struct timespec *time,uint32_t key,uint32_t state,enum weston_key_state_update update)
{
    assert(seat==&active->input->seat && time && key==KEY_F9 && update==STATE_UPDATE_AUTOMATIC);
    assert(state==WL_KEYBOARD_KEY_STATE_PRESSED || state==WL_KEYBOARD_KEY_STATE_RELEASED);
    active->toggles+=state==WL_KEYBOARD_KEY_STATE_PRESSED;
}
void weston_touch_device_destroy(struct weston_touch_device *device){assert(device==active->input->device);}
void weston_seat_release(struct weston_seat *seat){assert(seat==&active->input->seat && !active->touch.num_tp);}
static int independent(void *data)
{struct fixture *f=data;++f->independent_ticks;assert(!wl_event_source_timer_update(f->observer,1));return 0;}
static void setup(struct fixture *f)
{
    memset(f,0,sizeof(*f));active=f;bad_clock=revoke_before_submit=false;test_clock_ns=0;
    f->input=calloc(1,sizeof(*f->input));assert(f->input);
    f->compositor.wl_display=wl_display_create();assert(f->compositor.wl_display);f->compositor.idle_inhibit=3;
    struct wl_event_loop *loop=wl_display_get_event_loop(f->compositor.wl_display);
    int events[2];assert(!pipe2(events,O_CLOEXEC|O_NONBLOCK) && !pipe2(f->visibility.pipe,O_CLOEXEC|O_NONBLOCK));
    struct pen_input *i=f->input;i->request_permission_fd=-1;i->fd=events[0];f->writer=events[1];i->visibility=&f->visibility;
    i->display_visible=true; /* The loop models an already presented output. */
    i->seat.compositor=&f->compositor;i->seat.touch_state=&f->touch;i->device=(void *)1;
    f->touch.seat=&i->seat;f->view.surface=&f->surface;f->touch.focus=&f->view;wl_list_init(&f->touch.focus_resource_list);
    struct pen_touch_config cfg={.slots=2,.width=960,.height=266,.rotation=270,.xmin=113,.xmax=378,.ymin=0,.ymax=960};
    assert(pen_evdev_init(&i->decoder,&cfg,emit,i));i->decoder.monotonic=true;
    i->gesture=pen_gesture_create(deliver,toggle,i);i->admission=pen_admission_create(feed_gesture,i);
    i->edge=pen_system_edge_create(emit_admitted,point_region,edge_clock,i);assert(i->gesture && i->admission && i->edge);
    strcpy(f->directory,"/tmp/pen-readiness-XXXXXX");assert(mkdtemp(f->directory));
    assert(snprintf(f->gate,sizeof(f->gate),"%s/input-enabled",f->directory)>0);
    assert(snprintf(f->scene_path,sizeof(f->scene_path),"%s/host-scene",f->directory)>0);
    publish(f->gate,"1",1);i->gate=strdup(f->gate);i->scene_path=strdup(f->scene_path);
    i->scene_required=true;i->session="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";i->output_rotation=270;
    f->kms.mode.hdisplay=266;f->kms.mode.vdisplay=960;i->kms=&f->kms;
    f->scene=(struct pen_host_scene){.magic=PEN_HOST_SCENE_MAGIC,.version=1,.state=PEN_HOST_CLEAR,.width=266,.height=960};
    memcpy(f->scene.session,i->session,32);heartbeat(f);
    i->allowed=true;i->clear_since_us=real_ns()/1000-100000;
    i->reader=wl_event_loop_add_fd(loop,i->fd,WL_EVENT_READABLE,receive,i);
    i->timer=wl_event_loop_add_timer(loop,gate_tick,i);i->gesture_timer=wl_event_loop_add_timer(loop,gesture_tick,i);
    i->visibility_timer=wl_event_loop_add_timer(loop,visibility_timeout,i);
    f->observer=wl_event_loop_add_timer(loop,independent,f);
    assert(i->reader && i->timer && i->gesture_timer && i->visibility_timer && f->observer);
    assert(!wl_event_source_timer_update(f->observer,1));
}
static void pump(struct fixture *f)
{heartbeat(f);assert(!wl_event_loop_dispatch(wl_display_get_event_loop(f->compositor.wl_display),2));assert(!f->exits);}
static void touch_pair(struct fixture *f)
{
    uint64_t ns=real_ns();
    struct input_event events[]={
        {.type=EV_ABS,.code=ABS_MT_SLOT,.value=0},{.type=EV_ABS,.code=ABS_MT_TRACKING_ID,.value=9},
        {.type=EV_ABS,.code=ABS_MT_POSITION_X,.value=200},{.type=EV_ABS,.code=ABS_MT_POSITION_Y,.value=400},
        {.type=EV_SYN,.code=SYN_REPORT},{.type=EV_ABS,.code=ABS_MT_TRACKING_ID,.value=-1},{.type=EV_SYN,.code=SYN_REPORT}};
    for(unsigned n=0;n<7;++n){uint64_t stamp=ns+(n>=5?10000000u:0);events[n].time=(struct timeval){stamp/1000000000u,(stamp%1000000000u)/1000};}
    assert(write(f->writer,events,sizeof(events))==sizeof(events));
    for(unsigned n=0;!f->input->visibility_waiting && n<10;++n)pump(f);
    assert(f->input->visibility_waiting && f->visibility.pending);
}
static void finish(struct fixture *f)
{
    bad_clock=false;pen_input_destroy(f->input);f->input=NULL;
    assert(!f->touch.num_tp && f->compositor.idle_inhibit==3 && !f->exits);
    /* A late reply after destruction must have no callback retaining input. */
    reply(f,f->visibility.serial);unsigned ticks=f->independent_ticks;
    while(f->independent_ticks==ticks)pump(f);
    assert(!wl_event_source_remove(f->observer));wl_display_destroy(f->compositor.wl_display);
    close(f->writer);close(f->visibility.pipe[0]);close(f->visibility.pipe[1]);
    assert(!unlink(f->gate) && !unlink(f->scene_path) && !rmdir(f->directory));active=NULL;test_clock_ns=0;
}
static void queued_report(struct fixture *f,bool down,int contacts,uint64_t ns)
{
    struct input_event events[9];unsigned count=0;
    for(int slot=0;slot<contacts;++slot){
        events[count++]=(struct input_event){.type=EV_ABS,.code=ABS_MT_SLOT,.value=slot};
        events[count++]=(struct input_event){.type=EV_ABS,.code=ABS_MT_TRACKING_ID,.value=down?10+slot:-1};
        if(down){
            events[count++]=(struct input_event){.type=EV_ABS,.code=ABS_MT_POSITION_X,.value=200+slot*15};
            events[count++]=(struct input_event){.type=EV_ABS,.code=ABS_MT_POSITION_Y,.value=400+slot*60};
        }
    }
    events[count++]=(struct input_event){.type=EV_SYN,.code=SYN_REPORT};
    for(unsigned n=0;n<count;++n)events[n].time=(struct timeval){ns/1000000000u,(ns%1000000000u)/1000};
    size_t bytes=count*sizeof(events[0]);assert(write(f->writer,events,bytes)==(ssize_t)bytes);
}
static void queued_gesture(void)
{
    for(unsigned fault=0;fault<11;++fault){
        struct fixture f;setup(&f);f.visibility.synchronous=true;
        if(fault==6){
            /* A real bounded socket queue can hold more than eight reads;
             * the default pipe capacity on some hosts cannot. */
            assert(!wl_event_source_remove(f.input->reader));close(f.input->fd);close(f.writer);
            int events[2];assert(!socketpair(AF_UNIX,SOCK_STREAM|SOCK_NONBLOCK|SOCK_CLOEXEC,0,events));
            f.input->fd=events[0];f.writer=events[1];
            f.input->reader=wl_event_loop_add_fd(wl_display_get_event_loop(f.compositor.wl_display),
                events[0],WL_EVENT_READABLE,receive,f.input);assert(f.input->reader);
        }
        char policy[128];assert(snprintf(policy,sizeof(policy),"%s/toolbar-gesture.enabled",f.directory)>0);
        publish(policy,"1",1);
        const char *previous=getenv("CHROMIUM_VAR_DIR");char *saved=previous?strdup(previous):NULL;
        assert(!setenv("CHROMIUM_VAR_DIR",f.directory,1));
        uint64_t start=real_ns();
        /* Both evdev and seat timestamps share this deterministic monotonic
         * clock; dispatch, pipe readiness and the gesture code are real. */
        for(unsigned tap=0;tap<3;++tap){
            test_clock_ns=start+tap*200000000u;heartbeat(&f);
            queued_report(&f,true,2,test_clock_ns);
            if(fault!=7)receive(f.input->fd,WL_EVENT_READABLE,f.input);
            test_clock_ns+=50000000u;heartbeat(&f);
            queued_report(&f,false,2,test_clock_ns);
            if(fault!=7)receive(f.input->fd,WL_EVENT_READABLE,f.input);
            assert(!f.toggles && f.input->allowed);
        }
        if(fault==7){
            test_clock_ns+=10000000u;heartbeat(&f);receive(f.input->fd,WL_EVENT_READABLE,f.input);
            assert(!f.down && !f.up && f.input->motion_deadline==(int64_t)((test_clock_ns-10000000u)/1000+500000));
        }
        uint64_t deadline=test_clock_ns+500000000u;
        if(fault>=8){
            f.visibility.synchronous=false;
            if(fault!=10){
                queued_report(&f,true,1,fault==8?deadline-10000000u:deadline+5000000u);
                queued_report(&f,false,1,deadline+8000000u);
            }
        }
        if(fault==0 || fault==4 || fault==5)queued_report(&f,true,1,deadline-10000000u);
        if(fault==2){publish(f.gate,"0",1);queued_report(&f,true,1,deadline-10000000u);}
        if(fault==3){close(f.writer);f.writer=-1;}
        if(fault==6){
            struct input_event noise[600];memset(noise,0,sizeof(noise));
            for(unsigned n=0;n<600;++n){
                noise[n].type=EV_MSC;noise[n].code=MSC_SERIAL;
                noise[n].time=(struct timeval){(deadline-20000000u)/1000000000u,((deadline-20000000u)%1000000000u)/1000};
            }
            assert(write(f.writer,noise,sizeof(noise))==sizeof(noise));
            queued_report(&f,true,1,deadline-10000000u);
        }
        test_clock_ns=deadline+10000000u;heartbeat(&f);
        if(fault==4 || fault==5){
            if(fault==4)gate_tick(f.input);else arm_gesture(f.input);
            assert(!f.toggles && f.input->decoder.current[0].tracking<0);
        }
        /* Force the timer callback before the readable evdev callback. */
        gesture_tick(f.input);
        assert(f.toggles==(fault==1 || fault==7?1u:0u));
        if(fault>=8){
            assert(f.input->visibility_waiting && f.visibility.pending);
            assert(pen_admission_count(f.input->admission)==(fault==10?0u:4u));
            test_clock_ns+=20000000u;heartbeat(&f);reply(&f,f.visibility.serial);
            visibility_dispatch(f.input);
            assert(f.input->allowed && !f.input->visibility_waiting);
            assert(f.toggles==(fault==8?0u:1u));
            f.visibility.synchronous=true;
            /* The failed candidate must replay, retaining the last tap's
             * source duration even though its delivery begins much later. */
            for(unsigned n=0;n<200;++n){test_clock_ns+=10000000u;heartbeat(&f);gesture_tick(f.input);}
            assert(f.toggles==(fault==8?0u:1u));
            assert(f.down==(fault==8?7u:fault==9?1u:0u) && f.up==f.down);
            if(fault!=10)assert(f.up_ns-f.down_ns==(fault==8?18000000u:3000000u));
        }
        if(fault==0 || fault==4 || fault==5)assert(f.input->decoder.current[0].tracking==10);
        if(fault==2)assert(!f.input->allowed);
        if(fault==3)assert(f.input->fd==-1 && !f.input->allowed);
        if(fault==6){
            assert(f.input->decoder.current[0].tracking<0 && !f.input->receiving);
            unsigned ticks=f.independent_ticks;
            for(unsigned n=0;(f.input->decoder.current[0].tracking<0 || f.independent_ticks==ticks) && n<10;++n)pump(&f);
            assert(f.input->decoder.current[0].tracking==10 && f.independent_ticks>ticks && !f.toggles);
        }
        assert(!unlink(policy));
        if(saved){assert(!setenv("CHROMIUM_VAR_DIR",saved,1));free(saved);}else assert(!unsetenv("CHROMIUM_VAR_DIR"));
        finish(&f);
    }
}
static void admitted_triple(void)
{
    struct fixture f;setup(&f);
    char policy[128];assert(snprintf(policy,sizeof(policy),"%s/toolbar-gesture.enabled",f.directory)>0);
    publish(policy,"1",1);
    const char *previous=getenv("CHROMIUM_VAR_DIR");char *saved=previous?strdup(previous):NULL;
    assert(!setenv("CHROMIUM_VAR_DIR",f.directory,1));
    uint64_t start=real_ns();
    for(unsigned tap=0;tap<3;++tap){
        queued_report(&f,true,2,start+tap*200000000u);
        queued_report(&f,false,2,start+tap*200000000u+50000000u);
    }
    test_clock_ns=start+500000000u;heartbeat(&f);receive(f.input->fd,WL_EVENT_READABLE,f.input);
    assert(f.input->visibility_waiting && pen_admission_count(f.input->admission)==18);
    test_clock_ns+=50000000u;heartbeat(&f);reply(&f,f.visibility.serial);visibility_dispatch(f.input);
    assert(f.input->allowed && !f.down && !f.up && !f.toggles);
    /* The physical350ms tap deadline is already past. Its queued physical UP
     * is only50ms after DOWN and must be delivered50ms later, not timed out
     * now or compressed into the first callback. */
    assert(f.input->motion_deadline==(int64_t)((start+600000000u)/1000));
    f.visibility.synchronous=true;
    for(unsigned step=1;step<=100;++step){
        test_clock_ns=start+550000000u+step*10000000u;heartbeat(&f);gesture_tick(f.input);
        assert(!f.down && !f.up);
        assert(f.toggles==(test_clock_ns>=start+1000000000u?1u:0u));
    }
    assert(!pen_admission_count(f.input->admission) && !f.input->motion_deadline);
    assert(!unlink(policy));
    if(saved){assert(!setenv("CHROMIUM_VAR_DIR",saved,1));free(saved);}else assert(!unsetenv("CHROMIUM_VAR_DIR"));
    finish(&f);
}
static void expired_recheck(void)
{
    for(unsigned fault=0;fault<18;++fault){
        struct fixture f;setup(&f);touch_pair(&f);
        uint64_t start=real_ns(),serial=f.visibility.serial;
        test_clock_ns=start+10000000u;heartbeat(&f);
        int permission=f.input->request_permission_fd;struct stat held;assert(!fstat(permission,&held));
        if(fault==1){publish(f.gate,"0",1);publish(f.gate,"1",1);}
        if(fault==2){
            f.scene.count=f.scene.opacity_count=1;f.scene.reserved[0]=(struct pen_host_rect){10,10,10,10};heartbeat(&f);
            assert(!read_gate(f.input,PEN_GATE_TIMER));f.scene.count=f.scene.opacity_count=0;heartbeat(&f);
        }
        if(fault==7)bad_clock=true;
        if(fault==8){test_clock_ns=start+200000000u;heartbeat(&f);}
        if(fault==11)f.visibility.fail_submit=true;
        f.visibility.expire_next=true;reply(&f,serial);visibility_dispatch(f.input);
        bool retry=fault!=1 && fault!=2 && fault!=7 && fault!=8 && fault!=11;
        assert(!f.down && !f.up && !f.toggles);
        if(retry){
            assert(f.input->visibility_waiting && f.input->pending && !f.input->allowed);
            assert(f.visibility.serial==serial+1 && pen_admission_count(f.input->admission)==4);
            struct stat current;assert(f.input->request_permission_fd==permission && !fstat(permission,&current));
            assert(current.st_ino==held.st_ino && current.st_dev==held.st_dev);
            if(fault==13){finish(&f);continue;}
            if(fault==3)f.visibility.terminal=PEN_VISIBLE_COVERED;
            if(fault==4)f.visibility.terminal=PEN_VISIBLE_IO_ERROR;
            if(fault==9){publish(f.gate,"0",1);publish(f.gate,"1",1);}
            if(fault==10){f.scene.count=f.scene.opacity_count=1;f.scene.reserved[0]=(struct pen_host_rect){20,20,10,10};heartbeat(&f);}
            if(fault==12){close(f.writer);f.writer=-1;receive_events(f.input,WL_EVENT_HANGUP,PEN_GATE_EVDEV);}
            test_clock_ns+=20000000u;heartbeat(&f);
            if(fault>=15){
                test_clock_ns=start+200000000u;heartbeat(&f);
                if(fault==16){
                    visibility_dispatch(f.input);
                    assert(f.input->visibility_waiting && f.visibility.pending && !f.input->pending);
                    assert(!pen_admission_count(f.input->admission) && !f.down && !f.up);
                }
                if(fault==17){
                    queued_report(&f,true,1,test_clock_ns);receive(f.input->fd,WL_EVENT_READABLE,f.input);
                    assert(f.input->visibility_waiting && !f.input->pending && !pen_admission_count(f.input->admission));
                }
            }
            if(fault==5 || fault==6){
                f.visibility.expire_next=true;reply(&f,f.visibility.serial);visibility_dispatch(f.input);
                assert(f.input->visibility_waiting && f.input->pending && pen_admission_count(f.input->admission)==4);
                test_clock_ns+=20000000u;heartbeat(&f);
                if(fault==6)f.visibility.expire_next=true;
            }
            reply(&f,f.visibility.serial-(fault==14));visibility_dispatch(f.input);
            bool allowed=fault==0 || fault==5;
            assert(!f.input->visibility_waiting && f.input->allowed==allowed);
            if(allowed){
                f.visibility.synchronous=true;
                for(unsigned tick=0;tick<100 && !f.up;++tick){test_clock_ns+=10000000u;heartbeat(&f);gesture_tick(f.input);}
                assert(f.down==1 && f.up==1 && f.up_ns-f.down_ns==10000000u);
            }else assert(!f.down && !f.up && !pen_admission_count(f.input->admission));
        }else assert(!f.input->visibility_waiting && !pen_admission_count(f.input->admission));
        assert(f.input->request_permission_fd==-1 && !f.touch.num_tp);
        finish(&f);
    }
}
static void completion_drains_ready_reports(void)
{
    for(unsigned fault=0;fault<6;++fault){
        struct fixture f;setup(&f);
        uint64_t start=real_ns();test_clock_ns=start;heartbeat(&f);
        queued_report(&f,true,1,start);receive(f.input->fd,WL_EVENT_READABLE,f.input);
        assert(f.input->visibility_waiting && pen_admission_count(f.input->admission)==2 && !f.down);
        struct input_event motion[]={
            {.type=EV_ABS,.code=ABS_MT_SLOT,.value=0},
            {.type=EV_ABS,.code=ABS_MT_POSITION_Y,.value=440},
            {.type=EV_SYN,.code=SYN_REPORT}};
        for(unsigned n=0;n<3;++n)motion[n].time=(struct timeval){(start+10000000u)/1000000000u,((start+10000000u)%1000000000u)/1000};
        assert(write(f.writer,motion,sizeof(motion))==sizeof(motion));
        queued_report(&f,false,1,start+20000000u);
        test_clock_ns=start+30000000u;heartbeat(&f);
        if(fault==1){publish(f.gate,"0",1);publish(f.gate,"1",1);}
        if(fault==2){f.scene.state=PEN_HOST_BLOCKED;heartbeat(&f);}
        if(fault==3)f.visibility.terminal=PEN_VISIBLE_COVERED;
        if(fault==4)f.visibility.terminal=PEN_VISIBLE_IO_ERROR;
        if(fault==5){close(f.writer);f.writer=-1;}
        uint64_t serial=f.visibility.serial;reply(&f,serial);visibility_dispatch(f.input);
        /* Force completion before the already-readable evdev callback. Its
         * reports must be consumed now, not trigger another authority job. */
        assert(!f.input->visibility_waiting && !f.visibility.pending);
        assert(f.input->decoder.current[0].tracking<0);
        struct pollfd queued={.fd=f.input->fd,.events=POLLIN};assert(!poll(&queued,1,0));
        receive(f.input->fd,WL_EVENT_READABLE,f.input);
        assert(f.visibility.serial==serial && !f.input->visibility_waiting);
        if(!fault){
            assert(f.down==1 && !f.up && f.input->allowed);
            f.visibility.synchronous=true;
            for(unsigned tick=1;tick<=2;++tick){test_clock_ns=start+(30000000u+tick*10000000u);heartbeat(&f);gesture_tick(f.input);}
            assert(f.up==1 && !f.cancel && f.up_ns-f.down_ns==20000000u);
        }else assert(!f.down && !f.up && !pen_admission_count(f.input->admission));
        finish(&f);
    }
}
static void fragmented_admission_clock(void)
{
    struct fixture f;setup(&f);
    uint64_t start=real_ns();test_clock_ns=start;heartbeat(&f);
    queued_report(&f,true,1,start);receive(f.input->fd,WL_EVENT_READABLE,f.input);
    test_clock_ns=start+30000000u;heartbeat(&f);reply(&f,f.visibility.serial);visibility_dispatch(f.input);
    assert(f.down==1 && !f.up && !f.motion && !pen_admission_count(f.input->admission));
    assert(f.down_ns==test_clock_ns/1000*1000);
    f.visibility.synchronous=true;
    struct input_event motion[]={
        {.type=EV_ABS,.code=ABS_MT_SLOT,.value=0},
        {.type=EV_ABS,.code=ABS_MT_POSITION_Y,.value=440},
        {.type=EV_SYN,.code=SYN_REPORT}};
    for(unsigned n=0;n<3;++n)motion[n].time=(struct timeval){(start+10000000u)/1000000000u,((start+10000000u)%1000000000u)/1000};
    assert(write(f.writer,motion,sizeof(motion))==sizeof(motion));
    test_clock_ns=start+31000000u;heartbeat(&f);receive(f.input->fd,WL_EVENT_READABLE,f.input);
    assert(!f.motion && !f.up && pen_admission_count(f.input->admission)==2);
    test_clock_ns=start+40000000u;heartbeat(&f);gesture_tick(f.input);
    assert(f.motion==1 && f.motion_ns-f.down_ns==10000000u);
    queued_report(&f,false,1,start+20000000u);
    test_clock_ns=start+41000000u;heartbeat(&f);receive(f.input->fd,WL_EVENT_READABLE,f.input);
    assert(!f.up);
    test_clock_ns=start+50000000u;heartbeat(&f);gesture_tick(f.input);
    assert(f.up==1 && f.up_ns-f.down_ns==20000000u && !f.cancel);
    /* The next short contact is read after the old contact's paced UP.
     * Its physical timestamp still belongs to the delayed timeline. A late
     * callback must not add another full delay for this contact. */
    for(unsigned n=0;n<4;++n){
        uint64_t source=start+25000000u+n*10000000u;
        queued_report(&f,true,1,source);queued_report(&f,false,1,source+3000000u);
        test_clock_ns=start+90000000u+n*10000000u;heartbeat(&f);
        receive(f.input->fd,WL_EVENT_READABLE,f.input);
        assert(f.down==2+n && f.up==f.down && !f.input->motion_deadline);
        assert(f.down_ns==source/1000*1000+30000000u && f.up_ns-f.down_ns==3000000u);
        assert(!pen_admission_count(f.input->admission) && !f.cancel && !f.touch.num_tp);
    }
    finish(&f);
}
int main(void)
{
    struct pen_input overflowing={.visibility_waiting=true,.visibility_rechecks=1,
        .visibility_started_ns=UINT64_MAX-50000000u,.last_clock_ns=UINT64_MAX-50000000u};
    assert(visibility_chain_expired(&overflowing));
    for(unsigned fault=0;fault<7;++fault){
        struct fixture f;setup(&f);touch_pair(&f);
        unsigned ticks=f.independent_ticks;
        while(f.independent_ticks<ticks+3)pump(&f);
        assert(!f.down && !f.up && pen_admission_count(f.input->admission)==4);
        uint64_t serial=f.visibility.serial;
        if(fault==1){publish(f.gate,"0",1);assert(!read_gate(f.input,PEN_GATE_TIMER));publish(f.gate,"1",1);}
        if(fault==2){f.scene.count=f.scene.opacity_count=1;f.scene.reserved[0]=(struct pen_host_rect){10,10,10,10};heartbeat(&f);
            assert(!read_gate(f.input,PEN_GATE_TIMER));f.scene.count=f.scene.opacity_count=0;heartbeat(&f);}
        if(fault==3){f.visibility.deadline=real_ns();assert(arm_visibility(f.input));}
        if(fault==4){finish(&f);continue;}
        if(fault==5)bad_clock=true;
        if(fault==6){publish(f.gate,"0",1);publish(f.gate,"1",1);}
        if(fault!=3)reply(&f,serial);
        for(unsigned n=0;f.input->visibility_waiting && n<250;++n)pump(&f);
        assert(!f.input->visibility_waiting);
        if(!fault){
            f.visibility.automatic=true;
            for(unsigned n=0;!f.up && n<100;++n)pump(&f);
            assert(f.down==1 && f.up==1 && f.up_ns-f.down_ns>=10000000 && !f.touch.num_tp);
        }else assert(!f.down && !f.up && !pen_admission_count(f.input->admission));
        finish(&f);
    }
    struct fixture revoked;setup(&revoked);
    assert(pen_input_trace_start(revoked.input,real_ns()));revoke_before_submit=true;
    assert(!read_gate(revoked.input,PEN_GATE_TIMER));
    assert(!revoked.input->visibility_waiting && !revoked.visibility.pending &&
        !revoked.input->visibility_samples && !revoked.input->visibility_sum.clock_errors);
    finish(&revoked);
    queued_gesture();
    admitted_triple();
    expired_recheck();
    completion_drains_ready_reports();
    fragmented_admission_clock();
    puts("Production readiness seat: real Wayland callbacks, eighteen expired-recheck and six completion-drain cases, authority/geometry revoke, timeout, clock, late-destroy, eleven queued/admission-expiry cases and paced physical triple passed");
}
