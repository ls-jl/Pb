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
#include "../platform/pen-admission.h"
#include <assert.h>
#include <stdio.h>
static enum pen_touch_event kinds[1024];static int64_t times[1024],sources[1024];static unsigned count;
static void emit(void *data,enum pen_touch_event kind,int id,double x,double y,
    const struct timespec *source,const struct timespec *time) {
    (void)data;(void)id;(void)x;(void)y;assert(count<1024);
    kinds[count]=kind;sources[count]=(int64_t)source->tv_sec*1000000+source->tv_nsec/1000;
    times[count++]=(int64_t)time->tv_sec*1000000+time->tv_nsec/1000;
}
static bool push(struct pen_admission *queue,enum pen_touch_event kind,int64_t time) {
    struct timespec stamp={time/1000000,time%1000000*1000};return pen_admission_push(queue,kind,1,100,100,&stamp);
}
static void fragmented_stream(void) {
    count=0;
    struct pen_admission *queue=pen_admission_create(emit,NULL);assert(queue);
    assert(push(queue,PEN_TOUCH_DOWN,1000000) && push(queue,PEN_TOUCH_FRAME,1000000));
    assert(!pen_admission_tick(queue,1050000,true) && count==2 && times[0]==1050000);
    assert(!pen_admission_count(queue));
    struct timespec future={1,20000000};assert(pen_admission_needs_queue(queue,&future));
    assert(push(queue,PEN_TOUCH_MOVE,1020000) && push(queue,PEN_TOUCH_FRAME,1020000));
    assert(!pen_admission_tick(queue,1080000,true) && count==4);
    assert(times[2]==1070000 && sources[2]==1020000);
    assert(push(queue,PEN_TOUCH_UP,1040000) && push(queue,PEN_TOUCH_FRAME,1040000));
    assert(!pen_admission_tick(queue,1120000,true) && count==6);
    assert(times[4]==1090000 && times[4]-times[0]==sources[4]-sources[0]);
    /* A new physical DOWN can be newer than the previous physical UP but
     * older than its shifted delivery. Never bypass that output boundary. */
    struct timespec next={1,80000000};assert(pen_admission_needs_queue(queue,&next));
    assert(push(queue,PEN_TOUCH_DOWN,1080000) && push(queue,PEN_TOUCH_FRAME,1080000));
    assert(!pen_admission_tick(queue,1130000,true) && times[6]==1130000);
    assert(push(queue,PEN_TOUCH_UP,1090000) && push(queue,PEN_TOUCH_FRAME,1090000));
    assert(pen_admission_tick(queue,1139999,true)==1140000 && count==8);
    assert(!pen_admission_tick(queue,1140000,true) && count==10 && times[8]==1140000);
    next=(struct timespec){1,150000000};assert(!pen_admission_needs_queue(queue,&next));
    pen_admission_destroy(queue);
}
static bool push_id(struct pen_admission *queue,enum pen_touch_event kind,int id,int64_t time) {
    struct timespec stamp={time/1000000,time%1000000*1000};return pen_admission_push(queue,kind,id,100,100,&stamp);
}
static void delayed_successive_contacts(void) {
    count=0;
    struct pen_admission *queue=pen_admission_create(emit,NULL);assert(queue);
    assert(push(queue,PEN_TOUCH_DOWN,1000000) && push(queue,PEN_TOUCH_UP,1010000));
    assert(pen_admission_tick(queue,1050000,true)==1060000 && count==1);
    /* A stalled timer finishes the old contact before the ready evdev FD is
     * drained. Subsequent physical contacts already owe the same50ms delay;
     * do not anchor each one again at this late callback's wall time. */
    assert(!pen_admission_tick(queue,1090000,true) && count==2 && times[1]==1060000);
    for(unsigned n=1;n<=4;++n){
        int64_t down=1000000+n*20000;
        struct timespec source={down/1000000,down%1000000*1000};
        assert(pen_admission_needs_queue(queue,&source));
        assert(push(queue,PEN_TOUCH_DOWN,down) && push(queue,PEN_TOUCH_FRAME,down));
        assert(push(queue,PEN_TOUCH_UP,down+10000) && push(queue,PEN_TOUCH_FRAME,down+10000));
        assert(!pen_admission_tick(queue,1090000+n*20000,true));
        assert(count==2+n*4 && times[count-4]==down+50000 && times[count-2]==down+60000);
    }
    /* A genuinely fresh contact starts a new timeline, not the old offset. */
    struct timespec fresh={2,0};assert(!pen_admission_needs_queue(queue,&fresh));
    assert(push(queue,PEN_TOUCH_DOWN,2000000) && push(queue,PEN_TOUCH_UP,2010000));
    assert(pen_admission_tick(queue,2020000,true)==2030000);
    assert(times[count-1]==2020000);
    assert(!pen_admission_tick(queue,2030000,true) && times[count-1]==2030000);
    /* Revocation discards the prior replay timeline even for queued old input. */
    struct timespec revoked={2,40000000};pen_admission_cancel(queue,&revoked);
    assert(push(queue,PEN_TOUCH_DOWN,2035000) && push(queue,PEN_TOUCH_UP,2036000));
    assert(pen_admission_tick(queue,2050000,true)==2051000 && times[count-1]==2050000);
    assert(!pen_admission_tick(queue,2051000,true) && times[count-1]==2051000);
    pen_admission_destroy(queue);
}
static void replay_boundaries(void) {
    for(unsigned fault=0;fault<3;++fault){
        count=0;struct pen_admission *queue=pen_admission_create(emit,NULL);assert(queue);
        assert(push(queue,PEN_TOUCH_DOWN,1000000) && push(queue,PEN_TOUCH_UP,1010000));
        assert(pen_admission_tick(queue,1050000,true)==1060000);
        assert(!pen_admission_tick(queue,1060000,true));
        assert(push(queue,PEN_TOUCH_DOWN,fault==0?1009000:1020000));
        if(!fault){
            assert(!pen_admission_tick(queue,1090000,true));
            assert(count==3 && kinds[2]==PEN_TOUCH_CANCEL);
        }else if(fault==1){
            assert(pen_admission_tick(queue,1060000,true)==1070000 && count==2);
            assert(pen_admission_tick(queue,1069999,true)==1070000 && count==2);
            assert(!pen_admission_tick(queue,1070000,true) && times[2]==1070000);
        }else{
            assert(!pen_admission_tick(queue,1090000,false) && count==2 && pen_admission_count(queue)==1);
            struct timespec cancel={1,90000000};pen_admission_cancel(queue,&cancel);
            assert(!pen_admission_count(queue) && kinds[count-1]==PEN_TOUCH_CANCEL);
        }
        pen_admission_destroy(queue);
    }
    count=0;struct pen_admission *queue=pen_admission_create(emit,NULL);assert(queue);
    assert(push(queue,PEN_TOUCH_DOWN,INT64_MAX-100) && push(queue,PEN_TOUCH_UP,INT64_MAX-90));
    assert(!pen_admission_tick(queue,INT64_MAX-5,true));
    assert(count==2 && times[0]==INT64_MAX-5 && kinds[1]==PEN_TOUCH_CANCEL && !pen_admission_count(queue));
    pen_admission_destroy(queue);
}
static void contact_lifetime(void) {
    count=0;struct pen_admission *queue=pen_admission_create(emit,NULL);assert(queue);
    assert(push_id(queue,PEN_TOUCH_DOWN,1,2000000));pen_admission_tick(queue,2050000,true);
    assert(push_id(queue,PEN_TOUCH_DOWN,2,2020000));pen_admission_tick(queue,2080000,true);
    assert(times[1]==2070000);
    assert(push_id(queue,PEN_TOUCH_UP,1,2030000));pen_admission_tick(queue,2090000,true);
    assert(times[2]==2080000);
    struct timespec later={3,0};assert(pen_admission_needs_queue(queue,&later));
    assert(push_id(queue,PEN_TOUCH_UP,2,2040000));pen_admission_tick(queue,2100000,true);
    assert(times[3]==2090000 && !pen_admission_needs_queue(queue,&later));
    for(int i=1;i<=PEN_TOUCH_SLOTS;++i)assert(push_id(queue,PEN_TOUCH_DOWN,i,2200000));
    assert(!pen_admission_tick(queue,2200000,true));
    assert(push_id(queue,PEN_TOUCH_DOWN,PEN_TOUCH_SLOTS+1,2200001));
    assert(!pen_admission_tick(queue,2200001,true) && kinds[count-1]==PEN_TOUCH_CANCEL);
    assert(!pen_admission_needs_queue(queue,&later));
    for(unsigned bad=0;bad<3;++bad){
        int64_t base=2300000+bad*100000;
        assert(push_id(queue,PEN_TOUCH_DOWN,1,base));pen_admission_tick(queue,base,true);
        if(bad<2){
            assert(push_id(queue,bad?PEN_TOUCH_UP:PEN_TOUCH_DOWN,bad?9:1,base+10000));
            assert(!pen_admission_tick(queue,base+10000,true) && kinds[count-1]==PEN_TOUCH_CANCEL);
        }else {struct timespec cancel={(base+10000)/1000000,(base+10000)%1000000*1000};pen_admission_cancel(queue,&cancel);}
        assert(!pen_admission_needs_queue(queue,&later));
    }
    for(unsigned bad=0;bad<2;++bad){
        int64_t base=4000000+bad*100000;
        assert(push_id(queue,PEN_TOUCH_DOWN,1,base));pen_admission_tick(queue,base+50000,true);
        assert(push_id(queue,PEN_TOUCH_MOVE,1,base+(bad?-1:20000)));
        pen_admission_tick(queue,base+(bad?60000:40000),true);
        assert(kinds[count-1]==PEN_TOUCH_CANCEL && !pen_admission_count(queue));
    }
    pen_admission_destroy(queue);
}
int main(void) {
    struct pen_admission *queue=pen_admission_create(emit,NULL);assert(queue);
    assert(push(queue,PEN_TOUCH_DOWN,1000000));assert(push(queue,PEN_TOUCH_FRAME,1000000));
    assert(push(queue,PEN_TOUCH_UP,1040000));assert(push(queue,PEN_TOUCH_FRAME,1040000));
    assert(!pen_admission_tick(queue,1049000,false) && !count);
    assert(pen_admission_tick(queue,1050000,true)==1090000 && count==2);
    assert(kinds[0]==PEN_TOUCH_DOWN && times[0]==1050000 && sources[0]==1000000);
    assert(pen_admission_oldest_us(queue)==1040000);
    pen_admission_tick(queue,1089999,true);assert(count==2);
    pen_admission_tick(queue,1090000,true);assert(count==4 && kinds[2]==PEN_TOUCH_UP && times[2]==1090000);
    assert(!pen_admission_count(queue) && !pen_admission_oldest_us(queue));
    assert(sources[2]==1040000 && times[2]-times[0]==sources[2]-sources[0]);
    assert(push(queue,PEN_TOUCH_DOWN,1200000) && pen_admission_oldest_us(queue)==1200000);
    struct timespec time={1,250000000};pen_admission_cancel(queue,&time);
    assert(count==5 && kinds[4]==PEN_TOUCH_CANCEL && !pen_admission_count(queue) && !pen_admission_oldest_us(queue));
    assert(!pen_admission_tick(queue,1500000,true) && count==5);
    for(int i=0;i<512;++i)assert(push(queue,PEN_TOUCH_MOVE,2000000+i));
    assert(!push(queue,PEN_TOUCH_UP,2200000));pen_admission_cancel(queue,&time);
    assert(!pen_admission_count(queue) && kinds[count-1]==PEN_TOUCH_CANCEL);
    pen_admission_destroy(queue);
    fragmented_stream();
    delayed_successive_contacts();
    replay_boundaries();
    contact_lifetime();
    puts("Production admission queue: retains initial tap, preserves duration, cancels uncertainty and bounds memory");
}
