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
 * Offscreen allocation experiment. Never creates a framebuffer, requests DRM
 * master, changes a plane, reads host pixels, or loads/unloads a module.
 */
#define _GNU_SOURCE
#include "../platform/pen-copy-client.c"
#include "../platform/pen-cached-gem.c"
#include "../platform/pen-visibility-scan.h"
#include <gbm.h>
#include <drm_fourcc.h>
#include <linux/dma-buf.h>
#include <sys/ioctl.h>
#include <sys/mman.h>

struct buffer {
    struct gbm_bo *bo, *mapped_bo;
    struct pen_cached_gem *cached;
    int fd;
    uint32_t width, height, pitch;
};
static const char *failure_stage = "startup";

static bool sync_buffer(int fd, uint64_t flags)
{
    struct dma_buf_sync sync = { .flags = flags };
    int result;
    do { result = ioctl(fd, DMA_BUF_IOCTL_SYNC, &sync); } while (result < 0 && errno == EINTR);
    return !result;
}

static void buffer_close(struct buffer *buffer)
{
    if (buffer->cached) {
        pen_cached_gem_destroy(buffer->cached);
        *buffer = (struct buffer) { .fd = -1 };
        return;
    }
    if (buffer->mapped_bo) gbm_bo_destroy(buffer->mapped_bo);
    if (buffer->fd >= 0) close(buffer->fd);
    if (buffer->bo) gbm_bo_destroy(buffer->bo);
    *buffer = (struct buffer) { .fd = -1 };
}

static bool buffer_open(struct gbm_device *device, uint32_t width, uint32_t height,
    struct buffer *buffer, bool cached)
{
    *buffer = (struct buffer) { .fd = -1, .width = width, .height = height };
    if (cached) {
        failure_stage = "cached-gem-allocation";
        buffer->cached = pen_cached_gem_create(width, height);
        if (!buffer->cached) return false;
        buffer->fd = buffer->cached->fd;
        buffer->pitch = buffer->cached->pitch;
        return true;
    }
    failure_stage = "gbm-create-linear";
    const uint64_t modifier_request = DRM_FORMAT_MOD_LINEAR;
    buffer->bo = gbm_bo_create_with_modifiers(device, width, height, GBM_FORMAT_ARGB8888,
        &modifier_request, 1);
    if (!buffer->bo) return false;
    buffer->pitch = gbm_bo_get_stride(buffer->bo);
    uint64_t modifier = gbm_bo_get_modifier(buffer->bo);
    int planes = gbm_bo_get_plane_count(buffer->bo);
    fprintf(stderr, "GBM allocation width=%u height=%u pitch=%u modifier=%#llx planes=%d\n",
        width, height, buffer->pitch, (unsigned long long)modifier, planes);
    failure_stage = "gbm-linear-layout";
    if (modifier != DRM_FORMAT_MOD_LINEAR || planes != 1 || buffer->pitch % 4 ||
        buffer->pitch < width * 4 || (uint64_t)buffer->pitch * height > PEN_COPY_MAX_BYTES)
        return false;
    failure_stage = "gbm-export";
    buffer->fd = gbm_bo_get_fd(buffer->bo);
    if (buffer->fd < 0 || fcntl(buffer->fd, F_SETFD, FD_CLOEXEC)) return false;
    struct stat st;
    if (fstat(buffer->fd, &st)) return false;
    fprintf(stderr, "GBM export bytes=%lld\n", (long long)st.st_size);
    failure_stage = "gbm-export-size";
    if (st.st_size < (int64_t)buffer->pitch * height) return false;
    struct gbm_import_fd_data data = { .fd = buffer->fd, .width = width, .height = height,
        .stride = buffer->pitch, .format = GBM_FORMAT_ARGB8888 };
    /* The vendor implementation maps imported BOs, not exported dma-buf mmap. */
    failure_stage = "gbm-import";
    buffer->mapped_bo = gbm_bo_import(device, GBM_BO_IMPORT_FD, &data,
        GBM_BO_USE_RENDERING | GBM_BO_USE_LINEAR);
    return buffer->mapped_bo != NULL;
}

