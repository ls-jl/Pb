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
#ifndef PEN_ROTATION_PLUGIN_H
#define PEN_ROTATION_PLUGIN_H
#include <stdbool.h>
#include <stdint.h>
struct weston_compositor;
#define PEN_SHELL_GEOMETRY_API "pen_shell_geometry_v2"
struct pen_shell_geometry_api {
    bool (*idle)(struct weston_compositor *);
    bool (*prepare)(struct weston_compositor *,uint32_t,int,int,int);
    bool (*ready)(struct weston_compositor *,uint32_t);
    void (*finish)(struct weston_compositor *,uint32_t);
    bool (*animate)(struct weston_compositor *,uint32_t,double);
};
#endif
