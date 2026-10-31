/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
 * Private, session-bound MiniApp scene evidence. Both ends ship together.
 */
#ifndef PEN_HOST_SCENE_H
#define PEN_HOST_SCENE_H
#include "pen-host-scene-wire.h"
#include <string.h>

/* Input-only rectangles follow the optional opacity rectangle: top, bottom,
 * then optional left-back. Top/bottom are either both present or both empty. */
static inline bool pen_host_rect_contains(const struct pen_host_rect *r, double x, double y)
{
    return x >= r->x && y >= r->y && x < r->x + r->width && y < r->y + r->height;
}
/* Touch samples are continuous, while host rectangles describe discrete
 * pixels. Cover the one-pixel footprint on both sides after rotation. This
 * padding is for input only, never for the framebuffer opacity exception. */
static inline bool pen_host_rect_touches(const struct pen_host_rect *r, double x, double y)
{
    return x >= r->x - 1.0 && y >= r->y - 1.0 &&
        x < r->x + r->width + 1.0 && y < r->y + r->height + 1.0;
}
/* Same logical-to-scanout transform as the cooperative Weston output. */
static inline struct pen_host_rect pen_host_rect_rotate(struct pen_host_rect r, int w, int h, int rotation)
{
    switch (rotation) {
    case 90: return (struct pen_host_rect){h - r.y - r.height, r.x, r.height, r.width};
    case 180: return (struct pen_host_rect){w - r.x - r.width, h - r.y - r.height, r.width, r.height};
    case 270: return (struct pen_host_rect){r.y, w - r.x - r.width, r.height, r.width};
    default: return r;
    }
}
static inline bool pen_host_scene_valid(const struct pen_host_scene *s, const char *session,
                                        uint64_t now, int w, int h)
{
    if (!session || strlen(session) != 32 || s->magic != PEN_HOST_SCENE_MAGIC || s->version != 1 ||
        memcmp(s->session, session, 32) || !s->observed_us || s->observed_us > now ||
        now - s->observed_us > 500000 || s->state > PEN_HOST_UNSUPPORTED ||
        s->width != (uint32_t)w || s->height != (uint32_t)h || s->count > PEN_HOST_SCENE_RECTS ||
        s->opacity_count > s->count || s->opacity_count > 1 ||
        (s->state != PEN_HOST_CLEAR && s->count)) return false;
    for (uint32_t i = 0; i < s->count; ++i)
        if (!pen_host_rect_valid(&s->reserved[i], w, h)) return false;
    return true;
}
#endif
