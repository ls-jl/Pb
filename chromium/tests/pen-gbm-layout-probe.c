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
 * Offscreen public-API layout experiment. No master/FB/plane/module operations.
 * Allocation success is not production eligibility or a modifier declaration.
 */
#define main pen_startup_probe_reference_main
#include "../runtime/pen-gpu-probe.c"
#undef main
#include "gbm-layout-oracle.h"
#include <GLES2/gl2ext.h>
#include <linux/dma-buf.h>
#include <signal.h>
#include <sys/ioctl.h>
#include <time.h>
#include <im2d.h>

_Static_assert(sizeof(rga_buffer_t)==96 && sizeof(im_handle_param_t)==12,"Unexpected RGA ABI");

struct target {
    int device, fd;
    uint32_t width, height, pitch;
    size_t bytes;
    uint8_t *pixels;
};

static void target_close(struct target *target)
{
    if (target->pixels) munmap(target->pixels,target->bytes);
    if (target->fd>=0) close(target->fd);
    /* The dedicated DRM file owns its dumb handle, including failed setup. */
    if (target->device>=0) close(target->device);
    *target=(struct target){.device=-1,.fd=-1};
}

static bool target_open(struct target *target, uint32_t width, uint32_t height)
{
    *target=(struct target){.device=-1,.fd=-1,.width=width,.height=height};
    target->device=open("/dev/dri/card0",O_RDWR|O_CLOEXEC|O_NOFOLLOW);
    if (target->device<0) return false;
    struct drm_mode_create_dumb create={.width=width,.height=height,.bpp=32};
    if (ioctl(target->device,DRM_IOCTL_MODE_CREATE_DUMB,&create)) return false;
    if (!create.handle || create.pitch%4 || create.pitch<width*4 ||
        create.size<(uint64_t)create.pitch*height || create.size>32*1024*1024) return false;
    target->pitch=create.pitch;target->bytes=create.size;
    struct drm_mode_map_dumb map={.handle=create.handle};
    if (ioctl(target->device,DRM_IOCTL_MODE_MAP_DUMB,&map)) return false;
    void *pixels=mmap(NULL,target->bytes,PROT_READ|PROT_WRITE,MAP_SHARED,target->device,map.offset);
    if (pixels==MAP_FAILED) return false;
    target->pixels=pixels;
    return drmPrimeHandleToFD(target->device,create.handle,DRM_CLOEXEC|DRM_RDWR,&target->fd)==0;
}

static bool sync_target(int fd, uint64_t flags)
{
    struct dma_buf_sync sync={.flags=flags};int rc;
    do {rc=ioctl(fd,DMA_BUF_IOCTL_SYNC,&sync);} while (rc<0 && errno==EINTR);
    return rc==0;
}

struct rga_api {
    __typeof__(&importbuffer_fd) import;
    __typeof__(&wrapbuffer_handle_t) wrap;
    __typeof__(&releasebuffer_handle) release;
    __typeof__(&imcopy_t) copy;
    __typeof__(&imrotate_t) rotate;
};

static unsigned destinations=1;
static uint64_t rga_ns, verification_ns;

static uint64_t layout_clock_ns(void)
{
    struct timespec now;
    if(clock_gettime(CLOCK_MONOTONIC,&now))_exit(96);
    return (uint64_t)now.tv_sec*1000000000u+now.tv_nsec;
}

static bool copy_verify(struct rga_api *rga, int source_fd, uint32_t pitch,
    uint32_t width, uint32_t height, uint32_t format, unsigned seed,
    unsigned rotation, int *base_flip, bool bgra)
{
    struct target target;
    bool ok=target_open(&target,rotation%2?height:width,rotation%2?width:height);
    if (!ok) {target_close(&target);return false;}
    int source_format=format==DRM_FORMAT_ABGR8888?RK_FORMAT_RGBA_8888:RK_FORMAT_BGRA_8888;
    int destination_format=bgra?RK_FORMAT_BGRA_8888:RK_FORMAT_RGBA_8888;
    im_handle_param_t sp={.width=pitch/4,.height=height,.format=(uint32_t)source_format};
    im_handle_param_t dp={.width=target.pitch/4,.height=target.height,.format=(uint32_t)destination_format};
    rga_buffer_handle_t source=rga->import(source_fd,&sp),destination=rga->import(target.fd,&dp);
    /* Unknown completion cannot return buffers to Mali or explicitly release
     * imports. Process exit closes the isolated RGA context instead. */
    if (!source || !destination) _exit(96);
    rga_buffer_t src=rga->wrap(source,width,height,pitch/4,height,source_format);
    rga_buffer_t dst=rga->wrap(destination,target.width,target.height,target.pitch/4,target.height,destination_format);
    static const int rotations[]={0,IM_HAL_TRANSFORM_ROT_90,IM_HAL_TRANSFORM_ROT_180,IM_HAL_TRANSFORM_ROT_270};
    uint64_t started=layout_clock_ns();
    int status=rotation?rga->rotate(src,dst,rotations[rotation],1):rga->copy(src,dst,1);
    rga_ns+=layout_clock_ns()-started;
    if (status!=IM_STATUS_SUCCESS) _exit(96);
    if (rga->release(source)!=IM_STATUS_SUCCESS || rga->release(destination)!=IM_STATUS_SUCCESS) _exit(96);
    if (!sync_target(target.fd,DMA_BUF_SYNC_START|DMA_BUF_SYNC_READ)) {target_close(&target);return false;}
    started=layout_clock_ns();
    bool normal=layout_verify_ordered(target.pixels,target.pitch,width,height,seed,rotation,false,bgra);
    bool flipped=layout_verify_ordered(target.pixels,target.pitch,width,height,seed,rotation,true,bgra);
    verification_ns+=layout_clock_ns()-started;
    if (*base_flip<0 && rotation==0) *base_flip=normal?0:flipped?1:-1;
    ok=*base_flip>=0 && (*base_flip?flipped:normal);
    bool ended=sync_target(target.fd,DMA_BUF_SYNC_END|DMA_BUF_SYNC_READ);
    target_close(&target);
    return ok && ended;
}

