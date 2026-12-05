/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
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
