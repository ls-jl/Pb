/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#define _GNU_SOURCE
#include "pen-parent.h"
#include "../shared/pen-parent-wire.h"
#include <linux/dma-buf.h>
#include <stdbool.h>
#include <sys/ioctl.h>
#include <wayland-server-core.h>
#include <fcntl.h>
#include <poll.h>
#include <pthread.h>
#include <stdlib.h>
#include <stdio.h>
#include <sys/eventfd.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/un.h>
#include <time.h>

struct parent_slot {int fd;uint32_t *map;uint64_t serial;bool busy;};
struct pen_parent {
    int socket,event,source_fd,job_fd;
    struct wl_event_source *socket_watch,*copy_watch,*timer;
    struct parent_slot slots[PEN_PARENT_SLOTS];
    struct pen_parent_packet hello,current;
    unsigned source_width,source_height,pitch,offset;
    size_t bytes;
    uint64_t serial;
    int copy_slot,copy_result;
    pthread_t worker;
    pthread_mutex_t mutex;
    pthread_cond_t condition;
    bool thread_started,sync_initialized,stop,job,copy_complete,inflight,frame_sent,failed;
    pen_parent_done done;void *data;
};
static bool cpu_access(int fd,bool start)
{
    struct dma_buf_sync sync={.flags=(start?DMA_BUF_SYNC_START:DMA_BUF_SYNC_END)|DMA_BUF_SYNC_READ};
    int result;do{result=ioctl(fd,DMA_BUF_IOCTL_SYNC,&sync);}while(result<0&&errno==EINTR);
    return result==0;
}
static uint64_t parent_ms(void){struct timespec t;if(clock_gettime(CLOCK_MONOTONIC,&t))return 0;return (uint64_t)t.tv_sec*1000+t.tv_nsec/1000000;}
static void fail(struct pen_parent *p)
{
    if(p->failed)return;
    p->failed=true;if(p->timer)wl_event_source_timer_update(p->timer,0);
    if(p->socket_watch){wl_event_source_remove(p->socket_watch);p->socket_watch=NULL;}
    p->done(p->data,-1,0,0);
}
static int timeout(void *data){errno=ETIMEDOUT;fail(data);return 0;}
static void *copy_loop(void *data)
{
    struct pen_parent *p=data;
    pthread_mutex_lock(&p->mutex);
    for(;;){
        while(!p->job&&!p->stop)pthread_cond_wait(&p->condition,&p->mutex);
        if(p->stop)break;
        int fd=p->job_fd,slot=p->copy_slot;unsigned pitch=p->pitch,offset=p->offset;
        p->job_fd=-1;p->job=false;
        pthread_mutex_unlock(&p->mutex);
        struct stat st;size_t bytes=(size_t)pitch*p->source_height+offset;
        int result=-1;void *map=MAP_FAILED;
        if(!fstat(fd,&st) && st.st_size>=(off_t)bytes && bytes<=32*1024*1024 &&
           cpu_access(fd,true)) {
            map=mmap(NULL,bytes,PROT_READ,MAP_SHARED,fd,0);
            if(map!=MAP_FAILED && pen_parent_copy(p->slots[slot].map,p->hello.width,p->hello.height,
                    (char*)map+offset,p->source_width,p->source_height,pitch,p->hello.rotation))result=0;
            if(map!=MAP_FAILED)munmap(map,bytes);
            if(!cpu_access(fd,false))result=-1;
        }
        close(fd);
        pthread_mutex_lock(&p->mutex);p->copy_result=result;p->copy_complete=true;
        uint64_t one=1;ssize_t n=write(p->event,&one,sizeof(one));(void)n;
    }
    pthread_mutex_unlock(&p->mutex);return NULL;
}
static int schedule_copy(struct pen_parent *p)
{
    if(p->copy_slot>=0 || p->source_fd<0)return 0;
    for(unsigned i=0;i<PEN_PARENT_SLOTS;++i)if(!p->slots[i].busy){
        p->slots[i].busy=true;p->slots[i].serial=p->current.serial;p->current.slot=i;p->copy_slot=(int)i;
        pthread_mutex_lock(&p->mutex);p->job_fd=p->source_fd;p->source_fd=-1;
        p->job=true;pthread_cond_signal(&p->condition);pthread_mutex_unlock(&p->mutex);
        return 0;
    }
    return 0;
}
static int copy_ready(int fd,uint32_t mask,void *data)
{
    struct pen_parent *p=data;uint64_t value;
    if(mask&(WL_EVENT_ERROR|WL_EVENT_HANGUP)){fail(p);return 0;}
    while(read(fd,&value,sizeof(value))==(ssize_t)sizeof(value)){}
    pthread_mutex_lock(&p->mutex);bool ready=p->copy_complete;int result=p->copy_result;p->copy_complete=false;
    pthread_mutex_unlock(&p->mutex);
    if(!ready || p->failed)return 0;
    if(result || pen_parent_send(p->socket,&p->current,NULL,0)){fail(p);return 0;}
    p->frame_sent=true;
    return 0;
}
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
            slot->busy=false;schedule_copy(p);
        }else if(reply.kind==PEN_PARENT_PRESENTED){
            if(!p->inflight || !p->frame_sent || reply.serial!=p->current.serial || reply.epoch!=p->current.epoch ||
               reply.slot!=p->current.slot || (reply.visible?!reply.presented_ns:reply.presented_ns!=0)){errno=ESTALE;fail(p);break;}
            p->inflight=false;p->copy_slot=-1;wl_event_source_timer_update(p->timer,0);
            p->done(p->data,0,reply.visible,reply.presented_ns);
        }else{errno=EPROTO;fail(p);break;}
    }
    return 0;
}
struct pen_parent *pen_parent_open(struct wl_event_loop *loop,const char *path,const char *session,
    uint32_t generation,unsigned width,unsigned height,unsigned rotation,pen_parent_done done,void *data)
{
    if(!loop||!path||!session||strlen(session)!=32||!done||rotation>270||rotation%90){errno=EINVAL;return NULL;}
    char expected[96];int length=snprintf(expected,sizeof(expected),"/run/pen-parent-%s/display.sock",session);
    if(length<1||length>=(int)sizeof(expected)||strcmp(path,expected)){errno=EPERM;return NULL;}
    struct pen_parent *p=calloc(1,sizeof(*p));if(!p)return NULL;
    p->socket=p->event=p->source_fd=p->job_fd=-1;p->copy_slot=-1;p->done=done;p->data=data;
    for(unsigned i=0;i<PEN_PARENT_SLOTS;++i)p->slots[i].fd=-1;
    p->hello=(struct pen_parent_packet){.magic=PEN_PARENT_MAGIC,.version=1,.size=sizeof(p->hello),
        .kind=PEN_PARENT_HELLO,.generation=generation,.slots=PEN_PARENT_SLOTS,
        .width=rotation%180?height:width,.height=rotation%180?width:height,.format=PEN_PARENT_ARGB,.rotation=rotation};
    p->hello.stride=p->hello.width*4;memcpy(p->hello.session,session,32);
    if(!pen_parent_packet_valid(&p->hello))goto error;
    p->source_width=width;p->source_height=height;p->bytes=(size_t)p->hello.stride*p->hello.height;
    int err=pthread_mutex_init(&p->mutex,NULL);
    if(err){errno=err;goto error;}
    err=pthread_cond_init(&p->condition,NULL);
    if(err){pthread_mutex_destroy(&p->mutex);errno=err;goto error;}
    p->sync_initialized=true;
    for(unsigned i=0;i<PEN_PARENT_SLOTS;++i){
        p->slots[i].fd=(int)syscall(SYS_memfd_create,"pen-parent-frame",MFD_CLOEXEC|MFD_ALLOW_SEALING);
        if(p->slots[i].fd<0 || fchmod(p->slots[i].fd,0600)||ftruncate(p->slots[i].fd,(off_t)p->bytes)||
           fcntl(p->slots[i].fd,F_ADD_SEALS,F_SEAL_GROW|F_SEAL_SHRINK)<0)goto error;
        p->slots[i].map=mmap(NULL,p->bytes,PROT_READ|PROT_WRITE,MAP_SHARED,p->slots[i].fd,0);
        if(p->slots[i].map==MAP_FAILED){p->slots[i].map=NULL;goto error;}
    }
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
    int fds[PEN_PARENT_SLOTS];for(unsigned i=0;i<PEN_PARENT_SLOTS;++i)fds[i]=p->slots[i].fd;
    if(pen_parent_send(p->socket,&p->hello,fds,PEN_PARENT_SLOTS))goto error;
    struct pollfd poller={p->socket,POLLIN,0};int result=poll(&poller,1,2000);
    struct pen_parent_packet reply;unsigned count;
    if(result!=1 || pen_parent_receive(p->socket,&reply,fds,&count)!=1)goto error;
    for(unsigned i=0;i<count;++i)close(fds[i]);
    if(count || reply.kind!=PEN_PARENT_READY || !pen_parent_same(&reply,&p->hello))goto error;
    p->event=eventfd(0,EFD_CLOEXEC|EFD_NONBLOCK);if(p->event<0)goto error;
    p->socket_watch=wl_event_loop_add_fd(loop,p->socket,WL_EVENT_READABLE,socket_ready,p);
    p->copy_watch=wl_event_loop_add_fd(loop,p->event,WL_EVENT_READABLE,copy_ready,p);
    p->timer=wl_event_loop_add_timer(loop,timeout,p);
    if(!p->socket_watch||!p->copy_watch||!p->timer)goto error;
    err=pthread_create(&p->worker,NULL,copy_loop,p);
    if(err){errno=err;goto error;}
    p->thread_started=true;
    return p;
error: {int error=errno;pen_parent_close(p);errno=error?error:EPROTO;return NULL;}
}
int pen_parent_submit(struct pen_parent *p,int fd,unsigned pitch,unsigned offset,uint32_t epoch)
{
    if(!p||p->failed||p->inflight||!epoch||pitch<p->source_width*4||pitch>16384||offset>32*1024*1024||p->serial==UINT64_MAX){errno=EBUSY;return -1;}
    p->source_fd=fcntl(fd,F_DUPFD_CLOEXEC,3);if(p->source_fd<0)return -1;
    p->current=p->hello;p->current.kind=PEN_PARENT_FRAME;p->current.serial=++p->serial;p->current.epoch=epoch;
    p->pitch=pitch;p->offset=offset;p->inflight=true;p->frame_sent=false;p->copy_slot=-1;
    if(wl_event_source_timer_update(p->timer,2000)||schedule_copy(p)){fail(p);return -1;}
    return 0;
}
int pen_parent_hide(struct pen_parent *p)
{
    if(!p||p->failed)return 0;
    struct pen_parent_packet packet=p->hello;packet.kind=PEN_PARENT_HIDE;
    return pen_parent_send(p->socket,&packet,NULL,0);
}
void pen_parent_close(struct pen_parent *p)
{
    if(!p)return;
    if(p->sync_initialized){pthread_mutex_lock(&p->mutex);p->stop=true;pthread_cond_signal(&p->condition);pthread_mutex_unlock(&p->mutex);}
    if(p->thread_started)pthread_join(p->worker,NULL);
    if(p->socket_watch)wl_event_source_remove(p->socket_watch);
    if(p->copy_watch)wl_event_source_remove(p->copy_watch);
    if(p->timer)wl_event_source_remove(p->timer);
    if(p->source_fd>=0)close(p->source_fd);
    if(p->job_fd>=0)close(p->job_fd);
    if(p->socket>=0)close(p->socket);
    if(p->event>=0)close(p->event);
    for(unsigned i=0;i<PEN_PARENT_SLOTS;++i){if(p->slots[i].map)munmap(p->slots[i].map,p->bytes);if(p->slots[i].fd>=0)close(p->slots[i].fd);}
    if(p->sync_initialized){pthread_cond_destroy(&p->condition);pthread_mutex_destroy(&p->mutex);}
    free(p);
}
