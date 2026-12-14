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
 * User-space Rockchip GEM allocation, no kernel implementation copied.
 * Only the GEM_CREATE/MAP_OFFSET wire ABI is declared here; no modeset, plane,
 * physical-address request, DRM master or module ownership is involved.
 */
#define _GNU_SOURCE
#include "pen-cached-gem.h"
#include "../shared/pen-drm-device.h"
#include "pen-copy-wire.h"
#include <drm.h>
#include <fcntl.h>
#include <stddef.h>
#include <stdlib.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>

struct pen_gem_create { uint64_t size; uint32_t flags, handle; };
struct pen_gem_map { uint32_t handle, pad; uint64_t offset; };
#define PEN_GEM_CREATE DRM_IOWR(DRM_COMMAND_BASE + 0x00, struct pen_gem_create)
#define PEN_GEM_MAP DRM_IOWR(DRM_COMMAND_BASE + 0x01, struct pen_gem_map)
#define PEN_GEM_CACHABLE (1u << 1)
#define PEN_GEM_DMA32 (1u << 5)
_Static_assert(sizeof(struct pen_gem_create) == 16 && offsetof(struct pen_gem_create, flags) == 8 &&
    offsetof(struct pen_gem_create, handle) == 12 && sizeof(struct pen_gem_map) == 16 &&
    offsetof(struct pen_gem_map, offset) == 8, "Rockchip GEM wire layout changed");

void pen_cached_gem_destroy(struct pen_cached_gem *buffer)
{
    if (!buffer) return;
    if (buffer->pixels) munmap(buffer->pixels, buffer->bytes);
    if (buffer->fd >= 0) close(buffer->fd);
    /* A dedicated open file description owns exactly this allocation. Closing
     * it also releases a handle created before a later ioctl/map failure. */
    if (buffer->device >= 0) close(buffer->device);
    free(buffer);
}

struct pen_cached_gem *pen_cached_gem_create(uint32_t width, uint32_t height)
{
    if (width < 16 || height < 16 || width > 4096 || height > 4096) {
        errno = EINVAL; return NULL;
    }
    uint32_t pitch = (width * 4 + 63) & ~63u;
    long page = sysconf(_SC_PAGESIZE);
    if (page < 4096 || page > 65536 || (page & (page-1))) { errno = EINVAL; return NULL; }
    uint64_t bytes = ((uint64_t)pitch * height + (uint64_t)page-1) & ~((uint64_t)page-1);
    if (!bytes || bytes > PEN_COPY_MAX_BYTES) { errno = E2BIG; return NULL; }
    struct pen_cached_gem *buffer = calloc(1, sizeof(*buffer));
    if (!buffer) return NULL;
    *buffer = (struct pen_cached_gem) { .device = -1, .fd = -1, .width = width,
        .height = height, .pitch = pitch, .bytes = (size_t)bytes };
    const char *path=getenv("CHROMIUM_DRM_DEVICE");
    if (!pen_drm_device_valid(path)) { errno=ENODEV; goto fail; }
    buffer->device = open(path, O_RDWR | O_NOFOLLOW | O_CLOEXEC);
    if (buffer->device < 0) goto fail;
    char name[32] = {0};
    struct drm_version version = { .name_len = sizeof(name)-1, .name = name };
    if (ioctl(buffer->device, DRM_IOCTL_VERSION, &version)) goto fail;
    if (version.name_len != 8 || memcmp(name, "rockchip", 8)) { errno = ENODEV; goto fail; }
    struct pen_gem_create create = { .size = bytes, .flags = PEN_GEM_CACHABLE | PEN_GEM_DMA32 };
    if (ioctl(buffer->device, PEN_GEM_CREATE, &create)) goto fail;
    if (!create.handle || create.size < bytes) { errno = EPROTO; goto fail; }
    struct drm_prime_handle prime = { .handle = create.handle, .flags = DRM_CLOEXEC | DRM_RDWR, .fd = -1 };
    if (ioctl(buffer->device, DRM_IOCTL_PRIME_HANDLE_TO_FD, &prime)) goto fail;
    buffer->fd = prime.fd;
    struct stat st;
    if (buffer->fd < 0) { errno = EPROTO; goto fail; }
    if (fstat(buffer->fd, &st)) goto fail;
    if (st.st_size < (int64_t)bytes) { errno = EPROTO; goto fail; }
    struct pen_gem_map map = { .handle = create.handle };
    if (ioctl(buffer->device, PEN_GEM_MAP, &map)) goto fail;
    if (map.offset > INT64_MAX || map.offset % (uint64_t)page) { errno = EPROTO; goto fail; }
    void *pixels = mmap(NULL, buffer->bytes, PROT_READ | PROT_WRITE, MAP_SHARED,
        buffer->device, (off_t)map.offset);
    if (pixels == MAP_FAILED) goto fail;
    buffer->pixels = pixels;
    return buffer;
fail:;
    int error = errno;
    pen_cached_gem_destroy(buffer);
    errno = error;
    return NULL;
}
