/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#define _POSIX_C_SOURCE 200809L
#include "pen-evdev.h"
#include "pen-time.h"
#include <limits.h>
#include <string.h>

static bool calibrate_axis(int minimum, int maximum, int offset, int pixels, int *low, int *high)
{
    if (minimum >= maximum || pixels < 2) return false;
    if (!offset) { *low = minimum; *high = maximum; return true; }
    int64_t first = (int64_t)minimum + offset;
    int64_t last = first + pixels - 1;
    if (first < minimum || last > maximum || first >= last) return false;
    *low = (int)first; *high = (int)last;
    return true;
}

bool pen_touch_calibrate(struct pen_touch_config *config, int offset_x, int offset_y,
                         const struct input_absinfo *x, const struct input_absinfo *y)
{
    if (!config || !x || !y || config->width < 2 || config->height < 2 ||
        (config->rotation != 0 && config->rotation != 90 && config->rotation != 180 && config->rotation != 270)) return false;
    bool swapped = config->rotation == 90 || config->rotation == 270;
    return calibrate_axis(x->minimum, x->maximum, offset_x, swapped ? config->height : config->width, &config->xmin, &config->xmax)
        && calibrate_axis(y->minimum, y->maximum, offset_y, swapped ? config->width : config->height, &config->ymin, &config->ymax);
}

static double normalized(int value, int minimum, int maximum)
{
    double result = ((double)value - minimum) / ((double)maximum - minimum);
    return result < 0 ? 0 : result > 1 ? 1 : result;
}

static void point_position(const struct pen_evdev *d, const struct pen_touch_point *point,
                           double *out_x, double *out_y)
{
    double x = normalized(point->x, d->config.xmin, d->config.xmax);
    double y = normalized(point->y, d->config.ymin, d->config.ymax), tx = x, ty = y;
    switch (d->config.rotation) {
    case 90: tx = y; ty = 1 - x; break;
    case 180: tx = 1 - x; ty = 1 - y; break;
    case 270: tx = 1 - y; ty = x; break;
    }
    *out_x = tx * (d->config.width - 1);
    *out_y = ty * (d->config.height - 1);
}

static void emit_point(struct pen_evdev *d, enum pen_touch_event event,
                       const struct pen_touch_point *point, const struct timespec *time)
{
    double x, y;
    point_position(d, point, &x, &y);
    d->emit(d->data, event, point->contact, x, y, time);
}

bool pen_evdev_init(struct pen_evdev *d, const struct pen_touch_config *config,
                   pen_touch_emit emit, void *data)
{
    if (!emit || config->slots < 1 || config->slots > PEN_TOUCH_SLOTS ||
        config->width < 2 || config->height < 2 || config->xmin >= config->xmax ||
        config->ymin >= config->ymax || (config->rotation != 0 && config->rotation != 90 &&
        config->rotation != 180 && config->rotation != 270)) return false;
    memset(d, 0, sizeof(*d));
    d->config = *config; d->emit = emit; d->data = data;
    for (int i = 0; i < PEN_TOUCH_SLOTS; ++i)
        d->current[i].tracking = d->delivered[i].tracking = d->released[i].tracking = -1;
    return true;
}

void pen_evdev_cancel(struct pen_evdev *d, const struct timespec *time)
{
    bool active = false;
    for (int i = 0; i < d->config.slots; ++i) {
        active |= d->delivered[i].tracking >= 0;
        d->delivered[i].tracking = -1;
        d->released[i].tracking = -1;
    }
    if (active) d->emit(d->data, PEN_TOUCH_CANCEL, 0, 0, 0, time);
    d->blocked = true;
}

static void invalidate_stream(struct pen_evdev *d, const struct timespec *time)
{
    bool active = false;
    for (int i = 0; i < d->config.slots; ++i)
        active |= d->delivered[i].tracking >= 0;
    pen_evdev_cancel(d, time);
    // Admission/replay or a gesture quiet period can still be pending after
    // every raw contact has lifted. A stream gap invalidates those too.
    if (!active) d->emit(d->data, PEN_TOUCH_CANCEL, 0, 0, 0, time);
}

void pen_evdev_seed(struct pen_evdev *d, const int *tracking, const int *x, const int *y)
{
    d->blocked = false; d->dropped = false;
    for (int i = 0; i < d->config.slots; ++i) {
        d->current[i] = (struct pen_touch_point) { .tracking = tracking[i], .x = x[i], .y = y[i],
            .valid_x = true, .valid_y = true };
        d->delivered[i].tracking = -1;
        d->released[i].tracking = -1;
        d->blocked |= tracking[i] >= 0;
    }
}

