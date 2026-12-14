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
#include <stdbool.h>
#include <dirent.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <sys/timerfd.h>
#include <sys/socket.h>
#include <time.h>
static pid_t fixture_waitpid(pid_t,int *,int);
static int fixture_clock(clockid_t,struct timespec *);
static ssize_t fixture_receive(int,struct msghdr *,int);
#define waitpid fixture_waitpid
#define clock_gettime fixture_clock
#define recvmsg fixture_receive
#include "../platform/pen-copy-client.c"
#undef waitpid
#undef clock_gettime
#undef recvmsg
static bool suppress_reap;
static int clock_mode;
static uint64_t clock_value;
static unsigned clock_reads;
static bool interrupt_receive;
static pid_t fixture_waitpid(pid_t pid,int *status,int options)
{return suppress_reap?0:waitpid(pid,status,options);}
static int fixture_clock(clockid_t clock,struct timespec *stamp)
{
    if(clock_mode==1){errno=EIO;return -1;}
    if(clock_mode==2){*stamp=pen_time_stamp(clock_value);return 0;}
    if(clock_mode>=3){
        ++clock_reads;
        if(clock_reads==2 && clock_mode==3){errno=EIO;return -1;}
        *stamp=pen_time_stamp(clock_value+(clock_reads==2?(clock_mode==4?-1000:200000000):0));return 0;
    }
    return clock_gettime(clock,stamp);
}
static ssize_t fixture_receive(int fd,struct msghdr *message,int flags)
{
    if(interrupt_receive){interrupt_receive=false;errno=EINTR;return -1;}
    return recvmsg(fd,message,flags);
}

