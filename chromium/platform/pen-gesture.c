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
#include "pen-gesture.h"
#include "browser-touch-gesture.h"
#include "../shared/pen-page-tools-edge.h"
#include <string.h>
#include <limits.h>
#include <math.h>

#define MAX_REPLAY_FRAMES 514
#define BACK_FRAMES 32
#define BACK_DECISION_US 200000
#define BACK_RELEASE_US 750000
enum back_phase { BACK_IDLE, BACK_HOLD, BACK_PASS, BACK_CLAIMED, BACK_DROP };
struct replay { BrowserTouchFrame frame; int64_t due; };
struct pen_gesture {
    BrowserToolbarGesture *core;
    BrowserTouchFrame raw, delivered;
    GQueue replay;
    int64_t replay_origin, replay_start;
    pen_touch_emit emit;
    pen_toolbar_toggle toggle;
    pen_swipe_back back, tools;
    bool back_enabled;
    bool tools_enabled, from_right;
    int panel_width, panel_height, right_inset;
    int back_side, back_id;
    enum back_phase back_phase;
    double back_x, back_y, back_dy;
    int64_t back_start;
    BrowserTouchFrame back_frames[BACK_FRAMES];
    int64_t back_delivery[BACK_FRAMES];
    size_t back_count;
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
    g->back_phase=BACK_IDLE;
    g->back_count=0;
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
static void toolbar_frame(struct pen_gesture *g,const BrowserTouchFrame *frame,int64_t now,bool enabled)
{
    if(!g_queue_is_empty(&g->replay)) {
        if(g->replay.length==MAX_REPLAY_FRAMES) {struct timespec time=timestamp(now);pen_gesture_cancel(g,&time);return;}
        queue_frame(frame,g);
    } else process_action(g,browser_toolbar_gesture_handle(g->core,frame,enabled),frame,now);
}
static void back_passthrough(struct pen_gesture *g,int64_t now,bool enabled)
{
    g->back_phase=BACK_PASS;
    size_t count=g->back_count;
    g->back_count=0;
    // Do not collapse a rejected edge scroll's velocity samples onto rejection
    // time. Preserve the already admitted timeline without another replay wait.
    for(size_t i=0;i<count && g->back_phase==BACK_PASS;++i) {
        if(g->back_delivery[i]>now){struct timespec time=timestamp(now);pen_gesture_cancel(g,&time);return;}
        toolbar_frame(g,&g->back_frames[i],g->back_delivery[i],enabled);
    }
}
static void touch_frame(struct pen_gesture *g,const BrowserTouchFrame *frame,int64_t now,bool enabled)
{
    unsigned contacts=0, starts=0;
    const BrowserTouchContact *first=NULL,*point=NULL;
    for(size_t i=0;i<BROWSER_TOUCH_MAX_CONTACTS;++i) {
        const BrowserTouchContact *p=&frame->contacts[i];
        if(p->active)++contacts;
        if(p->just_down){++starts;first=p;}
        if((p->active || p->just_up) && p->tracking_id==g->back_id)point=p;
    }
    if(g->back_phase==BACK_IDLE && contacts) {
        const int strip=pen_tools_edge_strip(g->back_side);
        const bool left=g->back_enabled && first && first->x<strip;
        const bool right=g->tools_enabled && first && pen_tools_edge_contains(g->panel_width,
            g->panel_height,g->right_inset,first->x,first->y);
        if((left || right) && contacts==1 && starts==1 && first->active &&
            g_queue_is_empty(&g->replay) &&
            !browser_toolbar_gesture_buffered_count(g->core)) {
            g->back_phase=BACK_HOLD;
            g->from_right=right;
            g->back_id=first->tracking_id;
            g->back_x=first->x;g->back_y=first->y;g->back_dy=0;
            g->back_start=frame->monotonic_us;
            point=first;
        } else g->back_phase=BACK_PASS;
    }
    if(g->back_phase==BACK_HOLD || g->back_phase==BACK_CLAIMED) {
        const int64_t age=frame->monotonic_us-g->back_start;
        const double dx=point ? (point->x-g->back_x)*(g->from_right?-1:1) : 0;
        if(point)g->back_dy=MAX(g->back_dy,fabs(point->y-g->back_y));
        const double dy=g->back_dy;
        const int distance=g->from_right?42:CLAMP(g->back_side/6,42,68);
        bool wrong=!(g->from_right?g->tools_enabled:g->back_enabled) || contacts>1 || !point ||
            (starts && first!=point) || age<0 ||
            (contacts==0 && !point->just_up);
        bool far=dx>=distance && dx>=2*dy;
        if(g->back_phase==BACK_HOLD) {
            if(wrong || age>=BACK_DECISION_US || dx<-8 || (dy>12 && dy*1.25>dx) ||
                g->back_count==BACK_FRAMES || (!contacts && !far)) {
                back_passthrough(g,now,enabled);
            } else if(far) {
                g->back_count=0;g->back_phase=BACK_CLAIMED;
            } else {
                g->back_delivery[g->back_count]=now;
                g->back_frames[g->back_count++]=*frame;
                return;
            }
        }
        if(g->back_phase==BACK_CLAIMED) {
            if(wrong || age>BACK_RELEASE_US)g->back_phase=BACK_DROP;
            else if(!contacts && far) {
                struct timespec time=timestamp(now);
                g->back_phase=BACK_IDLE;
                (g->from_right?g->tools:g->back)(g->data,g->back_x,g->back_y,&time);
                return;
            }
        }
    }
    if(g->back_phase==BACK_IDLE || g->back_phase==BACK_PASS)
        toolbar_frame(g,frame,now,enabled);
    if(!contacts)g->back_phase=BACK_IDLE;
}
struct pen_gesture *pen_gesture_create(pen_touch_emit emit,pen_toolbar_toggle toggle,void *data) {
    if(!emit || !toggle)return NULL;
    struct pen_gesture *g=g_new0(struct pen_gesture,1);
    g->core=browser_toolbar_gesture_new(NULL);g->emit=emit;g->toggle=toggle;g->data=data;
    g_queue_init(&g->replay);return g;
}
void pen_gesture_set_back_handler(struct pen_gesture *g,pen_swipe_back back)
{
    if(!g)return;
    g->back=back;
    if(!back)g->back_enabled=false;
}
void pen_gesture_back_policy(struct pen_gesture *g,int short_side,bool enabled)
{
    if(!g)return;
    g->back_side=short_side;
    g->back_enabled=g->back && enabled && short_side>0;
}
void pen_gesture_destroy(struct pen_gesture *g) {
    if(!g)return;
    browser_toolbar_gesture_free(g->core);g_queue_clear_full(&g->replay,g_free);g_free(g);
}
void pen_gesture_set_tools_handler(struct pen_gesture *g,pen_swipe_back tools)
{
    g->tools=tools;
    if (!tools) g->tools_enabled=false;
}
void pen_gesture_tools_policy(struct pen_gesture *g,int width,int height,int right_inset,bool enabled)
{
    g->panel_width=width;
    g->panel_height=height;
    g->right_inset=right_inset;
    g->tools_enabled=g->tools && enabled && width>=120 && height>=120 && right_inset>=0;
}
int64_t pen_gesture_tick_at(struct pen_gesture *g,int64_t horizon,int64_t now,bool enabled) {
    if(!g)return 0;
    int64_t back_deadline=0;
    const bool edge_enabled=g->from_right?g->tools_enabled:g->back_enabled;
    if(g->back_phase==BACK_HOLD) {
        back_deadline=g->back_start+BACK_DECISION_US;
        if(!edge_enabled || horizon>=back_deadline) {
            back_passthrough(g,now,enabled);
            back_deadline=0;
        }
    } else if(g->back_phase==BACK_CLAIMED && !edge_enabled)g->back_phase=BACK_DROP;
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
    int64_t toolbar_deadline=browser_toolbar_gesture_deadline_us(g->core);
    return back_deadline && (!toolbar_deadline || back_deadline<toolbar_deadline) ? back_deadline : toolbar_deadline;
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
        touch_frame(g,&g->raw,now,enabled);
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
