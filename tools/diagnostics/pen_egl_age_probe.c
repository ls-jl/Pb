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
 * Offscreen GBM-window buffer-age diagnostic. Never becomes DRM master,
 * creates KMS framebuffers, commits a plane, handles input or loads modules.
 */
#define _GNU_SOURCE
#include "pen_egl_age_logic.h"
#include "../../chromium/platform/pen-fence.h"
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES2/gl2.h>
#include <drm_fourcc.h>
#include <fcntl.h>
#include <gbm.h>
#include <linux/dma-buf.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

static PFNEGLCREATESYNCKHRPROC create_sync;
static PFNEGLDESTROYSYNCKHRPROC destroy_sync;
static PFNEGLDUPNATIVEFENCEFDANDROIDPROC dup_fence;
static PFNEGLSETDAMAGEREGIONKHRPROC set_damage;
static PFNEGLSWAPBUFFERSWITHDAMAGEEXTPROC swap_damage;

struct totals {
    unsigned frames, full, partial, ages[5], mismatches, mmap_reads, gbm_reads;
};

static bool extension(const char *list, const char *name)
{
    if (!list) return false;
    size_t length = strlen(name);
    for (const char *cursor = list; (cursor = strstr(cursor, name)); ++cursor)
        if ((cursor == list || cursor[-1] == ' ') &&
            (cursor[length] == ' ' || !cursor[length])) return true;
    return false;
}

static int64_t now_ms(void)
{
    struct timespec time;
    if (clock_gettime(CLOCK_MONOTONIC, &time)) return -1;
    return (int64_t)time.tv_sec * 1000 + time.tv_nsec / 1000000;
}

static bool wait_rendering(EGLDisplay display)
{
    const EGLint attributes[] = { EGL_SYNC_NATIVE_FENCE_FD_ANDROID,
                                  EGL_NO_NATIVE_FENCE_FD_ANDROID, EGL_NONE };
    EGLSyncKHR sync = create_sync(display, EGL_SYNC_NATIVE_FENCE_ANDROID, attributes);
    if (sync == EGL_NO_SYNC_KHR) return false;
    glFlush();
    int fd = dup_fence(display, sync);
    destroy_sync(display, sync);
    if (fd < 0) return false;
    bool ready = false;
    int64_t start = now_ms();
    while (start >= 0 && now_ms() - start < 2000) {
        enum pen_fence_state state = pen_fence_state(fd);
        if (state == PEN_FENCE_READY) { ready = true; break; }
        if (state == PEN_FENCE_FAILED) break;
        struct pollfd wait = { .fd = fd, .events = POLLIN };
        if (poll(&wait, 1, 10) < 0 && errno != EINTR) break;
    }
    close(fd);
    return ready;
}

static bool dma_sync(int fd, uint64_t flags)
{
    struct dma_buf_sync sync = { .flags = flags };
    int result;
    do { result = ioctl(fd, DMA_BUF_IOCTL_SYNC, &sync); } while (result && errno == EINTR);
    return result == 0;
}

static bool verify_pixels(const uint8_t *pixels, uint32_t stride, unsigned width,
                          unsigned height, unsigned frame, const unsigned *versions,
                          int *flipped, struct totals *totals)
{
    if (!frame) {
        if (pen_age_pixels_match(pixels, stride, width, height, versions, false))
            *flipped = 0;
        else if (pen_age_pixels_match(pixels, stride, width, height, versions, true))
            *flipped = 1;
        else { totals->mismatches++; return false; }
    }
    bool ok = pen_age_pixels_match(pixels, stride, width, height, versions, *flipped == 1);
    if (!ok) totals->mismatches++;
    return ok;
}

