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
/*
 * Run the real diagnostic helper; only evdev write and waiting are IO fakes.
 */
#define _POSIX_C_SOURCE 200809L
#define main injector_cli_main
#define write test_write
#define nanosleep test_nanosleep
#include "../../tools/diagnostics/evdev_touch_injector.c"
#undef main
#undef write
#undef nanosleep
#include <assert.h>

static int slot, active[2], major[2], touching, finger, syncs;
static int fail_clear, failed_clear, releases;

int test_nanosleep(const struct timespec *request, struct timespec *remaining)
{
    (void)request; (void)remaining; return 0;
}

ssize_t test_write(int fd, const void *bytes, size_t size)
{
    assert(fd == 7 && size == sizeof(struct input_event));
    const struct input_event *event = bytes;
    if (fail_clear && !failed_clear && event->type == EV_ABS &&
        event->code == ABS_MT_TOUCH_MAJOR && event->value == 0) {
        failed_clear = 1; errno = EIO; return -1;
    }
    if (event->type == EV_ABS) {
        if (event->code == ABS_MT_SLOT) { assert(event->value >= 0 && event->value < 2); slot = event->value; }
        if (event->code == ABS_MT_TRACKING_ID) {
            active[slot] = event->value >= 0;
            if (!active[slot]) ++releases;
        }
        if (event->code == ABS_MT_TOUCH_MAJOR) major[slot] = event->value;
    } else if (event->type == EV_KEY) {
        if (event->code == BTN_TOUCH) touching = event->value;
        if (event->code == BTN_TOOL_FINGER) finger = event->value;
    } else if (event->type == EV_SYN && event->code == SYN_REPORT) ++syncs;
    return (ssize_t)size;
}

static void reset(void)
{
    slot = active[0] = active[1] = major[0] = major[1] = touching = finger = syncs = 0;
    fail_clear = failed_clear = releases = 0;
}

int main(void)
{
    reset();
    assert(!touch_down(7, 10, 20) && active[0] && major[0] == 20 && touching && finger);
    assert(!touch_up(7));
    assert(!major[0] && !active[0] && !touching && !finger && syncs == 2);
    reset();
    assert(!tap(7, 10, 20));
    assert(!major[0] && !active[0] && !touching && !finger);
    reset();
    assert(!pair(7, 10, 20, 30, 40));
    assert(!major[0] && !active[0] && !active[1] && !touching && !finger && releases == 2);
    reset();
    assert(!touch_down(7, 10, 20));
    fail_clear = 1;
    assert(touch_up(7) && failed_clear);
    assert(!active[0] && !touching && !finger && syncs == 2 && releases == 1);
    puts("Actual touch release: size cleared; tap/pair released; failed size write cannot suppress UP/key/SYN cleanup");
    return 0;
}
