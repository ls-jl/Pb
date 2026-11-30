/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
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

struct pen_kms {
    int fd;
    uint32_t crtc, plane, format, current_fb;
    uint32_t properties[PEN_PROPERTY_COUNT];
    drmModeModeInfo mode;
    int width, height, x, y;
    uint64_t zpos;
    bool mutable_zpos, tested;
    /* Last operation only; readback is diagnostic, never an ownership grant. */
    const char *failure_stage;
    uint64_t observed_fb, observed_crtc;
    bool observed_plane;
};

/* The fd is borrowed. No function acquires master or changes a CRTC. */
struct pen_panel_mm { uint32_t width, height; };
uint32_t pen_kms_connector_crtc(int fd, const char *name, struct pen_panel_mm *panel);
unsigned pen_kms_navigation_dpi(const drmModeModeInfo *mode, struct pen_panel_mm panel);
int pen_kms_open(struct pen_kms *kms, int fd, uint32_t crtc_hint,
                 int width, int height, int x, int y);
int pen_kms_present(struct pen_kms *kms, uint32_t fb, int fence);
/* A failure retains current_fb; its backing storage must remain alive. */
int pen_kms_disable(struct pen_kms *kms);

#endif
