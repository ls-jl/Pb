/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
 * Configured type-B evdev seat. Host-session permission plus read-only upper
 * plane visibility: neither an input grab nor a guessed event device.
 */
#define _GNU_SOURCE
#include "pen-input.h"
#include "pen-evdev.h"
#include "pen-visibility.h"
#include "pen-kms.h"
#include "pen-host-scene-reader.h"
#include "pen-gesture.h"
#include "pen-admission.h"
#include "pen-system-edge.h"
#include "pen-gate-trace.h"
#include "pen-time.h"
#include "pen-touch-ids.h"
#include "../shared/pen-launch-input.h"
#include "../shared/pen-touch-lease.h"
#include <libweston/libweston.h>
#include "backend.h"
#include "libweston-internal.h"
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdlib.h>
#include <string.h>
#include <sys/inotify.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <unistd.h>

#define MAX_VISIBILITY_RECHECKS 2u
#define MAX_VISIBILITY_CHAIN_NS 100000000u

struct pen_input {
    struct weston_seat seat;
    struct weston_touch_device *device;
    struct pen_evdev decoder;
    struct pen_touch_ids wire_ids;
    struct wl_event_source *reader, *timer, *gesture_timer;
    struct wl_event_source *visibility_reader,*visibility_timer;
    struct pen_gesture *gesture;
    struct pen_admission *admission;
    struct pen_system_edge *edge;
    char *gate, *device_path;
    struct input_id device_id;
    char device_name[256];
    int fd;
    int scan_fd, scan_watch_fd, scan_code;
    const char *scan_path;
    struct wl_event_source *scan_reader, *scan_watcher;
    uint64_t scan_armed_ns, scan_down_ns, scan_retry_ns;
    bool allowed;
    bool pending;
    bool gesture_permitted;
    unsigned debug_received,debug_delivered,debug_edges,debug_gaps;
    int64_t motion_deadline;
    struct pen_visibility *visibility;
    enum pen_visibility_state visibility_state;
    uint64_t clear_since_us;
    const struct pen_kms *kms;
    char *scene_path;
    char *lease_path;
    struct pen_touch_lease lease;
    unsigned group_size;
    bool top_owned;
    const char *session;
    int output_rotation;
    bool scene_required, scene_loaded;
    unsigned scene_log;
    struct pen_host_scene scene;
    struct pen_gate_trace *trace;
    struct pen_launch_input *evidence;
    enum pen_launch_denial gate_reason;
    struct pen_visibility_profile visibility_sum;
    uint64_t visibility_max[PEN_VIS_COST_COUNT];
    unsigned visibility_samples, visibility_fault_samples, visibility_states[5],visibility_copy_results;
    uint64_t last_clock_ns;
    bool clock_failed, revoking, receiving;
    bool resync_pending,resync_seeded;
    bool visibility_waiting,visibility_stale,request_loaded,visibility_previously_allowed;
    unsigned visibility_rechecks;
    uint64_t visibility_started_ns;
    int request_permission_fd;
    struct pen_host_scene request_scene;
};
static bool read_gate(struct pen_input *, enum pen_gate_source);
static bool gesture_enabled(struct pen_input *);
static bool input_clock(struct pen_input *,struct timespec *);
static void clock_failure(struct pen_input *);
static bool arm_visibility(struct pen_input *);
static void arm_admission_timer(struct pen_input *);
static void scan_release(struct pen_input *);
static void scan_refresh(struct pen_input *);
bool pen_input_prepare_gpu(struct pen_input *input)
{return !input || input->lease_path || pen_visibility_prepare_gpu(input->visibility);}
static int receive_events(struct pen_input *,uint32_t,enum pen_gate_source);
static int drain_events(struct pen_input *,uint32_t,bool);
static int receive(int fd,uint32_t mask,void *data);
static bool open_configured_touch(struct pen_input *input, bool reopening);
static bool diagnostics(void)
{
    const char *value=getenv("CHROMIUM_PEN_DIAGNOSTICS");
    return value && !strcmp(value,"1");
}
static enum pen_edge_region point_region(void *data, double x, double y)
{
    struct pen_input *input = data;
    if (!input->scene_loaded || input->scene.state != PEN_HOST_CLEAR) return PEN_EDGE_NONE;
    double px = x, py = y;
    const int width = input->decoder.config.width, height = input->decoder.config.height;
    switch (input->output_rotation) {
    case 90: px = height - 1 - y; py = x; break;
    case 180: px = width - 1 - x; py = height - 1 - y; break;
    case 270: px = y; py = width - 1 - x; break;
    }
    px += input->kms->x; py += input->kms->y;
    for (uint32_t i = 0; i < input->scene.count; ++i)
        if (pen_host_rect_touches(&input->scene.reserved[i], px, py))
            return i < input->scene.opacity_count ? PEN_EDGE_OPAQUE :
                i-input->scene.opacity_count==PEN_HOST_BOTTOM_INDEX ? PEN_EDGE_SENSITIVE : PEN_EDGE_SYSTEM;
    return PEN_EDGE_NONE;
}
static bool point_allowed(void *data, double x, double y)
{ return point_region(data,x,y) != PEN_EDGE_OPAQUE; }
static int64_t edge_clock(void *data)
{
    struct pen_input *input=data;struct timespec now;
    if(!input || input->clock_failed || !input_clock(input,&now))return 0;
    return input->last_clock_ns/1000;
}
static void cancel_input(struct pen_input *input,const struct timespec *time)
{
    if(input->edge)pen_system_edge_cancel(input->edge,time);
    else pen_admission_cancel(input->admission,time);
}
static void revoke_input(struct pen_input *input)
{
    if(input->revoking)return;
    input->revoking=true;
    scan_release(input);
    if(input->visibility_waiting)input->visibility_stale=true;
    input->allowed=input->pending=input->gesture_permitted=input->scene_loaded=false;
    input->clear_since_us=0;input->motion_deadline=0;input->scene_log=0;
    memset(&input->scene,0,sizeof(input->scene));
    /* A trusted old timestamp is only for CANCEL, never new admission/replay. */
    struct timespec time=pen_time_stamp(input->last_clock_ns);
    cancel_input(input,&time);
    pen_evdev_cancel(&input->decoder,&time);
    input->revoking=false;
}
static void clock_failure(struct pen_input *input)
{
    if(input->revoking)return;
    input->gate_reason=PEN_CLOCK_INVALID;
    pen_launch_deny(input->evidence,input->last_clock_ns,input->gate_reason);
    bool first=!input->clock_failed;input->clock_failed=true;
    if(input->trace && input->trace->active)++input->trace->clock_errors;
    revoke_input(input);
    if(first)weston_log("Pen diagnostic touch gate: blocked reason=clock\n");
}
static bool input_clock(struct pen_input *input,struct timespec *time)
{
    uint64_t ns;
    if(!pen_time_now(time,&ns) || ns<input->last_clock_ns) {clock_failure(input);return false;}
    input->last_clock_ns=ns;return true;
}
static void feed_gesture(void *data,enum pen_touch_event event,int id,double x,double y,
    const struct timespec *source,const struct timespec *time)
{
    struct pen_input *input=data;
    if(event==PEN_TOUCH_FRAME)input->gesture_permitted=gesture_enabled(input);
    pen_gesture_feed_at(input->gesture,event,id,x,y,source,time,input->gesture_permitted);
}

static int number(const char *name, int minimum, int maximum, int *result)
{
    const char *value = getenv(name);
    char *end;
    if (!value || !*value) return -1;
    errno = 0;
    long n = strtol(value, &end, 10);
    if (errno || *end || n < minimum || n > maximum) return -1;
    *result = n;
    return 0;
}

