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
 * Actual async visibility copy over owned GBM sources, no host framebuffer. */
#define main gbm_probe_unused_main
#include "pen-gbm-copy-probe.c"
#undef main
#include "../platform/pen-visibility-copy.c"

static bool complete_copy(struct pen_visibility_copy *copy, int source, uint32_t source_pitch,
    const uint8_t **pixels, uint32_t *pitch)
{
    enum pen_copy_outcome outcome = pen_visibility_copy_submit(copy, source, source_pitch);
    while (outcome == PEN_COPY_PENDING) {
        outcome = pen_visibility_copy_complete(copy, pixels, pitch);
        if (outcome != PEN_COPY_PENDING) break;
        int fd = pen_visibility_copy_fd(copy);
        if (fd < 0 || !pen_visibility_copy_deadline_ns(copy)) return false;
        struct pollfd p = { .fd = fd, .events = POLLIN };
        int status = poll(&p, 1, 2);
        if (status < 0 && errno != EINTR) return false;
    }
    return outcome == PEN_COPY_READY;
}

static bool check_lease(const uint8_t *pixels, uint32_t pitch, uint32_t width,
    uint32_t height, unsigned sequence, bool transparent, uint64_t *scan_ns, uint64_t *verify_ns)
{
    struct timespec stamp;
    uint64_t start, scan_end, end;
    uint32_t combined = 0;
    if (!pixels || pitch < width * 4 || pitch % 4 || !pen_time_now(&stamp, &start)) return false;
    for (uint32_t y = 0; y < height; ++y)
        combined |= row_pixels((const void *)(pixels + (size_t)y * pitch), 0, (int)width);
    if (!pen_time_now(&stamp, &scan_end) || scan_end < start ||
        (combined >> 24) != (transparent ? 0u : 255u)) return false;
    for (uint32_t y = 0; y < height; ++y) {
        const uint32_t *row = (const void *)(pixels + (size_t)y * pitch);
        for (uint32_t x = 0; x < width; ++x)
            if (row[x] != pattern(x, y, sequence, transparent)) return false;
    }
    if (!pen_time_now(&stamp, &end) || end < scan_end) return false;
    *scan_ns = scan_end-start; *verify_ns = end-scan_end;
    return true;
}

int main(int argc, char **argv)
{
    if (argc != 2 || argv[1][0] != '/') return 2;
    setvbuf(stdout, NULL, _IOLBF, 0); alarm(20);
    int fd = open("/dev/dri/card0", O_RDWR | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) return 2;
    struct gbm_device *device = gbm_create_device(fd);
    struct pen_visibility_copy *copy = NULL;
    struct buffer source = { .fd = -1 };
    const uint32_t sizes[][2] = { {64,64}, {960,266}, {266,960}, {568,1210} };
    bool ok = device != NULL;
    unsigned sequence = 0;
    const char *allocator = NULL;
    for (unsigned shape = 0; ok && shape < sizeof(sizes)/sizeof(sizes[0]); ++shape) {
        uint32_t width = sizes[shape][0], height = sizes[shape][1];
        copy = pen_visibility_copy_create(argv[1], width, height);
        ok = copy && buffer_open(device, width, height, &source, false);
        for (unsigned round = 0; ok && round < 4; ++round) {
            ++sequence;
            bool transparent = round % 2;
            uint64_t write_ns, scan_ns, verify_ns, begin, end;
            uint32_t combined, pitch = 0;
            const uint8_t *pixels = NULL;
            struct timespec stamp;
            failure_stage = "visibility-source-write";
            ok = cpu_pixels(&source, sequence, transparent, true, &write_ns, &scan_ns, &combined);
            if (!ok) break;
            failure_stage = "visibility-async-copy";
            ok = pen_time_now(&stamp, &begin) && complete_copy(copy, source.fd, source.pitch, &pixels, &pitch);
            if (!ok) break;
            bool clock = pen_time_now(&stamp, &end) && end >= begin;
            const char *current = copy->target.gem ? "cached-gem" : "dma-heap";
            if (!allocator) allocator = current;
            failure_stage = "visibility-active-read-lease";
            bool equal = clock && !strcmp(allocator, current) && worker_is_neutral(copy->client) &&
                check_lease(pixels, pitch, width, height, sequence, transparent, &scan_ns, &verify_ns);
            bool synced = pen_visibility_copy_end(copy);
            ok = equal && synced;
            if (!ok) break;
            printf("{\"kind\":\"visibility_worker_pattern\",\"sequence\":%u,\"width\":%u,\"height\":%u,"
                "\"target_allocator\":\"%s\",\"source_pitch\":%u,\"target_pitch\":%u,\"transparent\":%s,"
                "\"linear\":true,\"target_equal\":true,\"worker_mali_absent\":true,\"copy_ipc_ns\":%llu,"
                "\"target_alpha_scan_ns\":%llu,\"target_verify_ns\":%llu,\"read_lease_ended\":true}\n",
                sequence, width, height, allocator, source.pitch, pitch, transparent ? "true" : "false",
                (unsigned long long)(end-begin), (unsigned long long)scan_ns, (unsigned long long)verify_ns);
            failure_stage = "visibility-source-unchanged";
            ok = cpu_pixels(&source, sequence, transparent, false, &write_ns, &scan_ns, &combined);
        }
        if (!ok) break;
        if (!pen_visibility_copy_destroy(copy)) _exit(96);
        copy = NULL; buffer_close(&source);
    }
    int error = errno;
    if (!pen_visibility_copy_destroy(copy)) _exit(96);
    buffer_close(&source);
    if (device) gbm_device_destroy(device);
    close(fd); alarm(0);
    if (!ok) fprintf(stderr, "Visibility GEM test rejected stage=%s sequence=%u errno=%d\n", failure_stage, sequence, error);
    else printf("{\"kind\":\"visibility_worker_complete\",\"patterns\":%u,\"target_allocator\":\"%s\","
        "\"source_unchanged\":true,\"worker_exit_confirmed\":true,\"drm_commit\":false,\"hardware_browser_accepted\":false}\n",
        sequence, allocator);
    return ok ? 0 : 1;
}
