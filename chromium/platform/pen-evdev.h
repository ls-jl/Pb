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
#ifndef PEN_EVDEV_H
#define PEN_EVDEV_H
#include <stdbool.h>
#include <stdint.h>
#include <linux/input.h>
#include <time.h>

#define PEN_TOUCH_SLOTS 10
enum pen_touch_event { PEN_TOUCH_FRAME, PEN_TOUCH_DOWN, PEN_TOUCH_MOVE, PEN_TOUCH_UP, PEN_TOUCH_CANCEL };
struct pen_touch_config { int slots, width, height, rotation, xmin, xmax, ymin, ymax; };
/* Offsets are the configured controller-unit origin. Uncropped axes retain
 * their real evdev range; cropped axes must fit the native pixel-sized region. */
bool pen_touch_calibrate(struct pen_touch_config *, int offset_x, int offset_y,
                         const struct input_absinfo *, const struct input_absinfo *);
struct pen_touch_point { int tracking, contact, x, y; bool valid_x, valid_y; };
typedef void (*pen_touch_emit)(void *, enum pen_touch_event, int, double, double, const struct timespec *);
typedef bool (*pen_touch_filter)(void *, double, double);
struct pen_evdev {
    struct pen_touch_config config;
    struct pen_touch_point current[PEN_TOUCH_SLOTS], delivered[PEN_TOUCH_SLOTS];
    /* Last valid position before retirement, bounded to one evdev report. */
    struct pen_touch_point released[PEN_TOUCH_SLOTS];
    int slot, next_contact;
    bool blocked, dropped, monotonic;
    pen_touch_emit emit;
    void *data;
    pen_touch_filter filter;
    void *filter_data;
    uint64_t last_clock_ns;
    uint64_t seed_ns;
    bool clock_failed;
};
bool pen_evdev_init(struct pen_evdev *, const struct pen_touch_config *, pen_touch_emit, void *);
void pen_evdev_cancel(struct pen_evdev *, const struct timespec *);
/* Seed from EVIOCGMTSLOTS. Held contacts are suppressed until all lift. */
void pen_evdev_seed(struct pen_evdev *, const int *, const int *, const int *);
/* True asks the reader to discard queued history and resynchronize after a
 * gap or a packet that straddled an ioctl snapshot. */
bool pen_evdev_feed(struct pen_evdev *, const struct input_event *, bool allowed);
#endif
