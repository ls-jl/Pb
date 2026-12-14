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
#include "../platform/pen-gesture.h"
#include "../shared/pen-page-tools-edge.h"
#include <assert.h>
#include <stdio.h>
struct event {enum pen_touch_event kind;int id;int64_t time;} events[2048];
static unsigned count,toggles,backs,tools_opened;
static void receive(void *data,enum pen_touch_event kind,int id,double x,double y,const struct timespec *time) {
    (void)data;(void)x;(void)y;assert(count<2048);
    events[count++]=(struct event){kind,id,(int64_t)time->tv_sec*1000000+time->tv_nsec/1000};
}
static void toggle(void *data,const struct timespec *time) {(void)data;(void)time;++toggles;}
static void back(void *data,double x,double y,const struct timespec *time)
{ (void)data;(void)time;assert(x==4 && y==80);++backs; }
static void tools(void *data,double x,double y,const struct timespec *time)
{ (void)data;(void)x;(void)y;(void)time;++tools_opened; }
static void feed(struct pen_gesture *g,enum pen_touch_event kind,int id,double x,double y,int64_t time,bool enabled) {
    struct timespec stamp={time/1000000,(time%1000000)*1000};pen_gesture_feed(g,kind,id,x,y,&stamp,enabled);
}
static void frame(struct pen_gesture *g,int64_t time,bool enabled) {feed(g,PEN_TOUCH_FRAME,0,0,0,time,enabled);}
static unsigned number(enum pen_touch_event kind) {unsigned result=0;for(unsigned i=0;i<count;++i)result+=events[i].kind==kind;return result;}
static void pair(struct pen_gesture *g,int first,int second,int64_t time) {
    feed(g,PEN_TOUCH_DOWN,first,300,120,time,true);feed(g,PEN_TOUCH_DOWN,second,360,120,time,true);frame(g,time,true);
    feed(g,PEN_TOUCH_UP,first,300,120,time+100000,true);feed(g,PEN_TOUCH_UP,second,360,120,time+100000,true);frame(g,time+100000,true);
}
static void edge_back_cases(void)
{
    for(int scenario=0;scenario<10;++scenario) {
        count=toggles=backs=0;
        struct pen_gesture *g=pen_gesture_create(receive,toggle,NULL);assert(g);
        pen_gesture_set_back_handler(g,back);
        pen_gesture_back_policy(g,280,scenario!=4);
        int x=scenario==3?80:4;
        feed(g,PEN_TOUCH_DOWN,1,x,80,1000000,true);frame(g,1000000,true);
        assert(number(PEN_TOUCH_DOWN)==(unsigned)(scenario==3 || scenario==4));
        if(scenario==6) {
            assert(pen_gesture_tick(g,1199999,true)==1200000 && !count);
            pen_gesture_tick(g,1200000,true);
            assert(number(PEN_TOUCH_DOWN)==1);
        }
        int64_t move=scenario==6?1220000:1060000;
        int end_x=scenario==1?6:scenario==2?9:110;
        int end_y=scenario==2?103:83;
        if(scenario==7) {
            // A second contact arriving before we claim the gesture belongs
            // to the existing multi-touch recognizer.
            feed(g,PEN_TOUCH_DOWN,2,100,80,1030000,false);frame(g,1030000,false);
            assert(number(PEN_TOUCH_DOWN)==2);
        }
        feed(g,PEN_TOUCH_MOVE,1,end_x,end_y,move,scenario!=7);frame(g,move,scenario!=7);
        assert(!backs);
        if(scenario==5) {
            feed(g,PEN_TOUCH_CANCEL,0,0,0,1080000,true);
            assert(!count);
        }
        if(scenario==8)pen_gesture_back_policy(g,280,false);
        if(scenario==9) {
            feed(g,PEN_TOUCH_DOWN,2,140,80,1080000,true);frame(g,1080000,true);
        }
        if(scenario==7 || scenario==9)feed(g,PEN_TOUCH_UP,2,140,80,move+70000,scenario!=7);
        feed(g,PEN_TOUCH_UP,1,end_x,end_y,move+70000,scenario!=7);frame(g,move+70000,scenario!=7);
        assert(backs==(unsigned)(scenario==0));
        if(scenario==0 || scenario==5 || scenario==8 || scenario==9)assert(!count);
        else {
            assert(number(PEN_TOUCH_DOWN)==(unsigned)(scenario==7?2:1));
            assert(number(PEN_TOUCH_UP)==number(PEN_TOUCH_DOWN) && !number(PEN_TOUCH_CANCEL));
        }
        assert(!toggles);
        pen_gesture_destroy(g);
    }
}
static void rejected_edge_scroll_timing(void)
{
    count=toggles=backs=0;
    struct pen_gesture *g=pen_gesture_create(receive,toggle,NULL);assert(g);
    pen_gesture_set_back_handler(g,back);pen_gesture_back_policy(g,280,true);
    feed(g,PEN_TOUCH_DOWN,1,4,80,1000000,true);frame(g,1000000,true);
    feed(g,PEN_TOUCH_MOVE,1,6,85,1015000,true);frame(g,1015000,true);
    assert(!count);
    feed(g,PEN_TOUCH_MOVE,1,7,120,1035000,true);frame(g,1035000,true);
    feed(g,PEN_TOUCH_UP,1,7,180,1050000,true);frame(g,1050000,true);
    assert(number(PEN_TOUCH_DOWN)==1 && number(PEN_TOUCH_UP)==1 && !number(PEN_TOUCH_CANCEL));
    assert(events[0].kind==PEN_TOUCH_DOWN && events[0].time==1000000);
    bool early_move=false,later_move=false;
    for(unsigned i=0;i<count;++i){
        if(i)assert(events[i].time>=events[i-1].time);
        if(events[i].kind==PEN_TOUCH_MOVE && events[i].time==1015000)early_move=true;
        if(events[i].kind==PEN_TOUCH_MOVE && events[i].time==1035000)later_move=true;
        if(events[i].kind==PEN_TOUCH_UP)assert(events[i].time==1050000);
    }
    assert(early_move && later_move && !backs && !toggles);
    pen_gesture_destroy(g);
}
static void shifted_edge_scroll_timing(void)
{
    count=toggles=backs=0;
    struct pen_gesture *g=pen_gesture_create(receive,toggle,NULL);assert(g);
    pen_gesture_set_back_handler(g,back);pen_gesture_back_policy(g,280,true);
    const enum pen_touch_event kinds[]={PEN_TOUCH_DOWN,PEN_TOUCH_MOVE,PEN_TOUCH_MOVE,PEN_TOUCH_UP};
    const int64_t times[]={1000000,1015000,1035000,1050000};
    const double ys[]={80,85,120,180};
    for(unsigned i=0;i<4;++i){
        struct timespec physical={times[i]/1000000,times[i]%1000000*1000};
        int64_t shifted=times[i]+500000;
        struct timespec delivered={shifted/1000000,shifted%1000000*1000};
        pen_gesture_feed_at(g,kinds[i],1,4,ys[i],&physical,&delivered,true);
        pen_gesture_feed_at(g,PEN_TOUCH_FRAME,0,0,0,&physical,&delivered,true);
    }
    assert(events[0].kind==PEN_TOUCH_DOWN && events[0].time==1500000);
    assert(number(PEN_TOUCH_DOWN)==1 && number(PEN_TOUCH_UP)==1 && !number(PEN_TOUCH_CANCEL));
    bool sampled=false;
    for(unsigned i=0;i<count;++i){
        if(i)assert(events[i].time>=events[i-1].time);
        if(events[i].kind==PEN_TOUCH_MOVE && events[i].time==1515000)sampled=true;
        if(events[i].kind==PEN_TOUCH_UP)assert(events[i].time==1550000);
    }
    assert(sampled && !backs && !toggles);pen_gesture_destroy(g);
}
static void right_edge_cases(void) {
    assert(pen_tools_host_right_inset(270,270,280,20)==0);
    assert(pen_tools_host_right_inset(270,180,280,20)==21);
    assert(pen_tools_host_right_inset(270,0,280,32)==33);
    assert(pen_tools_host_right_inset(270,0,280,0)==65);
    assert(pen_tools_host_right_inset(-1,180,280,20)<0);
    assert(pen_tools_parse_right_inset(NULL)<0 && pen_tools_parse_right_inset("21x")<0);
    assert(pen_tools_parse_right_inset("65")==65 && pen_tools_parse_right_inset("66")<0);
    for (int rotation=0;rotation<4;++rotation) {
        int w=rotation%2?280:936,h=rotation%2?936:280;
        int inset=pen_tools_host_right_inset(270,(270+90*rotation)%360,280,20);
        if (rotation%2) {
            const int marker=pen_tools_edge_marker(w,h,inset);
            assert(marker+5==w-inset);
            for (int dx=0;dx<3;++dx)
                assert(pen_tools_edge_contains(w,h,inset,marker+dx,pen_tools_edge_top(w,h)));
        }
        for (int scenario=0;scenario<10;++scenario) {
            if(scenario==8 && !inset)continue;
            count=tools_opened=0;
            struct pen_gesture *g=pen_gesture_create(receive,toggle,NULL);assert(g);
            pen_gesture_set_tools_handler(g,tools);
            pen_gesture_back_policy(g,280,true);
            pen_gesture_tools_policy(g,w,h,scenario==9?-1:inset,scenario!=5);
            const int x=scenario==8?w-4:pen_tools_edge_marker(w,h,inset)+1;
            const int y=scenario==6?h-10:pen_tools_edge_top(w,h)+16;
            if(scenario==8)assert(pen_tools_system_owns_right(w,inset,x));
            else assert(!pen_tools_system_owns_right(w,inset,x));
            feed(g,PEN_TOUCH_DOWN,1,x,y,1000000,false);frame(g,1000000,false);
            if(scenario==7) {
                feed(g,PEN_TOUCH_DOWN,2,x-20,y,1020000,false);frame(g,1020000,false);
            }
            if (scenario==3) pen_gesture_tick(g,1200000,false);
            const int64_t move=scenario==3?1250000:1060000;
            const int dx=scenario==1||scenario==2?0:50,dy=scenario==2?30:0;
            feed(g,PEN_TOUCH_MOVE,1,x-dx,y+dy,move,false);frame(g,move,false);
            assert(!tools_opened);
            if (scenario==4) feed(g,PEN_TOUCH_CANCEL,0,0,0,1080000,false);
            if (scenario==7) feed(g,PEN_TOUCH_UP,2,x-20,y,1120000,false);
            feed(g,PEN_TOUCH_UP,1,x-dx,y+dy,move+70000,false);frame(g,move+70000,false);
            assert(tools_opened==(unsigned)(scenario==0));
            if (scenario==0 || scenario==4) assert(!count);
            else {
                assert(number(PEN_TOUCH_DOWN)==(unsigned)(scenario==7?2:1));
                assert(number(PEN_TOUCH_UP)==number(PEN_TOUCH_DOWN));
                assert(events[0].time==1000000);
            }
            pen_gesture_destroy(g);
        }
    }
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
    edge_back_cases();
    rejected_edge_scroll_timing();
    shifted_edge_scroll_timing();
    right_edge_cases();
    puts("Production gesture bridge: toolbar, timed replay, Back and right edge tools passed");
}
