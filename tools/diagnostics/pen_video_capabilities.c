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
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <fcntl.h>
#include <time.h>
#include <linux/videodev2.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/stat.h>
#include <unistd.h>

enum { MAX_FORMATS = 64 };

static void json_bytes(const unsigned char *data, size_t size)
{
    putchar('"');
    for (size_t i = 0; i < size && data[i]; ++i) {
        unsigned char c = data[i];
        if (c == '"' || c == '\\') printf("\\%c", c);
        else if (c >= 32 && c <= 126) putchar(c);
        else printf("\\u%04x", c);
    }
    putchar('"');
}

static int query_ioctl(int fd, unsigned long command, void *argument)
{
    for (int attempt = 0; attempt < 4; ++attempt) {
        int result = ioctl(fd, command, argument);
        if (!result || errno != EINTR) return result;
    }
    errno = EINTR;
    return -1;
}

static bool video_path(const char *path)
{
    const char prefix[] = "/dev/video";
    if (strncmp(path, prefix, sizeof(prefix) - 1)) return false;
    const char *number = path + sizeof(prefix) - 1;
    if (!*number || strlen(number) > 4) return false;
    unsigned value = 0;
    for (; *number; ++number) {
        if (*number < '0' || *number > '9') return false;
        value = value * 10 + (unsigned)(*number - '0');
    }
    return value <= 4095;
}

static bool print_queue(int fd, enum v4l2_buf_type type)
{
    bool complete = false;
    int error = 0;
    unsigned count = 0;
    printf("{\"type\":%u,\"formats\":[", (unsigned)type);
    // Probe one extra index to distinguish exactly64 entries from truncation.
    for (unsigned index = 0; index <= MAX_FORMATS; ++index) {
        struct v4l2_fmtdesc format;
        memset(&format, 0, sizeof(format));
        format.type = type;
        format.index = index;
        if (query_ioctl(fd, VIDIOC_ENUM_FMT, &format)) {
            error = errno;
            complete = error == EINVAL;
            if (complete) error = 0;
            break;
        }
        if (index == MAX_FORMATS) break;
        if (count++) putchar(',');
        unsigned char fourcc[5] = {0};
        for (unsigned i = 0; i < 4; ++i) fourcc[i] = (format.pixelformat >> (i * 8)) & 255;
        printf("{\"fourcc\":%u,\"name\":", format.pixelformat);
        json_bytes(fourcc, 4);
        printf(",\"description\":");
        json_bytes(format.description, sizeof(format.description));
        printf(",\"flags\":%u}", format.flags);
    }
    printf("],\"complete\":%s,\"truncated\":%s,\"errno\":%d}",
           complete ? "true" : "false", !complete && !error ? "true" : "false", error);
    return complete;
}

int main(int argc, char **argv)
{
    if (argc != 3 || strcmp(argv[1], "--device") || !video_path(argv[2])) {
        fprintf(stderr, "usage: pen_video_capabilities --device /dev/videoN (query only)\n");
        return 64;
    }
    // No STREAMON, S_FMT, REQBUFS, memory mapping, controls or pixel reads.
    int fd = open(argv[2], O_RDONLY | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW);
    int error = fd < 0 ? errno : 0;
    struct stat status;
    if (!error && fstat(fd, &status)) error = errno;
    if (!error && !S_ISCHR(status.st_mode)) error = ENODEV;
    struct v4l2_capability capabilities;
    memset(&capabilities, 0, sizeof(capabilities));
    if (!error && query_ioctl(fd, VIDIOC_QUERYCAP, &capabilities)) error = errno;
    printf("{\"schema\":1,\"query_only\":true,\"streaming_tested\":false,\"device\":");
    json_bytes((const unsigned char *)argv[2], strlen(argv[2]));
    if (error) {
        printf(",\"errno\":%d,\"complete\":false}\n", error);
        if (fd >= 0) close(fd);
        return 1;
    }
    uint32_t caps = capabilities.capabilities & V4L2_CAP_DEVICE_CAPS
        ? capabilities.device_caps : capabilities.capabilities;
    printf(",\"driver\":"); json_bytes(capabilities.driver, sizeof(capabilities.driver));
    printf(",\"card\":"); json_bytes(capabilities.card, sizeof(capabilities.card));
    printf(",\"bus\":"); json_bytes(capabilities.bus_info, sizeof(capabilities.bus_info));
    printf(",\"version\":%u,\"capabilities\":%u,\"device_caps\":%u,\"effective_caps\":%u,"
           "\"streaming_advertised\":%s,\"queues\":[",
           capabilities.version, capabilities.capabilities, capabilities.device_caps, caps,
           caps & V4L2_CAP_STREAMING ? "true" : "false");
    bool complete = true;
    bool comma = false;
    if (caps & V4L2_CAP_VIDEO_CAPTURE) {
        complete &= print_queue(fd, V4L2_BUF_TYPE_VIDEO_CAPTURE);
        comma = true;
    }
    if (caps & V4L2_CAP_VIDEO_CAPTURE_MPLANE) {
        if (comma) putchar(',');
        complete &= print_queue(fd, V4L2_BUF_TYPE_VIDEO_CAPTURE_MPLANE);
    }
    printf("],\"complete\":%s,\"errno\":0}\n", complete ? "true" : "false");
    close(fd);
    return complete ? 0 : 2;
}
