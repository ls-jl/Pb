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
#define _GNU_SOURCE
#include <assert.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <GLES2/gl2ext.h>
#include <gbm.h>
#include <drm.h>
#include <drm_fourcc.h>
#include <xf86drm.h>
#include <im2d.h>
#include <linux/dma-buf.h>
#include "gbm-layout-oracle.h"
#include <time.h>

static const char *mode;
static int last_device=-1,exported=-1,live_maps,bo_count,sync_calls;
static int test_open(const char *path,int flags,...);
static int test_ioctl(int fd,unsigned long request,...);
static void *test_mmap(void *address,size_t length,int prot,int flags,int fd,off_t offset);
static int test_munmap(void *address,size_t length);
#define open test_open
#define ioctl test_ioctl
#define mmap test_mmap
#define munmap test_munmap
#include "layout-functions.inc"
#undef open
#undef ioctl
#undef mmap
#undef munmap

static int test_open(const char *path,int flags,...)
{
    assert(!strcmp(path,"/dev/dri/card0") && flags==(O_RDWR|O_CLOEXEC|O_NOFOLLOW));
    if(!strcmp(mode,"open-fail")){errno=EACCES;return -1;}
    last_device=open("/dev/null",O_RDWR|O_CLOEXEC);assert(last_device>=0);return last_device;
}
static int test_ioctl(int fd,unsigned long request,...)
{
    assert(fd==last_device || fd==exported || fd==91);
    va_list ap;va_start(ap,request);void *data=va_arg(ap,void *);va_end(ap);
    if(request==DRM_IOCTL_MODE_CREATE_DUMB) {
        if(!strcmp(mode,"create-fail"))return -1;
        struct drm_mode_create_dumb *p=data;p->handle=77;p->pitch=256;p->size=8192;
        if(!strcmp(mode,"bad-pitch"))p->pitch=1;
        if(!strcmp(mode,"bad-size"))p->size=1;
    } else if(request==DRM_IOCTL_MODE_MAP_DUMB) {
        if(!strcmp(mode,"map-ioctl-fail"))return -1;
        struct drm_mode_map_dumb *p=data;assert(p->handle==77);p->offset=0;
    } else {
        assert(request==DMA_BUF_IOCTL_SYNC);++sync_calls;
        if(!strcmp(mode,"sync-eintr") && sync_calls==1){errno=EINTR;return -1;}
        if(!strcmp(mode,"sync-fail")){errno=EIO;return -1;}
    }
    return 0;
}
static void *test_mmap(void *address,size_t length,int prot,int flags,int fd,off_t offset)
{
    assert(!address && length==8192 && prot==(PROT_READ|PROT_WRITE) && flags==MAP_SHARED && fd==last_device && !offset);
    if(!strcmp(mode,"mmap-fail"))return MAP_FAILED;
    void *p=malloc(length);assert(p);++live_maps;return p;
}
static int test_munmap(void *address,size_t length)
{assert(address && length==8192 && live_maps==1);free(address);--live_maps;return 0;}
int drmPrimeHandleToFD(int fd,uint32_t handle,uint32_t flags,int *out)
{
    assert(fd==last_device && handle==77 && flags==(DRM_CLOEXEC|DRM_RDWR));
    if(!strcmp(mode,"export-fail"))return -1;
    *out=dup(fd);assert(*out>=0);exported=*out;return 0;
}

