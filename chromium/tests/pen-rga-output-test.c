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
 * Production copy/lease code and the pinned Weston's actual reference code.
 * Only Wayland transport and the hardware IM2D calls are test boundaries.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include "fixtures/sync-file-ioctl.h"
static int test_dlclose(void *library);
#define dlclose test_dlclose
#define ioctl test_sync_file_ioctl
#include "../platform/pen-rga-output.c"
#undef ioctl
#undef dlclose
#include <assert.h>
#include <sys/eventfd.h>
#include <sys/mman.h>
#include "linux-explicit-synchronization-unstable-v1-server-protocol.h"

struct test_resource { struct wl_signal destroy; unsigned events; };
static struct linux_dmabuf_buffer dmabuf;
static struct wl_resource *buffer_resource;

struct wl_client *wl_resource_get_client(struct wl_resource *r)
{ assert(r); return (struct wl_client *)(uintptr_t)1; }
void wl_resource_add_destroy_listener(struct wl_resource *r, struct wl_listener *l)
{ wl_signal_add(&((struct test_resource *)r)->destroy,l); }
void wl_resource_post_event(struct wl_resource *r, uint32_t opcode, ...)
{ (void)opcode; ++((struct test_resource *)r)->events; }
void wl_resource_destroy(struct wl_resource *r)
{ wl_signal_emit(&((struct test_resource *)r)->destroy,r); }
struct linux_dmabuf_buffer *linux_dmabuf_buffer_get(struct wl_resource *r)
{ return r==buffer_resource?&dmabuf:NULL; }
#define container_of(ptr,type,member) ((type *)((char *)(ptr)-offsetof(type,member)))
#include "weston-reference-test.inc"

static unsigned imports, releases, copies, closes;
static int check_status, copy_status, release_status, last_rotation;
static bool import_failure;
static rga_buffer_handle_t import_buffer(int fd, im_handle_param_t *p)
{ assert(fd>=0 && p->width && p->height); ++imports; return import_failure?0:imports; }
static IM_STATUS release_buffer(rga_buffer_handle_t h)
{ assert(h); ++releases; return release_status; }
static rga_buffer_t wrap_buffer(rga_buffer_handle_t h,int w,int height,int stride,int hs,int format)
{ assert(h && w && height && stride>=w && hs>=height); return (rga_buffer_t){.width=w,.height=height,.format=format}; }
static IM_STATUS check_buffer(rga_buffer_t a,rga_buffer_t b,rga_buffer_t pat,
    im_rect ar,im_rect br,im_rect pr,int usage)
{ (void)pat;(void)ar;(void)br;(void)pr; assert(a.width && b.width); last_rotation=usage;return check_status; }
static IM_STATUS copy_buffer(rga_buffer_t a,rga_buffer_t b,int sync)
{ assert(a.width && b.width && sync==1); ++copies;return copy_status; }
static IM_STATUS rotate_buffer(rga_buffer_t a,rga_buffer_t b,int rotation,int sync)
{ assert(rotation==last_rotation);return copy_buffer(a,b,sync); }
static int test_dlclose(void *library) { assert(library); ++closes;return 0; }

struct fixture {
    struct test_resource normal,explicit;
    struct weston_buffer buffer;
    struct weston_buffer_release release;
    struct weston_surface surface;
    struct pen_rga_source source;
    struct pen_rga_output rga;
    int source_fd,target_fd,fence;
};

static void setup(struct fixture *f)
{
    memset(f,0,sizeof(*f));
    wl_signal_init(&f->normal.destroy);wl_signal_init(&f->explicit.destroy);
    wl_signal_init(&f->buffer.destroy_signal);
    f->buffer.resource=buffer_resource=(struct wl_resource *)&f->normal;
    f->buffer.width=32;f->buffer.height=16;
    f->release.resource=(struct wl_resource *)&f->explicit;f->release.fence_fd=-1;
    f->source_fd=memfd_create("source",MFD_CLOEXEC);
    f->target_fd=memfd_create("target",MFD_CLOEXEC);
    assert(f->source_fd>=0 && f->target_fd>=0);
    assert(!ftruncate(f->source_fd,32*16*4) && !ftruncate(f->target_fd,32*32*4));
    f->fence=eventfd(0,EFD_CLOEXEC|EFD_NONBLOCK);assert(f->fence>=0);
    memset(&dmabuf,0,sizeof(dmabuf));
    dmabuf.attributes.width=32;dmabuf.attributes.height=16;
    dmabuf.attributes.n_planes=1;dmabuf.attributes.format=DRM_FORMAT_ABGR8888;
    dmabuf.attributes.fd[0]=f->source_fd;dmabuf.attributes.stride[0]=128;
    dmabuf.attributes.modifier[0]=DRM_FORMAT_MOD_LINEAR;
    f->surface.acquire_fence_fd=f->fence;
    weston_buffer_reference(&f->surface.buffer_ref,&f->buffer);
    weston_buffer_release_reference(&f->surface.buffer_release_ref,&f->release);
    pen_rga_source_init(&f->source);
    f->rga=(struct pen_rga_output){.library=(void *)(uintptr_t)1,.import=import_buffer,
        .wrap=wrap_buffer,.release=release_buffer,.copy=copy_buffer,.rotate=rotate_buffer,.check=check_buffer};
    check_status=IM_STATUS_NOERROR;copy_status=release_status=IM_STATUS_SUCCESS;import_failure=false;
}

