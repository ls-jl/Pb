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
#ifndef PEN_ROTATION_H
#define PEN_ROTATION_H
#include <stdbool.h>
#include <stdint.h>
struct weston_compositor;
struct weston_output;
struct pen_input;
struct pen_rotation;
struct pen_rotation *pen_rotation_create(struct weston_output *,struct pen_input *,
    bool (*idle)(void *),void *);
bool pen_rotation_repaint(struct pen_rotation *);
uint32_t pen_rotation_frame_epoch(const struct pen_rotation *);
bool pen_rotation_can_present(const struct pen_rotation *,uint32_t);
void pen_rotation_presented(struct pen_rotation *,uint32_t);
void pen_rotation_destroy(struct pen_rotation *);
#endif
