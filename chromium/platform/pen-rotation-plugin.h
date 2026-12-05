/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_ROTATION_PLUGIN_H
#define PEN_ROTATION_PLUGIN_H
#include <stdbool.h>
#include <stdint.h>
struct weston_compositor;
#define PEN_SHELL_GEOMETRY_API "pen_shell_geometry_v2"
struct pen_shell_geometry_api {
    bool (*idle)(struct weston_compositor *);
    bool (*prepare)(struct weston_compositor *,uint32_t,int,int,int);
    bool (*ready)(struct weston_compositor *,uint32_t);
    void (*finish)(struct weston_compositor *,uint32_t);
    bool (*animate)(struct weston_compositor *,uint32_t,double);
};
#endif
