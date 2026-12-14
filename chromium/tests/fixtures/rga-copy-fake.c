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
 * Host-only IPC/lifetime fixture, not a model of real RGA completion. */
#define _GNU_SOURCE
#include "rga-copy-abi.h"
#include "../../platform/pen-copy-wire.h"
#include <assert.h>
#include <dirent.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#ifndef COPY_FAULT
#define COPY_FAULT 0
#endif
extern char **environ;
__attribute__((constructor)) static void check_environment(void)
{
    for(char **v=environ;*v;++v)
        assert(!strncmp(*v,"LD_LIBRARY_PATH=",16) || !strncmp(*v,"PATH=",5) || !strcmp(*v,"LANG=C"));
    assert(!getenv("LD_PRELOAD") && !getenv("COPY_TEST_SECRET"));
    DIR *dir=opendir("/proc/self/fd");assert(dir);struct dirent *e;
    while((e=readdir(dir)))if(e->d_name[0]!='.'){
        int fd=atoi(e->d_name);assert(fd<=3 || fd==dirfd(dir));
    }
    closedir(dir);
}
struct shape {int fd,width,height,pitch;};
rga_buffer_handle_t importbuffer_fd(int fd,im_handle_param_t *p)
{assert(p->format==RK_FORMAT_BGRA_8888);return COPY_FAULT==10?0:(rga_buffer_handle_t)(fd+1);}
rga_buffer_t wrapbuffer_handle_t(rga_buffer_handle_t handle,int w,int h,int ws,int hs,int format)
{
    assert(h==hs && format==RK_FORMAT_BGRA_8888);
    struct shape s={.fd=(int)handle-1,.width=w,.height=h,.pitch=ws*4};
    rga_buffer_t b={0};memcpy(&b,&s,sizeof(s));return b;
}
int releasebuffer_handle(rga_buffer_handle_t handle)
{assert(handle);return COPY_FAULT==3?-1:IM_STATUS_SUCCESS;}
IM_STATUS imcopy_t(rga_buffer_t source,rga_buffer_t destination,int synchronous)
{
    static unsigned calls; ++calls;
    assert(synchronous==1);struct shape s,d;memcpy(&s,&source,sizeof(s));memcpy(&d,&destination,sizeof(d));
    assert(s.width==d.width && s.height==d.height);
    if(COPY_FAULT==1)return -1;
    if(COPY_FAULT==2)for(;;)pause();
    if(COPY_FAULT==13 && calls==2)for(;;)pause();
    if(COPY_FAULT==14 && calls==2){
        unsigned char ready=0;
        while(!ready){
            assert(pread(s.fd,&ready,1,0)==1);
            struct timespec wait={0,1000000};if(!ready)nanosleep(&wait,NULL);
        }
    }
    if(COPY_FAULT==5)_exit(0);
    if(COPY_FAULT>=6 && COPY_FAULT<=9){
        struct pen_copy_reply reply={.magic=PEN_COPY_MAGIC,.version=1,.sequence=COPY_FAULT==6?999:1};
        if(COPY_FAULT==9)reply.magic=0;
        assert(pen_copy_send(3,&reply,COPY_FAULT==8?1:sizeof(reply),&s.fd,COPY_FAULT==7?1:0)>0);
        _exit(0);
    }
    size_t sb=(size_t)s.pitch*s.height,db=(size_t)d.pitch*d.height;
    void *src=mmap(NULL,sb,PROT_READ,MAP_SHARED,s.fd,0),*dst=mmap(NULL,db,PROT_READ|PROT_WRITE,MAP_SHARED,d.fd,0);
    assert(src!=MAP_FAILED && dst!=MAP_FAILED);
    int rows=COPY_FAULT==4?1:s.height;
    for(int y=0;y<rows;++y)memcpy((char *)dst+(size_t)y*d.pitch,(char *)src+(size_t)y*s.pitch,(size_t)s.width*4);
    assert(!munmap(src,sb) && !munmap(dst,db));
    if(COPY_FAULT==12){
        /* The normal worker will also ACK this completed first request. */
        struct pen_copy_reply reply={.magic=PEN_COPY_MAGIC,.version=1,.sequence=1};
        assert(pen_copy_send(3,&reply,sizeof(reply),NULL,0)==sizeof(reply));
    }
    return IM_STATUS_SUCCESS;
}
