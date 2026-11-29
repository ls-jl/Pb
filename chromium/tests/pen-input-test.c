/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
 * Exercise production seat cancellation and gate reads against real files.
 */
#include "../platform/pen-input.c"
#include <assert.h>
#include <stdarg.h>
#include <stdio.h>

static unsigned cancelled, frames, focused, woke, wire_cancelled;
static struct weston_touch *touch;
static unsigned keyboard_focus;
static bool active_wire_ids[32];
static int last_wire_id;
static int64_t last_touch_down_us,last_touch_up_us;
static unsigned posted_keys;
static uint32_t last_key,last_key_state;
static int64_t test_edge_time;
static int64_t test_edge_clock(void *data) { (void)data; return test_edge_time; }
static struct weston_surface focused_surface;
struct weston_view *weston_compositor_pick_view(struct weston_compositor *compositor,
    wl_fixed_t x,wl_fixed_t y,wl_fixed_t *sx,wl_fixed_t *sy)
{
    assert(compositor && x==wl_fixed_from_int(4) && y==wl_fixed_from_int(80));
    static struct weston_view picked={.surface=&focused_surface};
    *sx=x;*sy=y;return &picked;
}
struct weston_surface *weston_surface_get_main_surface(struct weston_surface *surface)
{ assert(surface); return &focused_surface; }
void weston_seat_set_keyboard_focus(struct weston_seat *seat, struct weston_surface *surface)
{ assert(seat && surface == &focused_surface); ++keyboard_focus; }
static enum pen_visibility_state visible = PEN_VISIBLE_CLEAR;
static unsigned visibility_reads;
static unsigned profiled_visibility_reads;
static void (*visibility_hook)(void);
static char trace_log[32768];
static size_t trace_log_size;
static int last_timer_delay;
static struct wl_event_source *observed_gate_timer;
static int last_gate_timer_delay;
struct pen_visibility_result pen_visibility_read(struct pen_visibility *guard)
{
    (void)guard;++visibility_reads;
    if(visibility_hook){void (*hook)(void)=visibility_hook;visibility_hook=NULL;hook();}
    struct pen_visibility_result result={.state=visible};
    if(visible==PEN_VISIBLE_IO_ERROR)strcpy(result.failure,"backend=cpu-alpha reason=fixture-deadline sequence=19");
    return result;
}
struct pen_visibility_result pen_visibility_read_scene(struct pen_visibility *guard, const struct pen_host_scene *scene)
{ (void)scene; return pen_visibility_read(guard); }
struct pen_visibility_result pen_visibility_read_profiled(struct pen_visibility *guard, const struct pen_host_scene *scene,
    struct pen_visibility_profile *profile)
{
    assert(profile);memset(profile,0,sizeof(*profile));++profiled_visibility_reads;
    profile->faults_valid=true;profile->minor_faults=3;
    return pen_visibility_read_scene(guard,scene);
}
bool pen_visibility_readiness(const struct pen_visibility *guard){(void)guard;return false;}
bool pen_visibility_prepare_gpu(struct pen_visibility *guard){(void)guard;return true;}
struct pen_visibility_result pen_visibility_submit(struct pen_visibility *guard,const struct pen_host_scene *scene,struct pen_visibility_profile *profile)
{(void)guard;(void)scene;(void)profile;assert(false);return (struct pen_visibility_result){0};}
struct pen_visibility_result pen_visibility_complete(struct pen_visibility *guard,struct pen_visibility_profile *profile)
{(void)guard;(void)profile;assert(false);return (struct pen_visibility_result){0};}
int pen_visibility_fd(const struct pen_visibility *guard){(void)guard;assert(false);return -1;}
uint64_t pen_visibility_deadline_ns(const struct pen_visibility *guard){(void)guard;assert(false);return 0;}
const char *pen_visibility_name(enum pen_visibility_state state) { (void)state; return "test"; }
struct wl_resource *wl_resource_from_link(struct wl_list *link) { return (void *)link; }
struct wl_list *wl_resource_get_link(struct wl_resource *resource) { return (void *)resource; }
void wl_resource_post_event(struct wl_resource *resource, uint32_t opcode, ...)
{ assert(resource && opcode == WL_TOUCH_CANCEL); ++wire_cancelled; }
void notify_touch_normalized(struct weston_touch_device *device, const struct timespec *time,
    int id, double x, double y, const struct weston_point2d_device_normalized *norm, int type)
{
    assert(device && time && id > 0 && id <= 31 && x >= 0 && y >= 0 && !norm);
    last_wire_id=id;
    if (type == WL_TOUCH_DOWN) {
        assert(!active_wire_ids[id]);active_wire_ids[id]=true;
        ++touch->num_tp; ++touch->seat->compositor->idle_inhibit;
        last_touch_down_us=(int64_t)time->tv_sec*1000000+time->tv_nsec/1000;
    }
    if (type == WL_TOUCH_UP) {
        assert(active_wire_ids[id]);active_wire_ids[id]=false;
        assert(touch->num_tp); --touch->num_tp; --touch->seat->compositor->idle_inhibit;
        last_touch_up_us=(int64_t)time->tv_sec*1000000+time->tv_nsec/1000;
    }
}
void notify_touch_cancel(struct weston_touch_device *device) { assert(device); ++cancelled;memset(active_wire_ids,0,sizeof(active_wire_ids)); }
void notify_touch_frame(struct weston_touch_device *device) { assert(device); ++frames; }
void weston_touch_set_focus(struct weston_touch *t, struct weston_view *view)
{ assert(t == touch && !view); ++focused; }
void weston_compositor_wake(struct weston_compositor *c) { assert(c); ++woke; }
void notify_key(struct weston_seat *seat,const struct timespec *time,uint32_t key,uint32_t state,enum weston_key_state_update update)
{(void)seat;(void)time;(void)update;last_key=key;last_key_state=state;++posted_keys;}
int wl_event_source_timer_update(struct wl_event_source *source,int delay)
{
    last_timer_delay=delay;
    if(source && source==observed_gate_timer)last_gate_timer_delay=delay;
    return 0;
}
int wl_event_source_remove(struct wl_event_source *source) {(void)source;assert(false);return 0;}
struct wl_event_loop *wl_display_get_event_loop(struct wl_display *display)
{(void)display;assert(false);return NULL;}
struct wl_event_source *wl_event_loop_add_fd(struct wl_event_loop *loop,int fd,uint32_t mask,wl_event_loop_fd_func_t callback,void *data)
{(void)loop;(void)fd;(void)mask;(void)callback;(void)data;assert(false);return NULL;}
void weston_compositor_exit_with_code(struct weston_compositor *compositor,int code)
{(void)compositor;(void)code;assert(false);}
int weston_log(const char *format, ...)
{
    if(strncmp(format,"Pen gate trace",14) && strncmp(format,"Pen visibility cost",19) &&
        strncmp(format,"Pen visibility failure:",23) && strncmp(format,"Pen host scene rejected:",24))return 0;
    va_list args;va_start(args,format);
    int count=vsnprintf(trace_log+trace_log_size,sizeof(trace_log)-trace_log_size,format,args);
    va_end(args);assert(count>=0 && (size_t)count<sizeof(trace_log)-trace_log_size);
    trace_log_size+=(size_t)count;return count;
}

