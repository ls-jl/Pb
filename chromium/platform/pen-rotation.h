/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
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
