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
 * Finite diagnostic observer of atomic renderer evidence, never a frame reader.
 */
#define _GNU_SOURCE
#include "pen-renderer-state.h"
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/inotify.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

static struct pen_renderer_state previous;
static unsigned char previous_wire[PEN_RENDERER_WIRE_SIZE];
static unsigned count;

static int snapshot(int directory, int output, const char* session)
{
    int fd = openat(directory, "browser-renderer", O_RDONLY | O_NONBLOCK | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) return errno == ENOENT ? 0 : -1;
    struct stat info;
    unsigned char bytes[PEN_RENDERER_WIRE_SIZE + 1];
    bool safe = !fstat(fd, &info) && S_ISREG(info.st_mode) && info.st_uid == geteuid() &&
        (info.st_mode & 0777) == 0600 && info.st_size == PEN_RENDERER_WIRE_SIZE;
    ssize_t size = safe ? read(fd, bytes, sizeof(bytes)) : -1;
    close(fd);
    struct pen_renderer_state current;
    if (!safe || size != PEN_RENDERER_WIRE_SIZE ||
        !pen_renderer_decode(bytes, (size_t)size, &current) || memcmp(current.session, session, 32)) return -1;
    if (count) {
        if (current.sequence == previous.sequence)
            return memcmp(bytes, previous_wire, PEN_RENDERER_WIRE_SIZE) ? -1 : 0;
        if (current.sequence < previous.sequence || current.observed_us < previous.observed_us ||
            current.presentation_epoch < previous.presentation_epoch || current.generation != previous.generation ||
            current.browser_pid != previous.browser_pid || current.browser_birth != previous.browser_birth ||
            current.supervisor_pid != previous.supervisor_pid || current.supervisor_birth != previous.supervisor_birth) return -1;
    }
    if (count == 64 || write(output, bytes, PEN_RENDERER_WIRE_SIZE) != PEN_RENDERER_WIRE_SIZE) return -1;
    previous = current;
    memcpy(previous_wire, bytes, PEN_RENDERER_WIRE_SIZE);
    ++count;
    return 0;
}

static int64_t milliseconds(void)
{
    struct timespec time;
    if (clock_gettime(CLOCK_MONOTONIC, &time)) return -1;
    return (int64_t)time.tv_sec * 1000 + time.tv_nsec / 1000000;
}

int main(int argc, char** argv)
{
    if (argc != 5 || strlen(argv[2]) != 32 || strspn(argv[2], "0123456789abcdef") != 32) return 2;
    char* end = NULL;
    errno = 0;
    long duration = strtol(argv[4], &end, 10);
    if (errno || !*argv[4] || *end || duration < 100 || duration > 15000) return 2;
    int directory = open(argv[1], O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    struct stat info;
    if (directory < 0 || fstat(directory, &info) || info.st_uid != geteuid() || (info.st_mode & 0777) != 0700) return 3;
    int notify = inotify_init1(IN_CLOEXEC | IN_NONBLOCK);
    char path[64];
    if (snprintf(path, sizeof(path), "/proc/self/fd/%d", directory) >= (int)sizeof(path)) return 3;
    if (notify < 0 || inotify_add_watch(notify, path, IN_MOVED_TO | IN_CLOSE_WRITE) < 0) return 3;
    int output = open(argv[3], O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
    if (output < 0 || snapshot(directory, output, argv[2]) || !count) return 4;
    int64_t start = milliseconds();
    if (start < 0) return 4;
    printf("READY %ld\n", (long)getpid());
    fflush(stdout);
    for (;;) {
        int64_t now = milliseconds();
        if (now < start) return 5;
        if (now - start >= duration) break;
        struct pollfd event = { .fd = notify, .events = POLLIN };
        int result = poll(&event, 1, (int)(duration - (now - start)));
        if (result < 0 && errno == EINTR) continue;
        if (result < 0 || (event.revents & (POLLERR | POLLHUP | POLLNVAL))) return 5;
        if (!result) continue;
        union { struct inotify_event align; unsigned char bytes[4096]; } buffer;
        ssize_t size = read(notify, buffer.bytes, sizeof(buffer.bytes));
        if (size < 0 && (errno == EINTR || errno == EAGAIN)) continue;
        if (size <= 0) return 5;
        for (size_t offset = 0; offset < (size_t)size;) {
            if ((size_t)size - offset < sizeof(struct inotify_event)) return 5;
            const struct inotify_event* item = (const void*)(buffer.bytes + offset);
            if (item->mask & IN_Q_OVERFLOW || item->len > (size_t)size - offset - sizeof(*item)) return 5;
            if (item->len && (!memchr(item->name, 0, item->len) ||
                (!strcmp(item->name, "browser-renderer") && snapshot(directory, output, argv[2])))) return 5;
            offset += sizeof(*item) + item->len;
        }
    }
    if (fsync(output) || close(output)) return 6;
    close(notify);close(directory);
    printf("{\"completed\":true,\"records\":%u}\n", count);
    return 0;
}
