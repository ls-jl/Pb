/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#include "../platform/pen-gesture.h"
#include <assert.h>
#include <stdio.h>
struct event {enum pen_touch_event kind;int id;int64_t time;} events[2048];
static unsigned count,toggles;
static void receive(void *data,enum pen_touch_event kind,int id,double x,double y,const struct timespec *time) {
    (void)data;(void)x;(void)y;assert(count<2048);
    events[count++]=(struct event){kind,id,(int64_t)time->tv_sec*1000000+time->tv_nsec/1000};
}
static void toggle(void *data,const struct timespec *time) {(void)data;(void)time;++toggles;}
static void feed(struct pen_gesture *g,enum pen_touch_event kind,int id,double x,double y,int64_t time,bool enabled) {
    struct timespec stamp={time/1000000,(time%1000000)*1000};pen_gesture_feed(g,kind,id,x,y,&stamp,enabled);
}
static void frame(struct pen_gesture *g,int64_t time,bool enabled) {feed(g,PEN_TOUCH_FRAME,0,0,0,time,enabled);}
static unsigned number(enum pen_touch_event kind) {unsigned result=0;for(unsigned i=0;i<count;++i)result+=events[i].kind==kind;return result;}
static void pair(struct pen_gesture *g,int first,int second,int64_t time) {
    feed(g,PEN_TOUCH_DOWN,first,300,120,time,true);feed(g,PEN_TOUCH_DOWN,second,360,120,time,true);frame(g,time,true);
    feed(g,PEN_TOUCH_UP,first,300,120,time+100000,true);feed(g,PEN_TOUCH_UP,second,360,120,time+100000,true);frame(g,time+100000,true);
}
int main(void) {
    struct pen_gesture *g=pen_gesture_create(receive,toggle,NULL);assert(g);
    pair(g,1,2,1000000);pair(g,3,4,1400000);pair(g,5,6,1800000);
    pen_gesture_tick(g,2399999,true);assert(!toggles && !count);
    pen_gesture_tick(g,2400000,true);assert(toggles==1 && !count);
    // A normal single tap has no pair-window delay.
    feed(g,PEN_TOUCH_DOWN,7,100,100,2500000,true);frame(g,2500000,true);
    assert(number(PEN_TOUCH_DOWN)==1 && events[0].time==2500000);
    feed(g,PEN_TOUCH_UP,7,100,100,2550000,true);frame(g,2550000,true);assert(number(PEN_TOUCH_UP)==1);
    pen_gesture_destroy(g);count=toggles=0;g=pen_gesture_create(receive,toggle,NULL);
    // Failed drag replays original relative timing, not a burst at failure.
    feed(g,PEN_TOUCH_DOWN,1,300,120,1000000,true);feed(g,PEN_TOUCH_DOWN,2,360,120,1000000,true);frame(g,1000000,true);
    feed(g,PEN_TOUCH_MOVE,1,350,120,1050000,true);frame(g,1050000,true);
    assert(number(PEN_TOUCH_DOWN)==2 && !number(PEN_TOUCH_MOVE));
    feed(g,PEN_TOUCH_UP,1,350,120,1060000,true);feed(g,PEN_TOUCH_UP,2,360,120,1060000,true);frame(g,1060000,true);
    pen_gesture_tick(g,1099999,true);assert(!number(PEN_TOUCH_MOVE) && !number(PEN_TOUCH_UP));
    pen_gesture_tick(g,1100000,true);assert(number(PEN_TOUCH_MOVE)==1);
    pen_gesture_tick(g,1110000,true);assert(number(PEN_TOUCH_UP)==2);
    assert(!toggles);
    pen_gesture_destroy(g);count=toggles=0;g=pen_gesture_create(receive,toggle,NULL);
    // Staggered pair cancels speculative DOWN; successful gesture never UP-clicks it.
    feed(g,PEN_TOUCH_DOWN,1,300,120,1000000,true);frame(g,1000000,true);
    feed(g,PEN_TOUCH_DOWN,2,360,120,1050000,true);frame(g,1050000,true);
    assert(number(PEN_TOUCH_CANCEL)==1);
    feed(g,PEN_TOUCH_UP,1,300,120,1100000,true);feed(g,PEN_TOUCH_UP,2,360,120,1100000,true);frame(g,1100000,true);
    pair(g,3,4,1400000);pair(g,5,6,1800000);pen_gesture_tick(g,2400000,true);
    assert(toggles==1 && number(PEN_TOUCH_UP)==0);
    pen_gesture_destroy(g);count=toggles=0;g=pen_gesture_create(receive,toggle,NULL);
    pair(g,1,2,1000000);pair(g,3,4,1400000);pair(g,5,6,1800000);
    feed(g,PEN_TOUCH_CANCEL,0,0,0,2000000,true);pen_gesture_tick(g,2500000,true);assert(!toggles && !count);
    // Disabled mode immediately preserves both contacts.
    feed(g,PEN_TOUCH_DOWN,7,300,120,2600000,false);feed(g,PEN_TOUCH_DOWN,8,360,120,2600000,false);frame(g,2600000,false);
    assert(number(PEN_TOUCH_DOWN)==2);
    pen_gesture_destroy(g);
    puts("Production gesture bridge: quiet acceptance, speculative cancel, relative replay, visibility reset and disabled passthrough passed");
}
