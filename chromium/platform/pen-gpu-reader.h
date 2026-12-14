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
#ifndef PEN_GPU_READER_H
#define PEN_GPU_READER_H
#include "pen-alpha-wire.h"
#define PEN_GPU_READER_ABI 1u
enum pen_gpu_read_state { PEN_GPU_READ_UNSAFE=-2, PEN_GPU_READ_ERROR=-1, PEN_GPU_READ_PENDING=0, PEN_GPU_READ_READY=1 };
/* ERROR is quiescent. PENDING retains the current job even for a stale poll;
 * UNSAFE requires process-owned quarantine, never ordinary source release. */
/* No EGL/GLES types or link dependency in the CPU/backend ABI. */
struct pen_gpu_reader_api {
    uint32_t version, size;
    void *(*create)(void);
    bool (*prepare)(void *);
    int (*begin)(void *, int, const struct pen_alpha_request *);
    int (*complete)(void *, uint64_t, bool *);
    int (*fd)(const void *);
    bool (*destroy)(void *);
};
#endif
