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
 * Chromium-owned startup probe, derived from the frozen WPE probe at fe81d43.
 * WPE source/manifests stay unchanged for rollback; Chromium compiles this file.
 */
#define _GNU_SOURCE
#include "../shared/pen-gpu-diagnostics.h"

#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <dlfcn.h>
#include <drm.h>
#include <drm_fourcc.h>
#include <errno.h>
#include <fcntl.h>
#include <gbm.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include <xf86drm.h>
#include <xf86drmMode.h>

#ifndef GBM_BO_USE_LINEAR
#define GBM_BO_USE_LINEAR (1U << 4)
#endif

typedef struct gbm_bo *(*GbmCreateWithModifiers2Fn)(
    struct gbm_device *, uint32_t, uint32_t, uint32_t,
    const uint64_t *, unsigned int, uint32_t);
typedef int (*GbmGetFdForPlaneFn)(struct gbm_bo *, int);

static struct pen_gpu_trace probe_trace;
static void probe_event(unsigned stage, bool ok, unsigned type, int code)
{
    pen_gpu_trace_event(&probe_trace,stage,ok?PEN_GPU_OK:PEN_GPU_FAILED,type,
        ok || (type==PEN_GPU_EGL && code==EGL_SUCCESS)?0:code);
}

static bool contains_case_insensitive(const char *value, const char *needle)
{
    if (!value || !needle)
        return false;
    size_t needle_length = strlen(needle);
    for (const char *cursor = value; *cursor; ++cursor) {
        if (!strncasecmp(cursor, needle, needle_length))
            return true;
    }
    return false;
}

static void report_symbol_origin(const char *name, const void *address)
{
    Dl_info info = { 0 };
    bool found = address && dladdr(address, &info) != 0;
    fprintf(stderr, "gpu_probe: symbol=%.64s object=%.256s resolved=%.96s\n",
            name, found && info.dli_fname ? info.dli_fname : "unknown",
            found && info.dli_sname ? info.dli_sname : "unknown");
}

static void report_gbm_device_failure(const char *path, const char *stage,
                                      int call_errno)
{
    fprintf(stderr,
            "gpu_probe: gbm_create_device failed node=%.256s stage=%.48s ",
            path, stage);
    if (call_errno)
        fprintf(stderr, "errno=%d (%.128s)\n", call_errno, strerror(call_errno));
    else
        fprintf(stderr, "errno=unset\n");

    /* Inspect the linked entry points, not an independently looked-up symbol.
     * The helper is built with -fPIC so these are not executable PLT stubs. */
    report_symbol_origin("gbm_create_device", (const void *)gbm_create_device);
    report_symbol_origin("eglGetProcAddress", (const void *)eglGetProcAddress);
    report_symbol_origin("eglGetDisplay", (const void *)eglGetDisplay);
    report_symbol_origin("eglInitialize", (const void *)eglInitialize);
}

static GLuint compile_shader(GLenum type, const char *source)
{
    GLuint shader = glCreateShader(type);
    if (!shader) {
        fprintf(stderr, "gpu_probe: shader creation failed\n");
        return 0;
    }
    GLint compiled = GL_FALSE;
    glShaderSource(shader, 1, &source, NULL);
    glCompileShader(shader);
    glGetShaderiv(shader, GL_COMPILE_STATUS, &compiled);
    if (compiled != GL_TRUE) {
        char log[512] = { 0 };
        glGetShaderInfoLog(shader, sizeof(log) - 1, NULL, log);
        fprintf(stderr, "gpu_probe: shader compile failed: %s\n", log);
        glDeleteShader(shader);
        return 0;
    }
    return shader;
}

