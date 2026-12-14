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
 * Own dumb-buffer experiment: no FB, master, plane, modeset or host pixels.
 */
#define _GNU_SOURCE
#include "../platform/pen-alpha-gpu.h"
#include "../platform/pen-alpha-scan.h"
#include <EGL/eglext.h>
#include <GLES3/gl31.h>
#include <gbm.h>
#include <drm_fourcc.h>
#include <xf86drm.h>
#include <drm_mode.h>
#include <linux/dma-buf.h>
#include <fcntl.h>
#include <stdio.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/prctl.h>
#include <signal.h>
#include <time.h>
#include <unistd.h>

struct buffer { struct drm_mode_create_dumb dumb; uint8_t *pixels; int prime; };
static uint64_t now_ns(void)
{
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) || t.tv_sec < 0) return 0;
    return (uint64_t)t.tv_sec * 1000000000u + t.tv_nsec;
}
static bool sync_buffer(int fd, uint64_t flags)
{ struct dma_buf_sync s={.flags=flags}; return !ioctl(fd,DMA_BUF_IOCTL_SYNC,&s); }
static void close_buffer(int card, struct buffer *b)
{
    if(b->pixels) munmap(b->pixels,b->dumb.size);
    if(b->prime>=0) close(b->prime);
    if(b->dumb.handle) { struct drm_mode_destroy_dumb d={.handle=b->dumb.handle}; ioctl(card,DRM_IOCTL_MODE_DESTROY_DUMB,&d); }
    *b=(struct buffer){.prime=-1};
}
static bool open_buffer(int card, struct buffer *b, uint32_t w, uint32_t h)
{
    b->dumb=(struct drm_mode_create_dumb){.width=w,.height=h,.bpp=32};
    if(ioctl(card,DRM_IOCTL_MODE_CREATE_DUMB,&b->dumb)) return false;
    struct drm_mode_map_dumb m={.handle=b->dumb.handle};
    if(b->dumb.size>PEN_ALPHA_MAX_BYTES || b->dumb.pitch<w*4 || b->dumb.pitch%4 ||
        ioctl(card,DRM_IOCTL_MODE_MAP_DUMB,&m) || drmPrimeHandleToFD(card,b->dumb.handle,DRM_CLOEXEC|DRM_RDWR,&b->prime)) return false;
    b->pixels=mmap(NULL,b->dumb.size,PROT_READ|PROT_WRITE,MAP_SHARED,card,m.offset);
    if(b->pixels==MAP_FAILED) { b->pixels=NULL; return false; }
    return true;
}
static bool fill(struct buffer *b, uint32_t x, uint32_t y, uint32_t alpha)
{
    if(!sync_buffer(b->prime,DMA_BUF_SYNC_START|DMA_BUF_SYNC_WRITE)) return false;
    for(uint32_t j=0;j<b->dumb.height;++j) {
        uint32_t *row=(void *)(b->pixels+(size_t)j*b->dumb.pitch);
        for(uint32_t i=0;i<b->dumb.pitch/4;++i)
            row[i]=i>=b->dumb.width?0xffffffffu:((i*7919u+j*104729u)^0xabcdefu)&0xffffffu;
    }
    if(alpha) ((uint32_t *)(b->pixels+(size_t)y*b->dumb.pitch))[x] |= alpha<<24;
    return sync_buffer(b->prime,DMA_BUF_SYNC_END|DMA_BUF_SYNC_WRITE);
}
static bool trial(struct pen_alpha_gpu *gpu, struct buffer *b, struct pen_alpha_request *r,
                  unsigned pattern, uint32_t x, uint32_t y, uint32_t alpha, bool expected)
{
    if(!fill(b,x,y,alpha) || !sync_buffer(b->prime,DMA_BUF_SYNC_START|DMA_BUF_SYNC_READ)) return false;
    uint64_t begin=now_ns(); bool cpu=pen_alpha_covered(r,b->pixels); uint64_t scanned=now_ns();
    if(!sync_buffer(b->prime,DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ) || !begin || scanned<begin || cpu!=expected) return false;
    uint64_t start=now_ns();
    if(!pen_alpha_gpu_begin(gpu,b->prime,r)) return false;
    uint64_t submitted=now_ns(),end=0; bool covered=false;
    enum pen_alpha_gpu_result result;
    do {
        result=pen_alpha_gpu_complete(gpu,r->sequence,&covered); end=now_ns();
        if(result==PEN_ALPHA_GPU_PENDING) { struct timespec pause={0,100000}; nanosleep(&pause,NULL); }
    } while(result==PEN_ALPHA_GPU_PENDING && end && end>=start && end-start<100000000);
    if(result!=PEN_ALPHA_GPU_READY || covered!=expected || submitted<start || end<submitted) return false;
    /* Re-read every source pixel after GPU completion, outside the timings. */
    if(!sync_buffer(b->prime,DMA_BUF_SYNC_START|DMA_BUF_SYNC_READ)) return false;
    bool intact=true;
    for(uint32_t j=0;j<b->dumb.height;++j) {
        const uint32_t *row=(void *)(b->pixels+(size_t)j*b->dumb.pitch);
        for(uint32_t i=0;i<b->dumb.pitch/4;++i) {
            uint32_t value=i>=b->dumb.width?0xffffffffu:((i*7919u+j*104729u)^0xabcdefu)&0xffffffu;
            if(alpha && i==x && j==y) value|=alpha<<24;
            if(row[i]!=value) intact=false;
        }
    }
    if(!sync_buffer(b->prime,DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ) || !intact) return false;
    printf("{\"sequence\":%llu,\"width\":%u,\"height\":%u,\"pattern\":%u,\"covered\":%s,"
        "\"cpu_scan_ns\":%llu,\"submit_ns\":%llu,\"gpu_roundtrip_ns\":%llu,\"source_unchanged\":true}\n",
        (unsigned long long)r->sequence,r->width,r->height,pattern,covered?"true":"false",
        (unsigned long long)(scanned-begin),(unsigned long long)(submitted-start),(unsigned long long)(end-start));
    return true;
}
int main(void)
{
    pid_t parent=getppid();
    if(parent<2 || prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=parent) return 2;
    alarm(30); setvbuf(stdout,NULL,_IOLBF,0);
    int card=open("/dev/dri/card0",O_RDWR|O_CLOEXEC|O_NOFOLLOW);
    if(card<0) return 2;
    struct gbm_device *device=gbm_create_device(card);
    PFNEGLGETPLATFORMDISPLAYEXTPROC platform=(PFNEGLGETPLATFORMDISPLAYEXTPROC)eglGetProcAddress("eglGetPlatformDisplayEXT");
    EGLDisplay display=device && platform?platform(EGL_PLATFORM_GBM_KHR,device,NULL):EGL_NO_DISPLAY;
    EGLint major,minor,count=0;
    const EGLint attrs[]={EGL_SURFACE_TYPE,EGL_PBUFFER_BIT,EGL_RENDERABLE_TYPE,EGL_OPENGL_ES3_BIT_KHR,
        EGL_RED_SIZE,8,EGL_GREEN_SIZE,8,EGL_BLUE_SIZE,8,EGL_ALPHA_SIZE,8,EGL_NONE};
    EGLConfig config=NULL;
    if(display==EGL_NO_DISPLAY || !eglInitialize(display,&major,&minor) || !eglBindAPI(EGL_OPENGL_ES_API) ||
        !eglChooseConfig(display,attrs,&config,1,&count) || count!=1) return 3;
    const EGLint context_attrs[]={EGL_CONTEXT_CLIENT_VERSION,3,EGL_NONE};
    const EGLint surface_attrs[]={EGL_WIDTH,8,EGL_HEIGHT,8,EGL_NONE};
    EGLContext context=eglCreateContext(display,config,EGL_NO_CONTEXT,context_attrs);
    EGLSurface surface=eglCreatePbufferSurface(display,config,surface_attrs);
    if(context==EGL_NO_CONTEXT || surface==EGL_NO_SURFACE || !eglMakeCurrent(display,surface,surface,context)) return 4;
    const char *renderer=(const char *)glGetString(GL_RENDERER);
    if(!renderer || !strstr(renderer,"Mali")) return 5;
    printf("{\"kind\":\"gpu_alpha_start\",\"renderer\":\"%s\",\"pid\":%ld}\n",renderer,(long)getpid());
    struct pen_alpha_gpu *gpu=pen_alpha_gpu_create(display);
    if(!gpu) { fprintf(stderr,"GPU reduction initialization failed egl=%#x gl=%#x\n",eglGetError(),glGetError()); return 6; }
    struct buffer b={.prime=-1}; bool ok=true; uint64_t sequence=0;
    const uint32_t shapes[][2]={{16,16},{960,266},{266,960},{568,1210}};
    for(unsigned shape=0;ok && shape<4;++shape) {
        uint32_t w=shapes[shape][0],h=shapes[shape][1];
        if(!open_buffer(card,&b,w,h)) { ok=false; break; }
        unsigned cases=shape?12:256;
        for(unsigned test=0;ok && test<cases;++test) {
            struct pen_alpha_request r={.magic=PEN_ALPHA_MAGIC,.version=PEN_ALPHA_VERSION,.sequence=++sequence,
                .width=w,.height=h,.pitch=b.dumb.pitch,.format=PEN_COPY_FORMAT,.w=w,.h=h};
            uint32_t x=test%w,y=test/w,alpha=1; bool expected=true;
            if(shape) {
                unsigned kind=test%4;
                alpha=kind?1u<<(test%8):0;
                x=w-2;y=1;
                if(kind==1 && test/4) { x=test/4==1?0:w-1; y=h-1; }
                if(kind==2) { r.skip_x=w-3;r.skip_w=2;r.skip_h=3;expected=false; }
                if(kind==3) { r.x=1;r.y=2;r.w=w-2;r.h=h-3;expected=false; }
                if(!kind) expected=false;
            }
            ok=trial(gpu,&b,&r,test,x,y,alpha,expected);
            if(!ok) fprintf(stderr,"GPU alpha failed shape=%u pattern=%u sequence=%llu egl=%#x gl=%#x\n",
                shape,test,(unsigned long long)sequence,eglGetError(),glGetError());
        }
        if(!ok) break;
        close_buffer(card,&b);
    }
    if(!pen_alpha_gpu_destroy(gpu)) { fputs("GPU alpha completion unknown; process teardown only\n",stderr); _exit(94); }
    close_buffer(card,&b); eglMakeCurrent(display,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT);
    eglDestroySurface(display,surface);eglDestroyContext(display,context);eglTerminate(display);
    gbm_device_destroy(device);close(card);alarm(0);
    printf("{\"kind\":\"gpu_alpha_done\",\"success\":%s,\"cases\":%llu,\"browser_accepted\":false}\n",ok?"true":"false",(unsigned long long)sequence);
    return ok?0:1;
}