static uint32_t pattern(uint32_t x, uint32_t y, unsigned sequence, bool transparent)
{
    uint32_t value = (x + sequence + 1) * 0x9e3779b9u ^ (y + 7) * 0x85ebca6bu;
    value ^= value >> 16; value *= 0x7feb352du; value ^= value >> 15;
    return transparent ? value & 0x00ffffffu : value | 0xff000000u;
}

static bool cpu_pixels(struct buffer *buffer, unsigned sequence, bool transparent,
    bool write, uint64_t *elapsed, uint64_t *scan_elapsed, uint32_t *combined)
{
    struct timespec stamp;
    uint64_t begin, scan_begin = 0, scan_end = 0, end;
    uint64_t access = write ? DMA_BUF_SYNC_WRITE : DMA_BUF_SYNC_READ;
    if (!pen_time_now(&stamp, &begin) ||
        !sync_buffer(buffer->fd, DMA_BUF_SYNC_START | access)) return false;
    uint32_t stride = 0;
    void *map_data = NULL;
    uint8_t *pixels;
    if (buffer->cached) {
        pixels = buffer->cached->pixels;
        stride = buffer->cached->pitch;
    } else pixels = gbm_bo_map(buffer->mapped_bo, 0, 0, buffer->width, buffer->height,
        write ? GBM_BO_TRANSFER_WRITE : GBM_BO_TRANSFER_READ, &stride, &map_data);
    bool ok = pixels && pixels != MAP_FAILED && !(stride % 4) && stride >= buffer->width * 4;
    uint32_t result = 0;
    if (ok) ok = pen_time_now(&stamp, &scan_begin);
    for (uint32_t y = 0; ok && y < buffer->height; ++y) {
        uint32_t *row = (void *)(pixels + (size_t)y * stride);
        if (!write) result |= row_pixels(row, 0, (int)buffer->width);
        else for (uint32_t x = 0; x < buffer->width; ++x)
            row[x] = pattern(x, y, sequence, transparent);
    }
    if (ok) ok = pen_time_now(&stamp, &scan_end) && scan_end >= scan_begin;
    /* Keep the integrity oracle out of the production row-reduction timing. */
    for (uint32_t y = 0; ok && !write && y < buffer->height; ++y) {
        uint32_t *row = (void *)(pixels + (size_t)y * stride);
        for (uint32_t x = 0; x < buffer->width; ++x) {
            uint32_t expected = pattern(x, y, sequence, transparent);
            if (row[x] != expected) { ok = false; break; }
        }
    }
    if (!buffer->cached && pixels && pixels != MAP_FAILED) gbm_bo_unmap(buffer->mapped_bo, map_data);
    /* END must run after every successful START, including failed maps/checks. */
    bool synced = sync_buffer(buffer->fd, DMA_BUF_SYNC_END | access);
    if (!pen_time_now(&stamp, &end) || end < begin || !synced || !ok) return false;
    *elapsed = end - begin; *scan_elapsed = scan_end - scan_begin; *combined = result;
    return true;
}

static bool worker_is_neutral(const struct pen_copy_client *client)
{
    char path[64], line[2048];
    snprintf(path, sizeof(path), "/proc/%ld/maps", (long)client->pid);
    FILE *file = fopen(path, "re");
    if (!file) return false;
    bool neutral = true, rga = false;
    while (fgets(line, sizeof(line), file)) {
        if (strstr(line, "libmali") || strstr(line, "mali/lib") || strstr(line, "libgbm_mali")) neutral = false;
        if (strstr(line, "/libexec/visibility/librga.so.2")) rga = true;
    }
    if (ferror(file)) neutral = false;
    fclose(file);
    return neutral && rga;
}

