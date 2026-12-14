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
#ifndef PEN_INPUT_H
#define PEN_INPUT_H
#include <stdbool.h>
#include <stdint.h>
struct weston_compositor;
struct pen_input;
struct pen_kms;
struct pen_orientation_geometry;
int pen_input_create(struct weston_compositor *, const struct pen_kms *, struct pen_input **);
void pen_input_destroy(struct pen_input *);
bool pen_input_prepare_gpu(struct pen_input *);
void pen_input_set_display_visible(struct pen_input *, bool);
bool pen_input_rotation_allowed(struct pen_input *);
bool pen_input_has_contacts(const struct pen_input *);
void pen_input_set_rotating(struct pen_input *,bool);
bool pen_input_apply_geometry(struct pen_input *,const struct pen_orientation_geometry *);
bool pen_input_trace_start(struct pen_input *, uint64_t now);
void pen_input_trace_stop(struct pen_input *, uint64_t now);
#endif