bool pen_evdev_feed(struct pen_evdev *d, const struct input_event *event, bool allowed)
{
    struct timespec time={0};uint64_t ns=0;bool valid;
    if(d->monotonic) {
        valid=event->time.tv_usec>=0 && event->time.tv_usec<1000000;
        if(valid) {
            time=(struct timespec){event->time.tv_sec,event->time.tv_usec*1000L};
            valid=pen_time_to_ns(&time,&ns);
        }
    } else valid=pen_time_now(&time,&ns);
    d->clock_failed=!valid || ns<d->last_clock_ns;
    if(d->clock_failed) {time=pen_time_stamp(d->last_clock_ns);allowed=false;}
    else d->last_clock_ns=ns;
    /* evdev exposes complete packets, but ioctls also see an unfinished one.
     * Fence its pre-snapshot deltas only after clamping any regressed clock:
     * CANCEL must not move backwards relative to already published touches. */
    if(valid && d->monotonic && d->seed_ns && ns<=d->seed_ns) {
        invalidate_stream(d,&time);d->dropped=true;return true;
    }
    if (!allowed) pen_evdev_cancel(d, &time);
    if (allowed && d->blocked && !d->dropped) {
        bool held = false;
        for (int i = 0; i < d->config.slots; ++i) held |= d->current[i].tracking >= 0;
        if (!held) d->blocked = false;
    }
    if (event->type == EV_SYN && event->code == SYN_DROPPED) {
        invalidate_stream(d, &time); d->dropped = true; return false;
    }
    if (d->dropped) return event->type == EV_SYN && event->code == SYN_REPORT;
    if (event->type == EV_ABS && event->code == ABS_MT_SLOT) {
        d->slot = event->value >= 0 && event->value < d->config.slots ? event->value : -1;
        if (d->slot < 0) invalidate_stream(d, &time);
        return false;
    }
    if (event->type == EV_ABS && d->slot >= 0) {
        struct pen_touch_point *p = &d->current[d->slot];
        switch (event->code) {
        case ABS_MT_TRACKING_ID:
            if (event->value != p->tracking && p->tracking >= 0 &&
                d->delivered[d->slot].tracking >= 0 &&
                p->contact == d->delivered[d->slot].contact)
                d->released[d->slot] = *p;
            if (event->value >= 0 && event->value != p->tracking) {
                if (d->next_contact == INT_MAX) { invalidate_stream(d, &time); d->next_contact = 0; }
                p->contact = ++d->next_contact;
            }
            p->tracking = event->value; break;
        case ABS_MT_POSITION_X: p->x = event->value; p->valid_x = true; break;
        case ABS_MT_POSITION_Y: p->y = event->value; p->valid_y = true; break;
        }
    }
    if (event->type != EV_SYN || event->code != SYN_REPORT) return false;
    struct pen_touch_point released[PEN_TOUCH_SLOTS];
    memcpy(released, d->released, sizeof(released));
    for (int i = 0; i < d->config.slots; ++i) d->released[i].tracking = -1;
    bool held = false, changed = false;
    for (int i = 0; i < d->config.slots; ++i) held |= d->current[i].tracking >= 0;
    if (!d->blocked && allowed && d->filter) {
        bool accepted = true;
        for (int i = 0; i < d->config.slots; ++i) {
            const struct pen_touch_point *points[] = {&d->current[i], &released[i]};
            for (unsigned n = 0; n < 2; ++n) {
                const struct pen_touch_point *point = points[n];
                if (point->tracking < 0 || !point->valid_x || !point->valid_y) continue;
                double x, y; point_position(d, point, &x, &y);
                accepted &= d->filter(d->filter_data, x, y);
            }
        }
        if (!accepted) {
            // Never emit the safe finger before checking its pair.
            invalidate_stream(d, &time);
        }
    }
    if (d->blocked || !allowed) {
        if (!held && allowed) d->blocked = false;
        return false;
    }
    for (int i = 0; i < d->config.slots; ++i) {
        struct pen_touch_point *p = &d->current[i], *old = &d->delivered[i];
        if (old->tracking >= 0 && (p->tracking < 0 || old->contact != p->contact)) {
            const struct pen_touch_point *end = &released[i];
            if (end->tracking < 0 || end->contact != old->contact || !end->valid_x || !end->valid_y)
                end = old;
            emit_point(d, PEN_TOUCH_UP, end, &time);
            if (d->blocked) return false;
            old->tracking = -1; changed = true;
        }
        if (p->tracking < 0 || !p->valid_x || !p->valid_y) continue;
        if (old->tracking < 0) { emit_point(d, PEN_TOUCH_DOWN, p, &time); changed = true; }
        else if (old->x != p->x || old->y != p->y) { emit_point(d, PEN_TOUCH_MOVE, p, &time); changed = true; }
        /* Delivery can revoke authority and cancel this report reentrantly. */
        if (d->blocked) return false;
        *old = *p;
    }
    if (changed) d->emit(d->data, PEN_TOUCH_FRAME, 0, 0, 0, &time);
    return false;
}
