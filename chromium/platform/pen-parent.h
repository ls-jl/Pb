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
#ifndef PEN_PARENT_H
#define PEN_PARENT_H
#include <stdint.h>
struct wl_event_loop;
struct pen_parent;
typedef void (*pen_parent_done)(void *data,int status,int visible,uint64_t stamp);
typedef void (*pen_parent_retire)(void *data,void *token);
struct pen_parent *pen_parent_open(struct wl_event_loop *,const char *socket,const char *session,
    uint32_t generation,unsigned source_width,unsigned source_height,unsigned rotation,
    pen_parent_done done,pen_parent_retire retire,void *data);
/* All source fences must already be complete. Retain the source until retire. */
int pen_parent_submit(struct pen_parent *,int source_fd,unsigned pitch,unsigned offset,uint32_t epoch,uint32_t buffer_key,void *token);
int pen_parent_hide(struct pen_parent *);
int pen_parent_close(struct pen_parent *);
#endif
