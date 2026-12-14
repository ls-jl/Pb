// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
#include "../platform/pen-evdev.h"
#include <assert.h>
#include <math.h>
#include <stdio.h>

struct record { enum pen_touch_event event; int id; double x, y; } records[256];
static unsigned count;
static void receive(void *data, enum pen_touch_event event, int id, double x, double y,
                    const struct timespec *time)
{
    (void)data; assert(time->tv_sec == 12 && time->tv_nsec == 3000000);
    assert(count < sizeof(records) / sizeof(records[0]));
    records[count++] = (struct record) {event, id, x, y};
}
static bool feed(struct pen_evdev *d, int type, int code, int value, bool allowed)
{
    struct input_event e = { .time = {.tv_sec = 12, .tv_usec = 3000},
        .type = type, .code = code, .value = value };
    return pen_evdev_feed(d, &e, allowed);
}
static void point(struct pen_evdev *d, int slot, int tracking, int x, int y)
{
    feed(d, EV_ABS, ABS_MT_SLOT, slot, true);
    feed(d, EV_ABS, ABS_MT_TRACKING_ID, tracking, true);
    feed(d, EV_ABS, ABS_MT_POSITION_X, x, true);
    feed(d, EV_ABS, ABS_MT_POSITION_Y, y, true);
}
static void report(struct pen_evdev *d, bool allowed) { feed(d, EV_SYN, SYN_REPORT, 0, allowed); }
static bool region_filter(void *data, double x, double y)
{ (void)y; return x >= *(double *)data; }

