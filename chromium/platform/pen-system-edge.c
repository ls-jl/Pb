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
#include "pen-system-edge.h"
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

enum mode { PASS, HOLD, DROP, VERIFY_TAP, REPLAY_TAP };
struct pen_system_edge {
    pen_touch_emit emit;
    pen_edge_classify classify;
    pen_edge_clock clock;
    void *data;
    enum mode mode;
    int contacts[PEN_TOUCH_SLOTS], count, id;
    double x, y, last_x, last_y;
    double slop_squared;
    int64_t source_down, started, barrier, duration, release_at;
    uint64_t generation;
};
static int64_t micros(const struct timespec *time)
{ return (int64_t)time->tv_sec * 1000000 + time->tv_nsec / 1000; }
static void cancel_delivery(struct pen_system_edge *edge, const struct timespec *time)
{ edge->emit(edge->data, PEN_TOUCH_CANCEL, 0, 0, 0, time); }
struct pen_system_edge *pen_system_edge_create(pen_touch_emit emit, pen_edge_classify classify,
                                               pen_edge_clock clock, void *data)
{
    if (!emit || !classify || !clock) return NULL;
    struct pen_system_edge *edge = calloc(1, sizeof(*edge));
    if (edge) { edge->emit=emit; edge->classify=classify; edge->clock=clock; edge->data=data; }
    return edge;
}
void pen_system_edge_destroy(struct pen_system_edge *edge) { free(edge); }
void pen_system_edge_cancel(struct pen_system_edge *edge, const struct timespec *time)
{
    if (!edge) return;
    edge->mode=PASS; edge->count=0;
    ++edge->generation;
    cancel_delivery(edge, time);
}
void pen_system_edge_feed(struct pen_system_edge *edge, enum pen_touch_event event, int id,
                           double x, double y, const struct timespec *time)
{
    if (!edge) return;
    if (event==PEN_TOUCH_CANCEL) { pen_system_edge_cancel(edge,time); return; }
    if (event==PEN_TOUCH_FRAME) {
        if (edge->mode==PASS) edge->emit(edge->data,event,id,x,y,time);
        return;
    }
    const int64_t now=edge->clock(edge->data);
    if (now<=0) { pen_system_edge_cancel(edge,time); edge->mode=DROP; return; }
    if (event==PEN_TOUCH_DOWN) {
        if (edge->mode==VERIFY_TAP || edge->mode==REPLAY_TAP) {
            edge->mode=PASS; ++edge->generation; cancel_delivery(edge,time);
        }
        for (int i=0;i<edge->count;++i) if (edge->contacts[i]==id) {
            pen_system_edge_cancel(edge,time); edge->mode=DROP; return;
        }
        if (edge->count==PEN_TOUCH_SLOTS) { pen_system_edge_cancel(edge,time); edge->mode=DROP; return; }
        const int previous=edge->count;
        edge->contacts[edge->count++]=id;
        const enum pen_edge_region region=edge->classify(edge->data,x,y);
        if (edge->mode==DROP) return;
        if (edge->mode==HOLD || region==PEN_EDGE_OPAQUE) {
            edge->mode=DROP; cancel_delivery(edge,time); return;
        }
        if (!previous && region>=PEN_EDGE_SYSTEM) {
            ++edge->generation;
            edge->mode=HOLD; edge->id=id; edge->x=edge->last_x=x; edge->y=edge->last_y=y;
            edge->source_down=micros(time); edge->started=now;
            // The configured bottom detector can activate on a single pixel
            // of motion; only sub-pixel stationary samples qualify there.
            edge->slop_squared=region==PEN_EDGE_SENSITIVE ? .25 : 4;
            // A new physical edge contact also interrupts a toolbar gesture's
            // quiet period. It is not permission to send an early page DOWN.
            cancel_delivery(edge,time); return;
        }
    } else if (event==PEN_TOUCH_MOVE && edge->mode==HOLD) {
        edge->last_x=x; edge->last_y=y;
        const double dx=x-edge->x,dy=y-edge->y;
        if (dx*dx+dy*dy>edge->slop_squared || now-edge->started>=350000) {
            edge->mode=DROP; cancel_delivery(edge,time);
        }
        return;
    } else if (event==PEN_TOUCH_UP) {
        int index=-1;
        for (int i=0;i<edge->count;++i) if (edge->contacts[i]==id) index=i;
        if (index<0) return;
        edge->contacts[index]=edge->contacts[--edge->count];
        if (edge->mode==HOLD) {
            const int64_t duration=micros(time)-edge->source_down;
            const double dx=x-edge->x,dy=y-edge->y;
            if (!edge->count && id==edge->id && duration>=0 && duration<=350000 &&
                now>=edge->started && now-edge->started<=350000 && dx*dx+dy*dy<=edge->slop_squared) {
                edge->last_x=x; edge->last_y=y;
                edge->mode=VERIFY_TAP; edge->barrier=now;edge->duration=duration;
            } else { edge->mode=edge->count ? DROP : PASS; cancel_delivery(edge,time); }
            return;
        }
        if (edge->mode==DROP) { if (!edge->count) edge->mode=PASS; return; }
    }
    if (edge->mode==PASS) edge->emit(edge->data,event,id,x,y,time);
}
int64_t pen_system_edge_tick(struct pen_system_edge *edge, int64_t now, bool allowed, uint64_t observed_us)
{
    if (!edge) return 0;
    struct timespec time={now/1000000,(now%1000000)*1000};
    if (!allowed) { pen_system_edge_cancel(edge,&time); return 0; }
    if (edge->mode==HOLD) {
        if (now<edge->started || now-edge->started>=350000) {
            edge->mode=DROP; cancel_delivery(edge,&time); return 0;
        }
        return edge->started+350000;
    }
    if(edge->mode==REPLAY_TAP) {
        if(now<edge->barrier || !observed_us || observed_us>(uint64_t)now) {
            pen_system_edge_cancel(edge,&time);return 0;
        }
        if(now<edge->release_at)return edge->release_at;
        /* A late callback must not resurrect an old click after a stalled
         * compositor. Cancelling also releases the admitted contact. */
        if(now-edge->release_at>=500000) {pen_system_edge_cancel(edge,&time);return 0;}
        edge->mode=PASS;
        const uint64_t generation=edge->generation;
        edge->emit(edge->data,PEN_TOUCH_UP,edge->id,edge->last_x,edge->last_y,&time);
        if(generation!=edge->generation)return 0;
        edge->emit(edge->data,PEN_TOUCH_FRAME,0,0,0,&time);
        return 0;
    }
    if (edge->mode!=VERIFY_TAP) return 0;
    if (now<edge->barrier || now-edge->barrier>=500000) {
        pen_system_edge_cancel(edge,&time); return 0;
    }
    if (observed_us>(uint64_t)edge->barrier && observed_us<=(uint64_t)now) {
        /* Preserve the physical dwell after authority validation. Compressing
         * DOWN/UP into one tick hides the contact from frame-polled clients.
         * New physical contacts and every authority loss cancel this replay. */
        int64_t dwell=edge->duration>0?edge->duration:1000;
        if(now>INT64_MAX-dwell) {pen_system_edge_cancel(edge,&time);return 0;}
        edge->mode=REPLAY_TAP;edge->barrier=now;edge->release_at=now+dwell;
        const uint64_t generation=edge->generation;
        edge->emit(edge->data,PEN_TOUCH_DOWN,edge->id,edge->x,edge->y,&time);
        if (generation!=edge->generation) return 0;
        edge->emit(edge->data,PEN_TOUCH_FRAME,0,0,0,&time);
        if (generation!=edge->generation) return 0;
        return edge->release_at;
    }
    return now+50000 < edge->barrier+500000 ? now+50000 : edge->barrier+500000;
}
