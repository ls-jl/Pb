/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_DRM_UAPI_H
#define PEN_DRM_UAPI_H

#include <drm.h>
#include <errno.h>
#include <stdint.h>
#include <sys/ioctl.h>

/* Equivalent to libdrm's convenience API, which is newer than Bullseye. */
static inline int pen_drm_close_handle(int fd, uint32_t handle)
{
    struct drm_gem_close request = { .handle = handle };
    int status;
    do {
        status = ioctl(fd, DRM_IOCTL_GEM_CLOSE, &request);
    } while (status == -1 && (errno == EINTR || errno == EAGAIN));
    return status;
}

#endif
