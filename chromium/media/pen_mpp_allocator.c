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
#include <stdint.h>
#include <mpp_buffer.h>

/* MPP documents allocation flags in the high bits of its C enum argument.
 * Keep that conversion in C: storing those bits in a C++ enum is outside the
 * enum's declared value range and is rejected by enum sanitization. */
int pen_buffer_group_create(void** group, uint32_t flags)
{
    return mpp_buffer_group_get(group, (MppBufferType)flags,
                               MPP_BUFFER_INTERNAL, "pen_mpp", __func__);
}