static void deliver(void *data, enum pen_touch_event event, int id, double x, double y,
                 const struct timespec *time)
{
    struct pen_input *input = data;
    if(event==PEN_TOUCH_DOWN || event==PEN_TOUCH_UP || event==PEN_TOUCH_CANCEL)
        pen_launch_count(input->evidence,input->last_clock_ns,event==PEN_TOUCH_DOWN?
            PEN_NOTIFY_DOWN:event==PEN_TOUCH_UP?PEN_NOTIFY_UP:PEN_NOTIFY_CANCEL);
    if(diagnostics() && event!=PEN_TOUCH_MOVE && event!=PEN_TOUCH_FRAME && input->debug_delivered++<96){
        struct timespec stamp;uint64_t observed=0;
        if(!pen_time_now(&stamp,&observed))observed=0;
        weston_log("Pen gesture delivery type=%d id=%d x=%.1f y=%.1f wire_us=%lld observed_us=%llu\n",
            event,id,x,y,(long long)time->tv_sec*1000000+time->tv_nsec/1000,
            (unsigned long long)(observed/1000));
    }
    switch (event) {
    case PEN_TOUCH_CANCEL: {
        pen_touch_ids_cancel(&input->wire_ids);
        /* The pinned Weston default grab has an empty cancel implementation. */
        struct wl_resource *resource;
        wl_resource_for_each(resource, &input->seat.touch_state->focus_resource_list)
            wl_touch_send_cancel(resource);
        notify_touch_cancel(input->device);
        /* Weston 10 leaves contact count/idle inhibits intact on cancel;
         * there will be no later UPs from the suppressed contacts. */
        while (input->seat.touch_state->num_tp > 0) {
            if (input->seat.compositor->idle_inhibit) --input->seat.compositor->idle_inhibit;
            --input->seat.touch_state->num_tp;
        }
        weston_touch_set_focus(input->seat.touch_state, NULL);
        weston_compositor_wake(input->seat.compositor);
        break;
    }
    case PEN_TOUCH_FRAME:
        notify_touch_frame(input->device);
        pen_touch_ids_frame(&input->wire_ids);
        break;
    default: {
        const int wire_id = event == PEN_TOUCH_DOWN ? pen_touch_ids_down(&input->wire_ids,id) :
            pen_touch_ids_point(&input->wire_ids,id,event == PEN_TOUCH_UP);
        if (wire_id <= 0) {
            if (wire_id < 0) {
                deliver(input,PEN_TOUCH_CANCEL,0,0,0,time);
                input->wire_ids.failed = true;
                weston_log("Pen input routing: invalid contact mapping; cancelled until reset\n");
            }
            return;
        }
        notify_touch(input->device, time, wire_id, x, y,
            event == PEN_TOUCH_DOWN ? WL_TOUCH_DOWN : event == PEN_TOUCH_MOVE ? WL_TOUCH_MOTION : WL_TOUCH_UP);
        if (event == PEN_TOUCH_DOWN && input->seat.keyboard_state && input->seat.touch_state->focus)
            weston_seat_set_keyboard_focus(&input->seat,
                weston_surface_get_main_surface(input->seat.touch_state->focus->surface));
        break;
    }
    }
}

static int gesture_policy(void)
{
    char *path=NULL;
    const char *directory=getenv("CHROMIUM_VAR_DIR");
    int fd=-1;
    if(directory && asprintf(&path,"%s/toolbar-gesture.enabled",directory)>=0) {
        fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
        free(path);
    }
    struct stat st;char value=0;
    bool valid=fd>=0 && !fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_uid==geteuid()
        && (st.st_mode&0777)==0600 && st.st_size==1 && read(fd,&value,1)==1 && value>='0' && value<='7';
    if(fd>=0)close(fd);
    return valid ? value-'0' : 0;
}
static bool gesture_enabled(struct pen_input *input)
{
    // Bit 0 is the toolbar, bit 1 is Back, and bit 2 permits the head key.
    int policy=gesture_policy();
    const struct pen_touch_config *config=&input->decoder.config;
    pen_gesture_back_policy(input->gesture,config->width<config->height?config->width:config->height,policy&2);
    return policy&1;
}
static void toggle(void *data,const struct timespec *time)
{
    struct pen_input *input=data;
    if(!input->allowed)return;
    notify_key(&input->seat,time,KEY_F9,WL_KEYBOARD_KEY_STATE_PRESSED,STATE_UPDATE_AUTOMATIC);
    notify_key(&input->seat,time,KEY_F9,WL_KEYBOARD_KEY_STATE_RELEASED,STATE_UPDATE_AUTOMATIC);
    weston_log("Pen toolbar gesture: accepted/toggled\n");
}
static void swipe_back(void *data,double x,double y,const struct timespec *time)
{
    struct pen_input *input=data;
    if(!input->allowed || !input->seat.keyboard_state)return;
    // No DOWN was delivered, so focus the same surface a normal touch would
    // have selected, including when this is the first gesture after restore.
    wl_fixed_t sx,sy;
    struct weston_view *view=weston_compositor_pick_view(input->seat.compositor,
        wl_fixed_from_double(x),wl_fixed_from_double(y),&sx,&sy);
    if(!view)return;
    weston_seat_set_keyboard_focus(&input->seat,weston_surface_get_main_surface(view->surface));
    notify_key(&input->seat,time,KEY_F10,WL_KEYBOARD_KEY_STATE_PRESSED,STATE_UPDATE_AUTOMATIC);
    notify_key(&input->seat,time,KEY_F10,WL_KEYBOARD_KEY_STATE_RELEASED,STATE_UPDATE_AUTOMATIC);
}

static void scan_release(struct pen_input *input)
{
    if (input->scan_reader) {
        wl_event_source_remove(input->scan_reader);
        input->scan_reader=NULL;
    }
    if (input->scan_fd>=0 && input->scan_path) close(input->scan_fd);
    input->scan_fd=-1;input->scan_down_ns=0;input->scan_armed_ns=0;
}

static bool scan_key_bit(const unsigned char *keys,unsigned code)
{ return (keys[code/8] & (1u<<(code%8))) != 0; }

static bool scan_source(int fd,unsigned code)
{
    struct stat st;
    char name[64]={0};
    unsigned char types[(EV_MAX+8)/8]={0},keys[(KEY_MAX+8)/8]={0};
    if(fstat(fd,&st) || !S_ISCHR(st.st_mode) ||
       ioctl(fd,EVIOCGNAME(sizeof(name)-1),name)<0 || strcmp(name,"led_control") ||
       ioctl(fd,EVIOCGBIT(0,sizeof(types)),types)<0 || scan_key_bit(types,EV_ABS) ||
       scan_key_bit(types,EV_REL) || ioctl(fd,EVIOCGBIT(EV_KEY,sizeof(keys)),keys)<0 ||
       !scan_key_bit(keys,code)) return false;
    // EVIOCGRAB applies to a whole device, not a key code.
    for(unsigned i=0;i<=KEY_MAX;++i)if(i!=code && scan_key_bit(keys,i))return false;
    return true;
}

static bool scan_press(struct pen_input *input,const struct input_event *event,uint64_t stamp)
{
    if (event->type!=EV_KEY || event->code!=input->scan_code || stamp<=input->scan_armed_ns)
        return false;
    if (event->value==1 && !input->scan_down_ns) input->scan_down_ns=stamp;
    if (event->value!=0) return false;
    uint64_t down=input->scan_down_ns;
    input->scan_down_ns=0;
    return down && stamp>down && stamp-down<=500000000;
}

static int scan_receive(int fd,uint32_t mask,void *data)
{
    struct pen_input *input=data;
    if(mask&(WL_EVENT_ERROR|WL_EVENT_HANGUP))goto fail;
    if(!read_gate(input,PEN_GATE_EVDEV) || !(gesture_policy()&4))goto fail;
    if(fd!=input->scan_fd)return 0;
    struct input_event events[32];
    ssize_t bytes=read(fd,events,sizeof(events));
    if(bytes<0 && (errno==EINTR || errno==EAGAIN))return 0;
    if(bytes<=0 || bytes%(ssize_t)sizeof(*events))goto fail;
    for(size_t i=0;i<(size_t)bytes/sizeof(*events);++i) {
        const struct input_event *event=&events[i];
        if(event->type==EV_SYN && event->code==SYN_DROPPED)goto fail;
        if(event->type!=EV_KEY)continue;
        struct timespec source={event->time.tv_sec,event->time.tv_usec*1000L},now;
        uint64_t stamp;
        if(!pen_time_to_ns(&source,&stamp) || !input_clock(input,&now) ||
           stamp>input->last_clock_ns)goto fail;
        if(!scan_press(input,event,stamp))continue;
        if(!read_gate(input,PEN_GATE_EVDEV) || !(gesture_policy()&4))goto fail;
        if(fd!=input->scan_fd)return 0;
        wl_fixed_t sx,sy;
        struct weston_view *view=weston_compositor_pick_view(input->seat.compositor,
            wl_fixed_from_int(input->decoder.config.width/2),
            wl_fixed_from_int(input->decoder.config.height/2),&sx,&sy);
        if(!view || !input->seat.keyboard_state)continue;
        weston_seat_set_keyboard_focus(&input->seat,weston_surface_get_main_surface(view->surface));
        notify_key(&input->seat,&now,KEY_F12,WL_KEYBOARD_KEY_STATE_PRESSED,STATE_UPDATE_AUTOMATIC);
        notify_key(&input->seat,&now,KEY_F12,WL_KEYBOARD_KEY_STATE_RELEASED,STATE_UPDATE_AUTOMATIC);
    }
    return 0;
fail:
    scan_release(input);
    input->scan_retry_ns=input->last_clock_ns+1000000000;
    return 0;
}

