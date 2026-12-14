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
 * AGPL section 7, Covered Pb Code only: LICENSES/Pb-Mali-Linking-Exception-1.0.txt
 * GPU-only plugin: a dedicated context, preserving the caller's EGL binding.
 */
#include "pen-alpha-gpu.h"
#include "pen-gpu-reader.h"
#include "pen-fence.h"
#include <EGL/eglext.h>
#include <GLES3/gl31.h>
#include <fcntl.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

struct binding { EGLDisplay display; EGLContext context; EGLSurface draw,read; };
struct reader {
    EGLDisplay display;
    EGLContext context;
    EGLSurface surface;
    struct pen_alpha_gpu *gpu;
    PFNEGLCREATESYNCKHRPROC create_sync;
    PFNEGLDESTROYSYNCKHRPROC destroy_sync;
    PFNEGLDUPNATIVEFENCEFDANDROIDPROC dup_fence;
    EGLSyncKHR sync;
    int fence;
    uint64_t sequence;
    bool pending, unknown, attempted;
};

static struct binding save_binding(void)
{
    return (struct binding){eglGetCurrentDisplay(),eglGetCurrentContext(),
        eglGetCurrentSurface(EGL_DRAW),eglGetCurrentSurface(EGL_READ)};
}
static bool restore_binding(struct reader *r, struct binding b)
{
    EGLDisplay display=b.display==EGL_NO_DISPLAY?r->display:b.display;
    if(eglMakeCurrent(display,b.draw,b.read,b.context)) return true;
    r->unknown=true;return false;
}
static bool enter_context(struct reader *r)
{
    if(r->unknown || r->context==EGL_NO_CONTEXT) return false;
    if(eglMakeCurrent(r->display,r->surface,r->surface,r->context)) return true;
    r->unknown=true;return false;
}
static bool initialize(struct reader *r)
{
    if(r->gpu) return true;
    if(r->attempted) return false;
    r->attempted=true;
    struct binding original=save_binding();
    if(original.display==EGL_NO_DISPLAY || original.context==EGL_NO_CONTEXT || eglQueryAPI()!=EGL_OPENGL_ES_API)
        return false;
    r->display=original.display;
    r->create_sync=(PFNEGLCREATESYNCKHRPROC)eglGetProcAddress("eglCreateSyncKHR");
    r->destroy_sync=(PFNEGLDESTROYSYNCKHRPROC)eglGetProcAddress("eglDestroySyncKHR");
    r->dup_fence=(PFNEGLDUPNATIVEFENCEFDANDROIDPROC)eglGetProcAddress("eglDupNativeFenceFDANDROID");
    const char *extensions=eglQueryString(r->display,EGL_EXTENSIONS);
    if(!r->create_sync || !r->destroy_sync || !r->dup_fence || !extensions ||
        !strstr(extensions,"EGL_ANDROID_native_fence_sync")) return false;
    EGLConfig config=NULL;EGLint count=0;
    const EGLint config_attrs[]={EGL_SURFACE_TYPE,EGL_PBUFFER_BIT,EGL_RENDERABLE_TYPE,EGL_OPENGL_ES3_BIT_KHR,
        EGL_RED_SIZE,8,EGL_GREEN_SIZE,8,EGL_BLUE_SIZE,8,EGL_ALPHA_SIZE,8,EGL_NONE};
    const EGLint context_attrs[]={EGL_CONTEXT_CLIENT_VERSION,3,EGL_NONE};
    const EGLint surface_attrs[]={EGL_WIDTH,8,EGL_HEIGHT,8,EGL_NONE};
    if(!eglChooseConfig(r->display,config_attrs,&config,1,&count) || count!=1) return false;
    r->context=eglCreateContext(r->display,config,EGL_NO_CONTEXT,context_attrs);
    r->surface=eglCreatePbufferSurface(r->display,config,surface_attrs);
    if(r->context==EGL_NO_CONTEXT || r->surface==EGL_NO_SURFACE) return false;
    if(!enter_context(r)) return false;
    r->gpu=pen_alpha_gpu_create(r->display);
    bool restored=restore_binding(r,original);
    return r->gpu && restored;
}
static void *reader_create(void)
{
    struct reader *r=calloc(1,sizeof(*r));
    if(r) r->fence=-1;
    return r;
}
static bool reader_prepare(void *owner)
{struct reader *r=owner;return r && !r->unknown && !r->pending && initialize(r);}
static int reader_begin(void *owner,int source,const struct pen_alpha_request *request)
{
    struct reader *r=owner;
    if(!r || r->unknown) return PEN_GPU_READ_UNSAFE;
    if(r->pending) return PEN_GPU_READ_UNSAFE;
    if(!request || !pen_alpha_valid(request)) return PEN_GPU_READ_ERROR;
    if(!initialize(r)) return r->unknown?PEN_GPU_READ_UNSAFE:PEN_GPU_READ_ERROR;
    struct binding original=save_binding();
    if(!enter_context(r)) return PEN_GPU_READ_UNSAFE;
    bool submitted=pen_alpha_gpu_begin(r->gpu,source,request);
    int state=PEN_GPU_READ_ERROR;
    if(submitted) {
        r->pending=true;r->sequence=request->sequence;
        const EGLint attrs[]={EGL_NONE};
        r->sync=r->create_sync(r->display,EGL_SYNC_NATIVE_FENCE_ANDROID,attrs);
        if(r->sync!=EGL_NO_SYNC_KHR) {
            glFlush();r->fence=r->dup_fence(r->display,r->sync);
            if(r->fence>=0 && !fcntl(r->fence,F_SETFD,FD_CLOEXEC) && r->destroy_sync(r->display,r->sync)) {
                r->sync=EGL_NO_SYNC_KHR;state=PEN_GPU_READ_PENDING;
            }
        }
        if(state!=PEN_GPU_READ_PENDING) r->unknown=true;
    } else if(!pen_alpha_gpu_idle(r->gpu)) r->unknown=true;
    if(!restore_binding(r,original) || r->unknown) return PEN_GPU_READ_UNSAFE;
    return state;
}
static int reader_complete(void *owner,uint64_t sequence,bool *covered)
{
    if(covered) *covered=false;
    struct reader *r=owner;
    if(!r || r->unknown) return PEN_GPU_READ_UNSAFE;
    if(!r->pending) return PEN_GPU_READ_ERROR;
    if(!covered) return PEN_GPU_READ_UNSAFE;
    if(sequence!=r->sequence) return PEN_GPU_READ_PENDING;
    enum pen_fence_state fence=pen_fence_state(r->fence);
    if(fence==PEN_FENCE_WAITING) return PEN_GPU_READ_PENDING;
    if(fence==PEN_FENCE_FAILED) { r->unknown=true;return PEN_GPU_READ_UNSAFE; }
    struct binding original=save_binding();
    if(!enter_context(r)) return PEN_GPU_READ_UNSAFE;
    enum pen_alpha_gpu_result result=pen_alpha_gpu_complete(r->gpu,sequence,covered);
    /* A signaled later native fence must cover the earlier GL fence. */
    if(result==PEN_ALPHA_GPU_PENDING || !pen_alpha_gpu_idle(r->gpu)) r->unknown=true;
    else {close(r->fence);r->fence=-1;r->pending=false;}
    if(!restore_binding(r,original) || r->unknown) {*covered=false;return PEN_GPU_READ_UNSAFE;}
    return result==PEN_ALPHA_GPU_READY?PEN_GPU_READ_READY:PEN_GPU_READ_ERROR;
}
static int reader_fd(const void *owner)
{ const struct reader *r=owner;return r && r->pending && !r->unknown?r->fence:-1; }
static bool reader_destroy(void *owner)
{
    struct reader *r=owner;
    if(!r) return true;
    if(r->unknown) return false;
    if(r->pending) {
        bool ignored;
        int state=reader_complete(r,r->sequence,&ignored);
        if(state==PEN_GPU_READ_PENDING || state==PEN_GPU_READ_UNSAFE) return false;
    }
    if(r->gpu) {
        struct binding original=save_binding();
        if(!enter_context(r)) return false;
        bool freed=pen_alpha_gpu_destroy(r->gpu);
        bool restored=restore_binding(r,original);
        if(freed)r->gpu=NULL;
        if(!freed || !restored)return false;
    }
    if(r->context!=EGL_NO_CONTEXT && !eglDestroyContext(r->display,r->context)) {r->unknown=true;return false;}
    if(r->surface!=EGL_NO_SURFACE && !eglDestroySurface(r->display,r->surface)) {r->unknown=true;return false;}
    free(r);return true;
}
__attribute__((visibility("default"))) const struct pen_gpu_reader_api pen_gpu_reader_v1={
    PEN_GPU_READER_ABI,sizeof(struct pen_gpu_reader_api),reader_create,reader_prepare,reader_begin,reader_complete,reader_fd,reader_destroy
};
