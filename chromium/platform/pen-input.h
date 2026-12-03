/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_INPUT_H
#define PEN_INPUT_H
#include <stdbool.h>
#include <stdint.h>
struct weston_compositor;
struct pen_input;
struct pen_kms;
int pen_input_create(struct weston_compositor *, const struct pen_kms *, struct pen_input **);
void pen_input_destroy(struct pen_input *);
bool pen_input_prepare_gpu(struct pen_input *);
void pen_input_set_display_visible(struct pen_input *, bool);
bool pen_input_trace_start(struct pen_input *, uint64_t now);
void pen_input_trace_stop(struct pen_input *, uint64_t now);
#endif