static void core_flush(struct fixture *f)
{
    weston_buffer_reference(&f->surface.buffer_ref,NULL);
    weston_buffer_release_reference(&f->surface.buffer_release_ref,NULL);
}

static void ready(struct fixture *f)
{ uint64_t one=1;assert(write(f->fence,&one,sizeof(one))==sizeof(one)); }

static void teardown(struct fixture *f)
{
    core_flush(f);
    assert(f->source.state==PEN_RGA_EMPTY);
    assert(pen_rga_output_close(&f->rga));
    close(f->fence);close(f->source_fd);close(f->target_fd);
}

static void lease_and_copy(void)
{
    for(unsigned rotation=0;rotation<4;++rotation) {
        struct fixture f;setup(&f);
        assert(pen_rga_source_retain(&f.source,&f.surface,32,16)==1);
        assert(f.buffer.busy_count==2 && f.release.ref_count==2);
        core_flush(&f);
        assert(f.buffer.busy_count==1 && f.release.ref_count==1 && !f.normal.events && !f.explicit.events);
        assert(!pen_rga_source_discard_ready(&f.source) && !pen_rga_source_release_done(&f.source));
        unsigned before=copies;
        assert(pen_rga_output_copy(&f.rga,&f.source,0,f.target_fd,32,16,128,DRM_FORMAT_XRGB8888,0)==PEN_RGA_COPY_FAILED);
        assert(copies==before && f.source.state==PEN_RGA_HELD);
        ready(&f);
        bool quarter=rotation==1 || rotation==3;
        assert(pen_rga_output_copy(&f.rga,&f.source,0,f.target_fd,quarter?16:32,quarter?32:16,
            128,DRM_FORMAT_XRGB8888,rotation)==PEN_RGA_COPY_OK);
        const int expected[]={0,IM_HAL_TRANSFORM_ROT_270,IM_HAL_TRANSFORM_ROT_180,IM_HAL_TRANSFORM_ROT_90};
        assert(last_rotation==expected[rotation] && copies==before+1 && f.source.state==PEN_RGA_DONE);
        assert(!f.normal.events && !f.explicit.events && pen_rga_source_release_done(&f.source));
        assert(f.normal.events==1 && f.explicit.events==1 && !f.buffer.busy_count && !f.release.ref_count);
        assert(!pen_rga_source_release_done(&f.source));
        teardown(&f);
    }
}

static void unsupported_and_identity(void)
{
    struct fixture f;setup(&f);
    f.surface.acquire_fence_fd=-1;
    assert(!pen_rga_source_retain(&f.source,&f.surface,32,16));
    f.surface.acquire_fence_fd=f.fence;dmabuf.attributes.modifier[0]=DRM_FORMAT_MOD_INVALID;
    assert(!pen_rga_source_retain(&f.source,&f.surface,32,16));
    dmabuf.attributes.modifier[0]=DRM_FORMAT_MOD_LINEAR;
    assert(pen_rga_source_retain(&f.source,&f.surface,32,16)==1);ready(&f);
    unsigned before=copies;
    assert(pen_rga_output_copy(&f.rga,&f.source,0,f.source_fd,32,16,128,DRM_FORMAT_XRGB8888,0)==PEN_RGA_COPY_FAILED);
    assert(copies==before && !f.rga.faulted);
    check_status=IM_STATUS_NOT_SUPPORTED;
    assert(pen_rga_output_copy(&f.rga,&f.source,0,f.target_fd,32,16,128,DRM_FORMAT_XRGB8888,0)==PEN_RGA_COPY_UNSUPPORTED);
    assert(f.source.state==PEN_RGA_HELD && !f.rga.active_source && !f.rga.faulted);
    assert(pen_rga_source_discard_ready(&f.source));teardown(&f);
}