struct gbm_bo {uint32_t width,height,format;};
static struct gbm_bo bo;
struct gbm_bo *gbm_bo_create(struct gbm_device *d,uint32_t w,uint32_t h,uint32_t f,uint32_t flags)
{
    assert(d==(void *)1 && flags==21);
    if(!strcmp(mode,"bo-fail"))return NULL;
    assert(!bo_count);++bo_count;bo=(struct gbm_bo){w,h,f};return &bo;
}
struct gbm_bo *gbm_bo_create_with_modifiers(struct gbm_device *d,uint32_t w,uint32_t h,uint32_t f,const uint64_t *mods,const unsigned count)
{assert(count==1 && mods[0]==0);return gbm_bo_create(d,w,h,f,21);}
uint32_t gbm_bo_get_stride(struct gbm_bo *b){assert(b==&bo);return 256;}
int gbm_bo_get_plane_count(struct gbm_bo *b){assert(b==&bo);return !strcmp(mode,"bo-planes")?2:1;}
uint64_t gbm_bo_get_modifier(struct gbm_bo *b){assert(b==&bo);return !strcmp(mode,"bo-tiled")?1:DRM_FORMAT_MOD_INVALID;}
void gbm_bo_destroy(struct gbm_bo *b){assert(b==&bo && bo_count==1);--bo_count;}
int gbm_bo_get_fd(struct gbm_bo *b){assert(b==&bo);exported=open("/dev/null",O_RDWR|O_CLOEXEC);return exported;}
void glBindFramebuffer(GLenum target,GLuint name){assert(target==GL_FRAMEBUFFER && !name);}

static void oracle(void)
{
    const uint32_t sizes[][2]={{1,1},{64,32},{568,1210},{1210,568},{960,266},{266,960}};
    for(unsigned i=0;i<6;++i)for(unsigned r=0;r<4;++r)for(unsigned flip=0;flip<2;++flip) {
        uint32_t w=sizes[i][0],h=sizes[i][1],ow=r%2?h:w,oh=r%2?w:h,pitch=(ow*4+63)&~63u;
        uint8_t *p=calloc(oh,pitch);assert(p);
        for(uint32_t y=0;y<h;++y)for(uint32_t x=0;x<w;++x) {
            uint32_t dx=x,dy=y;
            if(r==1){dx=h-1-y;dy=x;}else if(r==2){dx=w-1-x;dy=h-1-y;}else if(r==3){dx=y;dy=w-1-x;}
            layout_color(x,flip?h-1-y:y,3,p+(size_t)dy*pitch+dx*4);
        }
        assert(layout_verify(p,pitch,w,h,3,r,flip));p[0]^=1;
        assert(!layout_verify(p,pitch,w,h,3,r,flip));p[0]^=1;
        for(uint32_t y=0;y<oh;++y)for(uint32_t x=0;x<ow;++x) {
            uint8_t *v=p+(size_t)y*pitch+x*4;uint8_t red=v[0];v[0]=v[2];v[2]=red;
        }
        assert(layout_verify_ordered(p,pitch,w,h,3,r,flip,true));
        if(w>1)assert(!layout_verify(p,pitch,w,h,3,r,flip));
        free(p);
    }
    assert(!layout_verify(NULL,4,1,1,0,0,false));
    const uint8_t p[4]={0};assert(!layout_verify(p,3,1,1,0,0,false));
    assert(!layout_verify(p,4,1,1,0,4,false));
}

int main(void)
{
    oracle();
    const char *modes[]={"open-fail","create-fail","bad-pitch","bad-size","map-ioctl-fail","mmap-fail","export-fail","normal"};
    for(unsigned i=0;i<8;++i) {
        mode=modes[i];last_device=exported=-1;struct target target;
        assert(target_open(&target,64,32)==(i==7));target_close(&target);
        assert(!live_maps);
        if(last_device>=0)assert(fcntl(last_device,F_GETFD)==-1 && errno==EBADF);
        if(exported>=0)assert(fcntl(exported,F_GETFD)==-1 && errno==EBADF);
    }
    mode="sync-eintr";sync_calls=0;assert(sync_target(91,DMA_BUF_SYNC_START|DMA_BUF_SYNC_READ) && sync_calls==2);
    mode="sync-fail";assert(!sync_target(91,DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ));
    const char *bo_modes[]={"bo-fail","bo-planes","bo-tiled","bo-size"};
    struct rga_api rga={0};
    for(unsigned i=0;i<4;++i) {
        mode=bo_modes[i];exported=-1;
        assert(test_case((void *)1,EGL_NO_DISPLAY,0,&rga,i+1,1,64,32,DRM_FORMAT_ABGR8888)==(i==0));
        assert(!bo_count);
        if(exported>=0)assert(fcntl(exported,F_GETFD)==-1 && errno==EBADF);
    }
    puts("Actual layout oracle, private target failures, sync EINTR and source rejection cleanup passed");return 0;
}
