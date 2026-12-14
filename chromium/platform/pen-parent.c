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
#define _GNU_SOURCE
#include "pen-parent.h"
#include "../shared/pen-parent-wire.h"
#include <stdbool.h>
#include <wayland-server-core.h>
#include <fcntl.h>
#include <poll.h>
#include <stdlib.h>
#include <stdio.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <time.h>

struct parent_slot {uint64_t serial;void *token;uint32_t key;bool busy;};
struct pen_parent {
    int socket;
    struct wl_event_source *socket_watch,*timer;
    struct parent_slot slots[PEN_PARENT_SLOTS];
    struct pen_parent_packet hello,current;
    uint64_t serial,hide_serial;
    bool inflight,frame_sent,failed,closing,drained,hide_active;
    pen_parent_done done;pen_parent_retire retire;void *data;
};
static uint64_t parent_ms(void)
{
    struct timespec t;if(clock_gettime(CLOCK_MONOTONIC,&t))return 0;
    return (uint64_t)t.tv_sec*1000+t.tv_nsec/1000000;
}
static void fail(struct pen_parent *p)
{
    if(p->failed)return;
    p->failed=true;if(p->timer)wl_event_source_timer_update(p->timer,0);
    if(p->socket_watch){wl_event_source_remove(p->socket_watch);p->socket_watch=NULL;}
    if(!p->closing)p->done(p->data,-1,0,0);
}
static int timeout(void *data){errno=ETIMEDOUT;fail(data);return 0;}
static int socket_ready(int fd,uint32_t mask,void *data)
{
    struct pen_parent *p=data;
    if(mask&(WL_EVENT_ERROR|WL_EVENT_HANGUP)){fail(p);return 0;}
    for(unsigned i=0;i<16;++i){
        struct pen_parent_packet reply;int fds[PEN_PARENT_SLOTS];unsigned count;
        int result=pen_parent_receive(fd,&reply,fds,&count);if(!result)break;
        for(unsigned j=0;j<count;++j)close(fds[j]);
        if(result<0 || count || !pen_parent_same(&reply,&p->hello)){fail(p);break;}
        if(reply.kind==PEN_PARENT_RELEASE){
            struct parent_slot *slot=&p->slots[reply.slot];
            if(!slot->busy || slot->serial!=reply.serial){errno=ESTALE;fail(p);break;}
            void *token=slot->token;slot->busy=false;slot->token=NULL;p->retire(p->data,token);
        }else if(reply.kind==PEN_PARENT_PRESENTED){
            if(!p->inflight || !p->frame_sent || reply.serial!=p->current.serial || reply.epoch!=p->current.epoch ||
               reply.slot!=p->current.slot || (reply.visible?!reply.presented_ns:reply.presented_ns!=0)){errno=ESTALE;fail(p);break;}
            p->inflight=false;wl_event_source_timer_update(p->timer,0);
            if(!p->closing)p->done(p->data,0,reply.visible,reply.presented_ns);
        }else if(reply.kind==PEN_PARENT_DRAINED){
            if(!p->hide_active || reply.serial!=p->hide_serial)continue;
            bool busy=false;for(unsigned j=0;j<PEN_PARENT_SLOTS;++j)busy|=p->slots[j].busy;
            if(busy){errno=EPROTO;fail(p);break;}
            p->drained=true;p->hide_active=false;
        }else{errno=EPROTO;fail(p);break;}
    }
    return 0;
}
struct pen_parent *pen_parent_open(struct wl_event_loop *loop,const char *path,const char *session,
    uint32_t generation,unsigned width,unsigned height,unsigned rotation,pen_parent_done done,
    pen_parent_retire retire,void *data)
{
    if(!loop||!path||!session||strlen(session)!=32||!done||!retire||rotation>270||rotation%90){errno=EINVAL;return NULL;}
    char expected[96];int length=snprintf(expected,sizeof(expected),"/run/pen-parent-%s/display.sock",session);
    if(length<1||length>=(int)sizeof(expected)||strcmp(path,expected)){errno=EPERM;return NULL;}
    struct pen_parent *p=calloc(1,sizeof(*p));if(!p)return NULL;
    p->socket=-1;p->done=done;p->retire=retire;p->data=data;
    p->hello=(struct pen_parent_packet){.magic=PEN_PARENT_MAGIC,.version=PEN_PARENT_VERSION,.size=sizeof(p->hello),
        .kind=PEN_PARENT_HELLO,.generation=generation,.slots=PEN_PARENT_SLOTS,
        .width=width,.height=height,.format=PEN_PARENT_XRGB,.rotation=rotation};
    p->hello.stride=width*4;memcpy(p->hello.session,session,32);
    if(!pen_parent_packet_valid(&p->hello))goto error;
    p->socket=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_NONBLOCK|SOCK_CLOEXEC,0);if(p->socket<0)goto error;
    struct sockaddr_un address={.sun_family=AF_UNIX};strcpy(address.sun_path,path);
    uint64_t start=parent_ms();int connected=-1;if(!start)goto error;
    do{connected=connect(p->socket,(void*)&address,sizeof(address));
        if(!connected)break;
        if(errno!=ENOENT&&errno!=ECONNREFUSED&&errno!=EAGAIN)goto error;
        usleep(10000);
    }while(parent_ms()-start<1500);
    if(connected)goto error;
    struct stat st;if(lstat(path,&st)||!S_ISSOCK(st.st_mode)||st.st_uid!=geteuid()||(st.st_mode&0777)!=0600)goto error;
    if(pen_parent_send(p->socket,&p->hello,NULL,0))goto error;
    struct pollfd poller={p->socket,POLLIN,0};int result=poll(&poller,1,2000),fds[PEN_PARENT_SLOTS];
    struct pen_parent_packet reply;unsigned count;
    if(result!=1 || pen_parent_receive(p->socket,&reply,fds,&count)!=1)goto error;
    for(unsigned i=0;i<count;++i)close(fds[i]);
    if(count || reply.kind!=PEN_PARENT_READY || !pen_parent_same(&reply,&p->hello))goto error;
    p->socket_watch=wl_event_loop_add_fd(loop,p->socket,WL_EVENT_READABLE,socket_ready,p);
    p->timer=wl_event_loop_add_timer(loop,timeout,p);
    if(!p->socket_watch||!p->timer)goto error;
    return p;
