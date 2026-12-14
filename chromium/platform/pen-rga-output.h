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
#ifndef PEN_RGA_OUTPUT_H
#define PEN_RGA_OUTPUT_H
#include <libweston/libweston.h>
#include <im2d.h>

enum pen_rga_source_state { PEN_RGA_EMPTY, PEN_RGA_HELD, PEN_RGA_READING, PEN_RGA_DONE };
enum pen_rga_copy_result { PEN_RGA_COPY_FAILED=-1, PEN_RGA_COPY_UNSUPPORTED=0, PEN_RGA_COPY_OK=1 };

struct pen_rga_source {
    struct weston_buffer_reference buffer;
    struct weston_buffer_release_reference release;
    int fd, fence;
    int width, height, pitch;
    uint32_t format;
    enum pen_rga_source_state state;
};

struct pen_rga_output {
    void *library;
    __typeof__(&importbuffer_fd) import;
    __typeof__(&wrapbuffer_handle_t) wrap;
    __typeof__(&releasebuffer_handle) release;
    __typeof__(&imcopy_t) copy;
    __typeof__(&imrotate_t) rotate;
    __typeof__(&imcheck_t) check;
    struct { int fd, width, height, pitch; rga_buffer_handle_t handle; } targets[2];
    rga_buffer_handle_t active_source;
    bool faulted;
};

void pen_rga_source_init(struct pen_rga_source *source);
/* 1 retained, 0 unsupported, -1 allocation/descriptor failure. */
int pen_rga_source_retain(struct pen_rga_source *source, struct weston_surface *surface, int width, int height);
bool pen_rga_source_release_done(struct pen_rga_source *source);
bool pen_rga_source_discard_ready(struct pen_rga_source *source);
int pen_rga_output_open(struct pen_rga_output *rga, const char *root);
/* False means unknown work/import ownership: keep the context/storage alive. */
bool pen_rga_output_close(struct pen_rga_output *rga);
enum pen_rga_copy_result pen_rga_output_copy(struct pen_rga_output *rga, struct pen_rga_source *source,
    unsigned slot, int fd, int width, int height, int pitch, uint32_t format, uint32_t transform);
#endif
