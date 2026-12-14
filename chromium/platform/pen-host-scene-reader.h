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
#ifndef PEN_HOST_SCENE_READER_H
#define PEN_HOST_SCENE_READER_H
#include "../shared/pen-host-scene.h"
#include <errno.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

/* Byte transport only. Validate with a clock sampled after this read so a
 * legitimate concurrent publisher is not mistaken for a future timestamp. */
static inline bool pen_host_scene_read(const char *path, struct pen_host_scene *scene)
{
    if (!path) return false;
    int fd = open(path, O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
    struct stat st;
    bool valid = fd >= 0 && !fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_uid == geteuid() &&
        (st.st_mode & 0777) == 0600 && st.st_size == sizeof(*scene);
    size_t used = 0;
    while (valid && used < sizeof(*scene)) {
        ssize_t count = read(fd, (char *)scene + used, sizeof(*scene) - used);
        if (count < 0 && errno == EINTR) continue;
        if (count <= 0) { valid = false; break; }
        used += (size_t)count;
    }
    if (fd >= 0) close(fd);
    return valid;
}
#endif