error: {
    int error=errno;
    if(p->socket>=0)close(p->socket);
    if(p->socket_watch)wl_event_source_remove(p->socket_watch);
    if(p->timer)wl_event_source_remove(p->timer);
    free(p);errno=error?error:EPROTO;return NULL;
}
}
int pen_parent_submit(struct pen_parent *p,int fd,unsigned pitch,unsigned offset,uint32_t epoch,uint32_t key,void *token)
{
    if(!p||p->failed||p->inflight||!epoch||!key||!token||pitch<p->hello.width*4||pitch>16384||offset>32*1024*1024||p->serial==UINT64_MAX){errno=EBUSY;return -1;}
    unsigned slot=PEN_PARENT_SLOTS;
    for(unsigned i=0;i<PEN_PARENT_SLOTS;++i)if(p->slots[i].key==key){
        if(p->slots[i].busy){errno=EBUSY;return -1;}
        slot=i;break;
    }
    if(slot==PEN_PARENT_SLOTS){slot=0;while(slot<PEN_PARENT_SLOTS && p->slots[slot].busy)++slot;}
    if(slot==PEN_PARENT_SLOTS){errno=ENOBUFS;return -1;}
    p->current=p->hello;p->current.kind=PEN_PARENT_FRAME;p->current.serial=++p->serial;p->current.epoch=epoch;
    p->current.slot=slot;p->current.source_pitch=pitch;p->current.source_offset=offset;
    if(pen_parent_send(p->socket,&p->current,&fd,1))return -1;
    p->slots[slot]=(struct parent_slot){.serial=p->serial,.token=token,.key=key,.busy=true};
    p->inflight=true;p->frame_sent=true;p->drained=false;p->hide_active=false;
    if(wl_event_source_timer_update(p->timer,2000)){fail(p);return -1;}
    return 0;
}
int pen_parent_hide(struct pen_parent *p)
{
    if(!p||p->failed)return 0;
    if(p->hide_serial==UINT64_MAX){errno=EOVERFLOW;return -1;}
    struct pen_parent_packet packet=p->hello;packet.kind=PEN_PARENT_HIDE;
    packet.serial=++p->hide_serial;p->hide_active=true;p->drained=false;
    return pen_parent_send(p->socket,&packet,NULL,0);
}
int pen_parent_close(struct pen_parent *p)
{
    if(!p)return 0;
    p->closing=true;
    bool busy=false;for(unsigned i=0;i<PEN_PARENT_SLOTS;++i)busy|=p->slots[i].busy;
    int result=0;
    if(busy || !p->failed) {
        p->drained=false;
        if(pen_parent_hide(p))result=-1;
        const uint64_t start=parent_ms();
        while(!result && !p->failed && !p->drained && start && parent_ms()-start<1500) {
            struct pollfd poller={p->socket,POLLIN,0};int ready=poll(&poller,1,50);
            if(ready<0&&errno!=EINTR){result=-1;break;}
            if(ready>0)socket_ready(p->socket,(poller.revents&POLLIN)?WL_EVENT_READABLE:WL_EVENT_HANGUP,p);
        }
        if(!p->drained)result=-1;
    }
    if(p->socket_watch)wl_event_source_remove(p->socket_watch);
    if(p->timer)wl_event_source_remove(p->timer);
    if(p->socket>=0)close(p->socket);
    free(p);return result;
}
