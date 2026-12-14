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
 * Execute the diagnostic's real main with deterministic DRM/clock boundaries.
 */
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <xf86drm.h>
#include <xf86drmMode.h>

static int test_open(const char *, int, ...);
static int test_close(int);
static unsigned test_alarm(unsigned);
static int test_clock(clockid_t, struct timespec *);
static drmModeRes *test_resources(int);
static drmModeCrtc *test_crtc(int, uint32_t);
static void test_free_resources(drmModeRes *);
static void test_free_crtc(drmModeCrtc *);
static int test_cap(int, uint64_t, uint64_t *);
static int test_wait(int, drmVBlank *);
static int test_sequence(int, uint32_t, uint64_t *, uint64_t *);

#define open test_open
#define close test_close
#define alarm test_alarm
#define clock_gettime test_clock
#define drmModeGetResources test_resources
#define drmModeGetCrtc test_crtc
#define drmModeFreeResources test_free_resources
#define drmModeFreeCrtc test_free_crtc
#define drmGetCap test_cap
#define drmWaitVBlank test_wait
#define drmCrtcGetSequence test_sequence
#define main probe_main
#include "../../tools/diagnostics/pen_vblank_probe.c"
#undef main
#undef open
#undef close
#undef alarm
#undef clock_gettime

static const char *scenario;
static uint64_t clock_ns = 1000000000, stamp_ns = 1000000000, sequence_number;
static unsigned waits, queries, closed;
static uint32_t crtc_ids[] = {68};
static drmModeRes resources = {.count_crtcs = 1, .crtcs = crtc_ids};
static drmModeCrtc crtc = {.crtc_id = 68, .mode_valid = 1,
    .mode = {.clock = 30000, .htotal = 500, .vtotal = 1000}};

static int test_open(const char *name, int flags, ...)
{
    assert(!strcmp(name, "/dev/dri/card0"));
    assert(flags == (O_RDWR | O_CLOEXEC | O_NOFOLLOW));
    return 17;
}
static int test_close(int fd) { assert(fd == 17); ++closed; return 0; }
static unsigned test_alarm(unsigned seconds) { assert(seconds == 0 || seconds == 10); return 0; }
static int test_clock(clockid_t id, struct timespec *value)
{
    assert(id == CLOCK_MONOTONIC);
    clock_ns += 1000;
    value->tv_sec = clock_ns / 1000000000;
    value->tv_nsec = clock_ns % 1000000000;
    return 0;
}
static drmModeRes *test_resources(int fd) { assert(fd == 17); return &resources; }
static drmModeCrtc *test_crtc(int fd, uint32_t id) { assert(fd == 17 && id == 68); return &crtc; }
static void test_free_resources(drmModeRes *value) { assert(value == &resources); }
static void test_free_crtc(drmModeCrtc *value) { assert(value == &crtc); }
static int test_cap(int fd, uint64_t cap, uint64_t *value)
{
    assert(fd == 17 && cap == DRM_CAP_TIMESTAMP_MONOTONIC); *value = 1; return 0;
}
static int test_wait(int fd, drmVBlank *event)
{
    assert(fd == 17 && event->request.type == DRM_VBLANK_RELATIVE && event->request.sequence == 1);
    stamp_ns += 17023000;
    clock_ns = stamp_ns + 10000;
    event->reply.sequence = (uint32_t)++sequence_number;
    event->reply.tval_sec = stamp_ns / 1000000000;
    event->reply.tval_usec = stamp_ns % 1000000000 / 1000;
    ++waits;return 0;
}
static int test_sequence(int fd, uint32_t id, uint64_t *sequence, uint64_t *stamp)
{
    assert(fd == 17 && id == 68);++queries;
    if(!strcmp(scenario,"denied")) {errno = EACCES;return -1;}
    if(!strcmp(scenario,"unsupported") || (!strcmp(scenario,"query-failed") && queries == 2)) {
        errno = EOPNOTSUPP;return -1;
    }
    *sequence = sequence_number;*stamp = stamp_ns;
    if(!strcmp(scenario,"later")) {
        ++*sequence;*stamp += 17023000;clock_ns = *stamp + 1000;
    }
    if(!strcmp(scenario,"future")) *stamp = clock_ns + 1000000;
    if(!strcmp(scenario,"mismatch")) *stamp -= 1000;
    if(!strcmp(scenario,"backwards") && queries == 2) --*sequence;
    if(!strcmp(scenario,"zero")) *stamp = 0;
    return 0;
}
int main(int argc, char **argv)
{
    assert(argc == 2);scenario = argv[1];
    if(!strcmp(scenario,"wrap")) sequence_number = UINT32_MAX - 1;
    char *arguments[] = {"probe", "/dev/dri/card0", "5", NULL};
    int result = probe_main(3, arguments);
    assert(closed == 1);
    if(!strcmp(scenario,"good") || !strcmp(scenario,"wrap") ||
        !strcmp(scenario,"later") || !strcmp(scenario,"unsupported")) {
        assert(result == 0 && waits == 5);
        assert(queries == (!strcmp(scenario,"unsupported") ? 1u : 5u));
    } else assert(result == 1 && waits < 5);
    return result;
}
