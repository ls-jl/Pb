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
#ifndef PEN_DRM_DEVICE_H
#define PEN_DRM_DEVICE_H
#include <stdbool.h>
#include <string.h>

/* KMS primary minors are 0..63. Never accept a render node, a path alias
 * or arbitrary device text as the target of vendor GEM/probe ioctls. */
static inline bool pen_drm_card_number(const char *p)
{
    if (!p || *p<'0' || *p>'9') return false;
    if (!p[1]) return true;
    return *p!='0' && p[1]>='0' && p[1]<='9' && !p[2] &&
        (*p<'6' || (*p=='6' && p[1]<='3'));
}
static inline bool pen_drm_device_valid(const char *p)
{
    return p && !strncmp(p,"/dev/dri/card",13) && pen_drm_card_number(p+13);
}
#endif