static bool test_gles(void)
{
    static const char vertex_source[] =
        "attribute vec2 position;"
        "void main(){gl_Position=vec4(position,0.0,1.0);}";
    static const char fragment_source[] =
        "precision mediump float;"
        "void main(){gl_FragColor=vec4(0.125,0.5,0.875,1.0);}";
    static const GLfloat vertices[] = { -1.f, -1.f, 3.f, -1.f, -1.f, 3.f };
    GLuint vertex = compile_shader(GL_VERTEX_SHADER, vertex_source);
    GLuint fragment = compile_shader(GL_FRAGMENT_SHADER, fragment_source);
    if (!vertex || !fragment) {
        if (vertex) glDeleteShader(vertex);
        if (fragment) glDeleteShader(fragment);
        return false;
    }

    GLuint program = glCreateProgram();
    if (!program) {
        fprintf(stderr, "gpu_probe: program creation failed\n");
        glDeleteShader(vertex);
        glDeleteShader(fragment);
        return false;
    }
    glAttachShader(program, vertex);
    glAttachShader(program, fragment);
    glBindAttribLocation(program, 0, "position");
    glLinkProgram(program);
    GLint linked = GL_FALSE;
    glGetProgramiv(program, GL_LINK_STATUS, &linked);
    if (linked != GL_TRUE) {
        fprintf(stderr, "gpu_probe: shader link failed\n");
        glDeleteProgram(program);
        glDeleteShader(vertex);
        glDeleteShader(fragment);
        return false;
    }

    glViewport(0, 0, 8, 8);
    glUseProgram(program);
    glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, vertices);
    glEnableVertexAttribArray(0);
    glDrawArrays(GL_TRIANGLES, 0, 3);
    unsigned char pixel[4] = { 0 };
    glReadPixels(4, 4, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, pixel);
    GLenum error = glGetError();
    glDeleteProgram(program);
    glDeleteShader(vertex);
    glDeleteShader(fragment);
    /* The requested EGL config has at least eight bits per channel. Allow
     * rounding/dithering, but reject a plausible alpha with incorrect RGB. */
    static const int expected[4] = { 32, 128, 223, 255 };
    bool pixel_ok = true;
    for (unsigned int channel = 0; channel < 4; ++channel) {
        if (abs((int)pixel[channel] - expected[channel]) > 2)
            pixel_ok = false;
    }
    if (error != GL_NO_ERROR || !pixel_ok) {
        fprintf(stderr,
                "gpu_probe: GLES readback failed error=0x%x rgba=%u,%u,%u,%u "
                "expected=32,128,223,255 tolerance=2\n",
                error, pixel[0], pixel[1], pixel[2], pixel[3]);
        return false;
    }
    return true;
}

static int open_probe_drm_file(int source_fd, const char *path)
{
    struct stat source, target;
    if (fstat(source_fd, &source) || !S_ISCHR(source.st_mode))
        return -1;
    int fd = open(path, O_RDWR | O_CLOEXEC);
    if (fd < 0)
        return -1;
    if (fstat(fd, &target) || !S_ISCHR(target.st_mode) || source.st_rdev != target.st_rdev) {
        close(fd);
        return -1;
    }
    return fd;
}

static bool test_linear_cpu_map(int source_fd, const char *path, int dma_fd,
                                uint32_t pitch, uint32_t width, uint32_t height)
{
    size_t map_size = (size_t)pitch * height;
    void *mapped = mmap(NULL, map_size, PROT_READ | PROT_WRITE, MAP_SHARED, dma_fd, 0);
    if (mapped != MAP_FAILED) {
        memset(mapped, 0x5a, map_size);
        bool ok = munmap(mapped, map_size) == 0;
        if (ok) puts("gpu_probe: cpu_map=dmabuf_mmap");
        return ok;
    }

    /* A new open creates a separate GEM handle namespace; dup() would not.
     * Imported mapping BO destruction must never retire the source BO handle. */
    int fd = open_probe_drm_file(source_fd, path);
    if (fd < 0) return false;
    struct gbm_device *mapping_device = gbm_create_device(fd);
    if (!mapping_device) { close(fd); return false; }
    struct gbm_import_fd_data data = {
        .fd = dma_fd, .width = width, .height = height,
        .stride = pitch, .format = DRM_FORMAT_ARGB8888,
    };
    struct gbm_bo *imported = gbm_bo_import(mapping_device, GBM_BO_IMPORT_FD,
        &data, GBM_BO_USE_RENDERING | GBM_BO_USE_LINEAR);
    bool ok = false;
    if (imported) {
        uint32_t stride = 0;
        void *map_data = NULL;
        mapped = gbm_bo_map(imported, 0, 0, width, height,
            GBM_BO_TRANSFER_READ_WRITE, &stride, &map_data);
        if (mapped) {
            if (stride >= width * 4) {
                for (uint32_t row = 0; row < height; ++row)
                    memset((uint8_t *)mapped + (size_t)row * stride, 0x5a, width * 4);
                ok = true;
            }
            gbm_bo_unmap(imported, map_data);
        }
        gbm_bo_destroy(imported);
    }
    gbm_device_destroy(mapping_device);
    close(fd);
    if (ok) puts("gpu_probe: cpu_map=gbm_bo_map");
    return ok;
}

