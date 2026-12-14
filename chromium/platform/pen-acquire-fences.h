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
#ifndef PEN_ACQUIRE_FENCES_H
#define PEN_ACQUIRE_FENCES_H
#include "pen-fence.h"
#include <fcntl.h>
#include <stddef.h>
#include <unistd.h>

/* One in-flight output frame, bounded independently of client surface count.
 * FDs retain sync_file status across Weston's surface-state cleanup; buffer
 * references and GPU release fences remain owned by the GL renderer. */
#define PEN_ACQUIRE_FENCE_LIMIT 64
struct pen_acquire_fences {
    int fds[PEN_ACQUIRE_FENCE_LIMIT];
    size_t count, checked;
};

static inline void pen_acquire_fences_clear(struct pen_acquire_fences *set)
{
    for (size_t i = 0; i < set->count; ++i) close(set->fds[i]);
    set->count = set->checked = 0;
}

static inline int pen_acquire_fences_add(struct pen_acquire_fences *set, int fd)
{
    if (fd < 0) return 0;
    if (set->checked || set->count == PEN_ACQUIRE_FENCE_LIMIT) { errno = EOVERFLOW; return -1; }
    int owned = fcntl(fd, F_DUPFD_CLOEXEC, 3);
    if (owned < 0) return -1;
    set->fds[set->count++] = owned;
    return 0;
}

static inline enum pen_fence_state pen_acquire_fences_check(struct pen_acquire_fences *set, int *waiting_fd)
{
    *waiting_fd = -1;
    while (set->checked < set->count) {
        int fd = set->fds[set->checked];
        enum pen_fence_state state = pen_fence_state(fd);
        if (state == PEN_FENCE_FAILED) return state;
        if (state == PEN_FENCE_WAITING) { *waiting_fd = fd; return state; }
        ++set->checked;
    }
    return PEN_FENCE_READY;
}
#endif
