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
 * One bounded private cached copy; never a retained visibility decision. */
#define _GNU_SOURCE
#include "pen-visibility-copy.h"
#include "pen-cached-gem.h"
#include <errno.h>
#include <fcntl.h>
#include <linux/dma-buf.h>
#include <linux/dma-heap.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <sys/mman.h>

struct private_buffer {int fd;uint8_t *pixels;uint32_t pitch;size_t bytes;struct pen_cached_gem *gem;};
struct pen_visibility_copy {
    struct pen_copy_client *client;
    struct private_buffer target,probe;
    uint32_t width,height;
    bool initialized,broken,reading;
    unsigned waiting;
    int source;
    uint32_t source_pitch;
    uint64_t copied,failed,retiring;
};
static bool cpu_access(int fd,uint64_t flags)
{
    struct dma_buf_sync sync={.flags=flags};int status;
    do{status=ioctl(fd,DMA_BUF_IOCTL_SYNC,&sync);}while(status<0 && errno==EINTR);
    return !status;
}
static void close_private(struct private_buffer *b)
{
    if(b->gem)pen_cached_gem_destroy(b->gem);
    else {
        if(b->pixels)munmap(b->pixels,b->bytes);
        if(b->fd>=0)close(b->fd);
    }
    *b=(struct private_buffer){.fd=-1};
}
static bool allocate_private(struct private_buffer *b,uint32_t width,uint32_t height,bool cached)
{
    b->pitch=(width*4+63)&~63u;b->bytes=((size_t)b->pitch*height+4095)&~(size_t)4095;
    if(!b->bytes || b->bytes>PEN_COPY_MAX_BYTES)return false;
    int heap=open(cached?"/dev/dma_heap/system-dma32":"/dev/dma_heap/system-uncached-dma32",O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
    if(heap<0){
        /* Only a missing heap permits this fallback. Permission, exhaustion
         * and I/O failures must not be hidden by another allocator. */
        if(errno!=ENOENT)return false;
        b->gem=pen_cached_gem_create(width,height);
        if(!b->gem)return false;
        b->fd=b->gem->fd;b->pixels=b->gem->pixels;b->pitch=b->gem->pitch;b->bytes=b->gem->bytes;
        fprintf(stderr,"Pen visibility copy: allocator=cached-gem width=%u height=%u\n",width,height);
        return true;
    }
    struct dma_heap_allocation_data request={.len=b->bytes,.fd_flags=O_RDWR|O_CLOEXEC};
    int status=ioctl(heap,DMA_HEAP_IOCTL_ALLOC,&request);close(heap);if(status)return false;
    b->fd=(int)request.fd;b->pixels=mmap(NULL,b->bytes,PROT_READ|PROT_WRITE,MAP_SHARED,b->fd,0);
    if(b->pixels==MAP_FAILED){b->pixels=NULL;close_private(b);return false;}return true;
}
static enum pen_copy_outcome retire_copy(struct pen_visibility_copy *c)
{
    c->broken=true;
    enum pen_copy_outcome outcome=pen_copy_client_retire(c->client);
    if(outcome==PEN_COPY_DISABLED){
        close_private(&c->probe);close_private(&c->target);
        if(c->source>=0){close(c->source);c->source=-1;}c->waiting=0;
    }
    else ++c->retiring;
    return outcome;
}
static uint32_t probe_word(unsigned x,unsigned y)
{return ((x+1)*0x9e3779b9u^(y+7)*0x85ebca6bu)^(y%2?0xff000000u:0);}
static bool prepare_probe(struct pen_visibility_copy *c)
{
    if(!allocate_private(&c->target,c->width,c->height,true) || !allocate_private(&c->probe,64,64,false))return false;
    if(!cpu_access(c->probe.fd,DMA_BUF_SYNC_START|DMA_BUF_SYNC_WRITE))return false;
    for(unsigned y=0;y<64;++y)for(unsigned x=0;x<64;++x)
        ((uint32_t *)(c->probe.pixels+(size_t)y*c->probe.pitch))[x]=probe_word(x,y);
    return cpu_access(c->probe.fd,DMA_BUF_SYNC_END|DMA_BUF_SYNC_WRITE);
}
static bool verify_probe(struct pen_visibility_copy *c)
{
    if(!cpu_access(c->target.fd,DMA_BUF_SYNC_START|DMA_BUF_SYNC_READ))return false;
    bool equal=true;
    for(unsigned y=0;y<64;++y)for(unsigned x=0;x<64;++x)
        if(((uint32_t *)(c->target.pixels+(size_t)y*c->target.pitch))[x]!=probe_word(x,y))equal=false;
    bool synced=cpu_access(c->target.fd,DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ);
    if(!equal || !synced)return false;
    close_private(&c->probe);c->initialized=true;
    fprintf(stderr,"Pen visibility copy: selftest=passed bytes=%zu\n",c->target.bytes);return true;
}
static bool initialize_copy(struct pen_visibility_copy *c)
{
    if(!prepare_probe(c))return false;
    enum pen_copy_outcome outcome=pen_copy_client_run(c->client,c->probe.fd,c->target.fd,64,64,c->probe.pitch,c->target.pitch);
    return (outcome==PEN_COPY_READY || outcome==PEN_COPY_EXPIRED) && verify_probe(c);
}
struct pen_visibility_copy *pen_visibility_copy_create(const char *root,uint32_t width,uint32_t height)
{
    if(!root || !*root || width<64 || height<64 || width>4096 || height>4096 ||
        (uint64_t)((width*4+63)&~63u)*height>PEN_COPY_MAX_BYTES)return NULL;
    struct pen_visibility_copy *c=calloc(1,sizeof(*c));if(!c)return NULL;
    c->width=width;c->height=height;c->target.fd=c->probe.fd=c->source=-1;
    c->client=pen_copy_client_create_transfer(root);
    if(!c->client){free(c);return NULL;}return c;
}
enum pen_copy_outcome pen_visibility_copy_begin(struct pen_visibility_copy *c,int source,uint32_t pitch,
    const uint8_t **pixels,uint32_t *destination_pitch)
{
    *pixels=NULL;*destination_pitch=0;if(!c)return PEN_COPY_DISABLED;
    if(c->waiting)return PEN_COPY_BUSY;
    if(c->reading)return PEN_COPY_BUSY; /* Never overwrite an active READ lease. */
    if(c->broken)return retire_copy(c);
    if(!c->initialized && !initialize_copy(c)){++c->failed;return retire_copy(c);}
    enum pen_copy_outcome outcome=pen_copy_client_run(c->client,source,c->target.fd,c->width,c->height,pitch,c->target.pitch);
    if(outcome==PEN_COPY_EXPIRED)return outcome;
    if(outcome!=PEN_COPY_READY || !cpu_access(c->target.fd,DMA_BUF_SYNC_START|DMA_BUF_SYNC_READ)){
        ++c->failed;return retire_copy(c);
    }
    c->reading=true;++c->copied;*pixels=c->target.pixels;*destination_pitch=c->target.pitch;
    return PEN_COPY_READY;
}
static enum pen_copy_outcome submit_frame(struct pen_visibility_copy *c)
{
    enum pen_copy_outcome outcome=pen_copy_client_submit(c->client,c->source,c->target.fd,
        c->width,c->height,c->source_pitch,c->target.pitch);
    if(outcome==PEN_COPY_PENDING){c->waiting=2;return outcome;}
    ++c->failed;return retire_copy(c);
}
enum pen_copy_outcome pen_visibility_copy_submit(struct pen_visibility_copy *c,int source,uint32_t pitch)
{
    if(!c)return PEN_COPY_DISABLED;
    if(c->reading || c->waiting)return PEN_COPY_BUSY;
    if(c->broken)return retire_copy(c);
    c->source=fcntl(source,F_DUPFD_CLOEXEC,0);c->source_pitch=pitch;
    if(c->source<0)goto fail;
    if(c->initialized)return submit_frame(c);
    if(!prepare_probe(c) || pen_copy_client_submit(c->client,c->probe.fd,c->target.fd,
        64,64,c->probe.pitch,c->target.pitch)!=PEN_COPY_PENDING)goto fail;
    c->waiting=1;return PEN_COPY_PENDING;
fail:
    ++c->failed;return retire_copy(c);
}
enum pen_copy_outcome pen_visibility_copy_complete(struct pen_visibility_copy *c,const uint8_t **pixels,uint32_t *pitch)
{
    *pixels=NULL;*pitch=0;if(!c)return PEN_COPY_DISABLED;
    if(c->broken)return retire_copy(c);
    if(c->reading)return PEN_COPY_BUSY;
    if(!c->waiting)return PEN_COPY_IDLE;
    enum pen_copy_outcome outcome=pen_copy_client_complete(c->client);
    if(outcome==PEN_COPY_PENDING)return outcome;
    if(outcome!=PEN_COPY_READY && outcome!=PEN_COPY_EXPIRED)goto fail;
    if(c->waiting==1){
        /* This is an immutable owned self-test, not a page/authority result. */
        if(!verify_probe(c))goto fail;
        return submit_frame(c);
    }
    if(outcome==PEN_COPY_EXPIRED){
        close(c->source);c->source=-1;c->waiting=0;
        return outcome; /* Completed target is never opened as a fresh READ. */
    }
    if(!cpu_access(c->target.fd,DMA_BUF_SYNC_START|DMA_BUF_SYNC_READ))goto fail;
    close(c->source);c->source=-1;c->waiting=0;c->reading=true;++c->copied;
    *pixels=c->target.pixels;*pitch=c->target.pitch;return PEN_COPY_READY;
fail:
    ++c->failed;return retire_copy(c);
}
int pen_visibility_copy_fd(const struct pen_visibility_copy *c)
{
    if(!c)return -1;
    return c->broken?pen_copy_client_retirement_fd(c->client):pen_copy_client_fd(c->client);
}
uint64_t pen_visibility_copy_deadline_ns(const struct pen_visibility_copy *c)
{return c?pen_copy_client_deadline_ns(c->client):0;}
const struct pen_copy_failure *pen_visibility_copy_failure(const struct pen_visibility_copy *c)
{return c?pen_copy_client_failure(c->client):NULL;}
bool pen_visibility_copy_end(struct pen_visibility_copy *c)
{
    if(!c || !c->reading)return false;
    bool ok=cpu_access(c->target.fd,DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ);c->reading=false;
    if(!ok){++c->failed;retire_copy(c);}return ok;
}
bool pen_visibility_copy_destroy(struct pen_visibility_copy *c)
{
    if(!c)return true;
    if(c->reading)pen_visibility_copy_end(c);
    if(!pen_copy_client_destroy(c->client))return false;
    close_private(&c->target);close_private(&c->probe);
    if(c->source>=0)close(c->source);
    fprintf(stderr,"Pen visibility copy: copied=%llu failed=%llu retiring=%llu\n",
        (unsigned long long)c->copied,(unsigned long long)c->failed,(unsigned long long)c->retiring);
    free(c);return true;
}
