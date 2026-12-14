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
#include "pen-copy-client.h"
#include "pen-time.h"
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <time.h>

struct pen_copy_client {
    char *root;
    pid_t pid;
    int socket,process,pinned[2];
    uint64_t sequence,deadline_ns,resource_deadline_ns,last_ns,sent_ns;
    struct pen_copy_failure failure;
    struct pen_alpha_observation observation;
    bool disabled,pending,alpha,draining,observed,completion_aware;
};
static void record_failure(struct pen_copy_client *c,const char *reason,int error,uint64_t now,
    ssize_t bytes,unsigned fds,uint64_t worker_ns)
{
    if(!c || c->failure.reason)return;
    struct pollfd observations[]={{.fd=c->socket,.events=POLLIN},{.fd=c->process,.events=POLLIN}};
    /* Do not read expired replies, reap or alter ownership for diagnostics. */
    int ready=poll(observations,2,0);
    c->failure=(struct pen_copy_failure){.reason=reason,.error=error,.sequence=c->sequence,
        .sent_ns=c->sent_ns,.observed_ns=now,.deadline_ns=c->deadline_ns,
        .resource_deadline_ns=c->resource_deadline_ns,.worker_ns=worker_ns,
        .reply_bytes=bytes,.reply_fds=fds,.socket_events=ready>=0?observations[0].revents:-1,
        .process_events=ready>=0?observations[1].revents:-1};
}
const struct pen_copy_failure *pen_copy_client_failure(const struct pen_copy_client *c)
{return c && c->failure.reason?&c->failure:NULL;}
const struct pen_alpha_observation *pen_copy_client_alpha_observation(const struct pen_copy_client *c)
{return c && c->observed?&c->observation:NULL;}
static void release_pins(struct pen_copy_client *c)
{for(unsigned j=0;j<2;++j)if(c->pinned[j]>=0){close(c->pinned[j]);c->pinned[j]=-1;}}
static bool reaped(struct pen_copy_client *c)
{
    if(c->pid<=0)return true;
    int status;pid_t result=waitpid(c->pid,&status,WNOHANG);
    if(result!=c->pid){
        /* Weston's SIGCHLD source may already have reaped the child. A pidfd
         * exit notification, not ECHILD alone, proves its files are retired. */
        struct pollfd p={.fd=c->process,.events=POLLIN};
        if(result!=-1 || errno!=ECHILD || c->process<0 || poll(&p,1,0)!=1 || !(p.revents&POLLIN))return false;
    }
    c->pid=0;release_pins(c);
    if(c->process>=0){close(c->process);c->process=-1;}
    if(c->socket>=0){close(c->socket);c->socket=-1;}return true;
}
static void disable(struct pen_copy_client *c)
{
    c->disabled=true;c->pending=c->draining=false;c->deadline_ns=c->resource_deadline_ns=0;
    if(c->pid>0 && !reaped(c)){
        if(c->process>=0)syscall(SYS_pidfd_send_signal,c->process,SIGKILL,NULL,0);
        else if(c->socket>=0)shutdown(c->socket,SHUT_RDWR); /* No buffers were sent before pidfd acquisition. */
    }
}
static bool safe_file(const char *path,bool executable)
{
    struct stat st;
    return !lstat(path,&st) && S_ISREG(st.st_mode) && !(st.st_mode&0022) &&
        (st.st_uid==0 || st.st_uid==geteuid()) && (!executable || !access(path,X_OK));
}
static bool start(struct pen_copy_client *c)
{
    char *worker=NULL,*library=NULL,*libraries=NULL;int pair[2]={-1,-1},child=-1;bool ok=false;
    if(asprintf(&worker,"%s/libexec/%s",c->root,c->alpha?"pen-alpha-reader":"pen-vis-copy")<0 ||
        (!c->alpha && asprintf(&library,"%s/libexec/visibility/librga.so.2",c->root)<0) ||
        asprintf(&libraries,"LD_LIBRARY_PATH=%s/lib",c->root)<0)goto done;
    if(!safe_file(worker,true) || (!c->alpha && !safe_file(library,false)) || socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair))goto done;
    child=fcntl(pair[1],F_DUPFD_CLOEXEC,64);if(child<0)goto done;
    posix_spawn_file_actions_t actions;posix_spawnattr_t attributes;
    if(posix_spawn_file_actions_init(&actions))goto done;
    if(posix_spawnattr_init(&attributes)){posix_spawn_file_actions_destroy(&actions);goto done;}
    int result=posix_spawn_file_actions_addclose(&actions,pair[0]);
    if(!result)result=posix_spawn_file_actions_adddup2(&actions,child,3);
    if(!result && pair[1]!=3)result=posix_spawn_file_actions_addclose(&actions,pair[1]);
    if(!result)result=posix_spawn_file_actions_addclose(&actions,child);
    if(!result){
        /* Only the optional async worker needs closefrom. Never start it on
         * older libc with an incomplete inherited-descriptor policy. */
        int (*closefrom_action)(posix_spawn_file_actions_t *,int) =
            dlsym(RTLD_DEFAULT,"posix_spawn_file_actions_addclosefrom_np");
        result=closefrom_action?closefrom_action(&actions,4):ENOTSUP;
    }
    sigset_t mask,defaults;sigemptyset(&mask);sigemptyset(&defaults);
    for(unsigned j=0;j<3;++j)sigaddset(&defaults,(int[]){SIGTERM,SIGINT,SIGHUP}[j]);
    if(!result)result=posix_spawnattr_setsigmask(&attributes,&mask);
    if(!result)result=posix_spawnattr_setsigdefault(&attributes,&defaults);
    if(!result)result=posix_spawnattr_setflags(&attributes,POSIX_SPAWN_SETSIGMASK|POSIX_SPAWN_SETSIGDEF);
    char parent[32];snprintf(parent,sizeof(parent),"%ld",(long)getpid());
    char *argv[]={worker,c->alpha?parent:library,c->alpha?NULL:parent,NULL};
    /* No inherited Mali preload/search path, user URL, display or private data. */
    char *env[]={libraries,"PATH=/usr/bin:/bin","LANG=C",NULL};
    if(!result)result=posix_spawn(&c->pid,worker,&actions,&attributes,argv,env);
    posix_spawnattr_destroy(&attributes);posix_spawn_file_actions_destroy(&actions);
    if(result){c->pid=0;errno=result;goto done;}
    c->socket=pair[0];pair[0]=-1;
    /* This client is owned by Weston's main context; its SIGCHLD source cannot
     * dispatch during spawn/open. No request is sent without this identity. */
    c->process=(int)syscall(SYS_pidfd_open,c->pid,0);
    if(c->process<0){disable(c);goto done;}
    int flags=fcntl(c->socket,F_GETFL);if(flags<0 || fcntl(c->socket,F_SETFL,flags|O_NONBLOCK)){disable(c);goto done;}
    ok=true;
