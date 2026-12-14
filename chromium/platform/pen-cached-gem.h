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
#ifndef PEN_CACHED_GEM_H
#define PEN_CACHED_GEM_H
#include <stddef.h>
#include <stdint.h>

/* Private offscreen storage only. Caller must retire all external users before
 * destroy; exporting an fd is not a release fence or permission to reuse it. */
struct pen_cached_gem {
    int device, fd;
    uint8_t *pixels;
    uint32_t width, height, pitch;
    size_t bytes;
};
struct pen_cached_gem *pen_cached_gem_create(uint32_t width, uint32_t height);
void pen_cached_gem_destroy(struct pen_cached_gem *);
#endif
