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
#include <gbm.h>
#include <time.h>
#include <sys/ioctl.h>
static int mock_ioctl(int, unsigned long, ...);
static int mock_clock(clockid_t, struct timespec *);
static void *mock_map(struct gbm_bo *, uint32_t, uint32_t, uint32_t, uint32_t,
    uint32_t, uint32_t *, void **);
static void mock_unmap(struct gbm_bo *, void *);
#define ioctl mock_ioctl
#define clock_gettime mock_clock
#define gbm_bo_map mock_map
#define gbm_bo_unmap mock_unmap
#define main probe_main
#include "pen-gbm-copy-probe.c"
#undef main
#undef ioctl
#undef clock_gettime
#undef gbm_bo_map
#undef gbm_bo_unmap

static uint32_t pixels[4 * 3];
static unsigned starts, ends, maps, unmaps, clocks;
static unsigned fail_clock;
static bool fail_start, fail_end, fail_map, bad_stride, cached_path;
static uint64_t direction;
static int mock_ioctl(int fd, unsigned long request, ...)
{
    assert(fd == 111 && request == DMA_BUF_IOCTL_SYNC);
    va_list args;
    va_start(args, request);
    struct dma_buf_sync *sync = va_arg(args, struct dma_buf_sync *);
    va_end(args);
    if (sync->flags == (DMA_BUF_SYNC_START | direction)) {
        assert(!starts && !ends && !maps && !unmaps);
        ++starts;
        if (!fail_start) return 0;
    } else {
        assert(sync->flags == (DMA_BUF_SYNC_END | direction));
        assert(starts == 1 && !ends && unmaps == (unsigned)(!fail_map && !cached_path));
        ++ends;
        if (!fail_end) return 0;
    }
    errno = EIO;
    return -1;
}
static int mock_clock(clockid_t id, struct timespec *stamp)
{
    assert(id == CLOCK_MONOTONIC);
    ++clocks;
    *stamp = (struct timespec) { 10, (long)clocks * 10000 };
    return clocks == fail_clock ? -1 : 0;
}
static void *mock_map(struct gbm_bo *bo, uint32_t x, uint32_t y, uint32_t width,
    uint32_t height, uint32_t flags, uint32_t *stride, void **data)
{
    assert(bo == (struct gbm_bo *)1 && !x && !y && width == 3 && height == 3);
    assert(flags == (direction == DMA_BUF_SYNC_WRITE ? GBM_BO_TRANSFER_WRITE : GBM_BO_TRANSFER_READ));
    assert(starts == 1 && !ends && !maps && !unmaps);
    ++maps;
    *stride = bad_stride ? 11 : 16;
    *data = pixels;
    return fail_map ? MAP_FAILED : pixels;
}
static void mock_unmap(struct gbm_bo *bo, void *data)
{
    assert(bo == (struct gbm_bo *)1 && data == pixels && starts == 1 && !ends && maps == 1 && !unmaps);
    ++unmaps;
}
static void reset(bool write)
{
    starts = ends = maps = unmaps = clocks = fail_clock = 0;
    fail_start = fail_end = fail_map = bad_stride = cached_path = false;
    direction = write ? DMA_BUF_SYNC_WRITE : DMA_BUF_SYNC_READ;
}
int main(void)
{
    struct buffer b = { .fd = 111, .mapped_bo = (struct gbm_bo *)1, .width = 3, .height = 3, .pitch = 16 };
    uint64_t elapsed, scan;
    uint32_t combined;
    for (unsigned transparent = 0; transparent < 2; ++transparent) {
        memset(pixels, 0xa5, sizeof(pixels));
        reset(true);
        assert(cpu_pixels(&b, 7, transparent, true, &elapsed, &scan, &combined));
        assert(starts == 1 && ends == 1 && maps == 1 && unmaps == 1);
        for (unsigned y = 0; y < 3; ++y) assert(pixels[y * 4 + 3] == 0xa5a5a5a5u);
        reset(false);
        assert(cpu_pixels(&b, 7, transparent, false, &elapsed, &scan, &combined));
        assert((combined >> 24) == (transparent ? 0 : 255));
        pixels[10] ^= 1;
        reset(false);
        assert(!cpu_pixels(&b, 7, transparent, false, &elapsed, &scan, &combined));
        assert(ends == 1 && unmaps == 1);
        pixels[10] ^= 1;
        for (unsigned fault = 0; fault < 8; ++fault) {
            reset(false);
            if (fault == 0) fail_start = true;
            else if (fault == 1) fail_end = true;
            else if (fault == 2) fail_map = true;
            else if (fault == 3) bad_stride = true;
            else fail_clock = fault - 3;
            assert(!cpu_pixels(&b, 7, transparent, false, &elapsed, &scan, &combined));
            assert(ends == (unsigned)(fault != 0 && fault != 4));
        }
    }
    struct pen_cached_gem cached = { .fd = 111, .pixels = (uint8_t *)pixels, .pitch = 16 };
    b.cached = &cached;
    reset(true); cached_path = true;
    assert(cpu_pixels(&b, 9, true, true, &elapsed, &scan, &combined));
    assert(starts == 1 && ends == 1 && !maps && !unmaps);
    reset(false); cached_path = true;
    assert(cpu_pixels(&b, 9, true, false, &elapsed, &scan, &combined) && !(combined >> 24));
    assert(starts == 1 && ends == 1 && !maps && !unmaps);
    reset(false); cached_path = true; fail_end = true;
    assert(!cpu_pixels(&b, 9, true, false, &elapsed, &scan, &combined));
    assert(ends == 1 && !maps && !unmaps);
    puts("Actual GBM-probe CPU lease/map/pixel paths pass ASan/UBSan; no hardware acceptance");
    return 0;
}
