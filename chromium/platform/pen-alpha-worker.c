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
 * CPU-only full alpha reader experiment, owned by a private socketpair.
 * No GPU/RGA loader, DRM queries/commits, input device or pixel export.
 */
#define _GNU_SOURCE
#include "pen-alpha-scan.h"
#include "pen-time.h"
#include <fcntl.h>
#include <limits.h>
#include <linux/dma-buf.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/stat.h>

static bool access_source(int fd,uint64_t flags)
{
    struct dma_buf_sync sync={.flags=flags};int status;
    do{status=ioctl(fd,DMA_BUF_IOCTL_SYNC,&sync);}while(status<0 && errno==EINTR);
    return !status;
}
static bool sample(uint64_t *value,uint64_t *last)
{
    struct timespec stamp;
    if(!pen_time_now(&stamp,value) || *value<*last)return false;
    *last=*value;return true;
}
static bool cpu_sample(uint64_t *value)
{
    struct timespec t;
    if(clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t) || t.tv_sec<0 || t.tv_nsec<0 || t.tv_nsec>=1000000000L ||
        (uint64_t)t.tv_sec>(UINT64_MAX-(uint64_t)t.tv_nsec)/1000000000u)return false;
    *value=(uint64_t)t.tv_sec*1000000000u+t.tv_nsec;return true;
}
static bool read_source(int fd,const struct pen_alpha_request *r,struct pen_alpha_reply *reply,uint64_t *last)
{
    struct stat st;uint64_t bytes=pen_alpha_bytes(r);
    if(fstat(fd,&st) || !st.st_ino || st.st_size<=0 || (uint64_t)st.st_size<bytes ||
        (uint64_t)st.st_size>PEN_ALPHA_MAX_BYTES)return false;
    uint8_t *pixels=mmap(NULL,(size_t)bytes,PROT_READ,MAP_SHARED,fd,0);
    if(pixels==MAP_FAILED)return false;
    bool synced=false,ok=false;
    if(!sample(&reply->timing.mapped_ns,last))goto done;
    synced=access_source(fd,DMA_BUF_SYNC_START|DMA_BUF_SYNC_READ);
    if(!synced || !sample(&reply->timing.synced_ns,last))goto done;
    reply->covered=pen_alpha_covered(r,pixels);
    if(!sample(&reply->timing.scanned_ns,last))goto done;
    reply->scan_ns=reply->timing.scanned_ns-reply->timing.synced_ns;
    ok=access_source(fd,DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ);
    synced=false;
    if(!sample(&reply->timing.ended_ns,last))ok=false;
done:
    if(synced && !access_source(fd,DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ))ok=false;
    if(munmap(pixels,(size_t)bytes))ok=false;
    return ok;
}
int main(int argc,char **argv)
{
    if(argc!=2 || !*argv[1] || strspn(argv[1],"0123456789")!=strlen(argv[1]))return 2;
    char *end;errno=0;long parent=strtol(argv[1],&end,10);
    if(errno || *end || parent<2 || parent>INT_MAX || getppid()!=parent)return 2;
    struct ucred peer;socklen_t length=sizeof(peer),type_length=sizeof(int);int type=0;
    if(getsockopt(3,SOL_SOCKET,SO_PEERCRED,&peer,&length) || length!=sizeof(peer) ||
        peer.pid!=parent || peer.uid!=geteuid() || getsockopt(3,SOL_SOCKET,SO_TYPE,&type,&type_length) ||
        type!=SOCK_SEQPACKET || prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=parent)return 2;
    if(close_range(4,~0u,0) && errno!=ENOSYS)return 2;
    uint64_t sequence=0,last=0;
    for(;;){
        struct pen_alpha_request request={0};int fds[2];unsigned count=0;
        ssize_t bytes=pen_copy_receive(3,&request,sizeof(request),fds,&count);
        if(!bytes && !count)return 0;
        if(bytes!=sizeof(request) || count!=1 || !pen_alpha_valid(&request) ||
            sequence==UINT64_MAX || request.sequence!=sequence+1){
            for(unsigned i=0;i<count;++i)close(fds[i]);
            return 4;
        }
        sequence=request.sequence;
        struct pen_alpha_reply reply={.magic=PEN_ALPHA_MAGIC,.version=PEN_ALPHA_VERSION,.sequence=sequence};
        uint64_t cpu_begin=0,cpu_end=0;
        bool ok=sample(&reply.timing.received_ns,&last);
        bool cpu_begin_ok=cpu_sample(&cpu_begin);
        if(ok)ok=read_source(fds[0],&request,&reply,&last);
        close(fds[0]);
        bool cpu_end_ok=cpu_sample(&cpu_end);
        if(!sample(&reply.timing.completed_ns,&last))ok=false;
        reply.timing.cpu_ns=cpu_begin_ok && cpu_end_ok && cpu_end>=cpu_begin &&
            reply.timing.completed_ns>=reply.timing.received_ns &&
            cpu_end-cpu_begin<=reply.timing.completed_ns-reply.timing.received_ns?
            cpu_end-cpu_begin:PEN_ALPHA_CPU_UNKNOWN;
        /* Errors/unknown completion cannot masquerade as a CLEAR reply.
         * The caller retains its source until confirmed process exit. */
        if(!ok)return 5;
        if(pen_copy_send(3,&reply,sizeof(reply),NULL,0)!=sizeof(reply))return 6;
    }
}
