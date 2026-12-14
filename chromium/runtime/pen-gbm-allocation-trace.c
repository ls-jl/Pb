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
 * Diagnostic-only public GBM call observer. Never changes allocation policy.
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <gbm.h>
#include <inttypes.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdio.h>
#include <time.h>
#include <unistd.h>

#define TRACE_LIMIT 64U
#define MODIFIER_LIMIT 8U

static pthread_once_t symbols_once = PTHREAD_ONCE_INIT;
static atomic_uint sequence;
static _Thread_local unsigned depth;
static struct gbm_bo *(*create_bo)(struct gbm_device *, uint32_t, uint32_t, uint32_t, uint32_t);
static struct gbm_bo *(*create_modifiers)(struct gbm_device *, uint32_t, uint32_t, uint32_t, const uint64_t *, unsigned);
static struct gbm_bo *(*import_bo)(struct gbm_device *, uint32_t, void *, uint32_t);
static uint64_t (*get_modifier)(struct gbm_bo *);
static int (*get_planes)(struct gbm_bo *);
static uint32_t (*get_width)(struct gbm_bo *), (*get_height)(struct gbm_bo *);
static uint32_t (*get_format)(struct gbm_bo *), (*get_stride)(struct gbm_bo *);
static uint32_t (*get_offset)(struct gbm_bo *, int);

static void resolve_symbols(void)
{
    create_bo = dlsym(RTLD_NEXT, "gbm_bo_create");
    create_modifiers = dlsym(RTLD_NEXT, "gbm_bo_create_with_modifiers");
    import_bo = dlsym(RTLD_NEXT, "gbm_bo_import");
    get_modifier = dlsym(RTLD_NEXT, "gbm_bo_get_modifier");
    get_planes = dlsym(RTLD_NEXT, "gbm_bo_get_plane_count");
    get_width = dlsym(RTLD_NEXT, "gbm_bo_get_width");
    get_height = dlsym(RTLD_NEXT, "gbm_bo_get_height");
    get_format = dlsym(RTLD_NEXT, "gbm_bo_get_format");
    get_stride = dlsym(RTLD_NEXT, "gbm_bo_get_stride");
    get_offset = dlsym(RTLD_NEXT, "gbm_bo_get_offset");
}

static void record_allocation(const char *api, struct gbm_bo *bo, int result_errno,
                             uint32_t width, uint32_t height, uint32_t format,
                             bool flags_known, uint32_t flags, uint32_t import_type,
                             const uint64_t *modifiers, unsigned count)
{
    if (depth != 1) return;
    unsigned id = atomic_load_explicit(&sequence, memory_order_relaxed);
    do {
        if (id >= TRACE_LIMIT) return;
    } while (!atomic_compare_exchange_weak_explicit(&sequence, &id, id + 1,
                 memory_order_relaxed, memory_order_relaxed));
    struct timespec now;
    bool clock_ok = clock_gettime(CLOCK_MONOTONIC, &now) == 0;
    uint64_t timestamp = clock_ok ? (uint64_t)now.tv_sec * 1000000000 + now.tv_nsec : 0;
    bool metadata = bo && get_modifier && get_planes && get_width && get_height &&
                    get_format && get_stride && get_offset;
    int planes = metadata ? get_planes(bo) : 0;
    uint64_t modifier = metadata ? get_modifier(bo) : 0;
    char text[1024];
    int n = snprintf(text, sizeof(text),
        "Pen GBM allocation: {\"sequence\":%u,\"pid\":%ld,\"time_ns\":%" PRIu64
        ",\"api\":\"%s\",\"width\":%u,\"height\":%u,\"format\":%u,"
        "\"flags_known\":%s,\"flags\":%u,\"import_type\":%u,\"modifier_count\":%u,\"modifiers\":[",
        id + 1, (long)getpid(), timestamp, api, width, height, format,
        flags_known ? "true" : "false", flags, import_type, count);
    if (n < 0 || (size_t)n >= sizeof(text)) return;
    for (unsigned i = 0; modifiers && i < count && i < MODIFIER_LIMIT; ++i) {
        int written = snprintf(text + n, sizeof(text) - n, "%s%" PRIu64,
                               i ? "," : "", modifiers[i]);
        if (written < 0 || (size_t)written >= sizeof(text) - n) return;
        n += written;
    }
    int written = snprintf(text + n, sizeof(text) - n,
        "],\"success\":%s,\"errno\":%d,\"metadata\":%s,\"actual_width\":%u,"
        "\"actual_height\":%u,\"actual_format\":%u,\"planes\":%d,"
        "\"modifier\":%" PRIu64 ",\"stride0\":%u,\"offset0\":%u}\n",
        bo ? "true" : "false", result_errno, metadata ? "true" : "false",
        metadata ? get_width(bo) : 0, metadata ? get_height(bo) : 0,
        metadata ? get_format(bo) : 0, planes, modifier,
        metadata && planes > 0 ? get_stride(bo) : 0,
        metadata && planes > 0 ? get_offset(bo, 0) : 0);
    if (written < 0 || (size_t)written >= sizeof(text) - n) return;
    /* One bounded write; never flush a stream or retry a blocked diagnostic. */
    (void)write(STDERR_FILENO, text, (size_t)n + written);
}

struct gbm_bo *gbm_bo_create(struct gbm_device *device, uint32_t width,
                           uint32_t height, uint32_t format, uint32_t flags)
{
    int entry_errno = errno;
    pthread_once(&symbols_once, resolve_symbols);
    errno = entry_errno;
    ++depth;
    struct gbm_bo *bo = create_bo ? create_bo(device, width, height, format, flags) : NULL;
    int saved = create_bo ? errno : ENOSYS;
    record_allocation("create", bo, saved, width, height, format, true, flags, 0, NULL, 0);
    --depth;
    errno = saved;
    return bo;
}

struct gbm_bo *gbm_bo_create_with_modifiers(struct gbm_device *device, uint32_t width,
    uint32_t height, uint32_t format, const uint64_t *modifiers, const unsigned count)
{
    int entry_errno = errno;
    pthread_once(&symbols_once, resolve_symbols);
    errno = entry_errno;
    ++depth;
    struct gbm_bo *bo = create_modifiers ? create_modifiers(device, width, height, format, modifiers, count) : NULL;
    int saved = create_modifiers ? errno : ENOSYS;
    record_allocation("modifiers", bo, saved, width, height, format, false, 0, 0, modifiers, count);
    --depth;
    errno = saved;
    return bo;
}

struct gbm_bo *gbm_bo_import(struct gbm_device *device, uint32_t type, void *data, uint32_t flags)
{
    int entry_errno = errno;
    pthread_once(&symbols_once, resolve_symbols);
    errno = entry_errno;
    ++depth;
    struct gbm_bo *bo = import_bo ? import_bo(device, type, data, flags) : NULL;
    int saved = import_bo ? errno : ENOSYS;
    uint32_t width = 0, height = 0, format = 0;
    uint64_t modifier = 0;
    unsigned count = 0;
    if (data && type == GBM_BO_IMPORT_FD) {
        const struct gbm_import_fd_data *info = data;
        width = info->width; height = info->height; format = info->format;
    } else if (data && type == GBM_BO_IMPORT_FD_MODIFIER) {
        const struct gbm_import_fd_modifier_data *info = data;
        width = info->width; height = info->height; format = info->format;
        modifier = info->modifier; count = 1;
    }
    record_allocation("import", bo, saved, width, height, format, true, flags, type,
                      count ? &modifier : NULL, count);
    --depth;
    errno = saved;
    return bo;
}
