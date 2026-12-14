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
 * Own dumb buffers only: no framebuffer creation, master, plane or modeset.
 * Probe timing is not an integrated browser/visibility-authority measurement.
 */
#define _GNU_SOURCE
#include "../platform/pen-alpha-wire.h"
#include "../platform/pen-time.h"
#include <fcntl.h>
#include <linux/dma-buf.h>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <xf86drm.h>
#include <drm_mode.h>

struct buffer {struct drm_mode_create_dumb dumb;uint8_t *pixels;int prime;};
static uint64_t now_ns(void){struct timespec stamp;uint64_t ns;return pen_time_now(&stamp,&ns)?ns:0;}
static bool sync_buffer(int fd,uint64_t flags)
{struct dma_buf_sync sync={.flags=flags};return !ioctl(fd,DMA_BUF_IOCTL_SYNC,&sync);}
static void destroy(int card,struct buffer *b)
{
    if(b->pixels)munmap(b->pixels,b->dumb.size);
    if(b->prime>=0)close(b->prime);
    if(b->dumb.handle){struct drm_mode_destroy_dumb d={.handle=b->dumb.handle};ioctl(card,DRM_IOCTL_MODE_DESTROY_DUMB,&d);}
    *b=(struct buffer){.prime=-1};
}
static bool allocate(int card,struct buffer *b,unsigned w,unsigned h)
{
    b->dumb=(struct drm_mode_create_dumb){.width=w,.height=h,.bpp=32};
    if(ioctl(card,DRM_IOCTL_MODE_CREATE_DUMB,&b->dumb))return false;
    struct drm_mode_map_dumb map={.handle=b->dumb.handle};
    if(b->dumb.size>PEN_ALPHA_MAX_BYTES || b->dumb.pitch<w*4 || ioctl(card,DRM_IOCTL_MODE_MAP_DUMB,&map) ||
        drmPrimeHandleToFD(card,b->dumb.handle,DRM_CLOEXEC|DRM_RDWR,&b->prime))return false;
    b->pixels=mmap(NULL,b->dumb.size,PROT_READ|PROT_WRITE,MAP_SHARED,card,map.offset);
    if(b->pixels==MAP_FAILED){b->pixels=NULL;return false;}return true;
}
static uint32_t word(unsigned x,unsigned y,bool opaque)
{return (((x*7919u+y*104729u)^0x00abcdefu)&0x00ffffffu) | (opaque?0x80000000u:0);}
static bool pattern(struct buffer *b,bool write,bool opaque)
{
    if(!sync_buffer(b->prime,DMA_BUF_SYNC_START|(write?DMA_BUF_SYNC_WRITE:DMA_BUF_SYNC_READ)))return false;
    bool ok=true;
    for(unsigned y=0;y<b->dumb.height;++y){
        uint32_t *row=(void *)(b->pixels+(size_t)y*b->dumb.pitch);
        for(unsigned x=0;x<b->dumb.width;++x){
            uint32_t value=word(x,y,opaque && x==b->dumb.width-1 && y==b->dumb.height-1);
            if(write)row[x]=value;else if(row[x]!=value)ok=false;
        }
    }
    return sync_buffer(b->prime,DMA_BUF_SYNC_END|(write?DMA_BUF_SYNC_WRITE:DMA_BUF_SYNC_READ)) && ok;
}
static bool stop(pid_t pid,int *status)
{
    for(unsigned attempt=0;attempt<200;++attempt){
        pid_t result=waitpid(pid,status,WNOHANG);
        if(result==pid)return true;
        if(result<0)return false;
        if(attempt==20)kill(pid,SIGKILL);
        struct timespec pause={0,5000000};nanosleep(&pause,NULL);
    }
    return false;
}
static bool neutral_reader(pid_t pid,const char *expected)
{
    char path[64],exe[4096],line[4096];snprintf(path,sizeof(path),"/proc/%ld/exe",(long)pid);
    ssize_t length=readlink(path,exe,sizeof(exe)-1);
    if(length<1 || length>=(ssize_t)sizeof(exe)-1)return false;
    exe[length]=0;if(strcmp(exe,expected))return false;
    snprintf(path,sizeof(path),"/proc/%ld/maps",(long)pid);FILE *maps=fopen(path,"r");
    if(!maps)return false;
    bool ok=true,libc=false;
    while(fgets(line,sizeof(line),maps)){
        if(strstr(line,"libmali") || strstr(line,"libMali") || strstr(line,"libEGL") ||
            strstr(line,"libGLES") || strstr(line,"librga"))ok=false;
        if(strstr(line,"libc.so"))libc=true;
    }
    if(ferror(maps))ok=false;
    fclose(maps);return ok && libc;
}
int main(int argc,char **argv)
{
    if(argc!=3 || argv[1][0]!='/' || argv[2][0]!='/')return 2;
    pid_t owner=getppid();
    if(owner<2 || prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=owner)return 2;
    alarm(15);
    int card=open("/dev/dri/card0",O_RDWR|O_CLOEXEC),socket=-1,result=1,status=0;
    if(card<0)return 2;
    drmVersionPtr version=drmGetVersion(card);
    bool rockchip=version && version->name_len==8 && !memcmp(version->name,"rockchip",8);
    drmFreeVersion(version);if(!rockchip){close(card);return 2;}
    int pair[2];pid_t pid=0;struct buffer b={.prime=-1};uint64_t sequence=0;
    if(socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair)){close(card);return 2;}
    char parent[32],*libraries=NULL;snprintf(parent,sizeof(parent),"%ld",(long)getpid());
    if(asprintf(&libraries,"LD_LIBRARY_PATH=%s",argv[2])<0){close(card);close(pair[0]);close(pair[1]);return 2;}
    posix_spawn_file_actions_t actions;
    int code=posix_spawn_file_actions_init(&actions);
    if(!code){
        code=posix_spawn_file_actions_adddup2(&actions,pair[1],3);
        if(!code)code=posix_spawn_file_actions_addclosefrom_np(&actions,4);
        char *arguments[]={argv[1],parent,NULL},*environment[]={libraries,"PATH=/usr/bin:/bin","LANG=C",NULL};
        if(!code)code=posix_spawn(&pid,argv[1],&actions,NULL,arguments,environment);
        posix_spawn_file_actions_destroy(&actions);
    }
    free(libraries);close(pair[1]);socket=pair[0];if(code)goto done;
    printf("{\"probe_pid\":%ld,\"reader_pid\":%ld,\"kind\":\"alpha_probe_start\"}\n",(long)getpid(),(long)pid);fflush(stdout);
    const unsigned sizes[][2]={{64,64},{960,266},{266,960},{568,1210}};
    for(unsigned shape=0;shape<4;++shape){
        if(!allocate(card,&b,sizes[shape][0],sizes[shape][1]))goto done;
        for(unsigned repeat=0;repeat<3;++repeat)for(unsigned mode=0;mode<3;++mode){
            bool opaque=mode!=0;
            if(!pattern(&b,true,opaque))goto done;
            struct pen_alpha_request request={.magic=PEN_ALPHA_MAGIC,.version=PEN_ALPHA_VERSION,.sequence=++sequence,
                .width=b.dumb.width,.height=b.dumb.height,.pitch=b.dumb.pitch,.format=PEN_COPY_FORMAT,
                .w=b.dumb.width,.h=b.dumb.height};
            if(mode==2){request.skip_x=request.width-1;request.skip_y=request.height-1;request.skip_w=request.skip_h=1;}
            uint64_t began=now_ns(),budget=sequence==1?200000000u:30000000u;
            if(!began || pen_copy_send(socket,&request,sizeof(request),&b.prime,1)!=sizeof(request))goto done;
            unsigned ticks=0;
            for(;;){
                uint64_t now=now_ns();if(!now || now<began || now-began>=budget)goto done;
                struct pollfd p={.fd=socket,.events=POLLIN};int ready=poll(&p,1,2);
                if(ready<0 && errno==EINTR)continue;
                if(ready<0 || (ready && (!(p.revents&POLLIN) || p.revents&(POLLERR|POLLNVAL))))goto done;
                if(ready)break;
                ++ticks;
            }
            struct pen_alpha_reply reply;int fds[2];unsigned count=0;
            ssize_t bytes=pen_copy_receive(socket,&reply,sizeof(reply),fds,&count);
            for(unsigned i=0;i<count;++i)close(fds[i]);
            uint64_t ended=now_ns();
            if(bytes!=sizeof(reply) || count || reply.magic!=PEN_ALPHA_MAGIC || reply.version!=PEN_ALPHA_VERSION ||
                reply.sequence!=sequence || reply.reserved || reply.covered!=(mode==1) ||
                !ended || ended<began || ended-began>=budget ||
                !pen_alpha_timing_valid(&reply.timing,reply.scan_ns,began,ended) || !pattern(&b,false,opaque))goto done;
            if(sequence==1){
                if(!neutral_reader(pid,argv[1]))goto done;
                puts("{\"kind\":\"alpha_reader_maps\",\"neutral\":true,\"mali\":false,\"rga\":false}");
            }
            printf("{\"sequence\":%llu,\"width\":%u,\"height\":%u,\"mode\":%u,\"repeat\":%u,\"scan_ns\":%llu,\"roundtrip_ns\":%llu,\"parent_ticks\":%u}\n",
                (unsigned long long)sequence,request.width,request.height,mode,repeat,
                (unsigned long long)reply.scan_ns,(unsigned long long)(ended-began),ticks);
        }
        destroy(card,&b);
    }
    result=0;
done:
    if(socket>=0){shutdown(socket,SHUT_RDWR);close(socket);}
    if(pid && (!stop(pid,&status) || !WIFEXITED(status) || WEXITSTATUS(status))){
        /* Never explicitly recycle the buffer while reader retirement is
         * unknown. Its transferred DMA-BUF reference remains independently
         * pinned by that process; no scanout or shared pool was used. */
        fprintf(stderr,"alpha probe: reader not normally retired\n");return 1;
    }
    destroy(card,&b);close(card);
    fprintf(stderr,"alpha probe: result=%d jobs=%llu private_only=1\n",result,(unsigned long long)sequence);
    return result;
}