static EGLDisplay context_open(struct gbm_device *device, EGLContext *context, EGLSurface *surface)
{
    PFNEGLGETPLATFORMDISPLAYEXTPROC platform=(void *)eglGetProcAddress("eglGetPlatformDisplayEXT");
    EGLDisplay display=platform?platform(EGL_PLATFORM_GBM_KHR,device,NULL):eglGetDisplay((EGLNativeDisplayType)device);
    EGLint major,minor;
    if (display==EGL_NO_DISPLAY || !eglInitialize(display,&major,&minor)) return EGL_NO_DISPLAY;
    const EGLint attrs[]={EGL_SURFACE_TYPE,EGL_PBUFFER_BIT,EGL_RENDERABLE_TYPE,EGL_OPENGL_ES2_BIT,
        EGL_RED_SIZE,8,EGL_GREEN_SIZE,8,EGL_BLUE_SIZE,8,EGL_ALPHA_SIZE,8,EGL_NONE};
    EGLConfig config;EGLint count;
    if (!eglChooseConfig(display,attrs,&config,1,&count) || count!=1 || !eglBindAPI(EGL_OPENGL_ES_API)) goto fail;
    const EGLint ca[]={EGL_CONTEXT_CLIENT_VERSION,2,EGL_NONE},sa[]={EGL_WIDTH,8,EGL_HEIGHT,8,EGL_NONE};
    *context=eglCreateContext(display,config,EGL_NO_CONTEXT,ca);
    *surface=eglCreatePbufferSurface(display,config,sa);
    if (*context==EGL_NO_CONTEXT || *surface==EGL_NO_SURFACE || !eglMakeCurrent(display,*surface,*surface,*context)) goto fail;
    return display;
fail:
    if (*surface!=EGL_NO_SURFACE) eglDestroySurface(display,*surface);
    if (*context!=EGL_NO_CONTEXT) eglDestroyContext(display,*context);
    *surface=EGL_NO_SURFACE;*context=EGL_NO_CONTEXT;eglTerminate(display);
    return EGL_NO_DISPLAY;
}

static GLuint pattern_program(void)
{
    GLuint vertex=compile_shader(GL_VERTEX_SHADER,"attribute vec2 position;void main(){gl_Position=vec4(position,0.,1.);}");
    GLuint fragment=compile_shader(GL_FRAGMENT_SHADER,
        "precision highp float;uniform float seed;void main(){"
        "float x=gl_FragCoord.x;float y=gl_FragCoord.y;"
        "gl_FragColor=vec4(mod(floor(x/32.)+seed,4.)/3.,"
        "mod(floor(y/16.)+seed*2.,4.)/3.,"
        "mod(floor(x/64.)+floor(y/64.)+seed,4.)/3.,1.);}");
    if (!vertex || !fragment) {if(vertex)glDeleteShader(vertex);if(fragment)glDeleteShader(fragment);return 0;}
    GLuint program=glCreateProgram();glAttachShader(program,vertex);glAttachShader(program,fragment);
    glBindAttribLocation(program,0,"position");glLinkProgram(program);
    glDeleteShader(vertex);glDeleteShader(fragment);
    GLint linked;glGetProgramiv(program,GL_LINK_STATUS,&linked);
    if (!linked) {glDeleteProgram(program);return 0;}
    return program;
}

