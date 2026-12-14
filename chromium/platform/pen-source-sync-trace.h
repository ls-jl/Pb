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
