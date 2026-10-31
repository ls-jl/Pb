/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
 * Bounded, read-only sync-file metadata for the existing source trace samples.
 * This neither waits for completion nor acquires buffer/release ownership.
 */
#ifndef PEN_SOURCE_SYNC_TRACE_H
#define PEN_SOURCE_SYNC_TRACE_H
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <linux/sync_file.h>
#include <sys/ioctl.h>

struct pen_source_sync_observation {
    bool present, queried;
    int status, error;
    uint32_t fences;
};

static inline struct pen_source_sync_observation pen_source_sync_observe(int fd)
{
    struct pen_source_sync_observation result = { .present = fd >= 0 };
    if (fd < 0) return result;
    int saved = errno;
    for (unsigned attempt = 0; attempt < 4; ++attempt) {
        /* num_fences=0 requests only scalar metadata, never detailed names or
         * addresses. Reset even after an interrupted/partially written reply. */
        struct sync_file_info info = { 0 };
        if (!ioctl(fd, SYNC_IOC_FILE_INFO, &info)) {
            result.queried = true;
            result.status = info.status;
            result.fences = info.num_fences;
            result.error = 0;
            break;
        }
        result.error = errno;
        if (errno != EINTR) break;
    }
    errno = saved;
    return result;
}
#endif