static bool test_case(struct gbm_device *device, EGLDisplay display, GLuint program,
    struct rga_api *rga, unsigned sequence, unsigned method, uint32_t width, uint32_t height, uint32_t format)
{
    rga_ns=verification_ns=0;
    const uint64_t linear=DRM_FORMAT_MOD_LINEAR;
    uint32_t flags=GBM_BO_USE_SCANOUT|GBM_BO_USE_RENDERING|(method==1?GBM_BO_USE_LINEAR:0);
    errno=0;
    struct gbm_bo *bo=method==0?gbm_bo_create_with_modifiers(device,width,height,format,&linear,1):
        gbm_bo_create(device,width,height,format,flags);
    int allocation_errno=errno;
    if (!bo) {
        printf("{\"kind\":\"layout_case\",\"sequence\":%u,\"method\":%u,\"width\":%u,\"height\":%u,\"format\":%u,\"status\":\"allocation_rejected\",\"errno\":%d}\n",
            sequence,method,width,height,format,allocation_errno);return true;
    }
    uint32_t pitch=gbm_bo_get_stride(bo);int planes=gbm_bo_get_plane_count(bo);
    uint64_t modifier=gbm_bo_get_modifier(bo);
    int fd=-1,flip=-1;int64_t export_bytes=-1;unsigned frames=0,copies=0;
    EGLImageKHR image=EGL_NO_IMAGE_KHR;GLuint texture=0,framebuffer=0;
    uint8_t *reference=NULL;const char *stage="layout_bounds";bool ok=false;
    if (planes!=1 || pitch%4 || pitch<width*4 || (uint64_t)pitch*height>32*1024*1024 ||
        (modifier!=DRM_FORMAT_MOD_INVALID && modifier!=DRM_FORMAT_MOD_LINEAR)) goto done;
    /* Chromium's1x1 modifier verification is an allocation question; RGA has
     * independent minimum geometry, so never send it a1x1 image. */
    if(width<16 || height<16) {ok=true;stage="allocation_only";goto done;}
    stage="export";fd=gbm_bo_get_fd(bo);
    struct stat st;
    if (fd<0 || fcntl(fd,F_SETFD,FD_CLOEXEC) || fstat(fd,&st)) goto done;
    export_bytes=st.st_size;
    if(st.st_size<(int64_t)pitch*height) goto done;
    PFNEGLCREATEIMAGEKHRPROC create_image=(void *)eglGetProcAddress("eglCreateImageKHR");
    PFNGLEGLIMAGETARGETTEXTURE2DOESPROC bind_image=(void *)eglGetProcAddress("glEGLImageTargetTexture2DOES");
    PFNEGLDESTROYIMAGEKHRPROC destroy_image=(void *)eglGetProcAddress("eglDestroyImageKHR");
    stage="image_api";if(!create_image || !bind_image || !destroy_image) goto done;
    const EGLint attrs[]={EGL_WIDTH,(EGLint)width,EGL_HEIGHT,(EGLint)height,
        EGL_LINUX_DRM_FOURCC_EXT,(EGLint)format,EGL_DMA_BUF_PLANE0_FD_EXT,fd,
        EGL_DMA_BUF_PLANE0_OFFSET_EXT,0,EGL_DMA_BUF_PLANE0_PITCH_EXT,(EGLint)pitch,EGL_NONE};
    stage="egl_image";image=create_image(display,EGL_NO_CONTEXT,EGL_LINUX_DMA_BUF_EXT,NULL,attrs);
    if (image==EGL_NO_IMAGE_KHR) goto done;
    glGenTextures(1,&texture);glBindTexture(GL_TEXTURE_2D,texture);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
    bind_image(GL_TEXTURE_2D,image);
    glGenFramebuffers(1,&framebuffer);glBindFramebuffer(GL_FRAMEBUFFER,framebuffer);
    glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,texture,0);
    stage="fbo";if(glCheckFramebufferStatus(GL_FRAMEBUFFER)!=GL_FRAMEBUFFER_COMPLETE || glGetError()!=GL_NO_ERROR) goto done;
    reference=malloc((size_t)width*height*4);stage="reference";if(!reference) goto done;
    static const GLfloat vertices[]={-1,-1,3,-1,-1,3};
    glDisable(GL_DITHER);glDisable(GL_BLEND);glDisable(GL_SCISSOR_TEST);glViewport(0,0,width,height);
    glUseProgram(program);glVertexAttribPointer(0,2,GL_FLOAT,GL_FALSE,0,vertices);glEnableVertexAttribArray(0);
    for (unsigned seed=1;seed<=3;++seed) {
        glUniform1f(glGetUniformLocation(program,"seed"),(GLfloat)seed);glDrawArrays(GL_TRIANGLES,0,3);
        glFinish();glReadPixels(0,0,width,height,GL_RGBA,GL_UNSIGNED_BYTE,reference);
        stage="gpu_pixels";if(glGetError()!=GL_NO_ERROR || !layout_verify(reference,width*4,width,height,seed,0,false)) goto done;
        ++frames;
        for (unsigned rotation=0;rotation<4;++rotation) {
            for(unsigned order=0;order<destinations;++order) {
                stage="rga_pixels";if(!copy_verify(rga,fd,pitch,width,height,format,seed,rotation,&flip,order!=0)) goto done;
                ++copies;
            }
        }
    }
    ok=true;stage="verified";