static void scan_refresh(struct pen_input *input)
{
    if(!input->scan_path)return;
    if(input->fd<0 || !read_gate(input,PEN_GATE_TIMER) || !(gesture_policy()&4)) {
        scan_release(input);return;
    }
    if(input->scan_reader || input->last_clock_ns<input->scan_retry_ns)return;
    input->scan_retry_ns=input->last_clock_ns+1000000000;
    int fd=open(input->scan_path,O_RDONLY|O_NONBLOCK|O_CLOEXEC);
    if(fd<0)return;
    int clock=CLOCK_MONOTONIC;
    unsigned char held[(KEY_MAX+8)/8]={0};
    struct timespec now;
    if(!scan_source(fd,input->scan_code) || ioctl(fd,EVIOCSCLOCKID,&clock) ||
       ioctl(fd,EVIOCGKEY(sizeof(held)),held)<0 || scan_key_bit(held,input->scan_code) ||
       ioctl(fd,EVIOCGRAB,1) || ioctl(fd,EVIOCGKEY(sizeof(held)),held)<0 ||
       !input_clock(input,&now)) {
        close(fd);return;
    }
    struct wl_event_loop *loop=wl_display_get_event_loop(input->seat.compositor->wl_display);
    input->scan_reader=wl_event_loop_add_fd(loop,fd,WL_EVENT_READABLE,scan_receive,input);
    if(!input->scan_reader){close(fd);return;}
    input->scan_fd=fd;
    // A press racing acquisition has no matching owned DOWN; ignore its UP.
    input->scan_armed_ns=input->last_clock_ns;
}

static int scan_policy_changed(int fd,uint32_t mask,void *data)
{
    struct pen_input *input=data;
    char events[4096];
    if(mask&(WL_EVENT_ERROR|WL_EVENT_HANGUP)) {
        scan_release(input);
        wl_event_source_remove(input->scan_watcher);input->scan_watcher=NULL;
        close(input->scan_watch_fd);input->scan_watch_fd=-1;input->scan_path=NULL;
        return 0;
    }
    // Drain bounded notifications; reread the complete atomically published
    // policy, rather than making decisions from individual inotify records.
    for(unsigned i=0;i<4 && read(fd,events,sizeof(events))>0;++i){}
    scan_refresh(input);
    return 0;
}
static void arm_gesture(struct pen_input *input)
{
    if(!input->gesture_timer || input->revoking || input->clock_failed || input->visibility_waiting || input->receiving)return;
    /* Expire only after queued evdev timestamps have been consumed. This
     * also protects gate/visibility callbacks dispatched before the reader. */
    struct pollfd queued={.fd=input->fd,.events=POLLIN};
    if(input->fd>=0 && poll(&queued,1,0)!=0){
        wl_event_source_timer_update(input->gesture_timer,1);
        return;
    }
    struct timespec now;if(!input_clock(input,&now))return;
    int64_t us=input->last_clock_ns/1000;
    uint64_t observed=input->allowed && input->scene_loaded && input->scene.state==PEN_HOST_CLEAR
        ? input->scene.observed_us : 0;
    int64_t edge=pen_system_edge_tick(input->edge,us,input->allowed || input->pending,observed);
    if(edge && diagnostics() && input->debug_edges++<96)
        weston_log("Pen system edge wait: now_us=%lld deadline_us=%lld observed_us=%llu allowed=%d pending=%d\n",
            (long long)us,(long long)edge,(unsigned long long)observed,input->allowed,input->pending);
    int64_t admission=pen_admission_tick(input->admission,us,input->allowed);
    int64_t oldest=pen_admission_oldest_us(input->admission);
    int64_t horizon=oldest && oldest<us?oldest:us;
    int64_t next=input->allowed?pen_gesture_tick_at(input->gesture,horizon,us,gesture_enabled(input)):0;
    /* A queued physical report can precede an expired recognition deadline
     * while its paced delivery is still in the future. Wait for admission,
     * not a 1ms expiry loop; ready gesture replay deadlines remain eligible. */
    if(oldest && next && next<=us)next=0;
    if(edge && (!next || edge<next))next=edge;
    if(admission && (!next || admission<next))next=admission;
    input->motion_deadline=next;
    if(next) {
        int64_t delay=(next-us+999)/1000;
        if(delay<1)delay=1;
        if(delay>2000)delay=2000;
        wl_event_source_timer_update(input->gesture_timer,(int)delay);
    }
}
static int gesture_tick(void *data)
{
    struct pen_input *input=data;
    /* The timer and fd may both be ready; callback order is not event order. */
    return receive_events(input,0,PEN_GATE_GESTURE);
}
static void emit_admitted(void *data,enum pen_touch_event event,int id,double x,double y,const struct timespec *time)
{
    struct pen_input *input=data;
    if(diagnostics() && event!=PEN_TOUCH_MOVE && event!=PEN_TOUCH_FRAME && input->debug_received++<96)
        weston_log("Pen gesture decode type=%d id=%d x=%.1f y=%.1f source_ms=%lld source_us=%lld\n",
            event,id,x,y,(long long)time->tv_sec*1000+time->tv_nsec/1000000,
            (long long)time->tv_sec*1000000+time->tv_nsec/1000);
    if(event==PEN_TOUCH_CANCEL)pen_admission_cancel(input->admission,time);
    else if(input->pending || pen_admission_needs_queue(input->admission,time)) {
        if(!pen_admission_push(input->admission,event,id,x,y,time)) {
            weston_log("Pen input admission overflow; cancelling rather than dropping UP silently\n");
            pen_admission_cancel(input->admission,time);
            pen_evdev_cancel(&input->decoder,time);
        }
    } else feed_gesture(input,event,id,x,y,time,time);
}
static void emit(void *data,enum pen_touch_event event,int id,double x,double y,const struct timespec *time)
{
    struct pen_input *input=data;
    if(input->decoder.clock_failed) {clock_failure(input);return;}
    if(input->lease_path){
        if(event==PEN_TOUCH_CANCEL){input->group_size=0;input->top_owned=false;}
        if(event==PEN_TOUCH_DOWN && !input->group_size++){
            // The decoder already produced rotated logical Weston coordinates.
            int shortest=input->decoder.config.width<input->decoder.config.height?
                input->decoder.config.width:input->decoder.config.height;
            int strip=shortest/25;
            input->top_owned=y<(strip>8?strip:8);
            if(input->top_owned)pen_launch_count(input->evidence,input->last_clock_ns,PEN_EDGE_CONTACT);
        }
        if(event==PEN_TOUCH_UP && input->group_size)--input->group_size;
        if(!input->top_owned)emit_admitted(data,event,id,x,y,time);
        if(event==PEN_TOUCH_FRAME){
            if(!input->group_size)input->top_owned=false;
            arm_gesture(input);
        }
        return;
    }
    if(event==PEN_TOUCH_DOWN && pen_launch_active(input->evidence,input->last_clock_ns) &&
        point_region(input,x,y)!=PEN_EDGE_NONE)
        pen_launch_count(input->evidence,input->last_clock_ns,PEN_EDGE_CONTACT);
    if(diagnostics() && (event==PEN_TOUCH_DOWN || event==PEN_TOUCH_UP) && input->debug_edges++<96)
        weston_log("Pen system edge source: type=%d id=%d x=%.1f y=%.1f region=%d source_ms=%lld\n",
            event,id,x,y,point_region(input,x,y),(long long)time->tv_sec*1000+time->tv_nsec/1000000);
    if(input->edge)pen_system_edge_feed(input->edge,event,id,x,y,time);
    else emit_admitted(data,event,id,x,y,time);
    /* The edge callback may have resumed after a clock-triggered cancel. */
    if(input->clock_failed) {revoke_input(input);return;}
    if(event==PEN_TOUCH_FRAME || event==PEN_TOUCH_CANCEL)arm_gesture(input);
}