int main(int argc, char **argv)
{
    if ((argc != 2 && argc != 3) || argv[1][0] != '/' ||
        (argc == 3 && strcmp(argv[2], "--cached-gem"))) return 2;
    bool cached = argc == 3;
    const char *allocator = cached ? "cached-gem" : "gbm-linear";
    setvbuf(stdout, NULL, _IOLBF, 0);
    alarm(20);
    int fd = open("/dev/dri/card0", O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) return 2;
    struct gbm_device *device = gbm_create_device(fd);
    struct pen_copy_client *client = pen_copy_client_create(argv[1]);
    struct buffer source = { .fd = -1 }, target = { .fd = -1 };
    const uint32_t sizes[][2] = { {64,64}, {960,266}, {266,960}, {568,1210} };
    unsigned sequence = 0;
    bool ok = device && client;
    pid_t worker = 0;
    for (unsigned shape = 0; ok && shape < sizeof(sizes) / sizeof(sizes[0]); ++shape) {
        failure_stage = "linear-gbm-allocation-import";
        ok = buffer_open(device, sizes[shape][0], sizes[shape][1], &source, false) &&
            buffer_open(device, sizes[shape][0], sizes[shape][1], &target, cached);
        for (unsigned round = 0; ok && round < 4; ++round) {
            ++sequence;
            bool transparent = round % 2;
            struct timespec stamp;
            uint64_t begin, end, write_ns, read_ns, scan_ns;
            uint32_t combined;
            failure_stage = "source-write-sync";
            ok = cpu_pixels(&source, sequence, transparent, true, &write_ns, &scan_ns, &combined);
            if (!ok) break;
            failure_stage = "worker-copy-completion";
            if (ok) ok = pen_time_now(&stamp, &begin) &&
                pen_copy_client_run(client, source.fd, target.fd, source.width, source.height,
                    source.pitch, target.pitch) == PEN_COPY_READY &&
                pen_time_now(&stamp, &end) && end >= begin;
            if (!ok) break;
            if (!worker) worker = client->pid;
            failure_stage = "target-read-sync-pixel-verify";
            ok = client->pid == worker && worker_is_neutral(client) &&
                cpu_pixels(&target, sequence, transparent, false, &read_ns, &scan_ns, &combined);
            if (!ok) break;
            printf("{\"kind\":\"gbm_worker_pattern\",\"sequence\":%u,\"width\":%u,\"height\":%u,"
                "\"target_allocator\":\"%s\",\"source_pitch\":%u,\"target_pitch\":%u,\"transparent\":%s,\"linear\":true,"
                "\"target_equal\":true,\"worker_mali_absent\":true,\"copy_ipc_ns\":%llu,"
                "\"target_map_sync_verify_ns\":%llu,\"target_alpha_scan_ns\":%llu}\n",
                sequence, source.width, source.height, allocator, source.pitch, target.pitch,
                transparent ? "true" : "false", (unsigned long long)(end-begin),
                (unsigned long long)read_ns, (unsigned long long)scan_ns);
            failure_stage = "source-unchanged-check";
            ok = cpu_pixels(&source, sequence, transparent, false, &read_ns, &scan_ns, &combined);
        }
        if (!ok) break;
        buffer_close(&source); buffer_close(&target);
    }
    int error = errno;
    /* Do not return imported BOs to Mali while an RGA context may still write. */
    if (!pen_copy_client_destroy(client)) {
        fputs("GBM copy worker exit unconfirmed; retaining BOs until process exit\n", stderr);
        _exit(96);
    }
    buffer_close(&source); buffer_close(&target);
    if (device) gbm_device_destroy(device);
    close(fd); alarm(0);
    if (!ok) fprintf(stderr, "GBM copy rejected stage=%s sequence=%u errno=%d\n", failure_stage, sequence, error);
    else printf("{\"kind\":\"gbm_worker_complete\",\"patterns\":%u,\"target_allocator\":\"%s\",\"source_unchanged\":true,"
        "\"worker_exit_confirmed\":true,\"drm_commit\":false,\"hardware_browser_accepted\":false}\n", sequence, allocator);
    return ok ? 0 : 1;
}
