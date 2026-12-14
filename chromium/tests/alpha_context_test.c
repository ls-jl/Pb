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
 * Actual context/native-fence owner, with EGL/GL/syscall boundaries explicit.
 */
#define _GNU_SOURCE
#include <EGL/egl.h>
#include <EGL/eglext.h>
static __eglMustCastToProperFunctionPointerType base_proc(const char *);
static const char *base_extensions(EGLDisplay,EGLint);
#define main gpu_owner_fixture_main
#define eglGetProcAddress base_proc
#define eglQueryString base_extensions
#include "alpha_gpu_test.c"
#undef main
#undef eglGetProcAddress
#undef eglQueryString
#include "fixtures/sync-file-ioctl.h"
#define ioctl test_sync_file_ioctl
#include "../platform/pen-alpha-context.c"
#undef ioctl
#include <sys/eventfd.h>
#include <sys/wait.h>

static EGLSurface draw=(EGLSurface)11,read_surface=(EGLSurface)12;
static unsigned created_contexts,freed_contexts,freed_surfaces;
static bool duplicate_failed,restore_failed,context_free_failed;
static int event;
EGLSurface eglGetCurrentSurface(EGLint which) { return which==EGL_DRAW?draw:read_surface; }
EGLenum eglQueryAPI(void) { return EGL_OPENGL_ES_API; }
EGLBoolean eglMakeCurrent(EGLDisplay d,EGLSurface a,EGLSurface b,EGLContext c)
{
    assert(d==(EGLDisplay)1);
    if(restore_failed && c==(EGLContext)1)return EGL_FALSE;
    draw=a;read_surface=b;context=c;return EGL_TRUE;
}
EGLBoolean eglChooseConfig(EGLDisplay d,const EGLint *a,EGLConfig *c,EGLint n,EGLint *count)
{ (void)d;(void)a;assert(n==1);*c=(EGLConfig)1;*count=1;return EGL_TRUE; }
EGLContext eglCreateContext(EGLDisplay d,EGLConfig c,EGLContext share,const EGLint *a)
{ (void)d;(void)c;(void)a;assert(share==EGL_NO_CONTEXT);++created_contexts;return (EGLContext)2; }
EGLSurface eglCreatePbufferSurface(EGLDisplay d,EGLConfig c,const EGLint *a)
{ (void)d;(void)c;(void)a;return (EGLSurface)3; }
EGLBoolean eglDestroyContext(EGLDisplay d,EGLContext c)
{ (void)d;assert(c==(EGLContext)2 && context!=c);if(context_free_failed)return EGL_FALSE;++freed_contexts;return EGL_TRUE; }
EGLBoolean eglDestroySurface(EGLDisplay d,EGLSurface s)
{ (void)d;assert(s==(EGLSurface)3 && draw!=s && read_surface!=s);++freed_surfaces;return EGL_TRUE; }
static EGLSyncKHR native_create(EGLDisplay d,EGLenum t,const EGLint *a)
{ (void)d;assert(t==EGL_SYNC_NATIVE_FENCE_ANDROID && a[0]==EGL_NONE);return (EGLSyncKHR)4; }
static EGLBoolean native_destroy(EGLDisplay d,EGLSyncKHR s)
{ (void)d;assert(s==(EGLSyncKHR)4);return EGL_TRUE; }
static EGLint native_duplicate(EGLDisplay d,EGLSyncKHR s)
{ (void)d;(void)s;return duplicate_failed?-1:dup(event); }
__eglMustCastToProperFunctionPointerType eglGetProcAddress(const char *name)
{
    if(!strcmp(name,"eglCreateSyncKHR"))return (__eglMustCastToProperFunctionPointerType)native_create;
    if(!strcmp(name,"eglDestroySyncKHR"))return (__eglMustCastToProperFunctionPointerType)native_destroy;
    if(!strcmp(name,"eglDupNativeFenceFDANDROID"))return (__eglMustCastToProperFunctionPointerType)native_duplicate;
    return base_proc(name);
}
const char *eglQueryString(EGLDisplay d,EGLint n)
{ (void)d;(void)n;return "EGL_EXT_image_dma_buf_import EGL_ANDROID_native_fence_sync"; }
static void original(void)
{ assert(context==(EGLContext)1 && draw==(EGLSurface)11 && read_surface==(EGLSurface)12); }
static void signal_ready(void)
{ assert(!eventfd_write(event,1));wait_result=GL_ALREADY_SIGNALED; }
static void drain_event(void)
{ eventfd_t value;assert(!eventfd_read(event,&value));wait_result=GL_TIMEOUT_EXPIRED; }
int main(void)
{
    int fd=memfd_create("context-owned-source",MFD_CLOEXEC);assert(fd>=0 && !ftruncate(fd,4096));
    event=eventfd(0,EFD_CLOEXEC|EFD_NONBLOCK);assert(event>=0);
    struct reader *r=reader_create();struct pen_alpha_request req=request(1);bool covered=true;
    assert(reader_prepare(r));original();
    assert(reader_begin(r,fd,&req)==PEN_GPU_READ_PENDING);original();
    assert(created_contexts==1 && r->pending && r->gpu->pending);
    int fenced=reader_fd(r);assert(fenced>=0 && (fcntl(fenced,F_GETFD)&FD_CLOEXEC));
    assert(reader_complete(r,2,&covered)==PEN_GPU_READ_PENDING && r->pending && !covered);
    assert(reader_complete(r,1,&covered)==PEN_GPU_READ_PENDING && !covered);original();
    assert(!reader_destroy(r) && r->gpu->source>=0);
    signal_ready();output_value=1;
    assert(reader_complete(r,1,&covered)==PEN_GPU_READ_READY && covered);original();
    assert(reader_fd(r)==-1 && fcntl(fenced,F_GETFD)==-1);drain_event();
    ++req.sequence;assert(reader_begin(r,fd,&req)==PEN_GPU_READ_PENDING);original();
    signal_ready();output_value=0;
    assert(reader_destroy(r));original();drain_event();
    assert(freed_contexts==1 && freed_surfaces==1);
    compile_failed=true;r=reader_create();++req.sequence;
    assert(reader_begin(r,fd,&req)==PEN_GPU_READ_ERROR);original();
    unsigned created=created_contexts;
    assert(reader_begin(r,fd,&req)==PEN_GPU_READ_ERROR && created_contexts==created);
    assert(reader_destroy(r));compile_failed=false;original();
    for(unsigned fault=0;fault<7;++fault) {
        pid_t child=fork();assert(child>=0);
        if(!child) {
            r=reader_create();req=request(1);
            duplicate_failed=fault==0;restore_failed=fault==1;
            int started=reader_begin(r,fd,&req);
            if(fault<2)assert(started==PEN_GPU_READ_UNSAFE);
            else {
                assert(started==PEN_GPU_READ_PENDING);
                if(fault==2) {signal_ready();bad_destroy=true;assert(reader_complete(r,1,&covered)==PEN_GPU_READ_UNSAFE && !covered);}
                if(fault==3) {close(r->fence);assert(reader_complete(r,1,&covered)==PEN_GPU_READ_UNSAFE);}
                if(fault==4) {signal_ready();assert(reader_complete(r,1,&covered)==PEN_GPU_READ_READY);context_free_failed=true;}
                if(fault>=5) {
                    signal_ready();
                    test_sync_status=fault==5?-EIO:1;test_sync_error=fault==6?ENOTTY:0;
                    unsigned images=released_images,fences=deleted_fences;
                    int source=r->gpu->source,native=r->fence;
                    assert(reader_complete(r,1,&covered)==PEN_GPU_READ_UNSAFE && !covered);
                    assert(r->pending && r->unknown && r->gpu->pending);
                    assert(fcntl(source,F_GETFD)>=0 && fcntl(native,F_GETFD)>=0);
                    assert(released_images==images && deleted_fences==fences);
                }
            }
            assert(!reader_destroy(r));
            if(fault!=4)assert(r->gpu && (fault==1 || r->gpu->pending || r->gpu->unknown));
            _exit(0); /* Unknown GPU resources are intentionally process-owned. */
        }
        int status;assert(waitpid(child,&status,0)==child && WIFEXITED(status) && !WEXITSTATUS(status));
        if(fault>=2) {eventfd_t value;if(eventfd_read(event,&value))assert(errno==EAGAIN);}
    }
    close(fd);close(event);
    puts("GPU context/native fence actual-source tests passed; no hardware GL completion inferred");
}