done:
    if(child>=0)close(child);
    for(unsigned j=0;j<2;++j)if(pair[j]>=0)close(pair[j]);
    free(worker);free(library);free(libraries);return ok;
}
struct pen_copy_client *pen_copy_client_create(const char *root)
{
    if(!root || root[0]!='/' || strlen(root)>PATH_MAX-80)return NULL;
    struct pen_copy_client *c=calloc(1,sizeof(*c));if(!c)return NULL;
    c->root=strdup(root);c->socket=c->process=c->pinned[0]=c->pinned[1]=-1;
    if(!c->root){free(c);return NULL;}return c;
}
struct pen_copy_client *pen_copy_client_create_alpha(const char *root)
{
    struct pen_copy_client *c=pen_copy_client_create(root);
    if(c)c->alpha=c->completion_aware=true;
    return c;
}
struct pen_copy_client *pen_copy_client_create_transfer(const char *root)
{
    struct pen_copy_client *c=pen_copy_client_create(root);
    if(c)c->completion_aware=true;
    return c;
}
enum pen_copy_outcome pen_copy_client_retire(struct pen_copy_client *c)
{
    if(!c)return PEN_COPY_DISABLED;
    disable(c);return reaped(c)?PEN_COPY_DISABLED:PEN_COPY_RETIRING;
}
static enum pen_copy_outcome prepare_submit(struct pen_copy_client *c)
{
    if(!c)return PEN_COPY_DISABLED;
    if(c->disabled)return reaped(c)?PEN_COPY_DISABLED:PEN_COPY_RETIRING;
    if(c->pending)return PEN_COPY_BUSY;
    if(c->sequence==UINT64_MAX){
        record_failure(c,"sequence-exhausted",0,0,-1,0,0);
        disable(c);return reaped(c)?PEN_COPY_DISABLED:PEN_COPY_RETIRING;
    }
    c->failure=(struct pen_copy_failure){0};
    c->observed=false;
    return PEN_COPY_IDLE;
}
static enum pen_copy_outcome wrong_protocol(struct pen_copy_client *c)
{
    if(c && c->disabled)return reaped(c)?PEN_COPY_DISABLED:PEN_COPY_RETIRING;
    return c && c->pending?PEN_COPY_BUSY:PEN_COPY_DISABLED;
}
static enum pen_copy_outcome send_job(struct pen_copy_client *c,const void *request,size_t size,
    const int *fds,unsigned count,bool first)
{
    const char *reason="spawn";
    c->sent_ns=0;
    if(!c->pid && !start(c))goto fail;
    reason="source-pin";
    for(unsigned i=0;i<count;++i){c->pinned[i]=fcntl(fds[i],F_DUPFD_CLOEXEC,0);if(c->pinned[i]<0)goto fail;}
    struct timespec stamp;uint64_t now;
    const uint64_t budget=first?200000000u:30000000u;
    const uint64_t resource_budget=c->completion_aware && !first?100000000u:budget;
    if(c->completion_aware){
        reason="send-clock";
        if(!pen_time_now(&stamp,&now) || now>UINT64_MAX-resource_budget)goto fail;
    }
    reason="send";
    if(pen_copy_send(c->socket,request,size,c->pinned,count)!=(ssize_t)size)goto fail;
    reason="send-clock";
    if(!c->completion_aware && (!pen_time_now(&stamp,&now) || now>UINT64_MAX-resource_budget))goto fail;
    c->sent_ns=c->last_ns=now;c->deadline_ns=now+budget;c->resource_deadline_ns=now+resource_budget;
    c->pending=true;c->draining=false;return PEN_COPY_PENDING;
fail:
    record_failure(c,reason,errno,0,-1,0,0);
    disable(c);
    if(c->pid<=0)release_pins(c);
    return reaped(c)?PEN_COPY_DISABLED:PEN_COPY_RETIRING;
}
enum pen_copy_outcome pen_copy_client_submit(struct pen_copy_client *c,int source,int destination,
    uint32_t width,uint32_t height,uint32_t source_pitch,uint32_t destination_pitch)
{
    if(c && c->alpha)return wrong_protocol(c);
    enum pen_copy_outcome state=prepare_submit(c);if(state!=PEN_COPY_IDLE)return state;
    bool first=!c->sequence;
    struct pen_copy_request request={.magic=PEN_COPY_MAGIC,.version=1,.sequence=++c->sequence,
        .width=width,.height=height,.source_pitch=source_pitch,.destination_pitch=destination_pitch,.format=PEN_COPY_FORMAT};
    if(!pen_copy_valid(&request)){
        record_failure(c,"geometry",0,0,-1,0,0);return pen_copy_client_retire(c);
    }
    int fds[]={source,destination};return send_job(c,&request,sizeof(request),fds,2,first);
}
enum pen_copy_outcome pen_copy_client_submit_alpha(struct pen_copy_client *c,int source,const struct pen_alpha_request *geometry)
{
    if(!c || !c->alpha || !geometry)return wrong_protocol(c);
    enum pen_copy_outcome state=prepare_submit(c);if(state!=PEN_COPY_IDLE)return state;
    bool first=!c->sequence;
    struct pen_alpha_request request=*geometry;
    request.magic=PEN_ALPHA_MAGIC;request.version=PEN_ALPHA_VERSION;request.sequence=++c->sequence;
    if(!pen_alpha_valid(&request)){
        record_failure(c,"geometry",0,0,-1,0,0);return pen_copy_client_retire(c);
    }
    return send_job(c,&request,sizeof(request),&source,1,first);
}
int pen_copy_client_fd(const struct pen_copy_client *c)
{return c && c->pending && !c->disabled?c->socket:-1;}
int pen_copy_client_retirement_fd(const struct pen_copy_client *c)
{return c && c->disabled && c->pid>0?c->process:-1;}
uint64_t pen_copy_client_deadline_ns(const struct pen_copy_client *c)
{return c && c->pending && !c->disabled?(c->draining?c->resource_deadline_ns:c->deadline_ns):0;}
static enum pen_copy_outcome complete_job(struct pen_copy_client *c,struct pen_alpha_reply *alpha)
{
    if(!c)return PEN_COPY_DISABLED;
    if(c->disabled)return reaped(c)?PEN_COPY_DISABLED:PEN_COPY_RETIRING;
    if(!c->pending)return PEN_COPY_IDLE;
    struct timespec stamp;uint64_t now=0,worker_ns=0;
    const char *reason="receive-clock";int error=0;ssize_t bytes=-1;unsigned count=0;
    if(!pen_time_now(&stamp,&now)){error=errno;goto fail;}
    reason="clock-backwards";if(now<c->last_ns)goto fail;
    bool expired_before=now>=c->deadline_ns;
    reason="deadline-before-receive";if(expired_before && !c->completion_aware)goto fail;
    c->last_ns=now;
    union {struct pen_copy_reply copy;struct pen_alpha_reply alpha;} reply={0};
    size_t size=c->alpha?sizeof(reply.alpha):sizeof(reply.copy);
    int fds[2];
    bytes=pen_copy_receive(c->socket,&reply,size,fds,&count);
    error=bytes<0?errno:0;
    for(unsigned j=0;j<count;++j)close(fds[j]);
    if(bytes<0 && (error==EAGAIN || error==EWOULDBLOCK || error==EINTR)){
        if(expired_before){
            if(c->completion_aware && now<c->resource_deadline_ns){c->draining=true;return PEN_COPY_PENDING;}
            reason="deadline-before-receive";goto fail;
        }
        return PEN_COPY_PENDING;
    }
    reason="receive";if(bytes<0)goto fail;
    reason="peer-closed";if(!bytes)goto fail;
    reason="reply-length";if(bytes!=(ssize_t)size)goto fail;
    reason="reply-rights";if(count)goto fail;
    if(c->alpha){
        worker_ns=reply.alpha.scan_ns;
        reason="reply-magic";if(reply.alpha.magic!=PEN_ALPHA_MAGIC)goto fail;
        reason="reply-version";if(reply.alpha.version!=PEN_ALPHA_VERSION)goto fail;
        reason="reply-sequence";if(reply.alpha.sequence!=c->sequence)goto fail;
        reason="reply-covered";if(reply.alpha.covered>1)goto fail;
        reason="reply-reserved";if(reply.alpha.reserved)goto fail;
        reason="worker-duration";if(worker_ns>(c->sequence==1?200000000u:30000000u))goto fail;
    }else {
        reason="reply-magic";if(reply.copy.magic!=PEN_COPY_MAGIC)goto fail;
        reason="reply-version";if(reply.copy.version!=1)goto fail;
        reason="reply-sequence";if(reply.copy.sequence!=c->sequence)goto fail;
        reason="reply-status";if(reply.copy.status)goto fail;
        reason="reply-reserved";if(reply.copy.reserved)goto fail;
    }
    reason="complete-clock";if(!pen_time_now(&stamp,&now)){error=errno;goto fail;}
    reason="clock-backwards";if(now<c->last_ns)goto fail;
    if(c->alpha){
        reason="reply-timing";
        if(!pen_alpha_timing_valid(&reply.alpha.timing,worker_ns,c->sent_ns,now))goto fail;
        c->observation=(struct pen_alpha_observation){.sequence=c->sequence,.sent_ns=c->sent_ns,
            .observed_ns=now,.worker=reply.alpha.timing,.expired=expired_before || now>=c->deadline_ns};
        c->observed=true;
    }
    bool expired=expired_before || now>=c->deadline_ns;
    reason=expired_before?"deadline-before-receive":"deadline-after-receive";
    if(expired){
        if(!c->completion_aware)goto fail;
        /* Valid alpha/copy replies prove READ END or synchronous RGA/import
         * completion, not freshness: discard the result,
         * finish this source lease, and require an entirely new authority job.
         * No late/missing/invalid reply may return READY or extend a deadline. */
        record_failure(c,reason,0,now,bytes,count,worker_ns);
    }
    c->last_ns=now;
    c->pending=c->draining=false;c->deadline_ns=c->resource_deadline_ns=0;release_pins(c);
    if(expired)return PEN_COPY_EXPIRED;
    if(alpha)*alpha=reply.alpha;
    return PEN_COPY_READY;
fail:
    record_failure(c,reason,error,now,bytes,count,worker_ns);
    return pen_copy_client_retire(c);
}
enum pen_copy_outcome pen_copy_client_complete(struct pen_copy_client *c)
{return c && c->alpha?wrong_protocol(c):complete_job(c,NULL);}
enum pen_copy_outcome pen_copy_client_complete_alpha(struct pen_copy_client *c,struct pen_alpha_reply *reply)
{
    if(reply)memset(reply,0,sizeof(*reply));
    return !c || !c->alpha || !reply?wrong_protocol(c):complete_job(c,reply);
}
enum pen_copy_outcome pen_copy_client_run(struct pen_copy_client *c,int source,int destination,
    uint32_t width,uint32_t height,uint32_t source_pitch,uint32_t destination_pitch)
{
    enum pen_copy_outcome outcome=pen_copy_client_submit(c,source,destination,width,height,source_pitch,destination_pitch);
    while(outcome==PEN_COPY_PENDING){
        outcome=pen_copy_client_complete(c);
        if(outcome!=PEN_COPY_PENDING)break;
        /* complete() checked the deadline against last_ns without resetting it. */
        uint64_t deadline=pen_copy_client_deadline_ns(c);
        if(deadline<=c->last_ns)return pen_copy_client_retire(c);
        uint64_t remaining=deadline-c->last_ns;
        struct pollfd p={.fd=pen_copy_client_fd(c),.events=POLLIN};
        int ready=poll(&p,1,(int)((remaining+999999)/1000000));
        if(ready<0 && errno==EINTR)continue;
        if(ready<0 || (ready && (!(p.revents&POLLIN) || p.revents&(POLLERR|POLLNVAL)))){
            record_failure(c,"poll",ready<0?errno:0,c->last_ns,-1,0,0);
            return pen_copy_client_retire(c);
        }
    }
    return outcome;
}
bool pen_copy_client_destroy(struct pen_copy_client *c)
{
    if(!c)return true;
    if(c->socket>=0)shutdown(c->socket,SHUT_RDWR);
    for(unsigned tries=0;!reaped(c);++tries){
        if(tries==2)disable(c);
        if(tries==40)return false;
        struct timespec delay={0,5000000};nanosleep(&delay,NULL);
    }
    release_pins(c);if(c->socket>=0)close(c->socket);
    free(c->root);free(c);return true;
}
