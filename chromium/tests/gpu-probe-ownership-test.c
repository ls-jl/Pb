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
 * Actual probe function; GBM/DRM boundaries model per-open-file GEM handles.
 */
#define _GNU_SOURCE
#include <assert.h>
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

struct gbm_device { int fd; };
struct gbm_bo { int fd; uint32_t handle; bool source; };
static const char *mode;
static bool armed, source_live;
static struct gbm_device *source_device;
static int opens, live_fds, live_devices, live_bos, live_maps, alias_closes;
static bool descriptors[1024], handles[1024], framebuffers[1024];

static int probe_open(const char *path, int flags)
{
    assert(!strcmp(path, "/dev/dri/card0") && (flags & O_CLOEXEC));
    if (armed) {
        ++opens;
        if (!strcmp(mode, "map_open_fail") || !strcmp(mode, "scan_open_fail")) {
            errno = EACCES; return -1;
        }
    }
    int fd = open(armed && !strcmp(mode, "device_changed") ? "/dev/zero" : "/dev/null", O_RDWR | O_CLOEXEC);
    assert(fd >= 0 && fd < 1024 && !descriptors[fd]);
    descriptors[fd] = true; ++live_fds;
    return fd;
}
static int probe_close(int fd)
{
    assert(fd >= 0 && fd < 1024 && descriptors[fd]);
    descriptors[fd] = handles[fd] = framebuffers[fd] = false;
    --live_fds; return close(fd);
}
static bool map_fallback(void)
{ return strncmp(mode, "map_", 4) == 0; }
static void *probe_mmap(void *address, size_t bytes, int protection, int flags, int fd, off_t offset)
{
    assert(!address && bytes && protection == (PROT_READ | PROT_WRITE) && flags == MAP_SHARED && descriptors[fd] && offset == 0);
    if (map_fallback()) { errno = ENOSYS; return MAP_FAILED; }
    void *memory = malloc(bytes); assert(memory); ++live_maps; return memory;
}
static int probe_munmap(void *address, size_t bytes)
{ assert(address && bytes && live_maps); free(address); --live_maps; return 0; }

