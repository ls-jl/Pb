/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
 * Data ABI shared by MiniApp, Weston and browser capture admission.
 */
#ifndef PEN_HOST_SCENE_WIRE_H
#define PEN_HOST_SCENE_WIRE_H
#include <stdbool.h>
#include <stdint.h>
#define PEN_HOST_SCENE_MAGIC 0x50485331u
#define PEN_HOST_SCENE_RECTS 5
#define PEN_HOST_BOTTOM_INDEX 1
enum pen_host_scene_state { PEN_HOST_BLOCKED = 0, PEN_HOST_CLEAR = 1, PEN_HOST_UNSUPPORTED = 2 };
struct pen_host_rect { int32_t x, y, width, height; };
struct pen_host_scene {
    uint32_t magic, version;
    uint64_t observed_us;
    char session[32];
    uint32_t state, width, height, count, opacity_count;
    struct pen_host_rect reserved[PEN_HOST_SCENE_RECTS];
};
#ifdef __cplusplus
static_assert(sizeof(struct pen_host_scene) == 152, "Host scene ABI changed; version both endpoints");
#else
_Static_assert(sizeof(struct pen_host_scene) == 152, "Host scene ABI changed; version both endpoints");
#endif
static inline bool pen_host_rect_valid(const struct pen_host_rect *r, int w, int h)
{
    return r->x >= 0 && r->y >= 0 && r->width > 0 && r->height > 0 &&
        r->width <= w && r->height <= h && r->x <= w - r->width && r->y <= h - r->height;
}
#endif
