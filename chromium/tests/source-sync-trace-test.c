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
#include <errno.h>
#include <fcntl.h>
#include <linux/sync_file.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>

#ifdef PEN_SOURCE_SYNC_MOCK
static unsigned calls, interruptions;
static int failure, reply_status;
static unsigned reply_fences;

static int test_ioctl(int fd, unsigned long request, ...)
{
    assert(fd == 42 && request == SYNC_IOC_FILE_INFO);
    va_list arguments;
    va_start(arguments, request);
    struct sync_file_info *info = va_arg(arguments, struct sync_file_info *);
    va_end(arguments);
    const struct sync_file_info zero = { 0 };
    assert(!memcmp(info, &zero, sizeof(zero)));
    ++calls;
    if (calls <= interruptions) {
        memset(info, 0xff, sizeof(*info));
        errno = EINTR;
        return -1;
    }
    if (failure) { errno = failure; return -1; }
    info->status = reply_status;
    info->num_fences = reply_fences;
    return 0;
}
#define ioctl test_ioctl
#endif
#include "pen-source-sync-trace.h"
#ifdef PEN_SOURCE_SYNC_MOCK
#undef ioctl
#endif

int main(void)
{
    errno = EDOM;
    struct pen_source_sync_observation absent = pen_source_sync_observe(-1);
    assert(!absent.present && !absent.queried && !absent.error && errno == EDOM);
#ifdef PEN_SOURCE_SYNC_MOCK
    assert(!calls);
    const int statuses[] = { 0, 1, -EIO };
    for (unsigned i = 0; i < sizeof(statuses) / sizeof(statuses[0]); ++i) {
        calls = 0; reply_status = statuses[i]; reply_fences = i + 1;
        struct pen_source_sync_observation value = pen_source_sync_observe(42);
        assert(value.present && value.queried && !value.error &&
            value.status == statuses[i] && value.fences == i + 1 && calls == 1 && errno == EDOM);
    }
    calls = 0; reply_status = 1; reply_fences = 0;
    assert(pen_source_sync_observe(42).fences == 0 && calls == 1);
    for (unsigned i = 0; i < 2; ++i) {
        calls = 0; failure = i ? EBADF : ENOTTY;
        struct pen_source_sync_observation value = pen_source_sync_observe(42);
        assert(value.present && !value.queried && value.error == failure &&
            !value.status && !value.fences && calls == 1 && errno == EDOM);
    }
    calls = 0; failure = 0; interruptions = 3; reply_fences = 2;
    struct pen_source_sync_observation interrupted = pen_source_sync_observe(42);
    assert(interrupted.queried && !interrupted.error && interrupted.fences == 2 && calls == 4);
    calls = 0; interruptions = 10;
    interrupted = pen_source_sync_observe(42);
    assert(!interrupted.queried && interrupted.error == EINTR && calls == 4 && errno == EDOM);
    puts("source-sync trace: scalar metadata, errors, negative status and bounded interruption passed (ioctl mocked)");
#else
    int fds[2]; assert(!pipe2(fds, O_CLOEXEC | O_NONBLOCK));
    int flags = fcntl(fds[0], F_GETFD);
    struct pen_source_sync_observation pipe = pen_source_sync_observe(fds[0]);
    assert(pipe.present && !pipe.queried && pipe.error == ENOTTY && errno == EDOM);
    assert(fcntl(fds[0], F_GETFD) == flags);
    assert(write(fds[1], "a", 1) == 1);
    char byte; assert(read(fds[0], &byte, 1) == 1 && byte == 'a');
    close(fds[0]); close(fds[1]);
    puts("source-sync trace: real non-sync FD remains open, unread and unchanged");
#endif
    return 0;
}