int main(void)
{
    struct input_absinfo axis_x = {.minimum=0,.maximum=480}, axis_y = {.minimum=0,.maximum=960};
    struct pen_touch_config calibration = {.width=960,.height=266,.rotation=270};
    assert(pen_touch_calibrate(&calibration, 113, 0, &axis_x, &axis_y));
    assert(calibration.xmin == 113 && calibration.xmax == 378 && calibration.ymin == 0 && calibration.ymax == 960);
    calibration.width=266; calibration.height=960; calibration.rotation=180;
    assert(pen_touch_calibrate(&calibration, 113, 0, &axis_x, &axis_y));
    assert(calibration.xmin == 113 && calibration.xmax == 378);
    assert(!pen_touch_calibrate(&calibration, 300, 0, &axis_x, &axis_y));
    assert(!pen_touch_calibrate(&calibration, -1, 0, &axis_x, &axis_y));
    axis_x.minimum=-100; axis_x.maximum=4096; axis_y.minimum=20; axis_y.maximum=2048;
    assert(pen_touch_calibrate(&calibration, 0, 0, &axis_x, &axis_y));
    assert(calibration.xmin == -100 && calibration.xmax == 4096 && calibration.ymin == 20 && calibration.ymax == 2048);
    struct pen_evdev d;
    struct pen_touch_config cfg = { .slots = 5, .width = 960, .height = 266, .rotation = 270,
        .xmin = 113, .xmax = 378, .ymin = 0, .ymax = 960 };
    assert(pen_evdev_init(&d, &cfg, receive, NULL)); d.monotonic = true;
    int track[5] = {-1,-1,-1,-1,-1}, x[5] = {113}, y[5] = {960};
    pen_evdev_seed(&d, track, x, y);
    point(&d, 0, 100, 113, 960); report(&d, true);
    assert(count == 2 && records[0].event == PEN_TOUCH_DOWN && records[0].x == 0 && records[0].y == 0);
    int first = records[0].id;
    feed(&d, EV_ABS, ABS_MT_POSITION_X, 378, true); report(&d, true);
    assert(records[2].event == PEN_TOUCH_MOVE && records[2].y == 265);
    /* Replaced slots retire the old ID before announcing a new contact. */
    point(&d, 0, 101, 378, 0); report(&d, true);
    assert(records[4].event == PEN_TOUCH_UP && records[4].id == first);
    assert(records[5].event == PEN_TOUCH_DOWN && records[5].id > first && records[5].x == 959);
    point(&d, 1, 102, 113, 0); report(&d, true);
    assert(records[7].event == PEN_TOUCH_DOWN && records[7].id != records[5].id);
    /* A foreground loss cancels, and a held finger is never replayed. */
    report(&d, false); assert(records[count - 1].event == PEN_TOUCH_CANCEL);
    unsigned stopped = count;
    report(&d, true); assert(count == stopped);
    point(&d, 0, -1, 113, 0); point(&d, 1, -1, 113, 0); report(&d, true);
    point(&d, 1, 103, 113, 0); report(&d, true);
    assert(records[stopped].event == PEN_TOUCH_DOWN);
    assert(!feed(&d, EV_SYN, SYN_DROPPED, 0, true));
    assert(records[count - 1].event == PEN_TOUCH_CANCEL);
    stopped = count;
    point(&d, 2, 104, 200, 200); assert(feed(&d, EV_SYN, SYN_REPORT, 0, true));
    assert(count == stopped);
    track[1] = 103;
    pen_evdev_seed(&d, track, x, y); report(&d, true); assert(count == stopped);
    point(&d, 1, -1, 113, 0); report(&d, true);
    point(&d, 0, 105, 113, 0); report(&d, true);
    feed(&d, EV_ABS, ABS_MT_SLOT, 100, true);
    assert(records[count - 1].event == PEN_TOUCH_CANCEL);
    /* All mapping cases use the same production transform. */
    const double corners[][2] = {{0,0},{0,265},{959,265},{959,0}};
    for (int rotation = 0; rotation < 360; rotation += 90) {
        cfg.rotation = rotation;
        assert(pen_evdev_init(&d, &cfg, receive, NULL)); d.monotonic = true;
        count = 0;
        point(&d, 0, 1, 113, 0); report(&d, true);
        assert(fabs(records[0].x - corners[rotation / 90][0]) < .001);
        assert(fabs(records[0].y - corners[rotation / 90][1]) < .001);
    }
    cfg.rotation = 45; assert(!pen_evdev_init(&d, &cfg, receive, NULL));
    cfg.rotation = 270;
    assert(pen_evdev_init(&d, &cfg, receive, NULL)); d.monotonic = true;
    count = 0;
    report(&d, false);
    feed(&d, EV_ABS, ABS_MT_TRACKING_ID, 10, false);
    feed(&d, EV_ABS, ABS_MT_TRACKING_ID, -1, false);
    report(&d, false);
    point(&d, 0, 11, 113, 0); report(&d, true);
    assert(count == 2 && records[0].event == PEN_TOUCH_DOWN);
    cfg.rotation = 0;
    assert(pen_evdev_init(&d, &cfg, receive, NULL)); d.monotonic = true;
    double minimum = 100;
    d.filter = region_filter; d.filter_data = &minimum;
    count = 0;
    point(&d, 0, 20, 200, 500);
    point(&d, 1, 21, 113, 500);
    report(&d, true);
    assert(count == 1 && records[0].event == PEN_TOUCH_CANCEL);
    report(&d, true); assert(count == 1);
    point(&d, 0, -1, 200, 500); point(&d, 1, -1, 113, 500); report(&d, true);
    point(&d, 0, 22, 200, 500); report(&d, true);
    assert(records[count - 2].event == PEN_TOUCH_DOWN);
    point(&d, 0, 22, 113, 500); report(&d, true);
    assert(records[count - 1].event == PEN_TOUCH_CANCEL);
    stopped = count;
    point(&d, 0, 22, 200, 500); report(&d, true);
    assert(count == stopped);
    point(&d, 0, -1, 200, 500); report(&d, true);
    point(&d, 0, 23, 200, 500); report(&d, true);
    point(&d, 0, -1, 200, 500); report(&d, true);
    stopped = count;
    point(&d, 0, 24, 113, 500); report(&d, true);
    assert(count == stopped + 1 && records[count - 1].event == PEN_TOUCH_CANCEL);
    puts("Production evdev decoder: rotation, multitouch, replacement, gate cancellation and SYN_DROPPED passed");
}