static bool test_linear_scanout(struct gbm_device *gbm, int drm_fd, const char *path)
{
    const uint32_t width = 64;
    const uint32_t height = 64;
    const uint64_t linear_modifier = DRM_FORMAT_MOD_LINEAR;
    GbmCreateWithModifiers2Fn create_with_modifiers2 =
        (GbmCreateWithModifiers2Fn)dlsym(RTLD_DEFAULT,
                                         "gbm_bo_create_with_modifiers2");
    GbmGetFdForPlaneFn get_fd_for_plane =
        (GbmGetFdForPlaneFn)dlsym(RTLD_DEFAULT, "gbm_bo_get_fd_for_plane");
    if (!create_with_modifiers2 || !get_fd_for_plane) {
        probe_event(PEN_GPU_GBM_ALLOC,false,0,0);
        fprintf(stderr, "gpu_probe: required GBM compatibility symbols missing\n");
        return false;
    }

    errno=0;
    struct gbm_bo *bo = create_with_modifiers2(
        gbm, width, height, DRM_FORMAT_ARGB8888, &linear_modifier, 1,
        GBM_BO_USE_RENDERING | GBM_BO_USE_SCANOUT | GBM_BO_USE_LINEAR);
    if (!bo) {
        errno=0;
        bo = gbm_bo_create(gbm, width, height, DRM_FORMAT_ARGB8888,
                           GBM_BO_USE_RENDERING | GBM_BO_USE_SCANOUT |
                               GBM_BO_USE_LINEAR);
    }
    probe_event(PEN_GPU_GBM_ALLOC,bo!=NULL,PEN_GPU_ERRNO,errno);
    if (!bo) {
        fprintf(stderr, "gpu_probe: linear ARGB8888 GBM allocation failed\n");
        return false;
    }

    bool ok = false;
    uint64_t modifier = gbm_bo_get_modifier(bo);
    int planes = gbm_bo_get_plane_count(bo);
    if (modifier != DRM_FORMAT_MOD_LINEAR && modifier != DRM_FORMAT_MOD_INVALID) {
        probe_event(PEN_GPU_LAYOUT,false,0,0);
        fprintf(stderr, "gpu_probe: non-linear modifier=0x%llx\n",
                (unsigned long long)modifier);
        goto out_bo;
    }
    if (planes != 1) {
        probe_event(PEN_GPU_LAYOUT,false,0,0);
        fprintf(stderr, "gpu_probe: unsupported plane_count=%d\n", planes);
        goto out_bo;
    }

    errno=0;
    int dma_fd = get_fd_for_plane(bo, 0);
    int export_error=errno;
    probe_event(PEN_GPU_EXPORT,dma_fd>=0,PEN_GPU_ERRNO,export_error);
    if (dma_fd < 0) {
        fprintf(stderr, "gpu_probe: DMA-BUF export failed errno=%d\n", export_error);
        goto out_bo;
    }
    uint32_t pitch = gbm_bo_get_stride(bo);
    if (!test_linear_cpu_map(drm_fd, path, dma_fd, pitch, width, height)) {
        probe_event(PEN_GPU_MAP,false,0,0);
        fprintf(stderr, "gpu_probe: DMA-BUF CPU mapping failed\n");
        close(dma_fd);
        goto out_bo;
    }
    probe_event(PEN_GPU_MAP,true,0,0);

    /* PRIME may return an existing handle on the same DRM file, without a
     * new ownership reference. Keep scanout imports separate from GBM BOs. */
    int import_fd = open_probe_drm_file(drm_fd, path);
    if (import_fd < 0) { probe_event(PEN_GPU_PRIME,false,0,0);close(dma_fd);goto out_bo; }
    uint32_t handle = 0;
    errno=0;
    if (drmPrimeFDToHandle(import_fd, dma_fd, &handle) != 0) {
        const int error=errno;
        probe_event(PEN_GPU_PRIME,false,PEN_GPU_ERRNO,error);
        fprintf(stderr, "gpu_probe: drmPrimeFDToHandle failed errno=%d\n", error);
        close(import_fd);
        close(dma_fd);
        goto out_bo;
    }
    probe_event(PEN_GPU_PRIME,true,0,0);
    uint32_t handles[4] = { handle, 0, 0, 0 };
    uint32_t pitches[4] = { pitch, 0, 0, 0 };
    uint32_t offsets[4] = { 0, 0, 0, 0 };
    uint32_t framebuffer = 0;
    errno=0;
    if (drmModeAddFB2(import_fd, width, height, DRM_FORMAT_ARGB8888,
                      handles, pitches, offsets, &framebuffer, 0) != 0) {
        const int error=errno;
        probe_event(PEN_GPU_FB,false,PEN_GPU_ERRNO,error);
        fprintf(stderr, "gpu_probe: drmModeAddFB2 failed errno=%d\n", error);
    } else {
        probe_event(PEN_GPU_FB,true,0,0);
        errno=0;
        ok = drmModeRmFB(import_fd, framebuffer) == 0;
        if(!ok)probe_event(PEN_GPU_PROBE_CLEANUP,false,PEN_GPU_ERRNO,errno);
    }
    struct drm_gem_close close_request = { .handle = handle };
    errno=0;
    if (drmIoctl(import_fd, DRM_IOCTL_GEM_CLOSE, &close_request)) {
        probe_event(PEN_GPU_PROBE_CLEANUP,false,PEN_GPU_ERRNO,errno);
        ok=false;
    }
    close(import_fd);
    close(dma_fd);

out_bo:
    gbm_bo_destroy(bo);
    return ok;
}