static void cache_and_faults(void)
{
    struct fixture f;setup(&f);ready(&f);
    unsigned before=imports;
    for(unsigned i=0;i<2;++i) {
        assert(pen_rga_source_retain(&f.source,&f.surface,32,16)==1);
        assert(pen_rga_output_copy(&f.rga,&f.source,0,f.target_fd,32,16,128,DRM_FORMAT_XRGB8888,0)==PEN_RGA_COPY_OK);
        assert(pen_rga_source_release_done(&f.source));
    }
    assert(imports==before+3); /* One target import, two source imports. */
    teardown(&f);
    for(int fault=0;fault<3;++fault) {
        setup(&f);ready(&f);assert(pen_rga_source_retain(&f.source,&f.surface,32,16)==1);
        if(fault==0)import_failure=true;
        if(fault==1)copy_status=IM_STATUS_FAILED;
        if(fault==2)release_status=IM_STATUS_FAILED;
        assert(pen_rga_output_copy(&f.rga,&f.source,0,f.target_fd,32,16,128,DRM_FORMAT_XRGB8888,0)==PEN_RGA_COPY_FAILED);
        assert(f.rga.faulted && f.source.state==PEN_RGA_READING);
        assert(!pen_rga_source_release_done(&f.source) && !pen_rga_source_discard_ready(&f.source));
        assert(!pen_rga_output_close(&f.rga));core_flush(&f);
        assert(f.buffer.busy_count==1 && f.release.ref_count==1 && !f.normal.events && !f.explicit.events);
        /* Only the harness resets fake hardware. Production quarantines it
         * until process exit; there is deliberately no force-release API. */
        f.source.state=PEN_RGA_HELD;assert(pen_rga_source_discard_ready(&f.source));
        f.rga.active_source=0;f.rga.faulted=false;release_status=IM_STATUS_SUCCESS;teardown(&f);
    }
}

static void destroyed_resources(void)
{
    for(int destroyed=0;destroyed<2;++destroyed) {
        struct fixture f;setup(&f);
        assert(pen_rga_source_retain(&f.source,&f.surface,32,16)==1);
        if(destroyed) {
            wl_resource_destroy(f.release.resource);
            assert(!f.source.release.buffer_release && !f.surface.buffer_release_ref.buffer_release);
        } else {
            wl_signal_emit(&f.buffer.destroy_signal,&f.buffer);
            assert(!f.source.buffer.buffer && !f.surface.buffer_ref.buffer);
        }
        assert(!pen_rga_source_discard_ready(&f.source));
        ready(&f);assert(pen_rga_source_discard_ready(&f.source));
        teardown(&f);
    }
}

static void signaled_fence_failure(void)
{
    /* A readable eventfd represents the kernel poll boundary only. A failed
     * sync_file status must keep both actual Weston references and FDs held. */
    for (unsigned fault = 0; fault < 3; ++fault) {
        struct fixture f;setup(&f);ready(&f);
        assert(pen_rga_source_retain(&f.source,&f.surface,32,16)==1);
        core_flush(&f);
        test_sync_status = fault == 0 ? -EIO : 1;
        test_sync_error = fault == 1 ? ENOTTY : fault == 2 ? EINTR : 0;
        unsigned before_imports=imports,before_copies=copies;
        assert(pen_rga_output_copy(&f.rga,&f.source,0,f.target_fd,32,16,128,
            DRM_FORMAT_XRGB8888,0)==PEN_RGA_COPY_FAILED);
        assert(imports==before_imports && copies==before_copies);
        assert(!pen_rga_source_discard_ready(&f.source) && !pen_rga_source_release_done(&f.source));
        assert(f.source.state==PEN_RGA_HELD && f.buffer.busy_count==1 && f.release.ref_count==1);
        assert(!f.normal.events && !f.explicit.events &&
            fcntl(f.source.fd,F_GETFD)>=0 && fcntl(f.source.fence,F_GETFD)>=0);
        /* Test-only reset. Production never turns an errored fence successful. */
        test_sync_status=1;test_sync_error=0;
        assert(pen_rga_source_discard_ready(&f.source));teardown(&f);
    }
}

int main(void)
{
    lease_and_copy();unsupported_and_identity();cache_and_faults();destroyed_resources();
    signaled_fence_failure();
    assert(closes && imports && releases && copies && test_sync_queries);
    puts("Production RGA output: dual Weston references, fences, rotation, cache, fallback and quarantine passed");
}