static bool verify_front(struct gbm_bo *bo, const char *path, unsigned width,
                         unsigned height, unsigned frame, const unsigned *versions,
                         int *flipped, struct totals *totals)
{
    uint64_t modifier = gbm_bo_get_modifier(bo);
    uint32_t pitch = gbm_bo_get_stride(bo);
    if (gbm_bo_get_width(bo) != width || gbm_bo_get_height(bo) != height ||
        gbm_bo_get_format(bo) != DRM_FORMAT_XRGB8888 ||
        gbm_bo_get_plane_count(bo) != 1 || pitch < width * 4 ||
        (modifier != DRM_FORMAT_MOD_LINEAR && modifier != DRM_FORMAT_MOD_INVALID))
        return false;
    int dma_fd = gbm_bo_get_fd(bo);
    if (dma_fd < 0) return false;
    bool ok = false;
    if (!dma_sync(dma_fd, DMA_BUF_SYNC_START | DMA_BUF_SYNC_READ)) goto close_dma;
    size_t length = (size_t)pitch * height;
    void *pixels = mmap(NULL, length, PROT_READ, MAP_SHARED, dma_fd, 0);
    if (pixels != MAP_FAILED) {
        totals->mmap_reads++;
        ok = verify_pixels(pixels, pitch, width, height, frame, versions, flipped, totals);
        if (munmap(pixels, length)) ok = false;
    } else {
        /* A new open, not dup(): imported GEM handles need their own namespace. */
        int map_fd = open(path, O_RDWR | O_CLOEXEC);
        struct stat original, imported;
        struct gbm_device *device = NULL;
        struct gbm_bo *mapped_bo = NULL;
        if (map_fd >= 0 && !fstat(gbm_device_get_fd(gbm_bo_get_device(bo)), &original) &&
            !fstat(map_fd, &imported) && S_ISCHR(imported.st_mode) &&
            original.st_rdev == imported.st_rdev)
            device = gbm_create_device(map_fd);
        struct gbm_import_fd_data data = { .fd = dma_fd, .width = width,
            .height = height, .stride = pitch, .format = DRM_FORMAT_XRGB8888 };
        if (device) mapped_bo = gbm_bo_import(device, GBM_BO_IMPORT_FD, &data,
                                             GBM_BO_USE_RENDERING | GBM_BO_USE_LINEAR);
        if (mapped_bo) {
            uint32_t stride = 0;
            void *map_data = NULL;
            pixels = gbm_bo_map(mapped_bo, 0, 0, width, height,
                                GBM_BO_TRANSFER_READ, &stride, &map_data);
            if (pixels && pixels != MAP_FAILED) {
                totals->gbm_reads++;
                ok = verify_pixels(pixels, stride, width, height, frame, versions, flipped, totals);
                gbm_bo_unmap(mapped_bo, map_data);
            }
            gbm_bo_destroy(mapped_bo);
        }
        if (device) gbm_device_destroy(device);
        if (map_fd >= 0) close(map_fd);
    }
    if (!dma_sync(dma_fd, DMA_BUF_SYNC_END | DMA_BUF_SYNC_READ)) ok = false;
close_dma:
    close(dma_fd);
    return ok;
}

static EGLint rectangles(uint64_t mask, unsigned width, unsigned height, EGLint *rects)
{
    EGLint count = 0;
    for (unsigned tile = 0; tile < PEN_AGE_TILES; ++tile) {
        if (!(mask & (UINT64_C(1) << tile))) continue;
        rects[count * 4] = (tile % PEN_AGE_COLUMNS) * (width / PEN_AGE_COLUMNS);
        rects[count * 4 + 1] = (tile / PEN_AGE_COLUMNS) * (height / PEN_AGE_ROWS);
        rects[count * 4 + 2] = width / PEN_AGE_COLUMNS;
        rects[count * 4 + 3] = height / PEN_AGE_ROWS;
        count++;
    }
    return count;
}