int main(int argc, char **argv)
{
    const char *generation=getenv("PEN_GPU_PROBE_GENERATION");
    if(generation && *generation && strlen(generation)<=9 && strspn(generation,"0123456789")==strlen(generation))
        pen_gpu_trace_open(&probe_trace,getenv("PEN_GPU_PROBE_WORK"),getenv("PEN_GPU_PROBE_SESSION"),
            (unsigned)strtoul(generation,NULL,10),PEN_GPU_PROBE);
    const char *drm_path = argc > 1 ? argv[1] : "/dev/dri/card0";
    int drm_fd = open(drm_path, O_RDWR | O_CLOEXEC);
    if (drm_fd < 0) {
        const int error=errno;
        probe_event(PEN_GPU_DRM_OPEN,false,PEN_GPU_ERRNO,error);
        fprintf(stderr, "gpu_probe: open %s failed errno=%d\n", drm_path, error);
        return 10;
    }
    probe_event(PEN_GPU_DRM_OPEN,true,0,0);
    errno = 0;
    struct gbm_device *gbm = gbm_create_device(drm_fd);
    int gbm_errno = errno;
    probe_event(PEN_GPU_GBM_DEVICE,gbm!=NULL,PEN_GPU_ERRNO,gbm_errno);
    if (!gbm) {
        report_gbm_device_failure(drm_path, "startup-gbm", gbm_errno);
        close(drm_fd);
        return 11;
    }

    PFNEGLGETPLATFORMDISPLAYEXTPROC get_platform_display =
        (PFNEGLGETPLATFORMDISPLAYEXTPROC)eglGetProcAddress(
            "eglGetPlatformDisplayEXT");
    EGLDisplay display = get_platform_display
        ? get_platform_display(EGL_PLATFORM_GBM_KHR, gbm, NULL)
        : eglGetDisplay((EGLNativeDisplayType)gbm);
    EGLint major = 0;
    EGLint minor = 0;
    if (display == EGL_NO_DISPLAY || !eglInitialize(display, &major, &minor)) {
        const EGLint error=eglGetError();
        probe_event(PEN_GPU_EGL_INIT,false,PEN_GPU_EGL,error);
        fprintf(stderr, "gpu_probe: EGL initialize failed error=0x%x\n",error);
        gbm_device_destroy(gbm);
        close(drm_fd);
        return 12;
    }
    probe_event(PEN_GPU_EGL_INIT,true,0,0);

    const EGLint config_attributes[] = {
        EGL_SURFACE_TYPE, EGL_PBUFFER_BIT,
        EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT,
        EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8,
        EGL_ALPHA_SIZE, 8, EGL_NONE
    };
    EGLConfig config = NULL;
    EGLint config_count = 0;
    if (!eglChooseConfig(display, config_attributes, &config, 1, &config_count) ||
        config_count != 1) {
        probe_event(PEN_GPU_EGL_CONFIG,false,PEN_GPU_EGL,eglGetError());
        fprintf(stderr, "gpu_probe: EGL config unavailable\n");
        eglTerminate(display);
        gbm_device_destroy(gbm);
        close(drm_fd);
        return 13;
    }
    probe_event(PEN_GPU_EGL_CONFIG,true,0,0);
    const EGLint context_attributes[] = {
        EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE
    };
    const EGLint surface_attributes[] = {
        EGL_WIDTH, 8, EGL_HEIGHT, 8, EGL_NONE
    };
    eglBindAPI(EGL_OPENGL_ES_API);
    EGLContext context = eglCreateContext(display, config, EGL_NO_CONTEXT,
                                          context_attributes);
    EGLSurface surface = eglCreatePbufferSurface(display, config,
                                                 surface_attributes);
    if (context == EGL_NO_CONTEXT || surface == EGL_NO_SURFACE ||
        !eglMakeCurrent(display, surface, surface, context)) {
        const EGLint error=eglGetError();
        probe_event(PEN_GPU_EGL_CONTEXT,false,PEN_GPU_EGL,error);
        fprintf(stderr, "gpu_probe: EGL context/surface failed error=0x%x\n",error);
        if (surface != EGL_NO_SURFACE) eglDestroySurface(display, surface);
        if (context != EGL_NO_CONTEXT) eglDestroyContext(display, context);
        eglTerminate(display);
        gbm_device_destroy(gbm);
        close(drm_fd);
        return 14;
    }
    probe_event(PEN_GPU_EGL_CONTEXT,true,0,0);

    const char *egl_vendor = eglQueryString(display, EGL_VENDOR);
    const char *gl_vendor = (const char *)glGetString(GL_VENDOR);
    const char *gl_renderer = (const char *)glGetString(GL_RENDERER);
    const char *gl_version = (const char *)glGetString(GL_VERSION);
    printf("gpu_probe: EGL=%d.%d egl_vendor=%s gl_vendor=%s renderer=%s version=%s\n",
           major, minor, egl_vendor ? egl_vendor : "unknown",
           gl_vendor ? gl_vendor : "unknown",
           gl_renderer ? gl_renderer : "unknown",
           gl_version ? gl_version : "unknown");
    bool mali = contains_case_insensitive(egl_vendor, "arm") ||
                contains_case_insensitive(gl_vendor, "arm") ||
                contains_case_insensitive(gl_renderer, "mali");
    bool gles_ok = mali && test_gles();
    probe_event(PEN_GPU_GLES,gles_ok,0,0);
    bool scanout_ok = gles_ok && test_linear_scanout(gbm, drm_fd, drm_path);

    eglMakeCurrent(display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
    eglDestroySurface(display, surface);
    eglDestroyContext(display, context);
    eglTerminate(display);
    gbm_device_destroy(gbm);
    close(drm_fd);
    if (!mali) {
        fprintf(stderr, "gpu_probe: renderer is not ARM/Mali\n");
        return 15;
    }
    if (!gles_ok)
        return 16;
    if (!scanout_ok)
        return 17;
    puts("gpu_probe: result=ok linear_dmabuf=1 cpu_map=1 scanout=1");
    return 0;
}
