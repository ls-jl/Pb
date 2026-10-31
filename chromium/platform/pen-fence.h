/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_FENCE_H
#define PEN_FENCE_H
#include <errno.h>
#include <linux/sync_file.h>
#include <poll.h>
#include <sys/ioctl.h>

enum pen_fence_state { PEN_FENCE_WAITING, PEN_FENCE_READY, PEN_FENCE_FAILED };

static inline enum pen_fence_state pen_fence_state(int fd)
{
    if (fd < 0) { errno = EBADF; return PEN_FENCE_FAILED; }
    struct pollfd check = { .fd = fd, .events = POLLIN };
    int result = poll(&check, 1, 0);
    if (result < 0 && errno == EINTR) return PEN_FENCE_WAITING;
    if (result < 0 || (check.revents & (POLLERR | POLLHUP | POLLNVAL))) {
        errno = EIO;
        return PEN_FENCE_FAILED;
    }
    if (!(check.revents & POLLIN)) return PEN_FENCE_WAITING;
    /* sync_file_poll() reports POLLIN for failed fences too. Only a
     * successful scalar status permits reading or releasing GPU buffers. */
    struct sync_file_info info = { 0 };
    if (ioctl(fd, SYNC_IOC_FILE_INFO, &info))
        return errno == EINTR ? PEN_FENCE_WAITING : PEN_FENCE_FAILED;
    if (info.status == 1) return PEN_FENCE_READY;
    if (!info.status) return PEN_FENCE_WAITING;
    errno = info.status < 0 ? (info.status >= -4095 ? -info.status : EIO) : EPROTO;
    return PEN_FENCE_FAILED;
}
#endif
