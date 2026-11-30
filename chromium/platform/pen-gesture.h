/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_GESTURE_H
#define PEN_GESTURE_H
#include "pen-evdev.h"
#include <stdint.h>
struct pen_gesture;
typedef void (*pen_toolbar_toggle)(void *, const struct timespec *);
typedef void (*pen_swipe_back)(void *, double x, double y, const struct timespec *);
struct pen_gesture *pen_gesture_create(pen_touch_emit, pen_toolbar_toggle, void *);
void pen_gesture_set_back_handler(struct pen_gesture *, pen_swipe_back);
void pen_gesture_back_policy(struct pen_gesture *, int short_side, bool enabled);
void pen_gesture_set_tools_handler(struct pen_gesture *, pen_swipe_back);
void pen_gesture_tools_policy(struct pen_gesture *, int width, int height, int right_inset, bool enabled);
void pen_gesture_destroy(struct pen_gesture *);
void pen_gesture_feed(struct pen_gesture *, enum pen_touch_event, int, double, double, const struct timespec *, bool enabled);
/* Recognition retains physical time across admission; delivery keeps replay pacing. */
void pen_gesture_feed_at(struct pen_gesture *, enum pen_touch_event, int, double, double,
    const struct timespec *source,const struct timespec *delivery,bool enabled);
/* Expiry and replay use monotonic time; returns the next absolute deadline. */
int64_t pen_gesture_tick(struct pen_gesture *, int64_t now_us, bool enabled);
/* Do not expire recognition past queued source events. Returned replay deadlines
 * use delivery time; a blocked recognition deadline may already be in the past. */
int64_t pen_gesture_tick_at(struct pen_gesture *,int64_t horizon_us,int64_t delivery_us,bool enabled);
void pen_gesture_cancel(struct pen_gesture *, const struct timespec *);
#endif
