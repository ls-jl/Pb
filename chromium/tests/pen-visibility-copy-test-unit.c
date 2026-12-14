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
 * Actual private-cache/lease logic with syscall and IPC boundaries mocked. */
#define _GNU_SOURCE
#include <assert.h>
#include <dirent.h>
#include <fcntl.h>
#include <stdarg.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
static int copy_open(const char *,int,...),copy_ioctl(int,unsigned long,...);
#define open copy_open
#define ioctl copy_ioctl
#include "../platform/pen-visibility-copy.c"
#undef open
#undef ioctl
struct pen_copy_client {bool retiring,queued;int source,target;uint32_t width,height,sp,dp;};
static unsigned allocation,calls,syncs,fail_sync,fail_allocation;
static unsigned gem_allocations,gem_destroyed,fail_gem;
static int heap_error;
static bool corrupt,pending,fail_copy,destroy_pending,deferred,completed_late;
static int copy_open(const char *path,int flags,...)
{
    assert(flags==(O_RDONLY|O_NOFOLLOW|O_CLOEXEC));
    assert(!strcmp(path,"/dev/dma_heap/system-dma32") || !strcmp(path,"/dev/dma_heap/system-uncached-dma32"));
    if(heap_error){errno=heap_error;return -1;}
    return memfd_create("heap",MFD_CLOEXEC);
}
struct pen_cached_gem *pen_cached_gem_create(uint32_t width,uint32_t height)
{
    if(++gem_allocations==fail_gem){errno=EOPNOTSUPP;return NULL;}
    struct pen_cached_gem *b=calloc(1,sizeof(*b));assert(b);
    b->device=-1;b->pitch=(width*4+63)&~63u;b->bytes=(size_t)b->pitch*height;
    b->fd=memfd_create("cached-gem-boundary",MFD_CLOEXEC);assert(b->fd>=0 && !ftruncate(b->fd,b->bytes));
    b->pixels=mmap(NULL,b->bytes,PROT_READ|PROT_WRITE,MAP_SHARED,b->fd,0);assert(b->pixels!=MAP_FAILED);
    return b;
}
void pen_cached_gem_destroy(struct pen_cached_gem *b)
{
    assert(b && b->fd>=0 && b->pixels);++gem_destroyed;
    assert(!munmap(b->pixels,b->bytes) && !close(b->fd));free(b);
}
static int copy_ioctl(int fd,unsigned long request,...)
{
    va_list args;va_start(args,request);void *value=va_arg(args,void *);va_end(args);
    assert(fd>=0);
    if(request==DMA_HEAP_IOCTL_ALLOC){
        struct dma_heap_allocation_data *a=value;
        if(++allocation==fail_allocation){errno=ENOMEM;return -1;}
        int buffer=memfd_create("private",MFD_CLOEXEC);assert(buffer>=0 && !ftruncate(buffer,a->len));a->fd=buffer;return 0;
    }
    assert(request==DMA_BUF_IOCTL_SYNC);struct dma_buf_sync *s=value;
    assert(s->flags&(DMA_BUF_SYNC_READ|DMA_BUF_SYNC_WRITE));
    if(++syncs==fail_sync){errno=EIO;return -1;}return 0;
}
struct pen_copy_client *pen_copy_client_create(const char *root)
{assert(!strcmp(root,"/owned/runtime"));return calloc(1,sizeof(struct pen_copy_client));}
struct pen_copy_client *pen_copy_client_create_transfer(const char *root)
{return pen_copy_client_create(root);}
const struct pen_copy_failure *pen_copy_client_failure(const struct pen_copy_client *c)
{(void)c;return NULL;}
enum pen_copy_outcome pen_copy_client_run(struct pen_copy_client *c,int source,int target,
    uint32_t width,uint32_t height,uint32_t sp,uint32_t dp)
{
    (void)c;++calls;if(fail_copy)return pending?PEN_COPY_RETIRING:PEN_COPY_DISABLED;
    uint8_t *a=mmap(NULL,(size_t)sp*height,PROT_READ,MAP_SHARED,source,0);
    uint8_t *b=mmap(NULL,(size_t)dp*height,PROT_READ|PROT_WRITE,MAP_SHARED,target,0);
    assert(a!=MAP_FAILED && b!=MAP_FAILED);
    for(uint32_t y=0;y<height;++y)memcpy(b+(size_t)y*dp,a+(size_t)y*sp,(size_t)width*4);
    if(corrupt)b[height*dp-1]^=0x80;
    assert(!munmap(a,(size_t)sp*height) && !munmap(b,(size_t)dp*height));return PEN_COPY_READY;
}
enum pen_copy_outcome pen_copy_client_retire(struct pen_copy_client *c)
{c->retiring=true;return pending?PEN_COPY_RETIRING:PEN_COPY_DISABLED;}
bool pen_copy_client_destroy(struct pen_copy_client *c)
{if(destroy_pending)return false;free(c);return true;}
enum pen_copy_outcome pen_copy_client_submit(struct pen_copy_client *c,int source,int target,
    uint32_t width,uint32_t height,uint32_t sp,uint32_t dp)
{
    assert(!c->queued);c->queued=true;c->source=source;c->target=target;c->width=width;c->height=height;c->sp=sp;c->dp=dp;
    return PEN_COPY_PENDING;
}
enum pen_copy_outcome pen_copy_client_complete(struct pen_copy_client *c)
{
    if(!c->queued)return PEN_COPY_IDLE;
    if(deferred)return PEN_COPY_PENDING;
    c->queued=false;
    enum pen_copy_outcome result=pen_copy_client_run(c,c->source,c->target,c->width,c->height,c->sp,c->dp);
    return result==PEN_COPY_READY && completed_late?PEN_COPY_EXPIRED:result;
}
int pen_copy_client_fd(const struct pen_copy_client *c){return c->queued?3:-1;}
int pen_copy_client_retirement_fd(const struct pen_copy_client *c){return c->retiring?4:-1;}
uint64_t pen_copy_client_deadline_ns(const struct pen_copy_client *c){return c->queued?1000000000:0;}
static unsigned descriptors(void)
{
    DIR *dir=opendir("/proc/self/fd");assert(dir);unsigned n=0;
    while(readdir(dir))++n;
    closedir(dir);return n;
}
static void reset(void)
{allocation=calls=syncs=fail_sync=fail_allocation=gem_allocations=gem_destroyed=fail_gem=0;
 heap_error=0;corrupt=pending=fail_copy=destroy_pending=deferred=completed_late=false;}
