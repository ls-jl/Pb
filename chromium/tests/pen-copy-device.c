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
 * Bounded private-buffer worker test. No DRM, input, app install or URL. */
#define _GNU_SOURCE
#include "../platform/pen-copy-client.c"
#include "../platform/pen-visibility-scan.h"
#include <linux/dma-buf.h>
#include <linux/dma-heap.h>
#include <sys/ioctl.h>
#include <sys/mman.h>

struct buffer {int fd;uint8_t *pixels;size_t bytes;uint32_t width,height,pitch;};
static bool access_buffer(int fd,uint64_t flags)
{
    struct dma_buf_sync sync={.flags=flags};int result;
    do{result=ioctl(fd,DMA_BUF_IOCTL_SYNC,&sync);}while(result<0 && errno==EINTR);
    return !result;
}
static bool allocate(const char *heap,uint32_t width,uint32_t height,struct buffer *b)
{
    *b=(struct buffer){.fd=-1,.width=width,.height=height,.pitch=(width*4+63)&~63u};
    b->bytes=((size_t)b->pitch*height+4095)&~(size_t)4095;
    if(b->bytes>PEN_COPY_MAX_BYTES)return false;
    int fd=open(heap,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);if(fd<0)return false;
    struct dma_heap_allocation_data request={.len=b->bytes,.fd_flags=O_RDWR|O_CLOEXEC};
    int result=ioctl(fd,DMA_HEAP_IOCTL_ALLOC,&request);close(fd);if(result)return false;
    b->fd=(int)request.fd;b->pixels=mmap(NULL,b->bytes,PROT_READ|PROT_WRITE,MAP_SHARED,b->fd,0);
    if(b->pixels==MAP_FAILED){close(b->fd);b->fd=-1;b->pixels=NULL;return false;}return true;
}
static void clear_buffer(struct buffer *b)
{if(b->pixels)munmap(b->pixels,b->bytes);if(b->fd>=0)close(b->fd);*b=(struct buffer){.fd=-1};}
static uint32_t pattern(uint32_t x,uint32_t y,unsigned sequence,bool transparent)
{
    uint32_t v=(x+sequence+1)*0x9e3779b9u^(y+7)*0x85ebca6bu;v^=v>>16;v*=0x7feb352du;v^=v>>15;
    return transparent?v&0x00ffffffu:v;
}
static bool fill(struct buffer *b,unsigned sequence,bool transparent)
{
    if(!access_buffer(b->fd,DMA_BUF_SYNC_START|DMA_BUF_SYNC_WRITE))return false;
    memset(b->pixels,0xa5,b->bytes);
    for(uint32_t y=0;y<b->height;++y)for(uint32_t x=0;x<b->width;++x)
        ((uint32_t *)(b->pixels+(size_t)y*b->pitch))[x]=pattern(x,y,sequence,transparent);
    return access_buffer(b->fd,DMA_BUF_SYNC_END|DMA_BUF_SYNC_WRITE);
}
static bool verify(struct buffer *b,unsigned sequence,bool transparent)
{
    if(!access_buffer(b->fd,DMA_BUF_SYNC_START|DMA_BUF_SYNC_READ))return false;
    bool equal=true;
    for(uint32_t y=0;y<b->height;++y)for(uint32_t x=0;x<b->width;++x)
        if(((uint32_t *)(b->pixels+(size_t)y*b->pitch))[x]!=pattern(x,y,sequence,transparent))equal=false;
    return access_buffer(b->fd,DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ) && equal;
}
static bool scan(struct buffer *b,uint64_t *duration,uint32_t *combined)
{
    struct timespec stamp;uint64_t start,end;uint32_t result=0;
    if(!pen_time_now(&stamp,&start) || !access_buffer(b->fd,DMA_BUF_SYNC_START|DMA_BUF_SYNC_READ))return false;
    for(uint32_t y=0;y<b->height;++y){
        const uint32_t *row=(const void *)(b->pixels+(size_t)y*b->pitch);
        result|=row_pixels(row,0,(int)b->width);
    }
    bool synced=access_buffer(b->fd,DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ);
    if(!pen_time_now(&stamp,&end) || end<start || !synced)return false;
    *combined=result;*duration=end-start;return true;
}
static bool neutral_worker(struct pen_copy_client *c)
{
    char path[64],line[2048];snprintf(path,sizeof(path),"/proc/%ld/maps",(long)c->pid);
    FILE *file=fopen(path,"re");if(!file)return false;bool rga=false,valid=true;
    while(fgets(line,sizeof(line),file)){
        if(strstr(line,"libmali") || strstr(line,"mali/lib") || strstr(line,"libgbm_mali"))valid=false;
        if(strstr(line,"/libexec/visibility/librga.so.2"))rga=true;
    }
    if(ferror(file))valid=false;
    fclose(file);return valid && rga;
}
static bool readiness_copy(struct pen_copy_client *c,struct buffer *source,struct buffer *target)
{
    if(pen_copy_client_complete(c)!=PEN_COPY_IDLE ||
        pen_copy_client_submit(c,source->fd,target->fd,source->width,source->height,source->pitch,target->pitch)!=PEN_COPY_PENDING)return false;
    uint64_t sequence=c->sequence,deadline=pen_copy_client_deadline_ns(c);int fd=pen_copy_client_fd(c);
    if(!deadline || fd<0 || pen_copy_client_submit(c,source->fd,target->fd,source->width,source->height,
        source->pitch,target->pitch)!=PEN_COPY_BUSY || sequence!=c->sequence)return false;
    enum pen_copy_outcome result;
    while((result=pen_copy_client_complete(c))==PEN_COPY_PENDING){
        if(pen_copy_client_fd(c)!=fd || pen_copy_client_deadline_ns(c)!=deadline)return false;
        struct pollfd p={.fd=fd,.events=POLLIN};int status=poll(&p,1,2);
        if(status<0 && errno!=EINTR)return false;
    }
    return result==PEN_COPY_READY && pen_copy_client_complete(c)==PEN_COPY_IDLE &&
        pen_copy_client_fd(c)==-1 && !pen_copy_client_deadline_ns(c);
}
static bool stopped_worker_timeout(struct pen_copy_client *c,struct buffer *source,struct buffer *target)
{
    pid_t child=c->pid;
    if(child<=0 || c->process<0 || syscall(SYS_pidfd_send_signal,c->process,SIGSTOP,NULL,0))return false;
    struct timespec stamp;uint64_t start,now;
    if(!pen_time_now(&stamp,&start))return false;
    for(;;){
        int status=0;pid_t observed=waitpid(child,&status,WUNTRACED|WNOHANG);
        if(observed==child){if(!WIFSTOPPED(status))return false;break;}
        if(observed<0 || !pen_time_now(&stamp,&now) || now<start || now-start>1000000000u)return false;
        struct timespec delay={0,1000000};nanosleep(&delay,NULL);
    }
    if(pen_copy_client_submit(c,source->fd,target->fd,source->width,source->height,source->pitch,target->pitch)!=PEN_COPY_PENDING)return false;
    uint64_t sequence=c->sequence,deadline=pen_copy_client_deadline_ns(c);unsigned pending=0;
    enum pen_copy_outcome outcome;
    while((outcome=pen_copy_client_complete(c))==PEN_COPY_PENDING){
        if(!deadline || pen_copy_client_deadline_ns(c)!=deadline || c->pinned[0]<0 || c->pinned[1]<0)return false;
        ++pending;struct timespec delay={0,1000000};nanosleep(&delay,NULL);
    }
    if(!pending || !c->disabled || (outcome!=PEN_COPY_RETIRING && outcome!=PEN_COPY_DISABLED))return false;
    if(!pen_time_now(&stamp,&start))return false;
    while(outcome==PEN_COPY_RETIRING){
        if(c->pinned[0]<0 || c->pinned[1]<0 || !pen_time_now(&stamp,&now) || now<start || now-start>1000000000u)return false;
        struct timespec delay={0,1000000};nanosleep(&delay,NULL);outcome=pen_copy_client_complete(c);
    }
    bool ok=outcome==PEN_COPY_DISABLED && !c->pid && c->pinned[0]<0 && c->pinned[1]<0 &&
        pen_copy_client_fd(c)==-1 && !pen_copy_client_deadline_ns(c) &&
        pen_copy_client_submit(c,source->fd,target->fd,source->width,source->height,source->pitch,target->pitch)==PEN_COPY_DISABLED && c->sequence==sequence;
    if(ok)printf("{\"kind\":\"worker_retirement\",\"version\":2,\"worker_pid\":%ld,\"pending_callbacks\":%u,"
        "\"fixed_deadline\":true,\"stopped_before_request\":true,\"exit_confirmed\":true,\"pins_released_after_exit\":true,\"no_respawn\":true}\n",(long)child,pending);
    return ok;
}
int main(int argc,char **argv)
{
    if(argc!=2)return 2;
    struct pen_copy_client *client=pen_copy_client_create(argv[1]);if(!client)return 2;
    const uint32_t sizes[][2]={{568,1210},{1210,568},{960,266}};bool ok=true;pid_t worker=0;unsigned sequence=0;
    struct buffer source={.fd=-1},destination={.fd=-1};
    for(unsigned shape=0;ok && shape<3;++shape){
        uint32_t w=sizes[shape][0],h=sizes[shape][1];
        ok=allocate("/dev/dma_heap/system-uncached-dma32",w,h,&source) && allocate("/dev/dma_heap/system-dma32",w,h,&destination);
        for(unsigned round=0;ok && round<6;++round){
            ++sequence;bool transparent=round%2;struct timespec stamp;uint64_t start,end,copy_ns=0,direct_ns=0,cached_ns=0;
            uint32_t direct=0,cached=0;
            bool readiness=round%2;
            ok=fill(&source,sequence,transparent) && scan(&source,&direct_ns,&direct) && pen_time_now(&stamp,&start);
            if(ok)ok=readiness?readiness_copy(client,&source,&destination):
                pen_copy_client_run(client,source.fd,destination.fd,w,h,source.pitch,destination.pitch)==PEN_COPY_READY;
            if(ok){ok=pen_time_now(&stamp,&end) && end>=start;copy_ns=end-start;}
            if(ok && !worker)worker=client->pid;
            ok=ok && client->pid==worker && neutral_worker(client) && scan(&destination,&cached_ns,&cached) && direct==cached &&
                verify(&destination,sequence,transparent) && verify(&source,sequence,transparent);
            if(ok)printf("{\"kind\":\"worker_pattern\",\"version\":2,\"completion\":\"%s\",\"single_completion\":true,\"sequence\":%u,\"width\":%u,\"height\":%u,\"transparent\":%s,"
                "\"all_pixel_words_equal\":true,\"source_unchanged\":true,\"worker_pid\":%ld,\"mali_absent\":true,"
                "\"direct_scan_sync_ns\":%llu,\"copy_ipc_ns\":%llu,\"cached_scan_sync_ns\":%llu}\n",
                readiness?"readiness":"sync-compat",sequence,w,h,transparent?"true":"false",(long)worker,(unsigned long long)direct_ns,
                (unsigned long long)copy_ns,(unsigned long long)cached_ns);
        }
        /* Unknown worker completion retains both imported objects until exit. */
        if(!ok)break;
        clear_buffer(&source);clear_buffer(&destination);
    }
    if(ok)ok=allocate("/dev/dma_heap/system-uncached-dma32",64,64,&source) &&
        allocate("/dev/dma_heap/system-dma32",64,64,&destination) && stopped_worker_timeout(client,&source,&destination);
    if(!pen_copy_client_destroy(client)){
        fputs("Visibility worker exit unconfirmed; retaining buffers until process exit\n",stderr);_exit(96);
    }
    clear_buffer(&source);clear_buffer(&destination);
    if(!ok)fprintf(stderr,"Visibility worker private-pattern test rejected sequence=%u errno=%d\n",sequence,errno);
    return ok?0:1;
}
