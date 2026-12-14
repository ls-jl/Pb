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
#include "../platform/pen-system-edge.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

struct fixture {
    struct pen_system_edge *edge;
    int64_t now;
    int kinds[128], ids[128], used;
    int64_t times[128];
    bool reenter;
};
static enum pen_edge_region classify(void *data,double x,double y)
{ (void)data;(void)y;return x<1 ? PEN_EDGE_OPAQUE : x<15 ? PEN_EDGE_SYSTEM : x<25 ? PEN_EDGE_SENSITIVE : PEN_EDGE_NONE; }
static int64_t now(void *data) { return ((struct fixture *)data)->now; }
static void output(void *data,enum pen_touch_event event,int id,double x,double y,const struct timespec *time)
{
    (void)x;(void)y;
    struct fixture *f=data;assert(f->used<128);
    f->kinds[f->used]=event;f->ids[f->used]=id;
    f->times[f->used++]=(int64_t)time->tv_sec*1000000+time->tv_nsec/1000;
    if(f->reenter && event==PEN_TOUCH_DOWN) {
        f->reenter=false;pen_system_edge_cancel(f->edge,time);
    }
}
static void init(struct fixture *f)
{
    memset(f,0,sizeof(*f));f->edge=pen_system_edge_create(output,classify,now,f);assert(f->edge);
}
static void feed(struct fixture *f,int64_t ms,enum pen_touch_event event,int id,double x)
{
    f->now=ms*1000;
    struct timespec time={ms/1000,(ms%1000)*1000000};
    pen_system_edge_feed(f->edge,event,id,x,100,&time);
}
static int count(struct fixture *f,int kind)
{ int n=0;for(int i=0;i<f->used;++i)n+=f->kinds[i]==kind;return n; }
int main(void)
{
    struct fixture f;
    init(&f);
    feed(&f,1000,PEN_TOUCH_DOWN,1,50);feed(&f,1000,PEN_TOUCH_FRAME,0,0);
    feed(&f,1030,PEN_TOUCH_MOVE,1,55);feed(&f,1060,PEN_TOUCH_UP,1,55);
    assert(count(&f,PEN_TOUCH_DOWN)==1 && count(&f,PEN_TOUCH_UP)==1 && !count(&f,PEN_TOUCH_CANCEL));
    pen_system_edge_destroy(f.edge);

    init(&f);
    feed(&f,1000,PEN_TOUCH_DOWN,2,10);feed(&f,1000,PEN_TOUCH_FRAME,0,0);
    assert(!count(&f,PEN_TOUCH_DOWN));
    assert(pen_system_edge_tick(f.edge,1100000,true,1090000)==1350000);
    feed(&f,1120,PEN_TOUCH_MOVE,2,11);
    feed(&f,1130,PEN_TOUCH_UP,2,11);feed(&f,1130,PEN_TOUCH_FRAME,0,0);
    assert(!count(&f,PEN_TOUCH_DOWN));
    assert(pen_system_edge_tick(f.edge,1200000,true,1100000));
    assert(!count(&f,PEN_TOUCH_DOWN));
    assert(pen_system_edge_tick(f.edge,1300000,true,1250000)==1430000);
    assert(count(&f,PEN_TOUCH_DOWN)==1 && !count(&f,PEN_TOUCH_UP));
    assert(pen_system_edge_tick(f.edge,1400000,true,1390000)==1430000);
    assert(!pen_system_edge_tick(f.edge,1430000,true,1420000));
    assert(count(&f,PEN_TOUCH_DOWN)==1 && count(&f,PEN_TOUCH_UP)==1 && f.used==5);
    assert(f.times[1]==1300000 && f.times[2]==1300000);
    assert(f.times[3]==1430000 && f.times[4]==1430000);
    pen_system_edge_destroy(f.edge);

    for(int failure=0;failure<7;++failure) {
        init(&f);feed(&f,1000,PEN_TOUCH_DOWN,3,10);
        if(failure==0)pen_system_edge_tick(f.edge,1350000,true,1340000);
        if(failure==1)feed(&f,1020,PEN_TOUCH_MOVE,3,13);
        if(failure==2)feed(&f,1020,PEN_TOUCH_DOWN,4,50);
        if(failure==3)pen_system_edge_tick(f.edge,1020000,false,1010000);
        if(failure==4)feed(&f,1020,PEN_TOUCH_UP,3,20);
        if(failure==5) {
            feed(&f,1060,PEN_TOUCH_UP,3,10);
            pen_system_edge_tick(f.edge,1560000,true,1000000);
        }
        if(failure==6) {
            feed(&f,1060,PEN_TOUCH_UP,3,10);
            pen_system_edge_tick(f.edge,1100000,false,1090000);
        }
        feed(&f,1600,PEN_TOUCH_UP,3,10);feed(&f,1600,PEN_TOUCH_UP,4,50);
        pen_system_edge_tick(f.edge,2000000,true,1999000);
        assert(!count(&f,PEN_TOUCH_DOWN));
        feed(&f,2100,PEN_TOUCH_DOWN,12,50);
        assert(count(&f,PEN_TOUCH_DOWN)==1);
        pen_system_edge_destroy(f.edge);
    }
    init(&f);
    feed(&f,1000,PEN_TOUCH_DOWN,5,50);feed(&f,1010,PEN_TOUCH_DOWN,6,10);
    assert(count(&f,PEN_TOUCH_DOWN)==2); // first contact did not activate a system edge
    pen_system_edge_destroy(f.edge);
    init(&f);
    feed(&f,1000,PEN_TOUCH_DOWN,7,10);feed(&f,1060,PEN_TOUCH_UP,7,10);
    feed(&f,1080,PEN_TOUCH_DOWN,8,50);
    pen_system_edge_tick(f.edge,1200000,true,1190000);
    assert(count(&f,PEN_TOUCH_DOWN)==1 && f.ids[f.used-1]==8);
    pen_system_edge_destroy(f.edge);
    init(&f);
    feed(&f,1000,PEN_TOUCH_DOWN,9,10);feed(&f,1060,PEN_TOUCH_UP,9,10);
    f.reenter=true;
    pen_system_edge_tick(f.edge,1200000,true,1190000);
    assert(count(&f,PEN_TOUCH_DOWN)==1 && !count(&f,PEN_TOUCH_UP));
    pen_system_edge_destroy(f.edge);
    init(&f);
    feed(&f,1000,PEN_TOUCH_DOWN,10,20);feed(&f,1020,PEN_TOUCH_MOVE,10,21);
    feed(&f,1060,PEN_TOUCH_UP,10,21);pen_system_edge_tick(f.edge,1200000,true,1190000);
    assert(!count(&f,PEN_TOUCH_DOWN));
    feed(&f,1300,PEN_TOUCH_DOWN,11,20);feed(&f,1360,PEN_TOUCH_UP,11,20);
    assert(pen_system_edge_tick(f.edge,1500000,true,1490000)==1560000);
    pen_system_edge_tick(f.edge,1560000,true,1550000);
    assert(count(&f,PEN_TOUCH_DOWN)==1 && count(&f,PEN_TOUCH_UP)==1);
    pen_system_edge_destroy(f.edge);

    for(int failure=0;failure<5;++failure) {
        init(&f);feed(&f,1000,PEN_TOUCH_DOWN,20,10);feed(&f,1060,PEN_TOUCH_UP,20,10);
        assert(pen_system_edge_tick(f.edge,1200000,true,1190000)==1260000);
        assert(count(&f,PEN_TOUCH_DOWN)==1 && !count(&f,PEN_TOUCH_UP));
        if(failure==0) {
            feed(&f,1210,PEN_TOUCH_DOWN,21,50);
            assert(count(&f,PEN_TOUCH_DOWN)==2);
            pen_system_edge_tick(f.edge,1300000,true,1290000);
            assert(!count(&f,PEN_TOUCH_UP));
            feed(&f,1320,PEN_TOUCH_UP,21,50);
            assert(count(&f,PEN_TOUCH_UP)==1);
            for(int i=0;i<f.used;++i)if(f.kinds[i]==PEN_TOUCH_UP)assert(f.ids[i]==21);
        } else {
            if(failure==1)pen_system_edge_tick(f.edge,1230000,false,1220000);
            if(failure==2)pen_system_edge_tick(f.edge,1760000,true,1750000);
            if(failure==3)pen_system_edge_tick(f.edge,1190000,true,1180000);
            if(failure==4)pen_system_edge_tick(f.edge,1260000,true,1270000);
            pen_system_edge_tick(f.edge,2000000,true,1990000);
            assert(!count(&f,PEN_TOUCH_UP));
        }
        assert(count(&f,PEN_TOUCH_CANCEL)>=2);
        pen_system_edge_destroy(f.edge);
    }
    init(&f);feed(&f,1000,PEN_TOUCH_DOWN,30,20);feed(&f,1120,PEN_TOUCH_UP,30,20);
    assert(pen_system_edge_tick(f.edge,1200000,true,1190000)==1320000);
    assert(!pen_system_edge_tick(f.edge,1320000,true,0));
    assert(!count(&f,PEN_TOUCH_UP));
    pen_system_edge_tick(f.edge,1370000,true,1360000);
    assert(!count(&f,PEN_TOUCH_UP) && count(&f,PEN_TOUCH_CANCEL)==2);
    pen_system_edge_destroy(f.edge);
    puts("Production system edges: fresh paced stationary tap, duration, new-contact/authority cancellation, expiry and stale delivery passed");
}