done:
    printf("{\"kind\":\"layout_case\",\"sequence\":%u,\"method\":%u,\"width\":%u,\"height\":%u,\"format\":%u,"
        "\"status\":\"%s\",\"pitch\":%u,\"planes\":%d,\"modifier\":%llu,\"export_bytes\":%lld,\"gpu_frames\":%u,\"rga_copies\":%u,\"source_y_flipped\":%d,\"rga_ns\":%llu,\"verification_ns\":%llu}\n",
        sequence,method,width,height,format,stage,pitch,planes,(unsigned long long)modifier,(long long)export_bytes,frames,copies,flip,
        (unsigned long long)rga_ns,(unsigned long long)verification_ns);
    free(reference);glBindFramebuffer(GL_FRAMEBUFFER,0);
    if(framebuffer)glDeleteFramebuffers(1,&framebuffer);if(texture)glDeleteTextures(1,&texture);
    if(image!=EGL_NO_IMAGE_KHR) {
        PFNEGLDESTROYIMAGEKHRPROC destroy=(void *)eglGetProcAddress("eglDestroyImageKHR");
        if(!destroy || !destroy(display,image)) _exit(96);
    }
    if(fd>=0)close(fd);gbm_bo_destroy(bo);
    return ok;
}

int main(int argc,char **argv)
{
    if((argc!=2 && argc!=3) || argv[1][0]!='/') return 2;
    unsigned first=0,last=6;
    if(argc==3) {
        if(!strcmp(argv[2],"--both-rgb-orders-first-half"))last=3;
        else if(!strcmp(argv[2],"--both-rgb-orders-second-half"))first=3;
        else return 2;
        destinations=2;
    }
    setvbuf(stdout,NULL,_IOLBF,0);alarm(60);
    int fd=open("/dev/dri/card0",O_RDWR|O_CLOEXEC|O_NOFOLLOW);
    if(fd<0)return 2;
    struct gbm_device *device=gbm_create_device(fd);if(!device){close(fd);return 2;}
    EGLContext context=EGL_NO_CONTEXT;EGLSurface surface=EGL_NO_SURFACE;
    EGLDisplay display=context_open(device,&context,&surface);
    void *library=NULL;GLuint program=0;int result=3;
    if(display==EGL_NO_DISPLAY)goto finish;
    const char *renderer=(void *)glGetString(GL_RENDERER);
    if(!contains_case_insensitive(renderer,"mali"))goto finish;
    library=dlopen(argv[1],RTLD_NOW|RTLD_LOCAL);if(!library)goto finish;
    struct rga_api rga={.import=dlsym(library,"importbuffer_fd"),.wrap=dlsym(library,"wrapbuffer_handle_t"),
        .release=dlsym(library,"releasebuffer_handle"),.copy=dlsym(library,"imcopy_t"),.rotate=dlsym(library,"imrotate_t")};
    if(!rga.import || !rga.wrap || !rga.release || !rga.copy || !rga.rotate)goto finish;
    program=pattern_program();if(!program)goto finish;
    static const uint32_t sizes[][2]={{1,1},{64,64},{568,1210},{1210,568},{960,266},{266,960}};
    static const uint32_t formats[]={DRM_FORMAT_ARGB8888,DRM_FORMAT_ABGR8888};
    unsigned sequence=first*6,failed=0;
    for(unsigned shape=first;shape<last;++shape)for(unsigned format=0;format<2;++format)for(unsigned method=0;method<3;++method)
        if(!test_case(device,display,program,&rga,++sequence,method,sizes[shape][0],sizes[shape][1],formats[format]))++failed;
    printf("{\"kind\":\"layout_complete\",\"cases\":%u,\"first\":%u,\"last\":%u,\"failed\":%u,\"destinations\":%u,\"drm_commit\":false,\"production_eligible\":false}\n",
        (last-first)*6,first*6+1,last*6,failed,destinations);
    result=failed?1:0;
finish:
    if(program)glDeleteProgram(program);if(library)dlclose(library);
    if(display!=EGL_NO_DISPLAY) {
        eglMakeCurrent(display,EGL_NO_SURFACE,EGL_NO_SURFACE,EGL_NO_CONTEXT);
        eglDestroySurface(display,surface);eglDestroyContext(display,context);eglTerminate(display);
    }
    gbm_device_destroy(device);close(fd);alarm(0);return result;
}
