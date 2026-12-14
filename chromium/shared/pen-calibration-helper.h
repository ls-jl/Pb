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
#ifndef PEN_CALIBRATION_HELPER_H
#define PEN_CALIBRATION_HELPER_H

#include <errno.h>
#include <spawn.h>
#include <stdio.h>
#include <sys/wait.h>
#include <unistd.h>

extern char **environ;

/* Return wait status like system(), but never interpret paths as shell text. */
static inline int
pen_calibration_helper_exec(const char *helper, const char *device,
                            const float matrix[6])
{
    char values[6][64];
    char *arguments[9];
    pid_t child;
    int status;
    if (!helper || !*helper || !device || !matrix) {
        errno = EINVAL;
        return -1;
    }
    arguments[0] = (char *)helper;
    arguments[1] = (char *)device;
    for (unsigned i = 0; i < 6; ++i) {
        int length = snprintf(values[i], sizeof(values[i]), "%f", matrix[i]);
        if (length < 0 || (size_t)length >= sizeof(values[i])) {
            errno = EOVERFLOW;
            return -1;
        }
        arguments[i + 2] = values[i];
    }
    arguments[8] = NULL;
    int error = posix_spawnp(&child, helper, NULL, NULL, arguments, environ);
    if (error) {
        errno = error;
        return -1;
    }
    while (waitpid(child, &status, 0) < 0) {
        if (errno != EINTR)
            return -1;
    }
    return status;
}

#endif
