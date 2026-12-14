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
 * Exercise the production fence gate, not a second completion model.
 * Real non-sync FDs must fail; only the mock syscall boundary supplies
 * sync_file statuses that a host without a GPU cannot create.
 */
#include <assert.h>
#include <errno.h>
#include <limits.h>
#include <linux/sync_file.h>
#include <poll.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/eventfd.h>
#include <sys/ioctl.h>
#include <unistd.h>

static bool mock;
static int poll_result, poll_error, info_error, status;
static short events;
static unsigned polls, queries;

static int test_poll(struct pollfd *fds, nfds_t count, int timeout)
{
    if (!mock) return poll(fds, count, timeout);
    assert(count == 1 && fds->fd == 42 && fds->events == POLLIN && !timeout);
    ++polls;
    fds->revents = events;
    errno = poll_error;
    return poll_result;
}

static int test_ioctl(int fd, unsigned long request, struct sync_file_info *info)
{
    if (!mock) return ioctl(fd, request, info);
    assert(fd == 42 && request == SYNC_IOC_FILE_INFO);
    const struct sync_file_info zero = { 0 };
    assert(!memcmp(info, &zero, sizeof(zero)));
    ++queries;
    if (info_error) {
        memset(info, 0xff, sizeof(*info));
        errno = info_error;
        return -1;
    }
    info->status = status;
    info->num_fences = 3;
    return 0;
}

#define poll test_poll
#define ioctl test_ioctl
#include "pen-fence.h"
#undef poll
#undef ioctl

static void real_descriptors(void)
{
    int fd = eventfd(0, EFD_CLOEXEC | EFD_NONBLOCK);
    assert(fd >= 0 && pen_fence_state(fd) == PEN_FENCE_WAITING);
    uint64_t signal = 1, value = 0;
    assert(write(fd, &signal, sizeof(signal)) == sizeof(signal));
    assert(pen_fence_state(fd) == PEN_FENCE_FAILED && errno == ENOTTY);
    /* Validation neither closes nor consumes the descriptor. */
    assert(read(fd, &value, sizeof(value)) == sizeof(value) && value == signal);
    close(fd);
    assert(pen_fence_state(fd) == PEN_FENCE_FAILED);
    assert(pen_fence_state(-1) == PEN_FENCE_FAILED && errno == EBADF);
    int broken[2];
    assert(!pipe(broken));
    close(broken[1]);
    assert(pen_fence_state(broken[0]) == PEN_FENCE_FAILED);
    close(broken[0]);
}

static void sync_file_status(void)
{
    mock = true;
    poll_result = 1;
    events = POLLIN;
    const int failed[] = { -EIO, -ECANCELED, -ETIMEDOUT, -4095, INT_MIN };
    for (unsigned i = 0; i < sizeof(failed) / sizeof(failed[0]); ++i) {
        status = failed[i];
        unsigned before = queries;
        assert(pen_fence_state(42) == PEN_FENCE_FAILED);
        assert(queries == before + 1);
        assert(errno == (status >= -4095 ? -status : EIO));
    }
    status = 0;
    assert(pen_fence_state(42) == PEN_FENCE_WAITING);
    status = 1;
    assert(pen_fence_state(42) == PEN_FENCE_READY);
    status = 2;
    assert(pen_fence_state(42) == PEN_FENCE_FAILED && errno == EPROTO);
    const int errors[] = { ENOTTY, EBADF, EIO, EINTR };
    for (unsigned i = 0; i < sizeof(errors) / sizeof(errors[0]); ++i) {
        info_error = errors[i];
        unsigned before = queries;
        assert(pen_fence_state(42) == (info_error == EINTR ? PEN_FENCE_WAITING : PEN_FENCE_FAILED));
        assert(errno == info_error && queries == before + 1);
    }
    /* A later retry starts with a fresh scalar request, after a partial EINTR. */
    info_error = 0;
    status = 1;
    assert(pen_fence_state(42) == PEN_FENCE_READY);
    unsigned before = queries;
    const short failures[] = { POLLERR, POLLHUP, POLLNVAL, POLLIN | POLLERR };
    for (unsigned i = 0; i < sizeof(failures) / sizeof(failures[0]); ++i) {
        events = failures[i];
        assert(pen_fence_state(42) == PEN_FENCE_FAILED);
    }
    events = 0;
    assert(pen_fence_state(42) == PEN_FENCE_WAITING);
    poll_result = 0;
    assert(pen_fence_state(42) == PEN_FENCE_WAITING);
    poll_result = -1;
    poll_error = EINTR;
    assert(pen_fence_state(42) == PEN_FENCE_WAITING);
    poll_error = EIO;
    assert(pen_fence_state(42) == PEN_FENCE_FAILED);
    assert(queries == before && polls > queries);
}

int main(void)
{
    (void)test_ioctl;
    sync_file_status();
    mock = false;
    real_descriptors();
    puts("pen-fence: signaled failure/status, bounded EINTR, poll errors and real non-sync FD rejection passed");
    return 0;
}
