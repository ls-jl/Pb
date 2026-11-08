/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_SYSTEM_EDGE_H
#define PEN_SYSTEM_EDGE_H
#include "pen-evdev.h"
enum pen_edge_region { PEN_EDGE_NONE, PEN_EDGE_OPAQUE, PEN_EDGE_SYSTEM, PEN_EDGE_SENSITIVE };
typedef enum pen_edge_region (*pen_edge_classify)(void *, double, double);
typedef int64_t (*pen_edge_clock)(void *);
struct pen_system_edge;
struct pen_system_edge *pen_system_edge_create(pen_touch_emit, pen_edge_classify, pen_edge_clock, void *);
void pen_system_edge_destroy(struct pen_system_edge *);
void pen_system_edge_cancel(struct pen_system_edge *, const struct timespec *);
void pen_system_edge_feed(struct pen_system_edge *, enum pen_touch_event, int, double, double, const struct timespec *);
/* A stationary tap starts only after a newer clear host observation, then
 * retains its physical dwell. New contacts or uncertain authority cancel it.
 * Returned absolute deadline shares the existing compositor input timer. */
int64_t pen_system_edge_tick(struct pen_system_edge *, int64_t now, bool allowed, uint64_t observed_us);
#endif
