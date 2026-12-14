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
#define _GNU_SOURCE 1
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <linux/videodev2.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

static const char *scenario;
static unsigned opened, closed, queried;
static bool is_case(const char *name) { return !strcmp(scenario, name); }

static int fake_open(const char *path, int flags)
{
    assert(!strcmp(path, "/dev/video30"));
    assert((flags & O_ACCMODE) == O_RDONLY);
    assert((flags & (O_CLOEXEC | O_NONBLOCK | O_NOFOLLOW)) == (O_CLOEXEC | O_NONBLOCK | O_NOFOLLOW));
    if (is_case("open-error")) { errno = EACCES; return -1; }
    ++opened;
    return 42;
}

static int fake_close(int fd) { assert(fd == 42); ++closed; return 0; }

static int fake_stat(int fd, struct stat *info)
{
    assert(fd == 42);
    if (is_case("stat-error")) { errno = EIO; return -1; }
    memset(info, 0, sizeof(*info));
    info->st_mode = is_case("regular") ? S_IFREG : S_IFCHR;
    return 0;
}

static int fake_ioctl(int fd, unsigned long command, void *argument)
{
    assert(fd == 42);
    // The real production query path must never issue a mutating ioctl.
    assert(command == VIDIOC_QUERYCAP || command == VIDIOC_ENUM_FMT);
    if (command == VIDIOC_QUERYCAP) {
        ++queried;
        if ((is_case("interrupt") && queried < 3) || is_case("interrupt-stuck")) {
            errno = EINTR; return -1;
        }
        if (is_case("query-error")) { errno = ENOTTY; return -1; }
        struct v4l2_capability *caps = argument;
        memset(caps->driver, 'D', sizeof(caps->driver));
        memcpy(caps->card, "test\"\n\\\xff", 9);
        memcpy(caps->bus_info, "platform:test", 13);
        caps->version = 0x050aa0;
        caps->capabilities = V4L2_CAP_VIDEO_CAPTURE | V4L2_CAP_STREAMING;
        if (!is_case("single")) {
            caps->capabilities |= V4L2_CAP_DEVICE_CAPS;
            caps->device_caps = V4L2_CAP_VIDEO_CAPTURE_MPLANE | V4L2_CAP_STREAMING;
        }
        if (is_case("both")) caps->device_caps |= V4L2_CAP_VIDEO_CAPTURE;
        if (is_case("no-capture")) caps->device_caps = V4L2_CAP_VIDEO_OUTPUT;
        return 0;
    }
    struct v4l2_fmtdesc *format = argument;
    assert(format->type == V4L2_BUF_TYPE_VIDEO_CAPTURE || format->type == V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE);
    if (!is_case("both")) assert(format->type == (is_case("single") ? V4L2_BUF_TYPE_VIDEO_CAPTURE : V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE));
    assert(format->index <= 64);
    if (is_case("enum-error") && format->index == 1) { errno = EIO; return -1; }
    if (is_case("empty") || (format->index >= (is_case("exact-limit") ? 64u : 2u) && !is_case("overflow"))) {
        errno = EINVAL; return -1;
    }
    format->pixelformat = format->index ? V4L2_PIX_FMT_NV12M : V4L2_PIX_FMT_NV12;
    memset(format->description, 'F', sizeof(format->description));
    return 0;
}

#define open fake_open
#define fstat fake_stat
#define close fake_close
#define ioctl fake_ioctl
#define main probe_main
#include "../../tools/diagnostics/pen_video_capabilities.c"
#undef open
#undef fstat
#undef close
#undef ioctl
#undef main

int main(int argc, char **argv)
{
    assert(argc >= 2);
    scenario = argv[1];
    int result = probe_main(argc - 1, argv + 1);
    assert(opened == closed);
    assert(!is_case("interrupt-stuck") || queried == 4);
    assert(!(is_case("regular") || is_case("stat-error")) || !queried);
    return result;
}