static unsigned fd_count(void)
{
    DIR *dir=opendir("/proc/self/fd");assert(dir);unsigned n=0;struct dirent *e;
    while((e=readdir(dir)))if(e->d_name[0]!='.')++n;
    closedir(dir);return n;
}
static void library(const char *root,const char *work,unsigned variant)
{
    char source[PATH_MAX],target[PATH_MAX];
    assert(snprintf(source,sizeof(source),"%s/lib%u.so",work,variant)<PATH_MAX);
    assert(snprintf(target,sizeof(target),"%s/libexec/visibility/librga.so.2",root)<PATH_MAX);
    assert(!unlink(target) || errno==ENOENT);assert(!link(source,target));
}
static void exact(struct pen_copy_client *c,int source,int destination,uint8_t *a,uint8_t *b)
{
    memset(b,0xc7,4096);
    enum pen_copy_outcome outcome=pen_copy_client_run(c,source,destination,19,16,80,128);
    if(outcome!=PEN_COPY_READY)fprintf(stderr,"copy outcome=%d pid=%ld errno=%d sequence=%llu\n",outcome,(long)c->pid,errno,(unsigned long long)c->sequence);
    assert(outcome==PEN_COPY_READY);
    for(unsigned y=0;y<16;++y){
        assert(!memcmp(a+y*80,b+y*128,19*4));
        for(unsigned x=19*4;x<128;++x)assert(b[y*128+x]==0xc7);
    }
}
static void wire_cases(int source,int destination)
{
    int pair[2],sent[]={source,destination},fds[2];unsigned n;char byte;
    unsigned before=fd_count();assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair));
    assert(pen_copy_send(pair[0],"a",1,sent,2)==1);
    assert(pen_copy_receive(pair[1],&byte,1,fds,&n)==1 && n==2 && byte=='a');
    for(unsigned j=0;j<n;++j){assert(fcntl(fds[j],F_GETFD)&FD_CLOEXEC);close(fds[j]);}
    assert(pen_copy_send(pair[0],"too big",7,sent,2)==7);
    errno=EAGAIN;
    assert(pen_copy_receive(pair[1],&byte,1,fds,&n)==-1 && !n && errno==EPROTO);
    for(unsigned descriptors=3;descriptors<=8;++descriptors){
        union {struct cmsghdr alignment;char bytes[CMSG_SPACE(8*sizeof(int))];} control={0};
        struct iovec iov={.iov_base=(void *)"x",.iov_len=1};
        struct msghdr message={.msg_iov=&iov,.msg_iovlen=1,.msg_control=control.bytes,
            .msg_controllen=CMSG_SPACE(descriptors*sizeof(int))};
        struct cmsghdr *header=CMSG_FIRSTHDR(&message);header->cmsg_level=SOL_SOCKET;
        header->cmsg_type=SCM_RIGHTS;header->cmsg_len=CMSG_LEN(descriptors*sizeof(int));
        int *values=(void *)CMSG_DATA(header);
        for(unsigned j=0;j<descriptors;++j)values[j]=source;
        assert(sendmsg(pair[0],&message,MSG_NOSIGNAL)==1);
        assert(pen_copy_receive(pair[1],&byte,1,fds,&n)==-1 && !n && fd_count()==before+2);
    }
    int flags=fcntl(pair[1],F_GETFL);assert(!fcntl(pair[1],F_SETFL,flags|O_NONBLOCK));
    assert(pen_copy_receive(pair[1],&byte,1,fds,&n)==-1 && !n && (errno==EAGAIN || errno==EWOULDBLOCK));
    close(pair[0]);close(pair[1]);assert(fd_count()==before);
}
static void asynchronous(struct pen_copy_client *c,int source,int destination,uint8_t *a,uint8_t *b)
{
    assert(pen_copy_client_complete(c)==PEN_COPY_IDLE);
    assert(pen_copy_client_fd(c)==-1 && !pen_copy_client_deadline_ns(c));
    int sent_source=fcntl(source,F_DUPFD_CLOEXEC,0),sent_destination=fcntl(destination,F_DUPFD_CLOEXEC,0);
    assert(sent_source>=0 && sent_destination>=0);
    assert(pen_copy_client_submit(c,sent_source,sent_destination,19,16,80,128)==PEN_COPY_PENDING);
    close(sent_source);close(sent_destination); /* Pins outlive the submitted descriptor numbers. */
    uint64_t sequence=c->sequence,deadline=pen_copy_client_deadline_ns(c);
    int pins[]={c->pinned[0],c->pinned[1]},socket=pen_copy_client_fd(c);
    assert(deadline && socket>=0);
    assert(pen_copy_client_submit(c,destination,source,16,16,128,128)==PEN_COPY_BUSY);
    assert(pen_copy_client_run(c,destination,source,16,16,128,128)==PEN_COPY_BUSY);
    assert(c->sequence==sequence && c->pinned[0]==pins[0] && c->pinned[1]==pins[1]);
    interrupt_receive=true;
    assert(pen_copy_client_complete(c)==PEN_COPY_PENDING && pen_copy_client_deadline_ns(c)==deadline);
    enum pen_copy_outcome outcome;
    while((outcome=pen_copy_client_complete(c))==PEN_COPY_PENDING){
        assert(pen_copy_client_deadline_ns(c)==deadline && pen_copy_client_fd(c)==socket);
        struct pollfd p={.fd=socket,.events=POLLIN};
        assert(poll(&p,1,2)>=0);
    }
    assert(outcome==PEN_COPY_READY && c->pinned[0]<0 && c->pinned[1]<0);
    assert(pen_copy_client_complete(c)==PEN_COPY_IDLE && pen_copy_client_fd(c)==-1 && !pen_copy_client_deadline_ns(c));
    for(unsigned y=0;y<16;++y)assert(!memcmp(a+y*80,b+y*128,19*4));
}
static void asynchronous_failures(const char *root,int source,int destination)
{
    unsigned before=fd_count();
    for(unsigned fault=0;fault<5;++fault){
        struct pen_copy_client *c=pen_copy_client_create(root);assert(c);
        clock_mode=2;clock_value=1000000000u;suppress_reap=true;
        assert(pen_copy_client_submit(c,source,destination,19,16,80,128)==PEN_COPY_PENDING);
        uint64_t deadline=pen_copy_client_deadline_ns(c);int pins[]={c->pinned[0],c->pinned[1]};
        int timer=timerfd_create(CLOCK_MONOTONIC,TFD_CLOEXEC|TFD_NONBLOCK);assert(timer>=0);
        struct itimerspec interval={.it_interval={0,1000000},.it_value={0,1000000}};
        assert(!timerfd_settime(timer,0,&interval,NULL));
        /* The worker is genuinely stuck in imcopy. Independent event-loop
         * callbacks must run before its deadline, not after a blocking wait. */
        for(unsigned tick=0;tick<5;++tick){
            struct pollfd fds[]={{.fd=pen_copy_client_fd(c),.events=POLLIN},{.fd=timer,.events=POLLIN}};
            assert(poll(fds,2,100)>0 && fds[1].revents&POLLIN && !fds[0].revents);
            uint64_t count;assert(read(timer,&count,sizeof(count))==sizeof(count) && count);
            assert(pen_copy_client_complete(c)==PEN_COPY_PENDING && pen_copy_client_deadline_ns(c)==deadline);
            assert(c->pinned[0]==pins[0] && c->pinned[1]==pins[1]);
        }
        close(timer);
        if(fault==0)clock_value=deadline;
        if(fault==1)clock_mode=1;
        if(fault==2)clock_value-=1000;
        if(fault==3)assert(pen_copy_client_retire(c)==PEN_COPY_RETIRING);
        if(fault==4){assert(!shutdown(c->socket,SHUT_RDWR));}
        assert(pen_copy_client_complete(c)==PEN_COPY_RETIRING && c->disabled);
        assert(pen_copy_client_fd(c)==-1 && !pen_copy_client_deadline_ns(c));
        assert(pen_copy_client_retirement_fd(c)>=0);
        assert(fcntl(pins[0],F_GETFD)>=0 && fcntl(pins[1],F_GETFD)>=0);
        assert(!pen_copy_client_destroy(c));suppress_reap=false;clock_mode=0;
        assert(pen_copy_client_destroy(c) && fd_count()==before);
    }
    puts("Readiness IPC: 25 independent timer callbacks during hung requests; fixed deadlines, clocks, cancel and HUP passed");
}
static void completion_clock_failures(const char *root,int source,int destination)
{
    unsigned before=fd_count();
    for(int fault=3;fault<=5;++fault){
        struct pen_copy_client *c=pen_copy_client_create(root);assert(c);
        assert(pen_copy_client_submit(c,source,destination,19,16,80,128)==PEN_COPY_PENDING);
        struct pollfd p={.fd=pen_copy_client_fd(c),.events=POLLIN};assert(poll(&p,1,200)==1 && p.revents&POLLIN);
        clock_mode=fault;clock_value=c->last_ns;clock_reads=0;suppress_reap=true;
        assert(pen_copy_client_complete(c)==PEN_COPY_RETIRING && clock_reads==2);
        assert(c->disabled && c->pinned[0]>=0 && c->pinned[1]>=0);
        clock_mode=0;suppress_reap=false;assert(pen_copy_client_destroy(c) && fd_count()==before);
    }
}
static void stale_acknowledgement(const char *root,int source,int destination)
{
    unsigned before=fd_count();struct pen_copy_client *c=pen_copy_client_create(root);assert(c);
    assert(pen_copy_client_run(c,source,destination,19,16,80,128)==PEN_COPY_READY);
    assert(pen_copy_client_submit(c,source,destination,19,16,80,128)==PEN_COPY_PENDING && c->sequence==2);
    int pins[]={c->pinned[0],c->pinned[1]};suppress_reap=true;
    struct pollfd p={.fd=pen_copy_client_fd(c),.events=POLLIN};assert(poll(&p,1,100)==1 && p.revents&POLLIN);
    assert(pen_copy_client_complete(c)==PEN_COPY_RETIRING && c->sequence==2);
    assert(c->pinned[0]==pins[0] && c->pinned[1]==pins[1] && fcntl(pins[0],F_GETFD)>=0 && fcntl(pins[1],F_GETFD)>=0);
    suppress_reap=false;assert(pen_copy_client_destroy(c) && fd_count()==before);
}
static void completed_transfer(const char *root,const char *work,int source,int destination,uint8_t *a,uint8_t *b)
{
    unsigned before=fd_count();library(root,work,0);
    struct pen_copy_client *c=pen_copy_client_create_transfer(root);assert(c);
    exact(c,source,destination,a,b);
    assert(pen_copy_client_submit(c,source,destination,19,16,80,128)==PEN_COPY_PENDING);
    struct pollfd packet={.fd=pen_copy_client_fd(c),.events=POLLIN};
    assert(poll(&packet,1,200)==1 && packet.revents&POLLIN);
    pid_t child=c->pid;clock_mode=2;clock_value=c->deadline_ns;
    assert(pen_copy_client_complete(c)==PEN_COPY_EXPIRED && !c->disabled && c->pid==child);
    assert(c->pinned[0]<0 && c->pinned[1]<0 && !pen_copy_client_deadline_ns(c));
    clock_mode=0;exact(c,source,destination,a,b);assert(c->pid==child && pen_copy_client_destroy(c));
    for(unsigned variant=13;variant<=14;++variant){
        library(root,work,variant);a[0]=1;c=pen_copy_client_create_transfer(root);assert(c);
        exact(c,source,destination,a,b);a[0]=0;
        assert(pen_copy_client_submit(c,source,destination,19,16,80,128)==PEN_COPY_PENDING);
        int pins[]={c->pinned[0],c->pinned[1]};child=c->pid;
        clock_mode=2;clock_value=c->deadline_ns;
        assert(pen_copy_client_complete(c)==PEN_COPY_PENDING);
        uint64_t resource=pen_copy_client_deadline_ns(c);assert(resource==c->sent_ns+100000000u);
        clock_value=resource-1;
        assert(pen_copy_client_complete(c)==PEN_COPY_PENDING && pen_copy_client_deadline_ns(c)==resource);
        assert(fcntl(pins[0],F_GETFD)>=0 && fcntl(pins[1],F_GETFD)>=0);
        if(variant==14){
            a[0]=1;packet=(struct pollfd){.fd=pen_copy_client_fd(c),.events=POLLIN};
            assert(poll(&packet,1,200)==1 && packet.revents&POLLIN);
            assert(pen_copy_client_complete(c)==PEN_COPY_EXPIRED && c->pid==child && !c->disabled);
            assert(c->pinned[0]<0 && c->pinned[1]<0);
            clock_mode=0;exact(c,source,destination,a,b);
        }else {
            clock_value=resource;suppress_reap=true;
            assert(pen_copy_client_complete(c)==PEN_COPY_RETIRING);
            assert(!pen_copy_client_destroy(c) && fcntl(pins[0],F_GETFD)>=0 && fcntl(pins[1],F_GETFD)>=0);
            clock_mode=0;suppress_reap=false;
        }
        assert(pen_copy_client_destroy(c) && fd_count()==before);
    }
    library(root,work,0);
}
int main(int argc,char **argv)
{
    assert(argc==3);const char *root=argv[1],*work=argv[2];
    assert(!pen_copy_client_create(NULL) && !pen_copy_client_create("relative"));
    assert(!setenv("COPY_TEST_SECRET","not-in-worker",1));
    assert(!setenv("LD_PRELOAD","/not-in-worker/mali.so",1));
    int source=memfd_create("copy-source",MFD_CLOEXEC),destination=memfd_create("copy-destination",MFD_CLOEXEC);
    assert(source>=0 && destination>=0 && !ftruncate(source,4096) && !ftruncate(destination,4096));
    uint8_t *a=mmap(NULL,4096,PROT_READ|PROT_WRITE,MAP_SHARED,source,0);
    uint8_t *b=mmap(NULL,4096,PROT_READ|PROT_WRITE,MAP_SHARED,destination,0);
    assert(a!=MAP_FAILED && b!=MAP_FAILED);
    for(unsigned j=0;j<4096;++j)a[j]=(uint8_t)(j*83+j/23);
    wire_cases(source,destination);
    unsigned before=fd_count();library(root,work,0);
    /* Deliberately non-CLOEXEC: must be closed before the RGA constructor. */
    int sentinel=fcntl(source,F_DUPFD,70);assert(sentinel>=70);
    struct pen_copy_client *c=pen_copy_client_create(root);assert(c);
    char checked[PATH_MAX];snprintf(checked,sizeof(checked),"%s/libexec/pen-vis-copy",root);assert(safe_file(checked,true));
    snprintf(checked,sizeof(checked),"%s/libexec/visibility/librga.so.2",root);assert(safe_file(checked,false));
    pid_t child=0;unsigned persistent=0;
    for(unsigned j=0;j<24;++j){
        exact(c,source,destination,a,b);
        if(!j){child=c->pid;persistent=fd_count();}
        assert(c->pid==child && child>0 && !c->disabled && c->pinned[0]<0 && c->pinned[1]<0 && fd_count()==persistent);
    }
    for(unsigned j=0;j<8;++j)asynchronous(c,source,destination,a,b);
    assert(pen_copy_client_destroy(c));close(sentinel);assert(fd_count()==before);
    library(root,work,2);asynchronous_failures(root,source,destination);
    library(root,work,0);completion_clock_failures(root,source,destination);
    library(root,work,12);stale_acknowledgement(root,source,destination);
    completed_transfer(root,work,source,destination,a,b);
    for(unsigned fault=1;fault<=10;++fault){
        if(fault==4)continue; /* A partial-success RGA mock is checked by the caller's self-test, not the wire. */
        library(root,work,fault);c=pen_copy_client_create(root);assert(c);suppress_reap=true;
        assert(pen_copy_client_run(c,source,destination,19,16,80,128)==PEN_COPY_RETIRING);
        child=c->pid;assert(c->disabled && child>0 && c->pinned[0]>=0 && c->pinned[1]>=0);
        int pinned0=c->pinned[0],pinned1=c->pinned[1];assert(fcntl(pinned0,F_GETFD)>=0 && fcntl(pinned1,F_GETFD)>=0);
        assert(pen_copy_client_run(c,source,destination,19,16,80,128)==PEN_COPY_RETIRING && c->pid==child);
        assert(!pen_copy_client_destroy(c) && fcntl(pinned0,F_GETFD)>=0 && fcntl(pinned1,F_GETFD)>=0);
        suppress_reap=false;assert(pen_copy_client_destroy(c));assert(fd_count()==before);
    }
    library(root,work,0);
    /* Already disabled stays disabled after confirmed reap; no respawn. */
    c=pen_copy_client_create(root);assert(c);exact(c,source,destination,a,b);disable(c);
    assert(pen_copy_client_destroy(c) && fd_count()==before);
    for(unsigned fault=0;fault<7;++fault){
        c=pen_copy_client_create(root);assert(c && start(c));
        struct pen_copy_request r={.magic=PEN_COPY_MAGIC,.version=1,.sequence=1,.width=19,.height=16,
            .source_pitch=80,.destination_pitch=128,.format=PEN_COPY_FORMAT};
        int pair[]={source,destination};unsigned count=2;size_t size=sizeof(r);
        if(fault==0)r.magic=0;
        if(fault==1)r.sequence=2;
        if(fault==2)pair[1]=source;
        if(fault==3)r.height=4096; /* Insufficient backing size. */
        if(fault==4)count=0;
        if(fault==5)size=1;
        if(fault==6)r.reserved=1;
        assert(pen_copy_send(c->socket,&r,size,pair,count)==(ssize_t)size);
        int status=0;assert(waitpid(c->pid,&status,0)==c->pid && WIFEXITED(status) && WEXITSTATUS(status)==4);
        assert(pen_copy_client_destroy(c) && fd_count()==before); /* Weston-style external reap. */
    }
    /* Invalid geometry cannot spawn or mutate buffers. */
    c=pen_copy_client_create(root);assert(c);
    assert(pen_copy_client_run(c,source,destination,0,16,80,128)==PEN_COPY_DISABLED && !c->pid);
    assert(pen_copy_client_destroy(c) && fd_count()==before);
    /* Writable/absent executables are never spawned. */
    char executable[PATH_MAX];snprintf(executable,sizeof(executable),"%s/libexec/pen-vis-copy",root);
    assert(!chmod(executable,0775));c=pen_copy_client_create(root);assert(c);
    assert(pen_copy_client_run(c,source,destination,19,16,80,128)==PEN_COPY_DISABLED && !c->pid);
    assert(pen_copy_client_destroy(c) && fd_count()==before && !chmod(executable,0755));
    assert(!munmap(a,4096) && !munmap(b,4096));close(source);close(destination);
    puts("Persistent copy IPC/lifetime tests passed (host mock; not RGA hardware acceptance)");return 0;
}
