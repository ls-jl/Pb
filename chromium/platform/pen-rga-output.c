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
#include "pen-rga-output.h"
#include "pen-fence.h"
#include "libweston-internal.h"
#include "linux-dmabuf.h"
#include <dlfcn.h>
#include <drm_fourcc.h>
#include <fcntl.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

_Static_assert(sizeof(rga_buffer_t)==96 && sizeof(im_handle_param_t)==12,"Unqualified RGA ABI");

void pen_rga_source_init(struct pen_rga_source *s)
{
    memset(s,0,sizeof(*s));s->fd=s->fence=-1;
}

int pen_rga_source_retain(struct pen_rga_source *s, struct weston_surface *surface, int width, int height)
{
    if(s->state!=PEN_RGA_EMPTY){errno=EBUSY;return -1;}
    struct weston_buffer *buffer=surface->buffer_ref.buffer;
    if(!buffer || !buffer->resource || !surface->buffer_release_ref.buffer_release || surface->acquire_fence_fd<0)
        return 0;
    struct linux_dmabuf_buffer *dmabuf=linux_dmabuf_buffer_get(buffer->resource);
    if(!dmabuf)return 0;
    const struct dmabuf_attributes *a=&dmabuf->attributes;
    if(width<16 || height<16 || width>4096 || height>4096 || a->width!=width || a->height!=height ||
        buffer->width!=width || buffer->height!=height || a->n_planes!=1 || a->flags || a->offset[0] ||
        a->modifier[0]!=DRM_FORMAT_MOD_LINEAR || a->stride[0]%4 || a->stride[0]<(uint32_t)width*4 ||
        (uint64_t)a->stride[0]*height>32*1024*1024 ||
        (a->format!=DRM_FORMAT_ARGB8888 && a->format!=DRM_FORMAT_ABGR8888))return 0;
    int fd=fcntl(a->fd[0],F_DUPFD_CLOEXEC,3);
    if(fd<0)return -1;
    struct stat info;
    if(fstat(fd,&info) || info.st_size<(int64_t)a->stride[0]*height){close(fd);errno=EINVAL;return -1;}
    int fence=fcntl(surface->acquire_fence_fd,F_DUPFD_CLOEXEC,3);
    if(fence<0){int error=errno;close(fd);errno=error;return -1;}
    weston_buffer_reference(&s->buffer,buffer);
    weston_buffer_release_reference(&s->release,surface->buffer_release_ref.buffer_release);
    s->fd=fd;s->fence=fence;s->width=width;s->height=height;s->pitch=a->stride[0];s->format=a->format;
    s->state=PEN_RGA_HELD;
    return 1;
}

static bool source_release(struct pen_rga_source *s, enum pen_rga_source_state expected)
{
    if(s->state!=expected || pen_fence_state(s->fence)!=PEN_FENCE_READY){errno=EBUSY;return false;}
    weston_buffer_reference(&s->buffer,NULL);
    weston_buffer_release_reference(&s->release,NULL);
    close(s->fd);close(s->fence);pen_rga_source_init(s);
    return true;
}

bool pen_rga_source_release_done(struct pen_rga_source *s){return source_release(s,PEN_RGA_DONE);}
bool pen_rga_source_discard_ready(struct pen_rga_source *s){return source_release(s,PEN_RGA_HELD);}

int pen_rga_output_open(struct pen_rga_output *rga, const char *root)
{
    char path[PATH_MAX];struct stat info;
    memset(rga,0,sizeof(*rga));
    if(!root || root[0]!='/' || snprintf(path,sizeof(path),"%s/libexec/rga/librga.so.2",root)>=(int)sizeof(path) ||
        lstat(path,&info) || !S_ISREG(info.st_mode) || (info.st_mode&0022) ||
        (info.st_uid && info.st_uid!=geteuid()))return -1;
    rga->library=dlopen(path,RTLD_NOW|RTLD_LOCAL);
    if(!rga->library)return -1;
    rga->import=dlsym(rga->library,"importbuffer_fd");rga->wrap=dlsym(rga->library,"wrapbuffer_handle_t");
    rga->release=dlsym(rga->library,"releasebuffer_handle");rga->copy=dlsym(rga->library,"imcopy_t");
    rga->rotate=dlsym(rga->library,"imrotate_t");rga->check=dlsym(rga->library,"imcheck_t");
    if(!rga->import || !rga->wrap || !rga->release || !rga->copy || !rga->rotate || !rga->check){
        dlclose(rga->library);memset(rga,0,sizeof(*rga));errno=ENOTSUP;return -1;
    }
    return 0;
}