static uint64_t gate_clock_ns(void)
{
    struct timespec now;uint64_t ns;
    return pen_time_now(&now,&ns)?ns:0;
}
static bool page_permission_file(const struct pen_input *input,int *held)
{
    if(held)*held=-1;
    int fd = open(input->gate, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    char value = 0;
    struct stat st;
    bool allowed = fd >= 0 && !fstat(fd, &st) && S_ISREG(st.st_mode) &&
        st.st_uid == geteuid() && (st.st_mode & 0777) == 0600 && st.st_size == 1 &&
        read(fd, &value, 1) == 1 && value == '1';
    if(allowed && held){*held=fd;fd=-1;}
    if (fd >= 0) close(fd);
    return allowed;
}
static bool page_permission(const struct pen_input *input,int *held)
{
    if(input->fd>=0)return page_permission_file(input,held);
    if(held)*held=-1;
    return false;
}
static bool page_permitted(const struct pen_input *input){return page_permission(input,NULL);}
static bool same_permission(const struct pen_input *input)
{
    /* The native writer atomically replaces input-enabled on visibility
     * changes. Keep its old inode alive: a rapid 1->0->1 cannot reuse it. */
    int current=-1;struct stat old,now;
    bool same=input->request_permission_fd>=0 && page_permission(input,&current) &&
        !fstat(input->request_permission_fd,&old) && !fstat(current,&now) && old.st_ino &&
        old.st_ino==now.st_ino && old.st_dev==now.st_dev;
    if(current>=0)close(current);
    return same;
}
static void release_permission(struct pen_input *input)
{if(input->request_permission_fd>=0)close(input->request_permission_fd);input->request_permission_fd=-1;}
static bool visibility_chain_expired(const struct pen_input *input)
{
    return input->visibility_waiting && (!input->visibility_started_ns ||
        input->visibility_started_ns>UINT64_MAX-MAX_VISIBILITY_CHAIN_NS ||
        input->last_clock_ns<input->visibility_started_ns ||
        input->last_clock_ns-input->visibility_started_ns>=MAX_VISIBILITY_CHAIN_NS);
}
static bool same_scene_geometry(const struct pen_host_scene *a,const struct pen_host_scene *b)
{
    return a->state==b->state && a->width==b->width && a->height==b->height &&
        a->count==b->count && a->opacity_count==b->opacity_count &&
        !memcmp(a->reserved,b->reserved,a->count*sizeof(a->reserved[0]));
}
static void cache_scene(struct pen_input *input,bool loaded,const struct pen_host_scene *scene,uint64_t now_us)
{
    unsigned scene_log=loaded?scene->state+1:0;
    bool changed=loaded && input->scene_loaded && !same_scene_geometry(scene,&input->scene);
    if(scene_log!=input->scene_log || changed) {
        weston_log("Pen host scene: state=%u masks=%u opacity=%u age_us=%llu\n",scene_log,
            loaded?scene->count:0,loaded?scene->opacity_count:0,
            (unsigned long long)(loaded?now_us-scene->observed_us:0));
        input->scene_log=scene_log;
    }
    input->scene_loaded=loaded;input->scene=*scene;
}
static void sample_visibility(struct pen_input *input,struct pen_visibility_result visible,const struct pen_visibility_profile *profile)
{
    if(!profile || !input->trace || !input->trace->active)return;
    if(visible.alpha_observed)pen_alpha_trace_record(&input->trace->alpha,&visible.alpha);
    ++input->visibility_samples;
    if(visible.copy_observed)++input->visibility_copy_results;
    if((unsigned)visible.state<5)++input->visibility_states[visible.state];
    input->visibility_sum.clock_errors+=profile->clock_errors;
    for(unsigned i=0;i<PEN_VIS_COST_COUNT;++i){
        input->visibility_sum.cost_us[i]+=profile->cost_us[i];
        if(profile->cost_us[i]>input->visibility_max[i])input->visibility_max[i]=profile->cost_us[i];
    }
    if(profile->faults_valid){
        ++input->visibility_fault_samples;
        input->visibility_sum.minor_faults+=profile->minor_faults;
        input->visibility_sum.major_faults+=profile->major_faults;
    }
}
static bool finish_gate(struct pen_input *input,struct pen_visibility_result visible,const struct pen_host_scene *original,
    bool loaded,bool permitted,bool was_pending,uint64_t trace_begin,uint64_t visibility_ns,enum pen_gate_source source)
{
    struct timespec now;if(!input_clock(input,&now))return false;
    uint64_t now_us=input->last_clock_ns/1000;
    bool allowed=permitted;
    if(visible.state==PEN_VISIBLE_CLEAR) {
        bool current_page=page_permitted(input);
        struct pen_host_scene current={0};
        bool current_read=input->kms && pen_host_scene_read(input->scene_path,&current);
        if(!input_clock(input,&now))return false;
        now_us=input->last_clock_ns/1000;
        bool current_loaded=current_read && pen_host_scene_valid(&current,input->session,now_us,
            input->kms->mode.hdisplay,input->kms->mode.vdisplay);
        bool consistent=loaded==current_loaded && (!loaded ||
            (same_scene_geometry(original,&current) && current.observed_us>=original->observed_us));
        if(!current_page || !consistent || (input->scene_required && !current_loaded)) {
            unsigned scene_log=input->scene_log;
            revoke_input(input);input->scene_log=scene_log;
            visible.state=PEN_VISIBLE_CHANGED;allowed=false;
            weston_log("Pen diagnostic touch gate: blocked reason=authority-change\n");
        }
        permitted &= current_page;
        cache_scene(input,current_loaded,&current,now_us);
    }
    if(visible.state==PEN_VISIBLE_CLEAR){
        if(!input->clear_since_us)input->clear_since_us=now_us;
        allowed &= now_us-input->clear_since_us>=50000;
    }else {input->clear_since_us=0;allowed=false;}
    input->pending=permitted && visible.state==PEN_VISIBLE_CLEAR && !allowed;
    if(permitted && loaded && original->state==PEN_HOST_CLEAR && !allowed && !input->pending){
        input->gate_reason=visible.state==PEN_VISIBLE_COVERED?PEN_DRM_COVERED:
            visible.state==PEN_VISIBLE_CHANGED?PEN_AUTH_CHANGED:PEN_DRM_UNKNOWN;
        pen_launch_deny(input->evidence,input->last_clock_ns,input->gate_reason);
    }
    if(!allowed && !input->pending && (input->allowed || was_pending || pen_admission_count(input->admission))){
        cancel_input(input,&now);pen_evdev_cancel(&input->decoder,&now);
    }
    if(permitted && visible.state!=input->visibility_state){
        weston_log("Pen upper-plane visibility: %s fb=%u read_us=%llu\n",
            pen_visibility_name(visible.state),visible.fb,(unsigned long long)visible.elapsed_us);
        if(visible.failure[0])weston_log("Pen visibility failure: %s\n",visible.failure);
        input->visibility_state=visible.state;
    }
    if(allowed!=input->allowed){
        weston_log("Pen diagnostic touch gate: %s reason=%s\n",allowed?"enabled":"blocked",
            permitted?pen_visibility_name(visible.state):"page-permission");
        input->allowed=allowed;
    }
    if(input->trace && input->trace->active)
        pen_gate_trace_record(input->trace,trace_begin,gate_clock_ns(),visibility_ns,source,visible.state,allowed);
    return allowed;
}
static bool read_gate(struct pen_input *input, enum pen_gate_source source)
{
    if(input->lease_path){
        struct pen_touch_lease lease={0};
        struct stat st;
        int fd=open(input->lease_path,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
        bool got=fd>=0 && !fstat(fd,&st) && S_ISREG(st.st_mode) &&
            st.st_uid==geteuid() && (st.st_mode&0777)==0600 && st.st_size==sizeof(lease) &&
            read(fd,&lease,sizeof(lease))==(ssize_t)sizeof(lease);
        if(fd>=0)close(fd);
        struct timespec now;
        if(!input_clock(input,&now))return false;
        input->clock_failed=false;
        bool valid=got && pen_touch_accept(&lease,&input->lease,input->session,input->last_clock_ns);
        bool allowed=valid && pen_focus_granted(lease.reason) && lease.grant_ns &&
            lease.grant_ns<=lease.observed_ns && page_permitted(input);
        if(input->allowed && (!allowed || lease.page!=input->lease.page || lease.grant_ns!=input->lease.grant_ns))
            revoke_input(input);
        if(valid)input->lease=lease;
        input->gate_reason=allowed?PEN_NO_DENIAL:!got?PEN_SCENE_MISSING:!valid?PEN_LEASE_EXPIRED:
            lease.reason==PEN_FOCUS_UNKNOWN?PEN_WINDOW_UNKNOWN:lease.reason==PEN_FOCUS_LOST?PEN_WINDOW_UNFOCUSED:
            lease.reason==PEN_FOCUS_PANEL?PEN_PANEL_VISIBLE:lease.reason==PEN_FOCUS_IME?PEN_OFFICIAL_IME:
            lease.reason==PEN_FOCUS_POWER?PEN_POWER_BLOCKED:PEN_PAGE_DENIED;
        pen_launch_deny(input->evidence,input->last_clock_ns,input->gate_reason);
        input->allowed=allowed;
        return allowed;
    }
    const uint64_t trace_begin = input->trace && input->trace->active ? gate_clock_ns() : 0;
    struct timespec now;if(!input_clock(input,&now))return false;
    input->clock_failed=false;
    bool permitted=page_permitted(input),allowed=permitted;
    const bool was_pending=input->pending;
    uint64_t now_us = input->last_clock_ns/1000;
    if(input->clear_since_us>now_us) {clock_failure(input);return false;}
    struct pen_host_scene scene = {0};
    bool scene_read=input->kms && pen_host_scene_read(input->scene_path,&scene);
    if(!input_clock(input,&now))return false;
    now_us=input->last_clock_ns/1000;
    bool loaded=scene_read && pen_host_scene_valid(&scene,input->session,now_us,
        input->kms->mode.hdisplay,input->kms->mode.vdisplay);
    /* An unreadable/stale host heartbeat is not a failed pixel read. Report
     * only a transition out of a valid scene; never renew its authority. */
    if(diagnostics() && !loaded && input->scene_loaded)
        weston_log("Pen host scene rejected: transport=%u now_us=%llu observed_us=%llu expected=%ux%u actual=%ux%u state=%u masks=%u opacity=%u\n",
            (unsigned)scene_read,(unsigned long long)now_us,(unsigned long long)scene.observed_us,
            (unsigned)input->kms->mode.hdisplay,(unsigned)input->kms->mode.vdisplay,
            scene.width,scene.height,scene.state,scene.count,scene.opacity_count);
    bool geometry_changed=loaded && input->scene_loaded && !same_scene_geometry(&scene,&input->scene);
    if (geometry_changed) {
        cancel_input(input, &now);
        pen_evdev_cancel(&input->decoder, &now);
        input->clear_since_us=0;
    }
    cache_scene(input,loaded,&scene,now_us);
    input->gate_reason=!permitted?PEN_PAGE_DENIED:input->scene_required&&!loaded?PEN_SCENE_MISSING:
        loaded&&scene.state!=PEN_HOST_CLEAR?(scene.state==PEN_HOST_UNSUPPORTED?PEN_SCENE_UNSUPPORTED:PEN_SCENE_BLOCKED):PEN_NO_DENIAL;
    pen_launch_deny(input->evidence,input->last_clock_ns,input->gate_reason);
    if ((input->scene_required && !loaded) || (loaded && scene.state != PEN_HOST_CLEAR)) allowed = false;
    if(input->visibility_waiting){
        if(visibility_chain_expired(input))revoke_input(input);
        bool consistent=same_permission(input) && input->request_loaded==loaded && (!loaded ||
            (same_scene_geometry(&input->request_scene,&scene) && scene.observed_us>=input->request_scene.observed_us));
        if(!allowed || !consistent){
            bool first=!input->visibility_stale;revoke_input(input);input->visibility_stale=true;
            if(first)weston_log("Pen diagnostic touch gate: blocked reason=authority-change\n");
        }
        input->allowed=false;input->pending=allowed && !input->visibility_stale;
        if(input->trace && input->trace->active)
            pen_gate_trace_record(input->trace,trace_begin,gate_clock_ns(),0,source,PEN_VISIBLE_PENDING,false);
        return false;
    }
    struct pen_visibility_result visible = { .state = PEN_VISIBLE_IO_ERROR };
    uint64_t visibility_ns=0;
    if (allowed) {
        const struct pen_host_scene *hint = loaded && scene.state == PEN_HOST_CLEAR ? &scene : NULL;
        struct pen_visibility_profile profile={0};
        struct pen_visibility_profile *record=input->trace && input->trace->active?&profile:NULL;
        uint64_t begin=record?gate_clock_ns():0;
        if(pen_visibility_readiness(input->visibility)){
            input->request_scene=scene;input->request_loaded=loaded;input->visibility_stale=false;
            if(page_permission(input,&input->request_permission_fd)){
                visible=pen_visibility_submit(input->visibility,hint,record);
                if(visible.state!=PEN_VISIBLE_PENDING){
                    if(visible.state==PEN_VISIBLE_CLEAR && !same_permission(input))visible.state=PEN_VISIBLE_CHANGED;
                    release_permission(input);
                }
            }else record=NULL;
        }else if(record)visible=pen_visibility_read_profiled(input->visibility,hint,record);
        else visible=hint?pen_visibility_read_scene(input->visibility,hint):pen_visibility_read(input->visibility);
        if(record){uint64_t ended=gate_clock_ns();if(begin && ended>=begin)visibility_ns=ended-begin;}
        if(visible.state==PEN_VISIBLE_PENDING){
            input->visibility_rechecks=0;input->visibility_started_ns=input->last_clock_ns;
            input->visibility_previously_allowed=input->allowed;
            input->visibility_waiting=true;input->pending=true;input->allowed=false;
            if(!arm_visibility(input))weston_compositor_exit_with_code(input->seat.compositor,93);
            if(record)pen_gate_trace_record(input->trace,trace_begin,gate_clock_ns(),visibility_ns,source,visible.state,false);
            return false;
        }
        sample_visibility(input,visible,record);
    }
    return finish_gate(input,visible,&scene,loaded,permitted,was_pending,trace_begin,visibility_ns,source);
}
static void remove_visibility_reader(struct pen_input *input)
{if(input->visibility_reader){wl_event_source_remove(input->visibility_reader);input->visibility_reader=NULL;}}
static int visibility_dispatch(struct pen_input *input)
{
    remove_visibility_reader(input);
    wl_event_source_timer_update(input->visibility_timer,0);
    if(!input->visibility_waiting)return 0;
    struct timespec now;
    if(input_clock(input,&now) && visibility_chain_expired(input))revoke_input(input);
    uint64_t begin=input->trace && input->trace->active?gate_clock_ns():0;
    struct pen_visibility_profile profile;
    struct pen_visibility_profile *record=begin?&profile:NULL;
    struct pen_visibility_result visible=pen_visibility_complete(input->visibility,record);
    uint64_t ended=record?gate_clock_ns():0;
    uint64_t active_ns=begin && ended>=begin?ended-begin:0;
    if(visible.state==PEN_VISIBLE_PENDING){
        if(record)pen_gate_trace_record(input->trace,begin,ended,active_ns,PEN_GATE_COMPLETION,visible.state,false);
        read_gate(input,PEN_GATE_COMPLETION);
        if(!arm_visibility(input))weston_compositor_exit_with_code(input->seat.compositor,93);
        return 0;
    }
    if(visible.recheck && !input->visibility_stale && input->visibility_rechecks<MAX_VISIBILITY_RECHECKS){
        struct timespec now;struct pen_host_scene current={0};
        bool clock_ok=input_clock(input,&now);
        bool loaded=clock_ok && input->kms && pen_host_scene_read(input->scene_path,&current);
        clock_ok=clock_ok && input_clock(input,&now);
        loaded=loaded && clock_ok && pen_host_scene_valid(&current,input->session,input->last_clock_ns/1000,
            input->kms->mode.hdisplay,input->kms->mode.vdisplay);
        bool consistent=clock_ok && same_permission(input) &&
            (!input->scene_required || loaded) && input->request_loaded==loaded && (!loaded ||
            (current.state==PEN_HOST_CLEAR && same_scene_geometry(&input->request_scene,&current) &&
                current.observed_us>=input->request_scene.observed_us));
        if(consistent && input->visibility_started_ns && input->last_clock_ns>=input->visibility_started_ns &&
            input->last_clock_ns-input->visibility_started_ns<MAX_VISIBILITY_CHAIN_NS){
            sample_visibility(input,visible,record);
            if(record)pen_gate_trace_record(input->trace,begin,ended,active_ns,PEN_GATE_COMPLETION,visible.state,false);
            cache_scene(input,loaded,&current,input->last_clock_ns/1000);
            begin=record?gate_clock_ns():0;
            if(record)memset(record,0,sizeof(*record));
            /* Retain the original permission inode and gesture origin. No
             * stale decision dispatches events; only this new read can admit
             * them. Authority changes and the bounded chain still cancel. */
            visible=pen_visibility_submit(input->visibility,loaded?&current:NULL,record);
            ended=record?gate_clock_ns():0;
            active_ns=begin && ended>=begin?ended-begin:0;
            ++input->visibility_rechecks;
            if(visible.state==PEN_VISIBLE_PENDING){
                input->allowed=false;input->pending=true;
                if(!arm_visibility(input))weston_compositor_exit_with_code(input->seat.compositor,93);
                if(record)pen_gate_trace_record(input->trace,begin,ended,active_ns,PEN_GATE_COMPLETION,visible.state,false);
                if(diagnostics())weston_log("Pen visibility recheck: attempt=%u chain_us=%llu\n",
                    input->visibility_rechecks,(unsigned long long)((input->last_clock_ns-input->visibility_started_ns)/1000));
                return 0;
            }
        }
    }
    input->visibility_waiting=false;
    if(!same_permission(input)){
        input->visibility_stale=true;
        weston_log("Pen diagnostic touch gate: blocked reason=permission-generation\n");
    }
    release_permission(input);
    if(input->visibility_stale && visible.state==PEN_VISIBLE_CLEAR)visible.state=PEN_VISIBLE_CHANGED;
    input->allowed=input->visibility_previously_allowed && !input->visibility_stale;
    sample_visibility(input,visible,record);
    finish_gate(input,visible,&input->request_scene,input->request_loaded,page_permitted(input),
        true,begin,active_ns,PEN_GATE_COMPLETION);
    input->visibility_stale=false;
    /* Complete the same callback's admission before another ready evdev
     * callback starts a duplicate check. This is not a cached CLEAR: plane,
     * permission generation and scene have just been verified above. */
    if(input->fd>=0 && !input->receiving){
        input->receiving=true;
        drain_events(input,0,input->allowed || input->pending);
    }else {arm_gesture(input);arm_admission_timer(input);}
    return 0;
}
static int visibility_ready(int fd,uint32_t mask,void *data)
{(void)fd;(void)mask;return visibility_dispatch(data);}
static int visibility_timeout(void *data){return visibility_dispatch(data);}
static bool arm_visibility(struct pen_input *input)
{
    remove_visibility_reader(input);
    if(!input->visibility_timer)return false;
    struct timespec now;if(!input_clock(input,&now))return false;
    int fd=pen_visibility_fd(input->visibility);
    uint64_t deadline=pen_visibility_deadline_ns(input->visibility);
    if(!deadline)return false;
    if(input->visibility_waiting && !input->visibility_stale){
        uint64_t chain=visibility_chain_expired(input)?input->last_clock_ns:
            input->visibility_started_ns+MAX_VISIBILITY_CHAIN_NS;
        if(chain<deadline)deadline=chain;
    }
    if(fd>=0){
        struct wl_event_loop *loop=wl_display_get_event_loop(input->seat.compositor->wl_display);
        input->visibility_reader=wl_event_loop_add_fd(loop,fd,WL_EVENT_READABLE,visibility_ready,input);
        if(!input->visibility_reader)return false;
    }
    uint64_t ms=deadline>input->last_clock_ns?(deadline-input->last_clock_ns+999999)/1000000:1;
    if(fd<0 && ms>5)ms=5;
    if(ms>2000)ms=2000;
    return !wl_event_source_timer_update(input->visibility_timer,(int)ms);
}

static bool gate_idle(const struct pen_input *input)
{
    if (input->fd < 0 || !input->allowed || input->pending || input->motion_deadline || pen_admission_count(input->admission))
        return false;
    for (int i = 0; i < input->decoder.config.slots; ++i)
        if (input->decoder.current[i].tracking >= 0) return false;
    return true;
}
static void arm_admission_timer(struct pen_input *input)
{
    if(!input->pending)return;
    int delay=50;
    /* Pending stabilization keeps its original deadline. Do not postpone it
     * on every evdev callback or alter the health timer of admitted input. */
    if(!input->visibility_waiting && input->clear_since_us){
        uint64_t deadline=(input->clear_since_us+50000)*1000;
        delay=deadline>input->last_clock_ns?(int)((deadline-input->last_clock_ns+999999)/1000000):1;
    }
    wl_event_source_timer_update(input->timer,delay);
}
static int gate_tick(void *data)
{
    struct pen_input *input = data;
    scan_refresh(input);
    if(input->fd < 0) {
        if(input->allowed || input->pending)revoke_input(input);
        /* The host can authorize reopening a node without authorizing any
         * event delivery until the new FD and full gate are both valid. */
        if(input->device_path && page_permission_file(input,NULL) && open_configured_touch(input,true)) {
            struct wl_event_loop *loop=wl_display_get_event_loop(input->seat.compositor->wl_display);
            input->reader=wl_event_loop_add_fd(loop,input->fd,WL_EVENT_READABLE,receive,input);
            if(!input->reader){close(input->fd);input->fd=-1;}
            else {
                input->resync_pending=true;
                weston_log("Pen configured touch reconnected; waiting for fresh contacts\n");
            }
        }
        wl_event_source_timer_update(input->timer,input->fd<0?1000:50);
        return 0;
    }
    if(input->resync_pending)receive_events(input,0,PEN_GATE_TIMER);
    /* No event can be delivered here while idle. Fresh evdev and every
     * gesture expiry still read full authority before dispatch or replay. */
    if (!gate_idle(input)) {
        read_gate(input, PEN_GATE_TIMER);
        arm_gesture(input);
    } else pen_gate_trace_idle(input->trace);
    if(input->pending)arm_admission_timer(input);
    else wl_event_source_timer_update(input->timer,gate_idle(input)?250:50);
    return 0;
}

static int seed(struct pen_input *input)
{
    /* Without a shared clock an unfinished packet cannot be fenced against
     * the ioctl snapshot. Fail closed instead of guessing its time boundary. */
    if(input->resync_pending && !input->decoder.monotonic)return -1;
    struct input_absinfo slot;
    if (ioctl(input->fd, EVIOCGABS(ABS_MT_SLOT), &slot) || slot.value < 0 ||
        slot.value >= input->decoder.config.slots) return -1;
    int values[3][PEN_TOUCH_SLOTS + 1] = {
        {ABS_MT_TRACKING_ID}, {ABS_MT_POSITION_X}, {ABS_MT_POSITION_Y}
    };
    int bytes = (input->decoder.config.slots + 1) * sizeof(int);
    for (int i = 0; i < 3; ++i)
        if (ioctl(input->fd, EVIOCGMTSLOTS(bytes), values[i])) return -1;
    /* Read the selected slot last. An unfinished kernel packet can become
     * readable only after this snapshot; its old events must not rewind it. */
    if (ioctl(input->fd, EVIOCGABS(ABS_MT_SLOT), &slot) || slot.value < 0 ||
        slot.value >= input->decoder.config.slots) return -1;
    struct timespec now;uint64_t boundary;
    if(!pen_time_now(&now,&boundary) || boundary<input->decoder.last_clock_ns)return -1;
    pen_evdev_seed(&input->decoder, values[0] + 1, values[1] + 1, values[2] + 1);
    input->decoder.slot = slot.value;
    input->decoder.seed_ns = input->decoder.monotonic ? boundary : 0;
    return 0;
}

static int receive_events(struct pen_input *input,uint32_t mask,enum pen_gate_source source)
{
    if(input->fd<0 || input->receiving)return 0;
    input->receiving=true;
    bool allowed = read_gate(input,source) || input->pending;
    return drain_events(input,mask,allowed);
}
static int drain_events(struct pen_input *input,uint32_t mask,bool allowed)
{
    struct input_event events[64];
    if (mask & (WL_EVENT_HANGUP | WL_EVENT_ERROR)) goto disconnected;
    /* Bound each callback so an input flood cannot starve repaint or shutdown. */
    for (int batch = 0; batch < 8; ++batch) {
        ssize_t bytes = read(input->fd, events, sizeof(events));
        if (bytes < 0 && errno == EINTR) continue;
        if (bytes < 0 && errno == EAGAIN) {
            if(!input->resync_pending)break;
            if(input->resync_seeded) {
                input->resync_pending=input->resync_seeded=false;
                if(diagnostics() && input->debug_gaps>0 && input->debug_gaps<=4)
                    weston_log("Pen configured touch stream resynchronized\n");
                break;
            }
            /* No historical read buffer may be replayed onto current ioctl
             * state. Verify the snapshot with another nonblocking read; any
             * racing packet invalidates it and is discarded before retry. */
            if(seed(input))goto disconnected;
            input->resync_seeded=true;
            continue;
        }
        if (bytes <= 0 || bytes % sizeof(events[0])) goto disconnected;
        if(pen_launch_active(input->evidence,input->last_clock_ns)){
            for(unsigned i=0;i<(unsigned)bytes/sizeof(events[0]);++i){
                if(events[i].type==EV_ABS && events[i].code==ABS_MT_TRACKING_ID){
                    pen_launch_count(input->evidence,input->last_clock_ns,events[i].value<0?PEN_RAW_UP:PEN_RAW_DOWN);
                    if(!allowed && events[i].value>=0 && input->gate_reason){
                        uint32_t none=0;
                        __atomic_compare_exchange_n(&input->evidence->first_blocked_down,&none,
                            (uint32_t)input->gate_reason,0,__ATOMIC_RELAXED,__ATOMIC_RELAXED);
                    }
                }
                if(events[i].type==EV_SYN && events[i].code==SYN_DROPPED)
                    pen_launch_count(input->evidence,input->last_clock_ns,PEN_RAW_GAP);
            }
        }
        if(input->resync_pending) {input->resync_seeded=false;continue;}
        for (unsigned i = 0; i < (unsigned)bytes / sizeof(events[0]); ++i) {
            if(events[i].type==EV_SYN && events[i].code==SYN_DROPPED && diagnostics() && input->debug_gaps<=4) {
                ++input->debug_gaps;
                if(input->debug_gaps<=4)
                    weston_log("Pen configured touch stream gap: SYN_DROPPED count=%u\n",input->debug_gaps);
            }
            const struct input_event *e=&events[i];
            bool after_grant=!input->lease_path || !input->decoder.monotonic ||
                (uint64_t)e->time.tv_sec*1000000000+(uint64_t)e->time.tv_usec*1000>=input->lease.grant_ns;
            bool resync=pen_evdev_feed(&input->decoder,e,after_grant && allowed && (input->allowed || input->pending));
            if(input->decoder.clock_failed)clock_failure(input);
            if(resync) {
                input->resync_pending=true;input->resync_seeded=false;
                break;
            }
        }
    }
    input->receiving=false;
    arm_gesture(input);
    arm_admission_timer(input);
    return 0;
disconnected:
    pen_launch_count(input->evidence,input->last_clock_ns,PEN_DISCONNECT);
    input->receiving=false;
    input->resync_pending=input->resync_seeded=false;
    revoke_input(input);
    weston_log("Pen configured touch disconnected; retrying only the configured device\n");
    wl_event_source_remove(input->reader); input->reader = NULL;
    close(input->fd); input->fd = -1;
    wl_event_source_timer_update(input->timer,1000);
    return 0;
}
static int receive(int fd,uint32_t mask,void *data)
{
    struct pen_input *input=data;
    if(fd!=input->fd || fd<0)return 0;
    if(!(mask&(WL_EVENT_HANGUP|WL_EVENT_ERROR))){
        struct pollfd queued={.fd=fd,.events=POLLIN};int ready;
        do{ready=poll(&queued,1,0);}while(ready<0 && errno==EINTR);
        if(!ready)return 0; /* A preceding completion may have drained this FD. */
    }
    return receive_events(input,mask,PEN_GATE_EVDEV);
}

static bool configure_device(struct pen_input *input, struct pen_touch_config *config)
{
    struct stat st;
    struct input_absinfo slots, x, y;
    if (input->fd < 0 || fstat(input->fd, &st) || !S_ISCHR(st.st_mode) ||
        ioctl(input->fd, EVIOCGABS(ABS_MT_SLOT), &slots) || slots.minimum != 0 ||
        slots.maximum < 0 || slots.maximum >= PEN_TOUCH_SLOTS ||
        ioctl(input->fd, EVIOCGABS(ABS_MT_POSITION_X), &x) ||
        ioctl(input->fd, EVIOCGABS(ABS_MT_POSITION_Y), &y)) return false;
    if (getenv("CHROMIUM_TOUCH_MIN_X") || getenv("CHROMIUM_TOUCH_MAX_X") ||
        getenv("CHROMIUM_TOUCH_MIN_Y") || getenv("CHROMIUM_TOUCH_MAX_Y")) {
        if (number("CHROMIUM_TOUCH_MIN_X", 0, INT32_MAX, &config->xmin) ||
            number("CHROMIUM_TOUCH_MAX_X", 0, INT32_MAX, &config->xmax) ||
            number("CHROMIUM_TOUCH_MIN_Y", 0, INT32_MAX, &config->ymin) ||
            number("CHROMIUM_TOUCH_MAX_Y", 0, INT32_MAX, &config->ymax)) return false;
    } else {
        int offset_x, offset_y;
        if (number("CHROMIUM_TOUCH_OFFSET_X", -4096, 4096, &offset_x) ||
            number("CHROMIUM_TOUCH_OFFSET_Y", -4096, 4096, &offset_y) ||
            !pen_touch_calibrate(config, offset_x, offset_y, &x, &y)) return false;
    }
    config->slots = slots.maximum + 1;
    return config->xmin >= x.minimum && config->xmax <= x.maximum &&
        config->ymin >= y.minimum && config->ymax <= y.maximum;
}

static bool open_configured_touch(struct pen_input *input, bool reopening)
{
    struct pen_touch_config config={0};
    if(number("CHROMIUM_PANEL_WIDTH",64,4096,&config.width) ||
       number("CHROMIUM_PANEL_HEIGHT",64,4096,&config.height) ||
       number("CHROMIUM_TOUCH_ROTATION",0,270,&config.rotation))return false;
    input->fd=open(input->device_path,O_RDONLY|O_NONBLOCK|O_CLOEXEC);
    struct input_id id={0};
    char name[sizeof(input->device_name)]={0};
    if(!configure_device(input,&config) || ioctl(input->fd,EVIOCGID,&id) ||
       ioctl(input->fd,EVIOCGNAME(sizeof(name)-1),name)<1)goto fail;
    if(reopening && (memcmp(&id,&input->device_id,sizeof(id)) || strcmp(name,input->device_name)))goto fail;
    if (!pen_evdev_init(&input->decoder, &config, emit, input)) goto fail;
    input->decoder.filter = input->lease_path ? NULL : point_allowed;
    input->decoder.filter_data = input;
    int clock = CLOCK_MONOTONIC;
    input->decoder.monotonic = !ioctl(input->fd, EVIOCSCLOCKID, &clock);
    if(reopening && !input->decoder.monotonic)goto fail;
    if(seed(input))goto fail;
    input->device_id=id;
    memcpy(input->device_name,name,sizeof(name));
    return true;
fail:
    if(input->fd>=0)close(input->fd);
    input->fd=-1;
    return false;
}

int pen_input_create(struct weston_compositor *c, const struct pen_kms *kms, struct pen_input **result)
{
    *result = NULL;
    const char *enabled = getenv("CHROMIUM_INPUT_BRINGUP");
    if (!enabled || !strcmp(enabled, "0")) return 0;
    const char *bringup = getenv("CHROMIUM_PLATFORM_BRINGUP");
    const char *path = getenv("CHROMIUM_TOUCH_DEVICE"), *directory = getenv("CHROMIUM_VAR_DIR");
    if (strcmp(enabled, "1") || !bringup || strcmp(bringup, "1") || !path ||
        strncmp(path, "/dev/input/", 11) || !directory || directory[0] != '/') return -1;
    struct pen_input *input = calloc(1, sizeof(*input));
    if (!input) return -1;
    input->fd = input->request_permission_fd = input->scan_fd = input->scan_watch_fd = -1;
    input->kms = kms;
    input->session = getenv("CHROMIUM_SESSION_ID");
    input->scene_required = getenv("CHROMIUM_HOST_SCENE_REQUIRED") &&
        !strcmp(getenv("CHROMIUM_HOST_SCENE_REQUIRED"), "1");
    // The standalone, sessionless DRM probe has no MiniApp focus producer.
    // An application session never falls back to this diagnostic gate.
    if (!input->session && !input->scene_required && diagnostics()) {
        if(asprintf(&input->scene_path,"%s/host-scene",directory)<0)goto fail;
        input->visibility=pen_visibility_create(kms);
        if(!input->visibility)goto fail;
        input->edge=pen_system_edge_create(emit_admitted,point_region,edge_clock,input);
        if(!input->edge)goto fail;
    } else if (!input->session || strlen(input->session) != 32 ||
               asprintf(&input->lease_path,"%s/touch-lease",directory)<0)goto fail;
    input->gesture=pen_gesture_create(deliver,toggle,input);
    if(!input->gesture)goto fail;
    pen_gesture_set_back_handler(input->gesture,swipe_back);
    input->admission=pen_admission_create(feed_gesture,input);
    if(!input->admission)goto fail;
    input->device_path=strdup(path);
    if(!input->device_path || number("CHROMIUM_PANEL_ROTATION",0,270,&input->output_rotation) ||
       input->output_rotation%90 || !open_configured_touch(input,false) ||
       asprintf(&input->gate,"%s/input-enabled",directory)<0)goto fail;
    const struct pen_touch_config config=input->decoder.config;
    weston_seat_init(&input->seat, c, "pen-configured-touch");
    if (weston_seat_init_keyboard(&input->seat, NULL)) goto fail_seat;
    if (weston_seat_init_touch(&input->seat)) goto fail_seat;
    input->device = weston_touch_create_touch_device(input->seat.touch_state, path, input, NULL);
    if (!input->device) goto fail_seat;
    struct wl_event_loop *loop = wl_display_get_event_loop(c->wl_display);
    input->reader = wl_event_loop_add_fd(loop, input->fd, WL_EVENT_READABLE, receive, input);
    input->timer = wl_event_loop_add_timer(loop, gate_tick, input);
    input->gesture_timer=wl_event_loop_add_timer(loop,gesture_tick,input);
    if(input->visibility)input->visibility_timer=wl_event_loop_add_timer(loop,visibility_timeout,input);
    if (!input->reader || !input->timer || !input->gesture_timer || (input->visibility && !input->visibility_timer) || wl_event_source_timer_update(input->timer, 50)) {
        pen_input_destroy(input); return -1;
    }
    const char *head=getenv("CHROMIUM_HEAD_KEY_NODE");
    const char prefix[]="/dev/input/by-path/";
    if(input->lease_path && head && !strncmp(head,prefix,sizeof(prefix)-1) &&
       head[sizeof(prefix)-1] && strlen(head)<=128 && !strchr(head+sizeof(prefix)-1,'/') &&
       !number("CHROMIUM_HEAD_KEY_CODE",1,KEY_MAX,&input->scan_code)) {
        input->scan_watch_fd=inotify_init1(IN_CLOEXEC|IN_NONBLOCK);
        if(input->scan_watch_fd>=0) {
            if(inotify_add_watch(input->scan_watch_fd,directory,IN_MOVED_TO|IN_DELETE|IN_CLOSE_WRITE)>=0)
                input->scan_watcher=wl_event_loop_add_fd(loop,input->scan_watch_fd,WL_EVENT_READABLE,scan_policy_changed,input);
            if(input->scan_watcher)input->scan_path=head;
            else {close(input->scan_watch_fd);input->scan_watch_fd=-1;}
        }
    }
    weston_log("Pen configured touch: device=%s slots=%d panel=%dx%d rotation=%d crop=%d..%d,%d..%d; foreground focus lease required\n",
        path, config.slots, config.width, config.height, config.rotation,
        config.xmin, config.xmax, config.ymin, config.ymax);
    *result = input;
    char *evidence_path=NULL;
    if(asprintf(&evidence_path,"%s/launch-input.v1",directory)>=0){
        input->evidence=pen_launch_map(evidence_path);
        free(evidence_path);
        if(input->evidence){
            struct pen_launch_input *p=input->evidence;
            __atomic_store_n(&p->panel_width,config.width,__ATOMIC_RELAXED);
            __atomic_store_n(&p->panel_height,config.height,__ATOMIC_RELAXED);
            __atomic_store_n(&p->drm_width,(int)kms->mode.hdisplay,__ATOMIC_RELAXED);
            __atomic_store_n(&p->drm_height,(int)kms->mode.vdisplay,__ATOMIC_RELAXED);
            __atomic_store_n(&p->output_rotation,input->output_rotation,__ATOMIC_RELAXED);
            __atomic_store_n(&p->touch_rotation,config.rotation,__ATOMIC_RELAXED);
            __atomic_store_n(&p->output_x,kms->x,__ATOMIC_RELAXED);
            __atomic_store_n(&p->output_y,kms->y,__ATOMIC_RELAXED);
            __atomic_fetch_add(&p->counts[PEN_SEAT_READY],1,__ATOMIC_RELEASE);
        }
    }
    return 0;
fail_seat:
    weston_seat_release(&input->seat);
fail:
    if (input->fd >= 0) close(input->fd);
    pen_visibility_destroy(input->visibility);
    pen_gesture_destroy(input->gesture);
    pen_admission_destroy(input->admission);
    pen_system_edge_destroy(input->edge);
    free(input->lease_path); free(input->device_path); free(input->scene_path); free(input->gate); free(input);
    return -1;
}

void pen_input_destroy(struct pen_input *input)
{
    if (!input) return;
    revoke_input(input);
    if(input->scan_watcher)wl_event_source_remove(input->scan_watcher);
    if(input->scan_watch_fd>=0 && input->scan_path)close(input->scan_watch_fd);
    if(input->evidence)munmap(input->evidence,sizeof(*input->evidence));
    if (input->reader) wl_event_source_remove(input->reader);
    if (input->timer) wl_event_source_remove(input->timer);
    if (input->gesture_timer) wl_event_source_remove(input->gesture_timer);
    remove_visibility_reader(input);
    if(input->visibility_timer)wl_event_source_remove(input->visibility_timer);
    if(input->visibility_waiting)release_permission(input);
    weston_touch_device_destroy(input->device);
    weston_seat_release(&input->seat);
    if (input->fd >= 0) close(input->fd);
    pen_visibility_destroy(input->visibility);
    pen_gesture_destroy(input->gesture);
    pen_admission_destroy(input->admission);
    pen_system_edge_destroy(input->edge);
    free(input->trace);
    free(input->lease_path); free(input->device_path); free(input->scene_path); free(input->gate); free(input);
}

bool pen_input_trace_start(struct pen_input *input, uint64_t now)
{
    if (!input) return true;
    if(input->visibility_waiting)return false; /* Do not start halfway through a profiled job. */
    if (!input->trace) input->trace = calloc(1, sizeof(*input->trace));
    if (!input->trace) return false;
    memset(&input->visibility_sum, 0, sizeof(input->visibility_sum));
    memset(input->visibility_max, 0, sizeof(input->visibility_max));
    memset(input->visibility_states, 0, sizeof(input->visibility_states));
    input->visibility_samples = input->visibility_fault_samples = input->visibility_copy_results = 0;
    pen_gate_trace_start(input->trace, now);
    return true;
}
void pen_input_trace_stop(struct pen_input *input, uint64_t now)
{
    if (!input || !input->trace || !input->trace->active) return;
    struct pen_gate_trace *trace = input->trace;
    pen_gate_trace_stop(trace, now);
    pen_alpha_trace_dump(&trace->alpha,weston_log);
    /* Export only after the measured window; no per-check file IO. */
    weston_log("Pen gate trace meta: {\"version\":1,\"started_ns\":%llu,\"stopped_ns\":%llu,\"count\":%u,\"dropped\":%u,\"clock_errors\":%u,\"idle_skips\":%u}\n",
        (unsigned long long)trace->started_ns, (unsigned long long)trace->stopped_ns,
        trace->count, trace->dropped, trace->clock_errors, trace->idle_skips);
    for (uint32_t i = 0; i < trace->count; ++i) {
        const struct pen_gate_timing *row = &trace->records[i];
        weston_log("Pen gate trace row: {\"trace_ns\":%llu,\"index\":%u,\"begin_ns\":%llu,\"end_ns\":%llu,\"visibility_ns\":%llu,\"source\":%u,\"state\":%u,\"allowed\":%u}\n",
            (unsigned long long)trace->started_ns, i, (unsigned long long)row->begin_ns,
            (unsigned long long)row->end_ns, (unsigned long long)row->visibility_ns,
            row->source, row->state, row->allowed);
    }
    weston_log("Pen visibility cost meta: {\"version\":1,\"trace_ns\":%llu,\"samples\":%u,\"states\":[%u,%u,%u,%u,%u],\"clock_errors\":%u,\"fault_samples\":%u,\"minor_faults\":%llu,\"major_faults\":%llu,\"copy_results\":%u}\n",
        (unsigned long long)trace->started_ns, input->visibility_samples,
        input->visibility_states[0], input->visibility_states[1], input->visibility_states[2],
        input->visibility_states[3], input->visibility_states[4], input->visibility_sum.clock_errors,
        input->visibility_fault_samples, (unsigned long long)input->visibility_sum.minor_faults,
        (unsigned long long)input->visibility_sum.major_faults,input->visibility_copy_results);
    for (unsigned i = 0; i < PEN_VIS_COST_COUNT; ++i)
        weston_log("Pen visibility cost row: {\"trace_ns\":%llu,\"phase\":%u,\"total_us\":%llu,\"max_us\":%llu}\n",
            (unsigned long long)trace->started_ns, i, (unsigned long long)input->visibility_sum.cost_us[i],
            (unsigned long long)input->visibility_max[i]);
}
