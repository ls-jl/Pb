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
#ifndef PEN_VISIBILITY_COPY_H
#define PEN_VISIBILITY_COPY_H
#include "pen-copy-client.h"
struct pen_visibility_copy;
struct pen_visibility_copy *pen_visibility_copy_create(const char *root,uint32_t width,uint32_t height);
/* The source must be the current checked linear/offset-zero primary object.
 * READY opens a READ lease; end() is mandatory even after an opaque scan. */
enum pen_copy_outcome pen_visibility_copy_begin(struct pen_visibility_copy *,int source,uint32_t pitch,
    const uint8_t **pixels,uint32_t *destination_pitch);
/* One event-driven self-test/frame job. No pixels are exposed while pending. */
enum pen_copy_outcome pen_visibility_copy_submit(struct pen_visibility_copy *,int source,uint32_t pitch);
enum pen_copy_outcome pen_visibility_copy_complete(struct pen_visibility_copy *,const uint8_t **pixels,uint32_t *pitch);
int pen_visibility_copy_fd(const struct pen_visibility_copy *);
uint64_t pen_visibility_copy_deadline_ns(const struct pen_visibility_copy *);
const struct pen_copy_failure *pen_visibility_copy_failure(const struct pen_visibility_copy *);
bool pen_visibility_copy_end(struct pen_visibility_copy *);
bool pen_visibility_copy_destroy(struct pen_visibility_copy *);
#endif
