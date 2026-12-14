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
 * Full production reader/decoder/gesture; only ioctl/read/clock are injected.
 */
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <linux/input.h>
#include <string.h>
#include <sys/ioctl.h>
#include <time.h>
#include <unistd.h>
static ssize_t resync_read(int,void *,size_t);
static int resync_ioctl(int,unsigned long,...);
static int resync_clock(clockid_t,struct timespec *);
#define read resync_read
#define ioctl resync_ioctl
#define clock_gettime resync_clock
#define main baseline_seat_main
#include "pen-input-test.c"
#undef main
#undef clock_gettime
#undef ioctl
#undef read

static struct input_event queue[4096];
static unsigned head,tail,read_calls,ioctl_calls,read_limit=64;
static int kernel_slot,kernel_tracking[2]={-1,-1};
static uint64_t now_ns=20000000000u,event_ns=10000000000u;
static bool race_snapshot;
static unsigned active,maximum,downs,ups,cancels,raw_cancels;
static uint64_t last_published_ns;
static int ids[2];
static struct pen_gesture *gesture;
static void add(unsigned type,unsigned code,int value)
{
    assert(tail<4096);
    queue[tail++]=(struct input_event){.time={event_ns/1000000000u,(event_ns%1000000000u)/1000},
        .type=type,.code=code,.value=value};
    event_ns+=1000;
}
static int resync_clock(clockid_t id,struct timespec *time)
{
    assert(id==CLOCK_MONOTONIC);
    *time=(struct timespec){now_ns/1000000000u,now_ns%1000000000u};return 0;
}
static ssize_t resync_read(int fd,void *buffer,size_t size)
{
    if(fd!=1234)return read(fd,buffer,size);
    ++read_calls;
    if(head==tail){errno=EAGAIN;return -1;}
    unsigned count=(tail-head)<read_limit?tail-head:read_limit;
    if(count>size/sizeof(queue[0]))count=size/sizeof(queue[0]);
    memcpy(buffer,queue+head,count*sizeof(queue[0]));head+=count;
    return count*sizeof(queue[0]);
}
static int resync_ioctl(int fd,unsigned long request,...)
{
    assert(fd==1234);++ioctl_calls;
    va_list args;va_start(args,request);void *p=va_arg(args,void *);va_end(args);
    if(request==EVIOCGABS(ABS_MT_SLOT)) {
        *(struct input_absinfo *)p=(struct input_absinfo){.value=kernel_slot,.maximum=1};return 0;
    }
    assert(request==EVIOCGMTSLOTS(3*sizeof(int)));
    int *values=p;
    if(values[0]==ABS_MT_TRACKING_ID) {
        values[1]=kernel_tracking[0];values[2]=kernel_tracking[1];
        if(race_snapshot) {
            race_snapshot=false;kernel_slot=0;kernel_tracking[0]=77;
            add(EV_ABS,ABS_MT_SLOT,0);add(EV_ABS,ABS_MT_TRACKING_ID,77);add(EV_SYN,SYN_REPORT,0);
        }
    } else {assert(values[0]==ABS_MT_POSITION_X || values[0]==ABS_MT_POSITION_Y);values[1]=20;values[2]=80;}
    return 0;
}
static void delivered_contact(void *p,enum pen_touch_event event,int id,double x,double y,const struct timespec *t)
{
    (void)p;(void)x;(void)y;
    uint64_t ns=(uint64_t)t->tv_sec*1000000000u+t->tv_nsec;
    assert(ns>=last_published_ns);last_published_ns=ns;
    if(event==PEN_TOUCH_DOWN) {
        assert(active<2);ids[active++]=id;++downs;if(active>maximum)maximum=active;
    } else if(event==PEN_TOUCH_UP) {
        unsigned n=0;while(n<active && ids[n]!=id)++n;
        assert(n<active);ids[n]=ids[--active];++ups;
    } else if(event==PEN_TOUCH_CANCEL) {active=0;++cancels;}
}
static void gesture_contact(void *p,enum pen_touch_event event,int id,double x,double y,const struct timespec *t)
{
    (void)p;
    if(event==PEN_TOUCH_CANCEL) {
        assert((uint64_t)t->tv_sec*1000000000u+t->tv_nsec>=last_published_ns);
        ++raw_cancels;
    }
    pen_gesture_feed(gesture,event,id,x,y,t,false);
}
static void forbidden_toggle(void *p,const struct timespec *t){(void)p;(void)t;assert(false);}
static void setup_reader(struct pen_input *input)
{
    head=tail=read_calls=ioctl_calls=0;read_limit=64;race_snapshot=false;
    active=maximum=downs=ups=cancels=raw_cancels=0;kernel_slot=1;kernel_tracking[0]=kernel_tracking[1]=-1;
    now_ns=20000000000u;event_ns=10000000000u;
    last_published_ns=0;
    *input=(struct pen_input){.fd=1234,.allowed=true,.display_visible=true};
    struct pen_touch_config cfg={.slots=2,.width=100,.height=100,.xmin=0,.xmax=99,.ymin=0,.ymax=99};
    assert(pen_evdev_init(&input->decoder,&cfg,gesture_contact,NULL));input->decoder.monotonic=true;
    gesture=pen_gesture_create(delivered_contact,forbidden_toggle,NULL);assert(gesture);
}
static void drain(struct pen_input *input)
{
    unsigned before=read_calls;input->receiving=true;drain_events(input,0,true);
    assert(!input->receiving && read_calls-before<=8 && input->fd==1234);
}
static void settle(struct pen_input *input)
{
    unsigned callbacks=0;
    do {drain(input);assert(++callbacks<1024);}while(head!=tail || input->resync_pending);
}
static void gap(void){add(EV_SYN,SYN_DROPPED,0);add(EV_SYN,SYN_REPORT,0);}
static void contact(int slot,int tracking,bool select)
{
    if(select)add(EV_ABS,ABS_MT_SLOT,slot);
    add(EV_ABS,ABS_MT_TRACKING_ID,tracking);
    if(tracking>=0) {add(EV_ABS,ABS_MT_POSITION_X,slot?80:20);add(EV_ABS,ABS_MT_POSITION_Y,slot?80:20);}
    add(EV_SYN,SYN_REPORT,0);
}
static void fresh_pair(struct pen_input *input)
{
    event_ns=(event_ns>now_ns?event_ns:now_ns)+1000000u;
    // No redundant SLOT: this is the kernel-selected slot from the snapshot.
    contact(kernel_slot,201,false);contact(1-kernel_slot,202,true);settle(input);
    if(active!=2 || maximum!=2)fprintf(stderr,"fresh chunk=%u slot=%d decoder_slot=%d active=%u max=%u down=%u up=%u blocked=%d tracking=%d,%d seed=%llu time=%llu\n",
        read_limit,kernel_slot,input->decoder.slot,active,maximum,downs,ups,input->decoder.blocked,
        input->decoder.current[0].tracking,input->decoder.current[1].tracking,
        (unsigned long long)input->decoder.seed_ns,(unsigned long long)event_ns);
    assert(active==2 && maximum==2);
    contact(kernel_slot,-1,true);contact(1-kernel_slot,-1,true);settle(input);
    assert(!active && ups==2);
}
int main(void)
{
    {
        struct pen_input input;setup_reader(&input);
        input.resync_pending=true;input.decoder.monotonic=false;
        assert(seed(&input)==-1 && !ioctl_calls);
        pen_gesture_destroy(gesture);
    }
    for(unsigned chunk=1;chunk<=64;++chunk) {
        struct pen_input input;setup_reader(&input);read_limit=chunk;
        gap();
        // Exact audit history: latest kernel slot is 1, historical first down
        // belongs to slot 0 without an ABS_MT_SLOT event.
        contact(0,101,false);contact(1,102,true);contact(0,-1,true);contact(1,-1,true);
        settle(&input);
        assert(!downs && !ups && !cancels && raw_cancels==1 && ioctl_calls==5);
        fresh_pair(&input);pen_gesture_destroy(gesture);
    }
    {
        struct pen_input input;setup_reader(&input);
        contact(0,10,true);contact(1,11,true);settle(&input);assert(active==2);
        gap();settle(&input);assert(cancels==1 && !active && ups==0);
        fresh_pair(&input);assert(downs==4);pen_gesture_destroy(gesture);
    }
    {
        struct pen_input input;setup_reader(&input);race_snapshot=true;
        gap();settle(&input);
        assert(ioctl_calls==10 && input.decoder.current[0].tracking==77 && input.decoder.blocked);
        assert(!downs && !active);
        event_ns=now_ns+1000000u;contact(0,-1,false);settle(&input);
        fresh_pair(&input);pen_gesture_destroy(gesture);
    }
    {
        struct pen_input input;setup_reader(&input);gap();settle(&input);
        // Kernel packet began before the snapshot but completed after EAGAIN.
        // Its deltas cannot be applied to a future selected-slot snapshot.
        event_ns=now_ns-1000000u;kernel_slot=0;
        contact(0,101,false);contact(1,102,true);contact(0,-1,true);contact(1,-1,true);
        settle(&input);assert(!downs && !ups && ioctl_calls==10);
        fresh_pair(&input);pen_gesture_destroy(gesture);
    }
    {
        struct pen_input input;setup_reader(&input);gap();
        settle(&input);event_ns=now_ns+1000000u;
        contact(1,101,false);contact(0,102,true);settle(&input);assert(active==2);
        const uint64_t published=last_published_ns;
        now_ns=event_ns+1000000u;event_ns=19000000000u;
        add(EV_SYN,SYN_REPORT,0);settle(&input);
        assert(!active && cancels==1 && last_published_ns>=published);
        assert(input.clock_failed && !input.allowed);
        input.clock_failed=false;input.allowed=true; /* A later healthy gate. */
        fresh_pair(&input);pen_gesture_destroy(gesture);
    }
    {
        struct pen_input input;setup_reader(&input);gap();
        for(unsigned n=0;n<1500;++n)add(EV_SYN,SYN_REPORT,0);
        drain(&input);assert(input.resync_pending && head<tail && read_calls==8 && !ioctl_calls);
        settle(&input);fresh_pair(&input);pen_gesture_destroy(gesture);
    }
    {
        struct pen_input input;setup_reader(&input);gap();read_limit=1;
        for(unsigned n=0;n<5;++n)add(EV_SYN,SYN_REPORT,0);
        drain(&input);
        // Budget ended immediately after seed, with no readable FD remaining.
        // The health timer must finish validation and rearm itself.
        assert(input.resync_pending && input.resync_seeded && head==tail && read_calls==8);
        char path[]="/tmp/pen-resync-gate-XXXXXX";
        int fd=mkstemp(path);assert(fd>=0 && write(fd,"1",1)==1);
        input.gate=path;input.clear_since_us=1;
        unsigned before=read_calls;gate_tick(&input);
        assert(!input.resync_pending && input.allowed && read_calls-before==1 && last_timer_delay==250);
        assert(!close(fd) && !unlink(path));
        fresh_pair(&input);pen_gesture_destroy(gesture);
    }
    puts("Actual evdev reader/decoder/gesture: 64 read boundaries, cancel/repress, racing and unfinished packets, bounded flood and timer continuation passed");
}