int main(void)
{
    assert(!pen_visibility_copy_create(NULL,568,1210) && !pen_visibility_copy_create("/owned/runtime",4096,4096));
    int source=memfd_create("source",MFD_CLOEXEC);assert(source>=0 && !ftruncate(source,4096*4));
    uint32_t data[4096];for(unsigned i=0;i<4096;++i)data[i]=i*1701u;
    assert(pwrite(source,data,sizeof(data),0)==sizeof(data));unsigned before=descriptors();
    for(unsigned fault=0;fault<12;++fault){
        reset();if(fault==1)fail_allocation=1;if(fault==2)fail_allocation=2;
        if(fault>=3 && fault<=8)fail_sync=fault-2;
        if(fault==9)corrupt=true;
        if(fault>=10){fail_copy=true;pending=true;}
        struct pen_visibility_copy *c=pen_visibility_copy_create("/owned/runtime",64,64);assert(c);
        const uint8_t *pixels;uint32_t pitch;
        enum pen_copy_outcome result=pen_visibility_copy_begin(c,source,256,&pixels,&pitch);
        if(!fault){
            assert(result==PEN_COPY_READY && pixels && pitch==256 && calls==2);
            assert(!memcmp(pixels,data,sizeof(data)));
            assert(pen_visibility_copy_begin(c,source,256,&pixels,&pitch)==PEN_COPY_BUSY && calls==2);
            assert(pen_visibility_copy_end(c) && !pen_visibility_copy_end(c));
            assert(pen_visibility_copy_begin(c,source,256,&pixels,&pitch)==PEN_COPY_READY && calls==3 && pen_visibility_copy_end(c));
        }else if(fault==8){assert(result==PEN_COPY_READY && !pen_visibility_copy_end(c));}
        else {
            assert(result==(pending?PEN_COPY_RETIRING:PEN_COPY_DISABLED) && !pixels && !pitch && c->broken);
            unsigned work=calls;assert(pen_visibility_copy_begin(c,source,256,&pixels,&pitch)==result && calls==work);
            if(pending){
                assert(c->probe.fd>=0 && c->target.fd>=0);
                if(fault==11){destroy_pending=true;assert(!pen_visibility_copy_destroy(c));destroy_pending=false;}
                pending=false;assert(pen_visibility_copy_begin(c,source,256,&pixels,&pitch)==PEN_COPY_DISABLED);
                assert(c->probe.fd<0 && c->target.fd<0);
            }
        }
        assert(pen_visibility_copy_destroy(c) && descriptors()==before);
    }
    reset();
    struct pen_visibility_copy *c=pen_visibility_copy_create("/owned/runtime",64,64);assert(c);
    int submitted=dup(source);assert(submitted>=0);
    assert(pen_visibility_copy_submit(c,submitted,256)==PEN_COPY_PENDING);close(submitted);
    int held=c->source;assert(held>=0 && fcntl(held,F_GETFD)>=0);
    assert(pen_visibility_copy_submit(c,source,256)==PEN_COPY_BUSY && c->source==held);
    const uint8_t *pixels;uint32_t pitch;deferred=true;
    for(unsigned i=0;i<3;++i){
        assert(pen_visibility_copy_complete(c,&pixels,&pitch)==PEN_COPY_PENDING && !pixels && !pitch);
        assert(pen_visibility_copy_fd(c)==3 && pen_visibility_copy_deadline_ns(c)==1000000000);
    }
    assert(pen_visibility_copy_begin(c,source,256,&pixels,&pitch)==PEN_COPY_BUSY && !pixels);
    deferred=false;
    assert(pen_visibility_copy_complete(c,&pixels,&pitch)==PEN_COPY_PENDING && c->initialized && c->waiting==2 && !pixels);
    assert(pen_visibility_copy_complete(c,&pixels,&pitch)==PEN_COPY_READY && !memcmp(pixels,data,sizeof(data)));
    assert(c->source<0 && pen_visibility_copy_submit(c,source,256)==PEN_COPY_BUSY);
    assert(pen_visibility_copy_end(c) && pen_visibility_copy_complete(c,&pixels,&pitch)==PEN_COPY_IDLE);
    assert(pen_visibility_copy_submit(c,source,256)==PEN_COPY_PENDING && c->waiting==2);
    destroy_pending=true;assert(!pen_visibility_copy_destroy(c) && c->source>=0 && c->target.fd>=0);
    destroy_pending=false;assert(pen_visibility_copy_destroy(c) && descriptors()==before);
    reset();c=pen_visibility_copy_create("/owned/runtime",64,64);corrupt=true;
    assert(pen_visibility_copy_submit(c,source,256)==PEN_COPY_PENDING);
    assert(pen_visibility_copy_complete(c,&pixels,&pitch)==PEN_COPY_DISABLED && !pixels && c->broken);
    assert(pen_visibility_copy_destroy(c) && descriptors()==before);
    for(unsigned fault=1;fault<=12;++fault){
        reset();c=pen_visibility_copy_create("/owned/runtime",64,64);assert(c);
        if(fault<=2)fail_allocation=fault;
        if(fault>=3 && fault<=8)fail_sync=fault-2;
        if(fault==9)corrupt=true;
        if(fault==10 || fault==11){fail_copy=true;pending=fault==11;}
        enum pen_copy_outcome outcome=pen_visibility_copy_submit(c,source,256);
        for(unsigned attempt=0;outcome==PEN_COPY_PENDING && attempt<3;++attempt){
            if(fault==12 && c->initialized){fail_copy=true;pending=true;}
            outcome=pen_visibility_copy_complete(c,&pixels,&pitch);
        }
        if(fault==8){assert(outcome==PEN_COPY_READY && !pen_visibility_copy_end(c));}
        else if(pending){
            assert(outcome==PEN_COPY_RETIRING && c->source>=0 && c->target.fd>=0);
            destroy_pending=true;assert(!pen_visibility_copy_destroy(c));destroy_pending=false;
            pending=false;assert(pen_visibility_copy_complete(c,&pixels,&pitch)==PEN_COPY_DISABLED && c->source<0 && c->target.fd<0);
        }else assert(outcome==PEN_COPY_DISABLED && c->source<0 && c->target.fd<0);
        assert(pen_visibility_copy_destroy(c) && descriptors()==before);
    }
    for(unsigned fault=0;fault<5;++fault){
        reset();heap_error=fault==1?EACCES:ENOENT;if(fault==2)fail_gem=1;if(fault==3)fail_gem=2;
        if(fault==4){fail_copy=true;pending=true;}
        c=pen_visibility_copy_create("/owned/runtime",64,64);assert(c);
        enum pen_copy_outcome result=pen_visibility_copy_begin(c,source,256,&pixels,&pitch);
        if(!fault){
            assert(result==PEN_COPY_READY && gem_allocations==2 && gem_destroyed==1 &&
                !memcmp(pixels,data,sizeof(data)) && pen_visibility_copy_end(c));
        }else if(fault==4){
            assert(result==PEN_COPY_RETIRING && !gem_destroyed && c->target.gem && c->probe.gem);
            destroy_pending=true;assert(!pen_visibility_copy_destroy(c) && !gem_destroyed);
            destroy_pending=false;pending=false;
            assert(pen_visibility_copy_begin(c,source,256,&pixels,&pitch)==PEN_COPY_DISABLED && gem_destroyed==2);
        }else{
            assert(result==PEN_COPY_DISABLED && !pixels);
            if(fault==1)assert(!gem_allocations);
        }
        assert(pen_visibility_copy_destroy(c) && descriptors()==before);
    }
    reset();c=pen_visibility_copy_create("/owned/runtime",64,64);assert(c);
    assert(pen_visibility_copy_submit(c,source,256)==PEN_COPY_PENDING);
    completed_late=true;
    assert(pen_visibility_copy_complete(c,&pixels,&pitch)==PEN_COPY_PENDING && c->initialized && c->waiting==2 && !pixels);
    unsigned old_syncs=syncs;
    assert(pen_visibility_copy_complete(c,&pixels,&pitch)==PEN_COPY_EXPIRED && !pixels && !pitch);
    assert(syncs==old_syncs && !c->reading && !c->broken && c->source<0 && !c->waiting);
    completed_late=false;
    assert(pen_visibility_copy_submit(c,source,256)==PEN_COPY_PENDING);
    assert(pen_visibility_copy_complete(c,&pixels,&pitch)==PEN_COPY_READY && !memcmp(pixels,data,sizeof(data)));
    assert(pen_visibility_copy_end(c) && pen_visibility_copy_destroy(c) && descriptors()==before);
    close(source);puts("Actual visibility copy: selftest, heap/GEM leases, missing-only fallback, failure retirement and cleanup passed");
}
