/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#include "../platform/pen-parent.c"
#include <assert.h>
static unsigned callbacks,failures;
static void done(void *data,int result,int visible,uint64_t ns)
{
    (void)data;++callbacks;if(result)++failures;
    else assert(visible && ns==12345);
}
static struct pen_parent *context(struct wl_event_loop *loop,int *peer)
{
    int pair[2];assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC|SOCK_NONBLOCK,0,pair));
    struct pen_parent *p=calloc(1,sizeof(*p));assert(p);
    p->socket=pair[0];*peer=pair[1];p->event=p->job_fd=p->source_fd=-1;
    p->copy_slot=0;p->inflight=true;p->done=done;
    for(unsigned i=0;i<PEN_PARENT_SLOTS;++i)p->slots[i].fd=-1;
    p->hello=(struct pen_parent_packet){.magic=PEN_PARENT_MAGIC,.version=1,.size=sizeof(p->hello),
        .kind=PEN_PARENT_HELLO,.generation=1,.slots=3,.width=80,.height=64,.stride=320,.format=PEN_PARENT_ARGB};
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
    pen_parent_close(p);close(peer);wl_event_loop_destroy(loop);
    return 0;
}