bool pen_rga_output_close(struct pen_rga_output *rga)
{
    if(rga->faulted || rga->active_source)return false;
    for(unsigned i=0;i<2;++i)if(rga->targets[i].handle){
        if(rga->release(rga->targets[i].handle)!=IM_STATUS_SUCCESS){rga->faulted=true;return false;}
        rga->targets[i].handle=0;
    }
    if(rga->library)dlclose(rga->library);
    memset(rga,0,sizeof(*rga));return true;
}

enum pen_rga_copy_result pen_rga_output_copy(struct pen_rga_output *rga, struct pen_rga_source *s,
    unsigned slot, int fd, int width, int height, int pitch, uint32_t format, uint32_t transform)
{
    if(s->state!=PEN_RGA_HELD || pen_fence_state(s->fence)!=PEN_FENCE_READY ||
        !rga->library || rga->faulted || rga->active_source){errno=EBUSY;return PEN_RGA_COPY_FAILED;}
    bool quarter=transform==WL_OUTPUT_TRANSFORM_90 || transform==WL_OUTPUT_TRANSFORM_270;
    if(slot>=2 || transform>WL_OUTPUT_TRANSFORM_270 || width!=(quarter?s->height:s->width) ||
        height!=(quarter?s->width:s->height) || pitch<width*4 || pitch%4 ||
        (format!=DRM_FORMAT_XRGB8888 && format!=DRM_FORMAT_ARGB8888))return PEN_RGA_COPY_UNSUPPORTED;
    struct stat src,dst;
    if(fstat(s->fd,&src) || fstat(fd,&dst) || !src.st_ino || !dst.st_ino ||
        (src.st_ino==dst.st_ino && src.st_dev==dst.st_dev) || dst.st_size<(int64_t)pitch*height){
        errno=EINVAL;return PEN_RGA_COPY_FAILED;
    }
    int sf=s->format==DRM_FORMAT_ABGR8888?RK_FORMAT_RGBA_8888:RK_FORMAT_BGRA_8888;
    im_handle_param_t sp={.width=s->pitch/4,.height=s->height,.format=(uint32_t)sf};
    im_handle_param_t dp={.width=pitch/4,.height=height,.format=RK_FORMAT_BGRA_8888};
    if(rga->targets[slot].handle && (rga->targets[slot].fd!=fd || rga->targets[slot].width!=width ||
        rga->targets[slot].height!=height || rga->targets[slot].pitch!=pitch)){
        errno=EINVAL;return PEN_RGA_COPY_FAILED;
    }
    if(!rga->targets[slot].handle){
        rga->targets[slot].handle=rga->import(fd,&dp);
        rga->targets[slot].fd=fd;rga->targets[slot].width=width;rga->targets[slot].height=height;rga->targets[slot].pitch=pitch;
    }
    rga->active_source=rga->import(s->fd,&sp);
    if(!rga->targets[slot].handle || !rga->active_source)goto unknown;
    rga_buffer_t a=rga->wrap(rga->active_source,s->width,s->height,s->pitch/4,s->height,sf);
    rga_buffer_t b=rga->wrap(rga->targets[slot].handle,width,height,pitch/4,height,RK_FORMAT_BGRA_8888);
    /* Weston output transforms map logical coordinates into buffer coordinates;
     * their quarter turns are opposite to IM2D's top-left RGB rotation. */
    const int rotations[]={0,IM_HAL_TRANSFORM_ROT_270,IM_HAL_TRANSFORM_ROT_180,IM_HAL_TRANSFORM_ROT_90};
    im_rect rect={0};rga_buffer_t empty={0};
    int checked=rga->check(a,b,empty,rect,rect,rect,rotations[transform]);
    if(checked!=IM_STATUS_NOERROR){
        if(rga->release(rga->active_source)!=IM_STATUS_SUCCESS)goto unknown;
        rga->active_source=0;return PEN_RGA_COPY_UNSUPPORTED;
    }
    s->state=PEN_RGA_READING;
    int status=transform?rga->rotate(a,b,rotations[transform],1):rga->copy(a,b,1);
    if(status!=IM_STATUS_SUCCESS || rga->release(rga->active_source)!=IM_STATUS_SUCCESS)goto unknown;
    rga->active_source=0;s->state=PEN_RGA_DONE;return PEN_RGA_COPY_OK;
unknown:
    s->state=PEN_RGA_READING;rga->faulted=true;errno=EIO;return PEN_RGA_COPY_FAILED;
}
