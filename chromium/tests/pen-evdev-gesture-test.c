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
 * Real decoder -> gesture core, no modeled recognition or fake clock reads.
 */
#include "../platform/pen-evdev.h"
#include "../platform/pen-gesture.h"
#include <assert.h>
#include <limits.h>
#include <math.h>
#include <stdio.h>

struct record { enum pen_touch_event event;int id;double x,y; };
struct state { struct pen_evdev decoder;struct pen_gesture *gesture;unsigned toggles,cancels,downs,count,backs;
    struct record records[32]; };
static void delivered(void *data,enum pen_touch_event event,int id,double x,double y,const struct timespec *time)
{
    (void)time;
    struct state *s=data;
    assert(s->count<32);s->records[s->count++]=(struct record){event,id,x,y};
    s->cancels+=event==PEN_TOUCH_CANCEL;s->downs+=event==PEN_TOUCH_DOWN;
}
static void toggle(void *data,const struct timespec *time)
{ (void)time;++((struct state *)data)->toggles; }
static void back(void *data,double x,double y,const struct timespec *time)
{ (void)time;assert(x<10 && y>70 && y<95);++((struct state *)data)->backs; }
static void decoded(void *data,enum pen_touch_event event,int id,double x,double y,const struct timespec *time)
{ struct state *s=data;pen_gesture_feed(s->gesture,event,id,x,y,time,true); }
static bool feed(struct state *s,int type,int code,int value,int64_t us)
{
    struct input_event event={.type=type,.code=code,.value=value,
        .time={.tv_sec=us/1000000,.tv_usec=us%1000000}};
    return pen_evdev_feed(&s->decoder,&event,true);
}
static void point(struct state *s,int slot,int tracking,int x,int64_t us)
{
    feed(s,EV_ABS,ABS_MT_SLOT,slot,us);feed(s,EV_ABS,ABS_MT_TRACKING_ID,tracking,us);
    feed(s,EV_ABS,ABS_MT_POSITION_X,x,us);feed(s,EV_ABS,ABS_MT_POSITION_Y,120,us);
}
static void pair(struct state *s,int id,int64_t us)
{
    point(s,0,id,300,us);point(s,1,id+1,360,us);feed(s,EV_SYN,SYN_REPORT,0,us);
    point(s,0,-1,300,us+100000);point(s,1,-1,360,us+100000);feed(s,EV_SYN,SYN_REPORT,0,us+100000);
}
static void init(struct state *s)
{
    *s=(struct state){0};s->gesture=pen_gesture_create(delivered,toggle,s);assert(s->gesture);
    struct pen_touch_config config={.slots=5,.width=960,.height=266,.rotation=0,
        .xmin=0,.xmax=959,.ymin=0,.ymax=265};
    assert(pen_evdev_init(&s->decoder,&config,decoded,s));s->decoder.monotonic=true;
}
static bool safe_point(void *data,double x,double y)
{ (void)data;(void)y;return x<600; }
static void logical_point(struct state *s,int x,int y,int tracking,int64_t us)
{
    const struct pen_touch_config *c=&s->decoder.config;
    double rx=(double)x/(c->width-1),ry=(double)y/(c->height-1);
    double tx=rx,ty=ry;
    switch(c->rotation) {
    case 90:tx=1-ry;ty=rx;break;
    case 180:tx=1-rx;ty=1-ry;break;
    case 270:tx=ry;ty=1-rx;break;
    }
    feed(s,EV_ABS,ABS_MT_SLOT,0,us);
    feed(s,EV_ABS,ABS_MT_POSITION_X,lround(tx*c->xmax),us);
    feed(s,EV_ABS,ABS_MT_POSITION_Y,lround(ty*c->ymax),us);
    feed(s,EV_ABS,ABS_MT_TRACKING_ID,tracking,us);
    feed(s,EV_SYN,SYN_REPORT,0,us);
}
int main(void)
{
    // A controller can report its last movement in the same packet as lift.
    // Coordinates after TRACKING_ID=-1 are noise, not that contact's endpoint.
    struct state fast;init(&fast);
    point(&fast,0,1,300,1000000);feed(&fast,EV_SYN,SYN_REPORT,0,1000000);
    feed(&fast,EV_ABS,ABS_MT_POSITION_X,500,1050000);
    feed(&fast,EV_ABS,ABS_MT_TRACKING_ID,-1,1050000);
    feed(&fast,EV_ABS,ABS_MT_POSITION_X,700,1050000);
    feed(&fast,EV_SYN,SYN_REPORT,0,1050000);
    assert(fast.count==5 && fast.records[2].event==PEN_TOUCH_MOVE);
    assert(fast.records[2].x==500 && fast.records[3].event==PEN_TOUCH_UP && fast.records[3].x==500);
    assert(fast.records[2].id==fast.records[0].id && fast.records[3].id==fast.records[0].id);
    pen_gesture_destroy(fast.gesture);

    // The gesture adapter must also retain endpoints supplied by other seats.
    init(&fast);struct timespec down={1,0},up={1,50000000};
    pen_gesture_feed(fast.gesture,PEN_TOUCH_DOWN,1,300,120,&down,false);
    pen_gesture_feed(fast.gesture,PEN_TOUCH_FRAME,0,0,0,&down,false);
    pen_gesture_feed(fast.gesture,PEN_TOUCH_UP,1,500,120,&up,false);
    pen_gesture_feed(fast.gesture,PEN_TOUCH_FRAME,0,0,0,&up,false);
    assert(fast.count==5 && fast.records[2].event==PEN_TOUCH_MOVE && fast.records[2].x==500);
    assert(fast.records[3].event==PEN_TOUCH_UP && fast.records[3].x==500);
    pen_gesture_destroy(fast.gesture);

    // Replacing the slot in that packet cannot use the next finger's position.
    init(&fast);
    point(&fast,0,1,300,1000000);feed(&fast,EV_SYN,SYN_REPORT,0,1000000);
    feed(&fast,EV_ABS,ABS_MT_POSITION_X,500,1050000);
    point(&fast,0,2,700,1050000);feed(&fast,EV_SYN,SYN_REPORT,0,1050000);
    assert(fast.count==6 && fast.records[2].event==PEN_TOUCH_MOVE && fast.records[2].x==500);
    assert(fast.records[3].event==PEN_TOUCH_UP && fast.records[3].x==500);
    assert(fast.records[4].event==PEN_TOUCH_DOWN && fast.records[4].x==700);
    assert(fast.records[4].id!=fast.records[0].id);
    pen_gesture_destroy(fast.gesture);

    // Final motion remains subject to the same host-region authority filter.
    init(&fast);fast.decoder.filter=safe_point;
    point(&fast,0,1,300,1000000);feed(&fast,EV_SYN,SYN_REPORT,0,1000000);
    feed(&fast,EV_ABS,ABS_MT_POSITION_X,700,1050000);
    feed(&fast,EV_ABS,ABS_MT_TRACKING_ID,-1,1050000);feed(&fast,EV_SYN,SYN_REPORT,0,1050000);
    assert(fast.count==3 && fast.records[2].event==PEN_TOUCH_CANCEL);
    pen_gesture_destroy(fast.gesture);

    // Rotation and the packet split must not change the final page position.
    for(int rotation=0;rotation<360;rotation+=90) {
        struct state split;init(&split);split.decoder.config.rotation=rotation;
        point(&split,0,1,300,1000000);feed(&split,EV_SYN,SYN_REPORT,0,1000000);
        feed(&split,EV_ABS,ABS_MT_POSITION_X,500,1040000);feed(&split,EV_SYN,SYN_REPORT,0,1040000);
        assert(split.records[2].event==PEN_TOUCH_MOVE);
        init(&fast);fast.decoder.config.rotation=rotation;
        point(&fast,0,1,300,1000000);feed(&fast,EV_SYN,SYN_REPORT,0,1000000);
        feed(&fast,EV_ABS,ABS_MT_POSITION_X,500,1050000);
        feed(&fast,EV_ABS,ABS_MT_TRACKING_ID,-1,1050000);feed(&fast,EV_SYN,SYN_REPORT,0,1050000);
        assert(fast.records[2].event==PEN_TOUCH_MOVE);
        assert(fabs(fast.records[2].x-split.records[2].x)<.0001 &&
               fabs(fast.records[2].y-split.records[2].y)<.0001);
        pen_gesture_destroy(fast.gesture);pen_gesture_destroy(split.gesture);

        for(int portrait=0;portrait<2;++portrait) {
            init(&fast);
            fast.decoder.config.rotation=rotation;
            if(portrait) {fast.decoder.config.width=266;fast.decoder.config.height=960;}
            pen_gesture_set_back_handler(fast.gesture,back);
            pen_gesture_back_policy(fast.gesture,266,true);
            logical_point(&fast,4,80,1,1000000);
            assert(!fast.count && !fast.backs);
            logical_point(&fast,105,83,-1,1080000);
            assert(fast.backs==1 && !fast.count);
            pen_gesture_destroy(fast.gesture);
        }
    }

    for(unsigned fault=0;fault<4;++fault) {
        struct state s;init(&s);
        pair(&s,1,1000000);pair(&s,3,1400000);pair(&s,5,1800000);
        assert(!s.downs && !s.toggles && !s.cancels);
        if(fault==1) {
            assert(!feed(&s,EV_SYN,SYN_DROPPED,0,2000000));
            assert(feed(&s,EV_SYN,SYN_REPORT,0,2010000));
            int tracking[5]={-1,-1,-1,-1,-1},x[5]={0},y[5]={0};
            pen_evdev_seed(&s.decoder,tracking,x,y);
        } else if(fault==2)feed(&s,EV_ABS,ABS_MT_SLOT,99,2000000);
        else if(fault==3) {
            s.decoder.next_contact=INT_MAX;
            point(&s,0,9,300,2000000);feed(&s,EV_SYN,SYN_REPORT,0,2000000);
        } else {
            // Inactive coordinate noise and empty reports do not interrupt quiet.
            feed(&s,EV_ABS,ABS_MT_POSITION_X,301,2000000);feed(&s,EV_SYN,SYN_REPORT,0,2000000);
        }
        pen_gesture_tick(s.gesture,2500000,true);
        assert(s.toggles==(fault==0));
        assert(!s.downs && !s.cancels);
        pen_gesture_destroy(s.gesture);
    }
    struct state s;init(&s);
    point(&s,0,1,300,1000000);feed(&s,EV_SYN,SYN_REPORT,0,1000000);
    assert(s.downs==1);
    feed(&s,EV_SYN,SYN_DROPPED,0,1050000);
    assert(s.cancels==1 && !s.toggles);
    pen_gesture_destroy(s.gesture);
    puts("Production evdev/gesture: final motion, replacement, rotation, authority, gaps and quiet passed");
}
