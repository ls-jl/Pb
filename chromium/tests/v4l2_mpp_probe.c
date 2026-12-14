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
#include <errno.h>
#include <dirent.h>
#include <fcntl.h>
#include <linux/videodev2.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <libv4l2.h>

static int probe(const char *path)
{
    int fd = open(path, O_RDWR | O_CLOEXEC);
    if (fd < 0) { perror("open descriptor"); return 1; }
    if (v4l2_fd_open(fd, V4L2_DISABLE_CONVERSION) < 0) {
        perror("v4l2_fd_open"); close(fd); return 1;
    }
    struct v4l2_capability capability = { 0 };
    if (v4l2_ioctl(fd, VIDIOC_QUERYCAP, &capability)) {
        perror("VIDIOC_QUERYCAP"); v4l2_close(fd); return 1;
    }
    printf("driver=%.*s card=%.*s capabilities=0x%x\n",
        (int)sizeof(capability.driver), capability.driver,
        (int)sizeof(capability.card), capability.card, capability.capabilities);
    int h264 = 0;
    for (unsigned index = 0; index < 32; ++index) {
        struct v4l2_fmtdesc format = { .index = index,
            .type = V4L2_BUF_TYPE_VIDEO_OUTPUT_MPLANE };
        if (v4l2_ioctl(fd, VIDIOC_ENUM_FMT, &format)) {
            if (errno == EINVAL) break;
            perror("VIDIOC_ENUM_FMT"); v4l2_close(fd); return 1;
        }
        printf("coded_format=%c%c%c%c\n", format.pixelformat & 255,
            (format.pixelformat >> 8) & 255, (format.pixelformat >> 16) & 255,
            (format.pixelformat >> 24) & 255);
        h264 |= format.pixelformat == V4L2_PIX_FMT_H264;
    }
    if (v4l2_close(fd)) { perror("v4l2_close"); return 1; }
    printf("mpp_plugin_h264=%d\n", h264);
    return h264 ? 0 : 1;
}

static int fd_count(void)
{
    DIR *directory = opendir("/proc/self/fd");
    if (!directory) return -1;
    int count = 0;
    struct dirent *entry;
    while ((entry = readdir(directory))) if (entry->d_name[0] != '.') ++count;
    closedir(directory);
    return count;
}

int main(int argc, char **argv)
{
    if (argc != 2) return 2;
    if (probe(argv[1])) return 1;
    int initial = fd_count();
    if (initial < 0) return 1;
    for (int i = 0; i < 20; ++i) if (probe(argv[1])) return 1;
    int final = fd_count();
    printf("plugin_reopen=20 fd_before=%d fd_after=%d\n", initial, final);
    return final == initial ? 0 : 1;
}
