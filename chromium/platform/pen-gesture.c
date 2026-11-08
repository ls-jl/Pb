/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#include "pen-gesture.h"
#include "browser-touch-gesture.h"
#include <string.h>
#include <limits.h>

#define MAX_REPLAY_FRAMES 514
struct replay { BrowserTouchFrame frame; int64_t due; };
struct pen_gesture {
    BrowserToolbarGesture *core;
    BrowserTouchFrame raw, delivered;
    GQueue replay;
    int64_t replay_origin, replay_start;
    pen_touch_emit emit;
    pen_toolbar_toggle toggle;
    void *data;
    int wire[BROWSER_TOUCH_MAX_CONTACTS], next_wire;
};
static struct timespec timestamp(int64_t us) { return (struct timespec){us / 1000000, (us % 1000000) * 1000}; }
static int64_t micros(const struct timespec *time) { return (int64_t)time->tv_sec * 1000000 + time->tv_nsec / 1000; }
static const BrowserTouchContact *active(const BrowserTouchFrame *frame, int id) {
    for (int i=0;i<BROWSER_TOUCH_MAX_CONTACTS;++i) if (frame->contacts[i].active && frame->contacts[i].tracking_id==id) return &frame->contacts[i];
    return NULL;
}
static void dispatch(struct pen_gesture *g, const BrowserTouchFrame *frame, int64_t at) {
    struct timespec time=timestamp(at); bool changed=false;
    int wire[BROWSER_TOUCH_MAX_CONTACTS]={0};
    for (int i=0;i<BROWSER_TOUCH_MAX_CONTACTS;++i) {
        const BrowserTouchContact *old=&g->delivered.contacts[i];
        if (old->active && !active(frame,old->tracking_id)) {
            const BrowserTouchContact *end=old;
            for(int j=0;j<BROWSER_TOUCH_MAX_CONTACTS;++j)
                if(frame->contacts[j].just_up && frame->contacts[j].tracking_id==old->tracking_id)
                    end=&frame->contacts[j];
            // wl_touch.up carries no coordinates. Preserve a final movement
            // bundled with lift before the contact disappears from the frame.
            if(end->x!=old->x || end->y!=old->y) {
                int id=old->tracking_id;
                g->emit(g->data,PEN_TOUCH_MOVE,g->wire[i],end->x,end->y,&time);
                if(!old->active || old->tracking_id!=id)return;
            }
            g->emit(g->data,PEN_TOUCH_UP,g->wire[i],end->x,end->y,&time);changed=true;
        }
    }
    for (int i=0;i<BROWSER_TOUCH_MAX_CONTACTS;++i) {
        const BrowserTouchContact *point=&frame->contacts[i];
        if (!point->active) continue;
        const BrowserTouchContact *old=active(&g->delivered,point->tracking_id);
        if(old)wire[i]=g->wire[old-g->delivered.contacts];
        else {
            if(g->next_wire==INT_MAX) {g->emit(g->data,PEN_TOUCH_CANCEL,0,0,0,&time);memset(&g->delivered,0,sizeof(g->delivered));g->next_wire=0;return;}
            wire[i]=++g->next_wire;
        }
        if (!old || old->x!=point->x || old->y!=point->y) {
            g->emit(g->data,old?PEN_TOUCH_MOVE:PEN_TOUCH_DOWN,wire[i],point->x,point->y,&time);changed=true;
        }
    }
    g->delivered=*frame;
    memcpy(g->wire,wire,sizeof(wire));
    if(changed)g->emit(g->data,PEN_TOUCH_FRAME,0,0,0,&time);
}
static void cancel_delivery(struct pen_gesture *g,const struct timespec *time) {
    bool held=false;
    for(int i=0;i<BROWSER_TOUCH_MAX_CONTACTS;++i)held|=g->delivered.contacts[i].active;
    if(held)g->emit(g->data,PEN_TOUCH_CANCEL,0,0,0,time);
    memset(&g->delivered,0,sizeof(g->delivered));
}
void pen_gesture_cancel(struct pen_gesture *g,const struct timespec *time) {
    if(!g)return;
    cancel_delivery(g,time);
    browser_toolbar_gesture_reset(g->core);
    g_queue_clear_full(&g->replay,g_free);
    memset(&g->raw,0,sizeof(g->raw));
}
static void queue_frame(const BrowserTouchFrame *frame,gpointer data) {
    struct pen_gesture *g=data;
    if(g->replay.length>=MAX_REPLAY_FRAMES)return;
    struct replay *item=g_new(struct replay,1);
    item->frame=*frame;
    item->due=g->replay_start+MAX((int64_t)0,frame->monotonic_us-g->replay_origin);
    g_queue_push_tail(&g->replay,item);
}
static void action(struct pen_gesture *g,BrowserToolbarGestureAction value,const BrowserTouchFrame *frame,int64_t now) {
    struct timespec time=timestamp(now);
    switch(value) {
    case BROWSER_TOOLBAR_GESTURE_PASS:
    case BROWSER_TOOLBAR_GESTURE_SPECULATIVE_PASS: if(frame)dispatch(g,frame,now);break;
    case BROWSER_TOOLBAR_GESTURE_CANCEL_BUFFER: cancel_delivery(g,&time);break;
    case BROWSER_TOOLBAR_GESTURE_BUFFER: break;
    case BROWSER_TOOLBAR_GESTURE_REPLAY:
        g->replay_start=now;
        // The core callback is chronological. Establish origin from its first
        // buffered frame, not from failure time (which would compress replay).
        g->replay_origin=-1;
        break;
    case BROWSER_TOOLBAR_GESTURE_TOGGLE:
        cancel_delivery(g,&time);browser_toolbar_gesture_reset(g->core);
        g->toggle(g->data,&time);break;
    }
}
static void replay_copy(const BrowserTouchFrame *frame,gpointer data) {
    struct pen_gesture *g=data;
    if(g->replay_origin<0)g->replay_origin=frame->monotonic_us;
    queue_frame(frame,g);
}
static void process_action(struct pen_gesture *g,BrowserToolbarGestureAction value,const BrowserTouchFrame *frame,int64_t now) {
    action(g,value,frame,now);
    if(value==BROWSER_TOOLBAR_GESTURE_REPLAY) {
        browser_toolbar_gesture_replay(g->core,replay_copy,g);
        // The core may fail before appending on buffer overflow. Preserve the
        // triggering frame too; duplicate snapshots emit no duplicate events.
        if(frame)queue_frame(frame,g);
    }
}
struct pen_gesture *pen_gesture_create(pen_touch_emit emit,pen_toolbar_toggle toggle,void *data) {
    if(!emit || !toggle)return NULL;
    struct pen_gesture *g=g_new0(struct pen_gesture,1);
    g->core=browser_toolbar_gesture_new(NULL);g->emit=emit;g->toggle=toggle;g->data=data;
    g_queue_init(&g->replay);return g;
}
void pen_gesture_destroy(struct pen_gesture *g) {
    if(!g)return;
    browser_toolbar_gesture_free(g->core);g_queue_clear_full(&g->replay,g_free);g_free(g);
}
int64_t pen_gesture_tick_at(struct pen_gesture *g,int64_t horizon,int64_t now,bool enabled) {
    if(!g)return 0;
    if(!enabled && browser_toolbar_gesture_buffered_count(g->core)) {
        BrowserTouchFrame frame=g->raw;frame.monotonic_us=horizon;
        process_action(g,browser_toolbar_gesture_handle(g->core,&frame,FALSE),NULL,now);
    }
    process_action(g,browser_toolbar_gesture_expire(g->core,horizon),NULL,now);
    while(!g_queue_is_empty(&g->replay)) {
        struct replay *item=g_queue_peek_head(&g->replay);
        if(item->due>now)return item->due;
        dispatch(g,&item->frame,item->due);g_free(g_queue_pop_head(&g->replay));
    }
    return browser_toolbar_gesture_deadline_us(g->core);
}
int64_t pen_gesture_tick(struct pen_gesture *g,int64_t now,bool enabled) {
    return pen_gesture_tick_at(g,now,now,enabled);
}
void pen_gesture_feed_at(struct pen_gesture *g,enum pen_touch_event event,int id,double x,double y,
    const struct timespec *source,const struct timespec *time,bool enabled) {
    if(!g)return;
    int64_t physical=micros(source),now=micros(time);
    if(event==PEN_TOUCH_CANCEL) {pen_gesture_cancel(g,time);return;}
    if(event==PEN_TOUCH_FRAME) {
        pen_gesture_tick_at(g,physical,now,enabled);
        g->raw.monotonic_us=physical;g->raw.event_time_ms=physical/1000;
        if(!g_queue_is_empty(&g->replay)) {
            if(g->replay.length==MAX_REPLAY_FRAMES) {pen_gesture_cancel(g,time);return;}
            queue_frame(&g->raw,g);
        } else process_action(g,browser_toolbar_gesture_handle(g->core,&g->raw,enabled),&g->raw,now);
        for(int i=0;i<BROWSER_TOUCH_MAX_CONTACTS;++i) {
            g->raw.contacts[i].just_down=false;g->raw.contacts[i].just_up=false;
        }
        pen_gesture_tick_at(g,physical,now,enabled);return;
    }
    BrowserTouchContact *point=NULL;
    for(int i=0;i<BROWSER_TOUCH_MAX_CONTACTS;++i)if(g->raw.contacts[i].active && g->raw.contacts[i].tracking_id==id)point=&g->raw.contacts[i];
    if(!point && event==PEN_TOUCH_DOWN) {
        for(int i=0;i<BROWSER_TOUCH_MAX_CONTACTS;++i)if(!g->raw.contacts[i].active && !g->raw.contacts[i].just_up) {point=&g->raw.contacts[i];break;}
        if(!point) {pen_gesture_feed_at(g,PEN_TOUCH_FRAME,0,0,0,source,time,enabled);
            for(int i=0;i<BROWSER_TOUCH_MAX_CONTACTS;++i)if(!g->raw.contacts[i].active) {point=&g->raw.contacts[i];break;}}
        if(point) {*point=(BrowserTouchContact){.tracking_id=id,.active=true,.just_down=true};}
    }
    if(!point)return;
    point->x=x;point->y=y;
    if(event==PEN_TOUCH_UP) {point->active=false;point->just_up=true;}
}
void pen_gesture_feed(struct pen_gesture *g,enum pen_touch_event event,int id,double x,double y,const struct timespec *time,bool enabled) {
    pen_gesture_feed_at(g,event,id,x,y,time,time,enabled);
}