int main(void)
{
    {
        struct pen_input head={.scan_code=134,.scan_armed_ns=1000000};
        struct input_event event={.type=EV_KEY,.code=134,.value=0};
        assert(!scan_press(&head,&event,2000000)); // held before the grab
        event.value=1;assert(!scan_press(&head,&event,999999));
        event.value=0;assert(!scan_press(&head,&event,2000000));
        event.value=1;assert(!scan_press(&head,&event,2000000));
        event.value=2;assert(!scan_press(&head,&event,50000000));
        event.value=0;assert(scan_press(&head,&event,90000000));
        assert(!scan_press(&head,&event,91000000));
        event.value=1;assert(!scan_press(&head,&event,100000000));
        assert(!scan_press(&head,&event,680000000)); // duplicate down must not shorten a hold
        event.value=0;assert(!scan_press(&head,&event,700000000));
        event.value=1;assert(!scan_press(&head,&event,800000000));
        scan_release(&head);
        event.value=0;assert(!scan_press(&head,&event,810000000));
    }
    struct weston_compositor compositor = { .idle_inhibit = 3 };
    struct weston_touch state = { 0 };
    struct pen_input input = { .fd = -1, .device = (void *)(uintptr_t)1 };
    input.seat.compositor = &compositor; input.seat.touch_state = &state;
    state.seat = &input.seat; touch = &state;
    struct weston_view view = {.surface = &focused_surface};
    state.focus = &view; input.seat.keyboard_state = (void *)(uintptr_t)1;
    struct wl_list resource;
    state.focus_resource_list.next = state.focus_resource_list.prev = &resource;
    resource.next = resource.prev = &state.focus_resource_list;
    struct pen_touch_config cfg = { .slots=2, .width=960, .height=266, .rotation=270,
        .xmin=113, .xmax=378, .ymin=0, .ymax=960 };
    assert(pen_evdev_init(&input.decoder, &cfg, emit, &input));
    struct timespec time = {0};
    deliver(&input, PEN_TOUCH_DOWN, 1, 10, 10, &time);
    deliver(&input, PEN_TOUCH_DOWN, 2, 20, 20, &time);
    assert(keyboard_focus == 2);
    assert(state.num_tp == 2 && compositor.idle_inhibit == 5);
    deliver(&input, PEN_TOUCH_CANCEL, 0, 0, 0, &time);
    assert(cancelled == 1 && wire_cancelled == 1 && !state.num_tp && compositor.idle_inhibit == 3 && focused == 1 && woke == 1);
    deliver(&input, PEN_TOUCH_DOWN, 3, 10, 10, &time);
    deliver(&input, PEN_TOUCH_UP, 3, 10, 10, &time);
    deliver(&input, PEN_TOUCH_FRAME, 0, 0, 0, &time);
    assert(!state.num_tp && compositor.idle_inhibit == 3 && frames == 1);
    input.gesture=pen_gesture_create(deliver,toggle,&input);
    assert(input.gesture);
    emit(&input,PEN_TOUCH_DOWN,7,100,100,&time);
    emit(&input,PEN_TOUCH_FRAME,0,0,0,&time);
    assert(state.num_tp==1 && compositor.idle_inhibit==4);
    emit(&input,PEN_TOUCH_UP,7,100,100,&time);
    emit(&input,PEN_TOUCH_FRAME,0,0,0,&time);
    assert(!state.num_tp && compositor.idle_inhibit==3);
    pen_gesture_destroy(input.gesture);input.gesture=NULL;
    /* The source IDs deliberately exceed Aura's 31-ID velocity limit. */
    for(int contact=10000;contact<11000;++contact) {
        deliver(&input,PEN_TOUCH_DOWN,contact,100,100,&time);
        deliver(&input,PEN_TOUCH_MOVE,contact,100,120,&time);
        deliver(&input,PEN_TOUCH_UP,contact,100,120,&time);
        deliver(&input,PEN_TOUCH_FRAME,0,0,0,&time);
    }
    deliver(&input,PEN_TOUCH_DOWN,20000,100,100,&time);
    const int retired_id=last_wire_id;
    deliver(&input,PEN_TOUCH_UP,20000,100,100,&time);
    deliver(&input,PEN_TOUCH_DOWN,20001,100,100,&time);
    assert(last_wire_id!=retired_id); // Never alias a replacement inside one source report.
    deliver(&input,PEN_TOUCH_FRAME,0,0,0,&time);
    deliver(&input,PEN_TOUCH_UP,20001,100,100,&time);
    deliver(&input,PEN_TOUCH_FRAME,0,0,0,&time);
    assert(!input.wire_ids.failed && !state.num_tp && compositor.idle_inhibit==3);
    char path[] = "/tmp/pen-input-gate-XXXXXX";
    int fd = mkstemp(path); assert(fd >= 0 && write(fd,"1",1) == 1);
    input.fd = fd; input.gate = path;
    input.gesture=pen_gesture_create(deliver,toggle,&input);
    input.admission=pen_admission_create(feed_gesture,&input);
    assert(input.gesture && input.admission);
    // Run a held edge tap through the real edge/admission/gesture/seat chain,
    // not only the edge recognizer's event collector.
    input.edge=pen_system_edge_create(emit_admitted,point_region,test_edge_clock,&input);
    assert(input.edge);
    struct pen_kms edge_kms={0};
    input.kms=&edge_kms; input.scene_loaded=true; input.scene.state=PEN_HOST_CLEAR;
    input.scene.count=1; input.scene.reserved[0]=(struct pen_host_rect){0,0,300,20};
    input.allowed=true;
    char policy_dir[]="/tmp/pen-edge-policy-XXXXXX",policy[128];
    assert(mkdtemp(policy_dir));
    assert(snprintf(policy,sizeof(policy),"%s/toolbar-gesture.enabled",policy_dir)>0);
    for(int enabled=0;enabled<2;++enabled) {
        int policy_fd=open(policy,O_WRONLY|O_CREAT|O_EXCL,0600);
        assert(policy_fd>=0 && write(policy_fd,enabled?"1":"0",1)==1);close(policy_fd);
        assert(!setenv("CHROMIUM_VAR_DIR",policy_dir,1));
        unsigned edge_frames=frames,edge_focus=keyboard_focus;
        int64_t offset=enabled?300000:0;
        struct timespec edge_down={2,offset*1000},edge_up={2,(offset+60000)*1000};
        test_edge_time=2000000+offset;
        emit(&input,PEN_TOUCH_DOWN,20,100,2,&edge_down);emit(&input,PEN_TOUCH_FRAME,0,0,0,&edge_down);
        assert(!state.num_tp);
        test_edge_time=2060000+offset;
        emit(&input,PEN_TOUCH_UP,20,100,2,&edge_up);emit(&input,PEN_TOUCH_FRAME,0,0,0,&edge_up);
        assert(!state.num_tp);
        assert(pen_system_edge_tick(input.edge,2200000+offset,true,2190000+offset)==2260000+offset);
        assert(frames==edge_frames+1 && keyboard_focus==edge_focus+1 && state.num_tp==1);
        assert(last_touch_down_us==2200000+offset);
        assert(!pen_system_edge_tick(input.edge,2260000+offset,true,2250000+offset));
        assert(frames==edge_frames+2 && keyboard_focus==edge_focus+1 && !state.num_tp);
        assert(last_touch_up_us-last_touch_down_us==60000 && compositor.idle_inhibit==3);
        assert(!unlink(policy));
    }
    pen_system_edge_destroy(input.edge);input.edge=NULL;
    // The application lease path reserves the system top edge first. Its
    // admitted left edge can emit one internal key without fake page touches.
    input.lease_path=policy;
    input.allowed=true;
    int policy_fd=open(policy,O_WRONLY|O_CREAT|O_EXCL,0600);
    assert(policy_fd>=0 && write(policy_fd,"2",1)==1);
    close(policy_fd);
    pen_gesture_set_back_handler(input.gesture,swipe_back);
    const unsigned before_keys=posted_keys,before_frames=frames,before_focus=keyboard_focus;
    for(int system=1;system>=0;--system) {
        struct timespec begin={2,system?700000000:850000000};
        struct timespec end={2,begin.tv_nsec+60000000};
        int y=system?4:80;
        emit(&input,PEN_TOUCH_DOWN,60+system,4,y,&begin);
        emit(&input,PEN_TOUCH_FRAME,0,0,0,&begin);
        emit(&input,PEN_TOUCH_UP,60+system,100,y,&end);
        emit(&input,PEN_TOUCH_FRAME,0,0,0,&end);
        assert(frames==before_frames && posted_keys==before_keys+(system?0:2));
    }
    assert(last_key==KEY_F10 && last_key_state==WL_KEYBOARD_KEY_STATE_RELEASED);
    assert(keyboard_focus==before_focus+1 && !state.num_tp && compositor.idle_inhibit==3);
    input.allowed=false;
    swipe_back(&input,4,80,&time);
    assert(posted_keys==before_keys+2 && keyboard_focus==before_focus+1);
    input.lease_path=NULL;
    assert(!unlink(policy) && !unsetenv("CHROMIUM_VAR_DIR") && !rmdir(policy_dir));
    input.kms=NULL;input.scene_loaded=false;input.allowed=false;
    assert(pen_input_trace_start(&input, gate_clock_ns()));
    assert(!read_gate(&input, PEN_GATE_TIMER) && input.pending);
    /* This independent tap follows the completed two-second edge scenarios. */
    struct timespec down={3,0},up={3,40000000};
    emit(&input,PEN_TOUCH_DOWN,40,100,100,&down);emit(&input,PEN_TOUCH_FRAME,0,0,0,&down);
    emit(&input,PEN_TOUCH_UP,40,100,100,&up);emit(&input,PEN_TOUCH_FRAME,0,0,0,&up);
    assert(pen_admission_count(input.admission)==4 && !state.num_tp);
    input.clear_since_us=1;assert(read_gate(&input, PEN_GATE_TIMER) && !input.pending);
    pen_admission_tick(input.admission,3050000,true);assert(state.num_tp==1);
    pen_admission_tick(input.admission,3090000,true);assert(!state.num_tp && !pen_admission_count(input.admission));
    assert(!fchmod(fd,0644)); assert(!read_gate(&input, PEN_GATE_TIMER));
    assert(!fchmod(fd,0600)); assert(!read_gate(&input, PEN_GATE_TIMER)); input.clear_since_us = 1; assert(read_gate(&input, PEN_GATE_TIMER));
    assert(pwrite(fd,"0",1,0) == 1); assert(!read_gate(&input, PEN_GATE_TIMER));
    assert(pwrite(fd,"1",1,0) == 1); assert(!read_gate(&input, PEN_GATE_TIMER)); input.clear_since_us = 1; assert(read_gate(&input, PEN_GATE_TIMER));
    visible = PEN_VISIBLE_COVERED; assert(!read_gate(&input, PEN_GATE_TIMER));
    visible = PEN_VISIBLE_IO_ERROR; assert(!read_gate(&input, PEN_GATE_TIMER));
    assert(strstr(trace_log,"Pen visibility failure: backend=cpu-alpha reason=fixture-deadline sequence=19\n"));
    size_t failure_log_size=trace_log_size;
    assert(!read_gate(&input,PEN_GATE_TIMER) && trace_log_size==failure_log_size);
    visible = PEN_VISIBLE_CLEAR;
    input.clear_since_us=1; assert(read_gate(&input, PEN_GATE_TIMER));
    unsigned reads=visibility_reads, skips=input.trace->idle_skips;
    for(int i=0;i<8;++i)gate_tick(&input);
    assert(visibility_reads==reads && input.trace->idle_skips==skips+8 && last_timer_delay==250);
    input.decoder.current[1].tracking=77;gate_tick(&input);
    assert(visibility_reads==++reads && last_timer_delay==50);
    input.decoder.current[1].tracking=-1;
    input.motion_deadline=1;gate_tick(&input);
    assert(visibility_reads==++reads && last_timer_delay==50);input.motion_deadline=0;
    assert(pen_admission_push(input.admission,PEN_TOUCH_FRAME,0,0,0,&down));gate_tick(&input);
    assert(visibility_reads==++reads && last_timer_delay==50);
    pen_admission_cancel(input.admission,&down);
    input.pending=true;gate_tick(&input);assert(visibility_reads==++reads && !input.pending);
    input.allowed=false;gate_tick(&input);assert(visibility_reads==++reads && input.allowed);
    /* Idle permission may change without a timer scan, but real evdev
     * always rechecks before delivering even the first DOWN. */
    int events[2];assert(!pipe2(events,O_NONBLOCK|O_CLOEXEC));input.fd=events[0];
    assert(pwrite(fd,"0",1,0)==1);gate_tick(&input);
    assert(visibility_reads==reads && input.allowed);
    unsigned old_frames=frames, old_focus=keyboard_focus;
    struct input_event blocked[] = {
        {.type=EV_ABS,.code=ABS_MT_SLOT,.value=0},
        {.type=EV_ABS,.code=ABS_MT_TRACKING_ID,.value=900},
        {.type=EV_ABS,.code=ABS_MT_POSITION_X,.value=200},
        {.type=EV_ABS,.code=ABS_MT_POSITION_Y,.value=200},
        {.type=EV_SYN,.code=SYN_REPORT},
        {.type=EV_ABS,.code=ABS_MT_TRACKING_ID,.value=-1},
        {.type=EV_SYN,.code=SYN_REPORT}
    };
    assert(write(events[1],blocked,sizeof(blocked))==sizeof(blocked));
    assert(!receive(events[0],WL_EVENT_READABLE,&input) && !input.allowed);
    assert(frames==old_frames && keyboard_focus==old_focus && !state.num_tp);
    assert(input.trace->records[input.trace->count-1].source==PEN_GATE_EVDEV);
    assert(pwrite(fd,"1",1,0)==1);input.clear_since_us=1;
    assert(read_gate(&input,PEN_GATE_EVDEV) && input.allowed);
    assert(visibility_reads==++reads);
    visible=PEN_VISIBLE_COVERED;gesture_tick(&input);
    assert(!input.allowed && visibility_reads==++reads);
    assert(input.trace->records[input.trace->count-1].source==PEN_GATE_GESTURE);
    close(events[0]);close(events[1]);input.fd=fd;visible=PEN_VISIBLE_CLEAR;
    struct pen_kms kms = {.x=0,.y=0}; kms.mode.hdisplay=kms.mode.vdisplay=16;
    input.kms = &kms; input.scene_required = true;
    input.session = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";
    char scene_path[] = "/tmp/pen-scene-XXXXXX";
    int scene_fd = mkstemp(scene_path); assert(scene_fd >= 0 && !fchmod(scene_fd,0600));
    input.scene_path = scene_path;
    struct timespec observed; clock_gettime(CLOCK_MONOTONIC,&observed);
    uint64_t observed_us = (uint64_t)observed.tv_sec*1000000 + observed.tv_nsec/1000;
    struct pen_host_scene scene = {.magic=PEN_HOST_SCENE_MAGIC,.version=1,.observed_us=observed_us,
        .state=PEN_HOST_CLEAR,.width=16,.height=16};
    memcpy(scene.session,input.session,32);
    assert(write(scene_fd,&scene,sizeof(scene))==sizeof(scene));
    input.clear_since_us=1; assert(read_gate(&input, PEN_GATE_TIMER));
    scene.observed_us-=600000;
    assert(pwrite(scene_fd,&scene,sizeof(scene),0)==sizeof(scene)); assert(!read_gate(&input, PEN_GATE_TIMER));
    scene.observed_us=observed_us; scene.state=PEN_HOST_BLOCKED;
    assert(pwrite(scene_fd,&scene,sizeof(scene),0)==sizeof(scene)); assert(!read_gate(&input, PEN_GATE_TIMER));
    scene.state=PEN_HOST_CLEAR;
    assert(pwrite(scene_fd,&scene,sizeof(scene),0)==sizeof(scene));
    assert(!read_gate(&input, PEN_GATE_TIMER) && input.pending);
    input.clear_since_us=1; assert(read_gate(&input, PEN_GATE_TIMER));
    close(scene_fd); unlink(scene_path); assert(!read_gate(&input, PEN_GATE_TIMER));
    struct pen_input mapped={.kms=&kms,.scene_loaded=true};
    mapped.scene.state=PEN_HOST_CLEAR; mapped.scene.count=1;
    mapped.scene.opacity_count=1;
    mapped.decoder.config.width=100; mapped.decoder.config.height=200;
    kms.x=3; kms.y=5;
    for(int rotation=0;rotation<360;rotation+=90) {
        mapped.output_rotation=rotation;
        struct pen_host_rect mask=pen_host_rect_rotate((struct pen_host_rect){60,80,20,20},100,200,rotation);
        mask.x+=kms.x; mask.y+=kms.y; mapped.scene.reserved[0]=mask;
        assert(!point_allowed(&mapped,70,90)); assert(point_allowed(&mapped,12,22));
        assert(!point_allowed(&mapped,79.8,90));
    }
    input.fd = -1; input.allowed=true;gate_tick(&input);
    assert(!input.allowed && !input.pending && last_timer_delay==1000);
    assert(page_permission_file(&input,NULL) && !page_permitted(&input));
    assert(!read_gate(&input, PEN_GATE_TIMER));
    close(fd); unlink(path); assert(!read_gate(&input, PEN_GATE_TIMER));
    assert(input.trace->count>=16 && !input.trace->clock_errors && !input.trace->dropped);
    for (unsigned i=0; i<input.trace->count; ++i)
        assert(input.trace->records[i].source>=PEN_GATE_TIMER && input.trace->records[i].source<=PEN_GATE_GESTURE);
    pen_input_trace_stop(&input, gate_clock_ns());
    assert(!input.trace->active && !input.trace->clock_errors);
    assert(input.visibility_samples==profiled_visibility_reads && input.visibility_samples>0);
    assert(input.visibility_fault_samples==input.visibility_samples && input.visibility_sum.minor_faults==3*input.visibility_samples);
    unsigned profiles=0;for(unsigned i=0;i<5;++i)profiles+=input.visibility_states[i];
    assert(profiles==input.visibility_samples && input.visibility_states[PEN_VISIBLE_COVERED]>0 && input.visibility_states[PEN_VISIBLE_IO_ERROR]>0);
    unsigned recorded=input.trace->count;
    assert(!read_gate(&input, PEN_GATE_TIMER) && input.trace->count==recorded);
    assert(profiled_visibility_reads==input.visibility_samples);
    assert(pen_input_trace_start(&input,gate_clock_ns()));
    assert(!input.visibility_samples && !input.visibility_fault_samples && !input.visibility_sum.minor_faults);
    pen_input_trace_stop(&input,gate_clock_ns());
    free(input.trace);
    pen_admission_destroy(input.admission);pen_gesture_destroy(input.gesture);
    assert(trace_log_size>0);fputs(trace_log,stdout);
    puts("Production seat/gate passed: cancel resets contacts, preserves foreign inhibits, blocks invalid or absent authority");
    return 0;
}
