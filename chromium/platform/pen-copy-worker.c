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
 * One private synchronous RGA context. No DRM operations or input authority.
 * Unknown completion fails by process exit, not by returning buffers early.
 */
#define _GNU_SOURCE
#include "pen-copy-wire.h"
#include <dlfcn.h>
#include <errno.h>
#include <limits.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#ifndef PEN_VIS_COPY_ABI
#define PEN_VIS_COPY_ABI <im2d.h>
#endif
#include PEN_VIS_COPY_ABI

_Static_assert(sizeof(rga_buffer_t)==96 && sizeof(im_handle_param_t)==12,"Unexpected IM2D ABI");
static int rejected(const char *stage,int code)
{fprintf(stderr,"Visibility copy worker rejected stage=%s errno=%d\n",stage,errno);return code;}

static bool valid_pair(const struct pen_copy_request *r,const int *fds)
{
    struct stat a,b;
    return !fstat(fds[0],&a) && !fstat(fds[1],&b) && a.st_ino && b.st_ino &&
        (a.st_dev!=b.st_dev || a.st_ino!=b.st_ino) && a.st_size>0 && b.st_size>0 &&
        (uint64_t)a.st_size>=(uint64_t)r->source_pitch*r->height &&
        (uint64_t)b.st_size>=(uint64_t)r->destination_pitch*r->height;
}

int main(int argc,char **argv)
{
    if(argc!=3 || argv[1][0]!='/' || !*argv[2] || strspn(argv[2],"0123456789")!=strlen(argv[2]))return rejected("arguments",2);
    char *end;errno=0;long parent=strtol(argv[2],&end,10);
    if(errno || *end || parent<2 || parent>INT_MAX || getppid()!=parent)return rejected("parent",2);
    struct ucred peer; socklen_t length=sizeof(peer);int type;
    socklen_t type_length=sizeof(type);
    if(getsockopt(3,SOL_SOCKET,SO_PEERCRED,&peer,&length) || length!=sizeof(peer) ||
        peer.pid!=parent || peer.uid!=geteuid() || getsockopt(3,SOL_SOCKET,SO_TYPE,&type,&type_length) ||
        type!=SOCK_SEQPACKET || prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=parent)return rejected("peer",2);
    /* spawn closes inherited descriptors before the loader runs. */
    if(close_range(4,~0u,0) && errno!=ENOSYS)return rejected("descriptors",2);
    struct stat library;
    if(lstat(argv[1],&library) || !S_ISREG(library.st_mode) || (library.st_mode&0022) ||
        (library.st_uid && library.st_uid!=geteuid()))return rejected("library-file",2);
    void *module=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL);if(!module)return rejected("library-load",3);
    __typeof__(&importbuffer_fd) import=dlsym(module,"importbuffer_fd");
    __typeof__(&wrapbuffer_handle_t) wrap=dlsym(module,"wrapbuffer_handle_t");
    __typeof__(&releasebuffer_handle) release=dlsym(module,"releasebuffer_handle");
    __typeof__(&imcopy_t) copy=dlsym(module,"imcopy_t");
    if(!import || !wrap || !release || !copy)return 3;
    uint64_t sequence=0;
    for(;;){
        struct pen_copy_request r={0};int fds[2];unsigned count=0;
        ssize_t bytes=pen_copy_receive(3,&r,sizeof(r),fds,&count);
        if(!bytes && !count)return 0;
        if(bytes!=sizeof(r) || count!=2 || !pen_copy_valid(&r) ||
            sequence==UINT64_MAX || r.sequence!=sequence+1 || !valid_pair(&r,fds)){
            for(unsigned j=0;j<count;++j)close(fds[j]);
            return 4;
        }
        sequence=r.sequence;
        im_handle_param_t sp={.width=r.source_pitch/4,.height=r.height,.format=RK_FORMAT_BGRA_8888};
        im_handle_param_t dp={.width=r.destination_pitch/4,.height=r.height,.format=RK_FORMAT_BGRA_8888};
        rga_buffer_handle_t source=import(fds[0],&sp),destination=import(fds[1],&dp);
        /* A failed import/copy/release may leave kernel work outstanding. Only
         * exit can retire this context; never ACK or explicitly release it. */
        if(!source || !destination)_exit(5);
        rga_buffer_t src=wrap(source,r.width,r.height,r.source_pitch/4,r.height,RK_FORMAT_BGRA_8888);
        rga_buffer_t dst=wrap(destination,r.width,r.height,r.destination_pitch/4,r.height,RK_FORMAT_BGRA_8888);
        if(copy(src,dst,1)!=IM_STATUS_SUCCESS)_exit(6);
        if(release(source)!=IM_STATUS_SUCCESS || release(destination)!=IM_STATUS_SUCCESS)_exit(7);
        close(fds[0]);close(fds[1]);
        struct pen_copy_reply reply={.magic=PEN_COPY_MAGIC,.version=1,.sequence=sequence};
        if(pen_copy_send(3,&reply,sizeof(reply),NULL,0)!=sizeof(reply))return 8;
    }
}
