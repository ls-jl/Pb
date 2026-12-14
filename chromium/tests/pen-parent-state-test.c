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
#include "../platform/pen-parent.c"
#include <assert.h>
static unsigned callbacks,failures;
static void retired(void *data,void *token){(void)data;(void)token;}
static void done(void *data,int result,int visible,uint64_t ns)
{
    (void)data;++callbacks;if(result)++failures;
    else assert(visible && ns==12345);
}
static struct pen_parent *context(struct wl_event_loop *loop,int *peer)
{
    int pair[2];assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC|SOCK_NONBLOCK,0,pair));
    struct pen_parent *p=calloc(1,sizeof(*p));assert(p);
    p->socket=pair[0];*peer=pair[1];p->inflight=true;p->done=done;p->retire=retired;
    p->hello=(struct pen_parent_packet){.magic=PEN_PARENT_MAGIC,.version=PEN_PARENT_VERSION,.size=sizeof(p->hello),
        .kind=PEN_PARENT_HELLO,.generation=1,.slots=3,.width=80,.height=64,.stride=320,.format=PEN_PARENT_XRGB};
    memset(p->hello.session,'a',32);
    p->current=p->hello;p->current.kind=PEN_PARENT_FRAME;p->current.serial=1;p->current.epoch=7;
    p->slots[0].serial=1;p->slots[0].busy=true;
    p->timer=wl_event_loop_add_timer(loop,timeout,p);assert(p->timer);
    return p;
}
static void reply(int peer,struct pen_parent *p,unsigned kind)
{
    struct pen_parent_packet r=p->current;r.kind=kind;r.visible=1;r.presented_ns=12345;
    assert(!pen_parent_send(peer,&r,NULL,0));socket_ready(p->socket,WL_EVENT_READABLE,p);
}
int main(void)
{
    struct wl_event_loop *loop=wl_event_loop_create();assert(loop);int peer;
    struct pen_parent *p=context(loop,&peer);
    reply(peer,p,PEN_PARENT_PRESENTED);assert(p->failed && callbacks==1 && failures==1);
    pen_parent_close(p);close(peer);
    p=context(loop,&peer);p->frame_sent=true;
    reply(peer,p,PEN_PARENT_PRESENTED);assert(!p->failed && !p->inflight && p->slots[0].busy);
    assert(callbacks==2 && failures==1);
    reply(peer,p,PEN_PARENT_RELEASE);assert(!p->slots[0].busy);
    reply(peer,p,PEN_PARENT_RELEASE);assert(p->failed && callbacks==3 && failures==2);
    pen_parent_close(p);close(peer);
    p=context(loop,&peer);p->frame_sent=true;
    reply(peer,p,PEN_PARENT_RELEASE);assert(!p->failed && p->inflight);
    reply(peer,p,PEN_PARENT_PRESENTED);assert(!p->inflight && !p->failed && callbacks==4);
    pen_parent_close(p);close(peer);
    p=context(loop,&peer);p->frame_sent=true;
    struct pen_parent_packet stale=p->current;stale.kind=PEN_PARENT_PRESENTED;stale.generation++;
    assert(!pen_parent_send(peer,&stale,NULL,0));socket_ready(p->socket,WL_EVENT_READABLE,p);
    assert(p->failed && p->slots[0].busy && callbacks==5 && failures==3);
    pen_parent_close(p);close(peer);
    p=context(loop,&peer);timeout(p);timeout(p);assert(callbacks==6 && failures==4);
    pen_parent_close(p);close(peer);
    p=context(loop,&peer);p->inflight=false;p->slots[0].busy=false;
    assert(!pen_parent_hide(p));
    struct pen_parent_packet hide;int fds[3];unsigned count;
    assert(pen_parent_receive(peer,&hide,fds,&count)==1 && !count && hide.serial==1);
    hide.kind=PEN_PARENT_DRAINED;
    assert(!pen_parent_send(peer,&hide,NULL,0));socket_ready(p->socket,WL_EVENT_READABLE,p);
    assert(p->drained && !p->failed);
    assert(!pen_parent_hide(p));assert(pen_parent_receive(peer,&hide,fds,&count)==1 && hide.serial==2);
    int fd=open("/dev/null",O_RDONLY|O_CLOEXEC);assert(fd>=0);
    assert(!pen_parent_submit(p,fd,320,0,8,99,p));close(fd);
    struct pen_parent_packet frame;
    assert(pen_parent_receive(peer,&frame,fds,&count)==1 && count==1);close(fds[0]);
    hide.kind=PEN_PARENT_DRAINED;assert(!pen_parent_send(peer,&hide,NULL,0));
    socket_ready(p->socket,WL_EVENT_READABLE,p);assert(!p->failed && p->inflight && !p->drained);
    p->failed=true;pen_parent_close(p);close(peer);wl_event_loop_destroy(loop);
    return 0;
}
