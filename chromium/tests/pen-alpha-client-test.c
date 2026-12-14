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
#include <assert.h>
#include <dirent.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <time.h>
#include <stdarg.h>
static pid_t alpha_waitpid(pid_t,int *,int);
static int alpha_clock(clockid_t,struct timespec *);
#define waitpid alpha_waitpid
#define clock_gettime alpha_clock
#include "../platform/pen-copy-client.c"
#include "../platform/pen-alpha-trace.h"
#undef waitpid
#undef clock_gettime
static bool suppress_reap,fail_clock;
static uint64_t forced_clock,forced_step;
static pid_t alpha_waitpid(pid_t pid,int *status,int flags){return suppress_reap?0:waitpid(pid,status,flags);}
static int alpha_clock(clockid_t clock,struct timespec *stamp)
{
    if(fail_clock){errno=EIO;return -1;}
    if(forced_clock){*stamp=pen_time_stamp(forced_clock);forced_clock+=forced_step;return 0;}
    return clock_gettime(clock,stamp);
}
static unsigned descriptors(void)
{DIR *dir=opendir("/proc/self/fd");assert(dir);unsigned count=0;while(readdir(dir))++count;closedir(dir);return count;}
static void worker(const char *root,const char *fixtures,unsigned fault)
{
    char path[PATH_MAX],target[PATH_MAX];
    assert(snprintf(path,sizeof(path),"%s/worker%u",fixtures,fault)<PATH_MAX);
    assert(snprintf(target,sizeof(target),"%s/libexec/pen-alpha-reader",root)<PATH_MAX);
    assert(!unlink(target) || errno==ENOENT);assert(!link(path,target));
}
static enum pen_copy_outcome completed(struct pen_copy_client *c,struct pen_alpha_reply *reply)
{
    enum pen_copy_outcome state;
    while((state=pen_copy_client_complete_alpha(c,reply))==PEN_COPY_PENDING){
        struct pollfd fd={.fd=pen_copy_client_fd(c),.events=POLLIN};assert(poll(&fd,1,2)>=0);
    }
    return state;
}
static char encoded[2048];
static size_t encoded_size;
static int trace_output(const char *format,...)
{
    va_list args;va_start(args,format);
    int length=vsnprintf(encoded+encoded_size,sizeof(encoded)-encoded_size,format,args);va_end(args);
    assert(length>=0 && (size_t)length<sizeof(encoded)-encoded_size);encoded_size+=(size_t)length;return length;
}
static void trace_bounds(const struct pen_alpha_observation *source,uint64_t started)
{
    struct pen_alpha_trace *trace=calloc(1,sizeof(*trace));assert(trace);trace->started_ns=started;
    struct pen_alpha_observation row=*source;row.sequence=0;pen_alpha_trace_record(trace,&row);assert(trace->invalid==1);
    row=*source;row.worker.cpu_ns=PEN_ALPHA_CPU_UNKNOWN;pen_alpha_trace_record(trace,&row);
    assert(trace->count==1);trace->stopped_ns=row.observed_ns+1;pen_alpha_trace_dump(trace,trace_output);
    assert(strstr(encoded,"\"cpu_ns\":null"));
    memset(trace,0,sizeof(*trace));trace->started_ns=started;
    for(unsigned i=0;i<=PEN_ALPHA_TRACE_CAPACITY;++i){
        row=*source;row.sequence=i+1;row.observed_ns+=i;
        row.expired=row.observed_ns-row.sent_ns>=(i?30000000u:200000000u);
        pen_alpha_trace_record(trace,&row);
    }
    assert(trace->count==PEN_ALPHA_TRACE_CAPACITY && trace->dropped==1 && !trace->invalid);
    row.sequence+=1;row.worker.mapped_ns=0;pen_alpha_trace_record(trace,&row);assert(trace->invalid==1);
    free(trace);
}
int main(int argc,char **argv)
{
    assert(argc==3);const char *root=argv[1],*fixtures=argv[2];
    int fd=memfd_create("owned-alpha-source",MFD_CLOEXEC);assert(fd>=0 && !ftruncate(fd,4096));
    int sentinel=dup2(fd,70);assert(sentinel==70);
    assert(!setenv("ALPHA_CLIENT_SECRET","not-for-worker",1));
    assert(!setenv("LD_PRELOAD","/not-for-worker/mali.so",1));
    unsigned before=descriptors();
    struct pen_alpha_request request={.width=16,.height=16,.pitch=64,.format=PEN_COPY_FORMAT,.w=16,.h=16};
    struct pen_alpha_reply reply;
    worker(root,fixtures,0);
    struct pen_copy_client *c=pen_copy_client_create_alpha(root);assert(c);
    assert(pen_copy_client_complete_alpha(c,&reply)==PEN_COPY_IDLE);
    assert(!pen_copy_client_failure(c));
    pid_t identity=0;
    struct timespec stamp;uint64_t trace_started;assert(pen_time_now(&stamp,&trace_started));
    struct pen_alpha_trace trace={.started_ns=trace_started};
    for(unsigned i=0;i<32;++i){
        unsigned char alpha=i%2?255:0;assert(pwrite(fd,&alpha,1,1023)==1);
        int sent=dup(fd);assert(sent>=0);
        assert(pen_copy_client_submit_alpha(c,sent,&request)==PEN_COPY_PENDING);close(sent);
        if(!i)identity=c->pid;
        assert(c->pid==identity && c->pinned[0]>=0 && c->pinned[1]<0);
        uint64_t sequence=c->sequence,deadline=c->deadline_ns;
        int pinned=c->pinned[0];
        assert(pen_copy_client_submit_alpha(c,fd,&request)==PEN_COPY_BUSY);
        assert(pen_copy_client_submit(c,fd,fd,16,16,64,64)==PEN_COPY_BUSY);
        assert(pen_copy_client_complete(c)==PEN_COPY_BUSY);
        assert(c->sequence==sequence && c->deadline_ns==deadline && c->pinned[0]==pinned);
        assert(completed(c,&reply)==PEN_COPY_READY && reply.covered==i%2 && reply.sequence==i+1);
        const struct pen_alpha_observation *observed=pen_copy_client_alpha_observation(c);assert(observed && !observed->expired);
        pen_alpha_trace_record(&trace,observed);
        assert(c->pinned[0]<0 && pen_copy_client_complete_alpha(c,&reply)==PEN_COPY_IDLE);
        assert(!pen_copy_client_failure(c));
    }
    assert(pen_copy_client_destroy(c) && descriptors()==before);
    assert(pen_time_now(&stamp,&trace.stopped_ns) && trace.count==32 && !trace.invalid && !trace.dropped);
    pen_alpha_trace_dump(&trace,printf);
    trace_bounds(&trace.rows[0],trace.started_ns);
    for(unsigned boundary=0;boundary<4;++boundary){
        c=pen_copy_client_create_alpha(root);assert(c);
        if(boundary>=2){
            assert(pen_copy_client_submit_alpha(c,fd,&request)==PEN_COPY_PENDING);
            assert(completed(c,&reply)==PEN_COPY_READY);
        }
        assert(pen_copy_client_submit_alpha(c,fd,&request)==PEN_COPY_PENDING);
        struct pollfd socket={.fd=pen_copy_client_fd(c),.events=POLLIN};
        assert(poll(&socket,1,200)==1 && socket.revents&POLLIN);
        int pin=c->pinned[0];pid_t child=c->pid;
        forced_clock=c->deadline_ns-boundary%2;forced_step=boundary%2;
        assert(pen_copy_client_complete_alpha(c,&reply)==PEN_COPY_EXPIRED);
        const struct pen_copy_failure *failure=pen_copy_client_failure(c);assert(failure);
        assert(!strcmp(failure->reason,boundary%2?"deadline-after-receive":"deadline-before-receive"));
        assert(failure->observed_ns==failure->deadline_ns && failure->reply_bytes==sizeof(reply));
        assert(failure->deadline_ns-failure->sent_ns==(boundary>=2?30000000u:200000000u));
        assert(fcntl(pin,F_GETFD)<0 && errno==EBADF && c->pid==child && !c->disabled);
        assert(!reply.magic && !reply.sequence && !reply.covered && !reply.scan_ns);
        assert(pen_copy_client_complete_alpha(c,&reply)==PEN_COPY_IDLE);
        forced_clock=forced_step=0;
        assert(pen_copy_client_submit_alpha(c,fd,&request)==PEN_COPY_PENDING && c->pid==child);
        assert(completed(c,&reply)==PEN_COPY_READY && !pen_copy_client_failure(c));
        assert(pen_copy_client_destroy(c) && descriptors()==before);
    }
    for(unsigned fault=1;fault<=10;++fault){
        worker(root,fixtures,fault);c=pen_copy_client_create_alpha(root);assert(c);
        assert(pen_copy_client_submit_alpha(c,fd,&request)==PEN_COPY_PENDING);
        int pin=c->pinned[0];suppress_reap=true;
        assert(completed(c,&reply)==PEN_COPY_RETIRING && c->pinned[0]==pin && fcntl(pin,F_GETFD)>=0);
        static const char *reasons[]={NULL,"deadline-before-receive","peer-closed","reply-sequence",
            "reply-covered","reply-reserved","worker-duration","reply-magic","reply-version",
            "reply-length","reply-rights"};
        const struct pen_copy_failure *failure=pen_copy_client_failure(c);assert(failure);
        assert(!strcmp(failure->reason,reasons[fault]) && failure->sequence==1 && failure->sent_ns);
        assert(failure->deadline_ns-failure->sent_ns==200000000u);
        assert(failure->observed_ns>=failure->sent_ns);
        assert(fault==1?failure->error==EAGAIN:failure->error==0);
        if(fault==1)assert(failure->observed_ns>=failure->deadline_ns && failure->reply_bytes==-1);
        if(fault==6)assert(failure->worker_ns==UINT64_MAX);
        struct pen_copy_failure saved=*failure;
        assert(pen_copy_client_complete_alpha(c,&reply)==PEN_COPY_RETIRING);
        assert(!memcmp(&saved,pen_copy_client_failure(c),sizeof(saved)));
        assert(!pen_copy_client_destroy(c) && fcntl(pin,F_GETFD)>=0);
        suppress_reap=false;assert(pen_copy_client_destroy(c) && descriptors()==before);
    }
    for(unsigned fault=3;fault<=10;++fault){
        worker(root,fixtures,fault);c=pen_copy_client_create_alpha(root);assert(c);
        assert(pen_copy_client_submit_alpha(c,fd,&request)==PEN_COPY_PENDING);
        struct pollfd socket={.fd=pen_copy_client_fd(c),.events=POLLIN};
        assert(poll(&socket,1,200)==1 && socket.revents&POLLIN);
        int pin=c->pinned[0];forced_clock=c->deadline_ns;suppress_reap=true;
        assert(pen_copy_client_complete_alpha(c,&reply)==PEN_COPY_RETIRING && fcntl(pin,F_GETFD)>=0);
        assert(strncmp(pen_copy_client_failure(c)->reason,"deadline",8));
        forced_clock=0;suppress_reap=false;assert(pen_copy_client_destroy(c) && descriptors()==before);
    }
    for(unsigned fault=13;fault<=21;++fault){
        worker(root,fixtures,fault);c=pen_copy_client_create_alpha(root);assert(c);
        assert(pen_copy_client_submit_alpha(c,fd,&request)==PEN_COPY_PENDING);
        int pin=c->pinned[0];suppress_reap=true;
        assert(completed(c,&reply)==PEN_COPY_RETIRING && fcntl(pin,F_GETFD)>=0);
        assert(!strcmp(pen_copy_client_failure(c)->reason,"reply-timing"));
        assert(!pen_copy_client_alpha_observation(c));
        suppress_reap=false;assert(pen_copy_client_destroy(c) && descriptors()==before);
    }
    for(unsigned controlled=11;controlled<=12;++controlled){
        unsigned char ready=1;assert(pwrite(fd,&ready,1,0)==1);
        worker(root,fixtures,controlled);c=pen_copy_client_create_alpha(root);assert(c);
        assert(pen_copy_client_submit_alpha(c,fd,&request)==PEN_COPY_PENDING);
        assert(completed(c,&reply)==PEN_COPY_READY);
        ready=0;assert(pwrite(fd,&ready,1,0)==1);
        assert(pen_copy_client_submit_alpha(c,fd,&request)==PEN_COPY_PENDING);
        uint64_t fresh=c->deadline_ns,sent=c->sent_ns;int pin=c->pinned[0];pid_t child=c->pid;
        forced_clock=fresh;suppress_reap=true;
        assert(pen_copy_client_complete_alpha(c,&reply)==PEN_COPY_PENDING);
        uint64_t resource=pen_copy_client_deadline_ns(c);
        assert(resource==sent+100000000u && fresh==sent+30000000u);
        assert(c->pid==child && fcntl(pin,F_GETFD)>=0 && !pen_copy_client_failure(c));
        forced_clock=resource-1;
        assert(pen_copy_client_complete_alpha(c,&reply)==PEN_COPY_PENDING && pen_copy_client_deadline_ns(c)==resource);
        if(controlled==12){
            ready=1;assert(pwrite(fd,&ready,1,0)==1);
            struct pollfd socket={.fd=pen_copy_client_fd(c),.events=POLLIN};
            assert(poll(&socket,1,200)==1 && socket.revents&POLLIN);
            assert(pen_copy_client_complete_alpha(c,&reply)==PEN_COPY_EXPIRED && !reply.magic && !reply.sequence);
            assert(c->pid==child && !c->disabled && c->pinned[0]<0);
            forced_clock=0;suppress_reap=false;
            assert(pen_copy_client_submit_alpha(c,fd,&request)==PEN_COPY_PENDING && c->pid==child);
            assert(completed(c,&reply)==PEN_COPY_READY);
        }else {
            forced_clock=resource;
            assert(pen_copy_client_complete_alpha(c,&reply)==PEN_COPY_RETIRING && fcntl(pin,F_GETFD)>=0);
            assert(!pen_copy_client_destroy(c) && fcntl(pin,F_GETFD)>=0);
            forced_clock=0;suppress_reap=false;
        }
        assert(pen_copy_client_destroy(c) && descriptors()==before);
    }
    worker(root,fixtures,0);c=pen_copy_client_create_alpha(root);assert(c);
    assert(pen_copy_client_submit_alpha(c,fd,&request)==PEN_COPY_PENDING);
    fail_clock=true;suppress_reap=true;
    assert(pen_copy_client_complete_alpha(c,&reply)==PEN_COPY_RETIRING && c->pinned[0]>=0);
    assert(!strcmp(pen_copy_client_failure(c)->reason,"receive-clock"));
    assert(pen_copy_client_failure(c)->observed_ns==0 && pen_copy_client_failure(c)->error==EIO);
    fail_clock=false;suppress_reap=false;assert(pen_copy_client_destroy(c) && descriptors()==before);
    c=pen_copy_client_create_alpha(root);assert(c);request.w=17;
    assert(pen_copy_client_submit_alpha(c,fd,&request)==PEN_COPY_DISABLED && !c->pid);
    assert(!strcmp(pen_copy_client_failure(c)->reason,"geometry"));
    assert(pen_copy_client_destroy(c) && descriptors()==before);
    close(sentinel);close(fd);
    puts("Actual alpha IPC client: persistent worker, neutral environment, pins, protocol, deadline, clock and retirement passed; host DMA/peer faults mocked");
}
