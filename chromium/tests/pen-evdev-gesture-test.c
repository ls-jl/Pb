/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
 * Real decoder -> gesture core, no modeled recognition or fake clock reads.
 */
#include "../platform/pen-evdev.h"
#include "../platform/pen-gesture.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>

struct state { struct pen_evdev decoder;struct pen_gesture *gesture;unsigned toggles,cancels,downs; };
static void delivered(void *data,enum pen_touch_event event,int id,double x,double y,const struct timespec *time)
{
    (void)id;(void)x;(void)y;(void)time;
    struct state *s=data;
    s->cancels+=event==PEN_TOUCH_CANCEL;s->downs+=event==PEN_TOUCH_DOWN;
}
static void toggle(void *data,const struct timespec *time)
{ (void)time;++((struct state *)data)->toggles; }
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
int main(void)
{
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
    puts("Production evdev/gesture: dropped stream, bad slot and ID wrap invalidate quiet; inactive noise stays harmless");
}
