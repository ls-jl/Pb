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
#ifndef PEN_KMS_H
#define PEN_KMS_H

#include <stdbool.h>
#include <stdint.h>
#include <xf86drmMode.h>

enum pen_plane_property {
    PEN_FB, PEN_CRTC, PEN_SRC_X, PEN_SRC_Y, PEN_SRC_W, PEN_SRC_H,
    PEN_DST_X, PEN_DST_Y, PEN_DST_W, PEN_DST_H, PEN_ZPOS, PEN_FENCE,
    PEN_PROPERTY_COUNT
};
enum pen_display_preset { PEN_DISPLAY_AUTO, PEN_DISPLAY_UPPER_ATOMIC, PEN_DISPLAY_UPPER_LEGACY };
enum pen_placement { PEN_UNDERLAY, PEN_UPPER_OVERLAY };
enum pen_submission { PEN_ATOMIC, PEN_LEGACY };

struct pen_kms {
    int fd;
    uint32_t crtc, plane, format, current_fb;
    uint32_t properties[PEN_PROPERTY_COUNT];
    drmModeModeInfo mode;
    int width, height, x, y;
    uint64_t zpos, original_zpos;
    bool mutable_zpos, tested;
    enum pen_placement placement;
    enum pen_submission submission;
    uint32_t primary, primary_format, pipe, selected_type;
    bool pending, completion_failed;
    uintptr_t completion_cookie;
    uint32_t flip_event_property;
    /* Last operation only; readback is diagnostic, never an ownership grant. */
    const char *failure_stage;
    const char *first_failure_stage;
    int first_error;
    uint64_t observed_fb, observed_crtc;
    bool observed_plane;
};

/* The fd is borrowed. No function acquires master or changes a CRTC. */
struct pen_panel_mm { uint32_t width, height; };
uint32_t pen_kms_connector_crtc(int fd, const char *name, struct pen_panel_mm *panel);
unsigned pen_kms_navigation_dpi(const drmModeModeInfo *mode, struct pen_panel_mm panel);
int pen_kms_open(struct pen_kms *kms, int fd, uint32_t crtc_hint,
                 int width, int height, int x, int y);
int pen_kms_open_mode(struct pen_kms *, int, uint32_t, int, int, int, int, enum pen_display_preset);
/* Read-only geometry for a parent-compositor output. No plane is selected. */
int pen_kms_parent_geometry(struct pen_kms *, int, uint32_t, int, int, int, int);
/* 0 is retired; 1 is submitted and must be completed before retiring frames. */
int pen_kms_present(struct pen_kms *kms, uint32_t fb, int fence);
int pen_kms_dispatch(struct pen_kms *);
/* Diagnostic opt-in before the first submission; mode/plane selection unchanged. */
int pen_kms_enable_flip_events(struct pen_kms *);
/* 1: original active mode; 0: host powered it off; -1: error or changed mode. */
int pen_kms_display_active(struct pen_kms *);
int pen_kms_resume(struct pen_kms *);
/* A failure retains current_fb; its backing storage must remain alive. */
int pen_kms_disable(struct pen_kms *kms);

#endif