static bool run_window(EGLDisplay display, EGLConfig config, EGLContext context,
                       struct gbm_device *gbm, const char *path, bool use_age,
                       bool can_query_age, unsigned width, unsigned height,
                       struct totals *totals)
{
    struct gbm_surface *window = gbm_surface_create(gbm, width, height,
        DRM_FORMAT_XRGB8888, GBM_BO_USE_SCANOUT | GBM_BO_USE_RENDERING);
    if (!window) return false;
    EGLSurface surface = eglCreateWindowSurface(display, config,
        (EGLNativeWindowType)window, NULL);
    if (surface == EGL_NO_SURFACE) { gbm_surface_destroy(window); return false; }
    const char *stage = "make-current/swap-interval";
    if (!eglMakeCurrent(display, surface, surface, context) || !eglSwapInterval(display, 0))
        goto fail;
    const char *renderer = (const char *)glGetString(GL_RENDERER);
    const char *vendor = (const char *)glGetString(GL_VENDOR);
    stage = "renderer-identity";
    if (!renderer || !vendor || !strcasestr(renderer, "Mali") || !strcasestr(vendor, "ARM"))
        goto fail;
    printf("egl_age: renderer=%s gl_vendor=%s\n", renderer, vendor);
    uint64_t history[2] = {0};
    unsigned versions[PEN_AGE_TILES] = {0}, valid = 0;
    struct gbm_bo *previous = NULL;
    int flipped = -1;
    glDisable(GL_DITHER);
    glViewport(0, 0, width, height);
    glEnable(GL_SCISSOR_TEST);
    for (unsigned frame = 0; frame < 64; ++frame) {
        EGLint age = 0;
        stage = "query-age";
        /* KHR_partial_update requires this query before SetDamageRegion,
         * including the full-repaint control which does not use the age. */
        if (can_query_age && !eglQuerySurface(display, surface, EGL_BUFFER_AGE_EXT, &age))
            goto fail;
        totals->ages[age < 0 || age > 3 ? 4 : age]++;
        uint64_t dirty = pen_age_dirty(frame);
        uint64_t repair = use_age ? pen_age_repair(dirty, age, history, valid) : PEN_AGE_ALL;
        if (!frame) repair = PEN_AGE_ALL;
        EGLint rects[PEN_AGE_TILES * 4];
        EGLint count = rectangles(repair, width, height, rects);
        stage = "set-damage";
        if (set_damage && !set_damage(display, surface, rects, count)) goto fail;
        for (unsigned tile = 0; tile < PEN_AGE_TILES; ++tile) {
            if (dirty & (UINT64_C(1) << tile)) versions[tile]++;
            if (!(repair & (UINT64_C(1) << tile))) continue;
            uint8_t rgb[3];
            pen_age_rgb(tile, versions[tile], rgb);
            glScissor((tile % PEN_AGE_COLUMNS) * (width / PEN_AGE_COLUMNS),
                      (tile / PEN_AGE_COLUMNS) * (height / PEN_AGE_ROWS),
                      width / PEN_AGE_COLUMNS, height / PEN_AGE_ROWS);
            glClearColor(rgb[0] / 255.f, rgb[1] / 255.f, rgb[2] / 255.f, 1.f);
            glClear(GL_COLOR_BUFFER_BIT);
        }
        stage = "draw";
        if (glGetError() != GL_NO_ERROR) goto fail;
        count = rectangles(dirty, width, height, rects);
        stage = "swap";
        if (!(swap_damage ? swap_damage(display, surface, rects, count) :
                            eglSwapBuffers(display, surface))) goto fail;
        stage = "lock-front";
        struct gbm_bo *front = gbm_surface_lock_front_buffer(window);
        if (!front) goto fail;
        if (front == previous) {
            fprintf(stderr, "egl_age: driver reused a locked front BO\n");
            _exit(22);
        }
        if (!wait_rendering(display)) {
            /* Completion is unknown. Do not return this BO to its pool. */
            fprintf(stderr, "egl_age: fence failed; quarantined until process exit\n");
            _exit(21);
        }
        bool matched = verify_front(front, path, width, height, frame,
                                     versions, &flipped, totals);
        if (previous) gbm_surface_release_buffer(window, previous);
        previous = front;
        if (!matched) {
            fprintf(stderr, "egl_age: front verification failed size=%ux%u frame=%u age=%d\n",
                    width, height, frame, age);
            goto finished;
        }
        if (repair == PEN_AGE_ALL) totals->full++; else totals->partial++;
        totals->frames++;
        history[1] = history[0]; history[0] = dirty;
        if (valid < 2) valid++;
        struct timespec pause = { .tv_nsec = 16000000 };
        nanosleep(&pause, NULL);
    }
    printf("egl_age: window=%ux%u orientation=%s verified=64\n", width, height,
           flipped ? "bottom-up" : "top-down");
    if (previous) gbm_surface_release_buffer(window, previous);
    eglMakeCurrent(display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
    eglDestroySurface(display, surface);
    gbm_surface_destroy(window);
    return true;
finished:
    if (previous) gbm_surface_release_buffer(window, previous);
    stage = "verify-front";
fail:
    fprintf(stderr, "egl_age: window failed stage=%s egl_error=0x%x errno=%d\n", stage, eglGetError(), errno);
    /* Failed GL/EGL operations can leave completion unknown. Do not recycle
     * their storage; the kernel/driver owns final retirement at process exit. */
    _exit(20);
}

int main(int argc, char **argv)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    if (argc != 3 || (strcmp(argv[2], "control") && strcmp(argv[2], "age"))) {
        fprintf(stderr, "Usage: %s /dev/dri/cardN control|age\n", argv[0]); return 2;
    }
    struct totals totals = {0};
    bool use_age = !strcmp(argv[2], "age");
    int fd = open(argv[1], O_RDWR | O_CLOEXEC);
    struct stat status;
    if (fd < 0 || fstat(fd, &status) || !S_ISCHR(status.st_mode)) return 10;
    struct gbm_device *gbm = gbm_create_device(fd);
    if (!gbm) { close(fd); return 11; }
    PFNEGLGETPLATFORMDISPLAYEXTPROC platform =
        (PFNEGLGETPLATFORMDISPLAYEXTPROC)eglGetProcAddress("eglGetPlatformDisplayEXT");
    EGLDisplay display = platform ? platform(EGL_PLATFORM_GBM_KHR, gbm, NULL) :
        eglGetDisplay((EGLNativeDisplayType)gbm);
    EGLint major, minor;
    if (display == EGL_NO_DISPLAY || !eglInitialize(display, &major, &minor)) return 12;
    const char *extensions = eglQueryString(display, EGL_EXTENSIONS);
    bool query_age = extension(extensions, "EGL_EXT_buffer_age") ||
                     extension(extensions, "EGL_KHR_partial_update");
    if (extension(extensions, "EGL_KHR_partial_update"))
        set_damage = (PFNEGLSETDAMAGEREGIONKHRPROC)eglGetProcAddress("eglSetDamageRegionKHR");
    if (extension(extensions, "EGL_EXT_swap_buffers_with_damage"))
        swap_damage = (PFNEGLSWAPBUFFERSWITHDAMAGEEXTPROC)eglGetProcAddress("eglSwapBuffersWithDamageEXT");
    else if (extension(extensions, "EGL_KHR_swap_buffers_with_damage"))
        swap_damage = (PFNEGLSWAPBUFFERSWITHDAMAGEEXTPROC)eglGetProcAddress("eglSwapBuffersWithDamageKHR");
    if (!extension(extensions, "EGL_ANDROID_native_fence_sync")) return 13;
    create_sync = (PFNEGLCREATESYNCKHRPROC)eglGetProcAddress("eglCreateSyncKHR");
    destroy_sync = (PFNEGLDESTROYSYNCKHRPROC)eglGetProcAddress("eglDestroySyncKHR");
    dup_fence = (PFNEGLDUPNATIVEFENCEFDANDROIDPROC)eglGetProcAddress("eglDupNativeFenceFDANDROID");
    if (!create_sync || !destroy_sync || !dup_fence) return 13;
    EGLint attributes[] = { EGL_SURFACE_TYPE, EGL_WINDOW_BIT,
        EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT, EGL_RED_SIZE, 8,
        EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_NONE };
    EGLConfig configs[64], selected = NULL;
    EGLint count = 0;
    if (!eglChooseConfig(display, attributes, configs, 64, &count)) return 14;
    for (int i = 0; i < count; ++i) {
        EGLint format = 0;
        if (eglGetConfigAttrib(display, configs[i], EGL_NATIVE_VISUAL_ID, &format) &&
            (uint32_t)format == DRM_FORMAT_XRGB8888) { selected = configs[i]; break; }
    }
    if (!selected || !eglBindAPI(EGL_OPENGL_ES_API)) return 14;
    EGLint context_attributes[] = { EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE };
    EGLContext context = eglCreateContext(display, selected, EGL_NO_CONTEXT, context_attributes);
    if (context == EGL_NO_CONTEXT) return 15;
    /* The scoped environment must really select Mali, not a software renderer. */
    const char *vendor = eglQueryString(display, EGL_VENDOR);
    if (!vendor || !strcasestr(vendor, "ARM")) return 16;
    printf("egl_age: vendor=%s egl=%d.%d age_query=%d partial_update=%d swap_damage=%d\n",
           vendor, major, minor, query_age, set_damage != NULL, swap_damage != NULL);
    bool ok = run_window(display, selected, context, gbm, argv[1], use_age, query_age,
                          128, 96, &totals) &&
              run_window(display, selected, context, gbm, argv[1], use_age, query_age,
                          96, 144, &totals);
    eglDestroyContext(display, context);
    eglTerminate(display);
    eglReleaseThread();
    gbm_device_destroy(gbm);
    close(fd);
    bool qualified = ok && use_age && totals.partial > 0;
    printf("{\"mode\":\"%s\",\"complete\":%s,\"incremental_qualified\":%s,"
           "\"browser_accepted\":false,\"kms_commits\":0,\"frames\":%u,\"full\":%u,"
           "\"partial\":%u,\"mismatches\":%u,\"mmap_reads\":%u,\"gbm_reads\":%u,"
           "\"age_histogram\":[%u,%u,%u,%u,%u]}\n", argv[2], ok ? "true" : "false",
           qualified ? "true" : "false", totals.frames, totals.full, totals.partial,
           totals.mismatches, totals.mmap_reads, totals.gbm_reads, totals.ages[0],
           totals.ages[1], totals.ages[2], totals.ages[3], totals.ages[4]);
    return !ok ? 20 : use_age && !qualified ? 3 : 0;
}