struct gbm_device *gbm_create_device(int fd)
{
    assert(descriptors[fd]);
    if (armed && !strcmp(mode, "map_device_fail")) return NULL;
    struct gbm_device *device = calloc(1, sizeof(*device)); assert(device);
    device->fd = fd; ++live_devices; return device;
}
void gbm_device_destroy(struct gbm_device *device)
{ assert(device && descriptors[device->fd]); free(device); --live_devices; }
struct gbm_bo *gbm_bo_create(struct gbm_device *device, uint32_t width, uint32_t height, uint32_t format, uint32_t flags)
{
    assert(device == source_device && width == 64 && height == 64 && format == DRM_FORMAT_ARGB8888 && flags);
    if (!strcmp(mode, "alloc_fail")) return NULL;
    struct gbm_bo *bo = calloc(1, sizeof(*bo)); assert(bo);
    bo->fd = device->fd; bo->handle = 100; bo->source = true;
    assert(!handles[bo->fd]); handles[bo->fd] = source_live = true; ++live_bos; return bo;
}
static struct gbm_bo *create_modifiers(struct gbm_device *device, uint32_t width, uint32_t height,
                                     uint32_t format, const uint64_t *modifiers, unsigned count, uint32_t flags)
{
    assert(count == 1 && modifiers[0] == DRM_FORMAT_MOD_LINEAR);
    return gbm_bo_create(device, width, height, format, flags);
}
static int export_fd(struct gbm_bo *bo, int plane)
{
    assert(bo->source && !plane);
    if (!strcmp(mode, "export_fail")) { errno = EIO; return -1; }
    int fd = open("/dev/null", O_RDWR | O_CLOEXEC); assert(fd >= 0 && fd < 1024);
    assert(!descriptors[fd]); descriptors[fd] = true; ++live_fds; return fd;
}
static void *probe_dlsym(void *scope, const char *name)
{
    assert(scope == RTLD_DEFAULT);
    if (!strcmp(mode, "symbols_fail")) return NULL;
    if (!strcmp(name, "gbm_bo_create_with_modifiers2")) return (void *)create_modifiers;
    assert(!strcmp(name, "gbm_bo_get_fd_for_plane")); return (void *)export_fd;
}
uint64_t gbm_bo_get_modifier(struct gbm_bo *bo)
{ assert(bo); return !strcmp(mode, "modifier_bad") ? UINT64_C(1) : DRM_FORMAT_MOD_INVALID; }
int gbm_bo_get_plane_count(struct gbm_bo *bo)
{ assert(bo); return !strcmp(mode, "planes_bad") ? 2 : 1; }
uint32_t gbm_bo_get_stride(struct gbm_bo *bo) { assert(bo); return 256; }
struct gbm_bo *gbm_bo_import(struct gbm_device *device, uint32_t type, void *data, uint32_t flags)
{
    struct gbm_import_fd_data *info = data;
    assert(type == GBM_BO_IMPORT_FD && descriptors[info->fd] && flags);
    if (!strcmp(mode, "map_import_fail")) return NULL;
    struct gbm_bo *bo = calloc(1, sizeof(*bo)); assert(bo);
    bo->fd = device->fd; bo->handle = bo->fd == source_device->fd ? 100 : 200;
    handles[bo->fd] = true; ++live_bos; return bo;
}
void *gbm_bo_map(struct gbm_bo *bo, uint32_t x, uint32_t y, uint32_t width, uint32_t height,
                 uint32_t flags, uint32_t *stride, void **data)
{
    assert(!bo->source && !x && !y && width == 64 && height == 64 && flags == GBM_BO_TRANSFER_READ_WRITE);
    if (!strcmp(mode, "map_map_fail")) return NULL;
    *stride = !strcmp(mode, "map_stride_fail") ? 1 : 256;
    *data = malloc(256 * 64); assert(*data); ++live_maps; return *data;
}
void gbm_bo_unmap(struct gbm_bo *bo, void *data)
{ assert(!bo->source && data && live_maps); free(data); --live_maps; }
void gbm_bo_destroy(struct gbm_bo *bo)
{
    assert(bo && descriptors[bo->fd]);
    if (bo->source) {
        if (!source_live || !handles[bo->fd]) ++alias_closes;
        source_live = false;
    } else if (bo->fd == source_device->fd && source_live) {
        ++alias_closes; source_live = false;
    }
    handles[bo->fd] = false; free(bo); --live_bos;
}
int drmPrimeFDToHandle(int fd, int dma_fd, uint32_t *handle)
{
    assert(descriptors[fd] && descriptors[dma_fd]);
    if (!strcmp(mode, "prime_fail")) { errno = EIO; return -1; }
    *handle = fd == source_device->fd ? 100 : 200; handles[fd] = true; return 0;
}
int drmModeAddFB2(int fd, uint32_t width, uint32_t height, uint32_t format,
                  const uint32_t handles_in[4], const uint32_t pitches[4], const uint32_t offsets[4], uint32_t *fb, uint32_t flags)
{
    assert(descriptors[fd] && handles[fd] && handles_in[0] && width == 64 && height == 64);
    assert(format == DRM_FORMAT_ARGB8888 && pitches[0] == 256 && !offsets[0] && !flags);
    if (!strcmp(mode, "addfb_fail")) { errno = EINVAL; return -1; }
    framebuffers[fd] = true; *fb = 300; return 0;
}
int drmModeRmFB(int fd, uint32_t fb)
{
    assert(framebuffers[fd] && fb == 300);
    if (!strcmp(mode, "rmfb_fail")) { errno = EIO; return -1; }
    framebuffers[fd] = false; return 0;
}
int drmIoctl(int fd, unsigned long request, void *data)
{
    const struct drm_gem_close *close_request = data;
    assert(descriptors[fd] && request == DRM_IOCTL_GEM_CLOSE && handles[fd]);
    if (!strcmp(mode, "gem_close_fail")) { errno = EIO; return -1; }
    if (fd == source_device->fd && source_live && close_request->handle == 100) {
        ++alias_closes; source_live = false;
    }
    handles[fd] = false; return 0;
}

#define open probe_open
#define close probe_close
#define mmap probe_mmap
#define munmap probe_munmap
#define dlsym probe_dlsym
#include "probe-function.inc"
#undef open
#undef close
#undef mmap
#undef munmap
#undef dlsym

int main(int argc, char **argv)
{
    assert(argc == 2); mode = argv[1];
    int fd = probe_open("/dev/dri/card0", O_RDWR | O_CLOEXEC);
    source_device = gbm_create_device(fd); assert(source_device); armed = true;
#ifdef PROBE_LEGACY_API
    bool result = test_linear_scanout(source_device, fd);
#else
    bool result = test_linear_scanout(source_device, fd, "/dev/dri/card0");
#endif
    bool expected = !strcmp(mode, "direct") || !strcmp(mode, "map_fallback");
    assert(fcntl(fd, F_GETFD) >= 0);
    gbm_device_destroy(source_device); probe_close(fd);
    if (alias_closes) { fprintf(stderr, "SOURCE_HANDLE_CLOSED_BY_OTHER_OWNER count=%d\n", alias_closes); return 1; }
    assert(!live_bos && !live_devices && !live_maps && !live_fds);
    for (int i = 0; i < 1024; ++i) assert(!handles[i] && !framebuffers[i] && !descriptors[i]);
    assert(result == expected);
    puts("actual GPU probe: independent DRM-file handles and complete cleanup passed");
    return 0;
}
