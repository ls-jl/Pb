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
#define main activity_cli_main
#include "../../tools/diagnostics/pen_evdev_activity.c"
#undef main
#include <assert.h>

int main(void)
{
    assert(valid_source("hyn_ts", "/dev/input/by-path/hyn_ts"));
    assert(valid_source("rk805 pwrkey", "/dev/input/by-path/rk805-pwrkey"));
    assert(!valid_source("bad\"name", "/dev/input/by-path/hyn_ts"));
    assert(!valid_source("hyn_ts", "/dev/input/by-path/../event0"));
    assert(!valid_source("hyn_ts", "/dev/input/by-path/.."));
    assert(!valid_source("hyn_ts", "/dev/input/event0"));
    assert(!valid_source("hyn_ts", "/dev/input/by-path/hyn_ts\n"));
    struct activity value = {0};
    struct input_event event = {.type = EV_SYN, .code = SYN_REPORT};
    assert(!account(&value, &event) && !value.meaningful);
    event = (struct input_event){.type = EV_ABS, .code = ABS_MT_POSITION_X, .value = INT32_MIN};
    assert(!account(&value, &event) && value.meaningful == 1 && !value.contacts);
    event = (struct input_event){.type = EV_ABS, .code = ABS_MT_TRACKING_ID, .value = 77};
    assert(!account(&value, &event) && value.contacts == 1);
    event.value = -1;
    assert(!account(&value, &event) && value.contacts == 1);
    assert(value.kind_count == 3 && value.kinds[0].type == EV_ABS &&
        value.kinds[0].code == ABS_MT_POSITION_X && value.kinds[0].value_class == -1);
    assert(value.kinds[1].code == ABS_MT_TRACKING_ID && value.kinds[1].value_class == 1 &&
        value.kinds[2].value_class == 0);
    event = (struct input_event){.type = EV_KEY, .code = KEY_HOME, .value = 1};
    assert(!account(&value, &event) && value.keys == 1);
    event.value = 0;
    assert(!account(&value, &event) && value.keys == 1);
    assert(value.kind_count == 5 && value.kinds[3].value_class == 1 && value.kinds[4].value_class == 0);
    event = (struct input_event){.type = EV_ABS, .code = ABS_MT_SLOT, .value = 1};
    assert(!account(&value, &event));
    event.value = 8;
    assert(!account(&value, &event) && value.kind_count == 6 && value.kinds[5].count == 2 &&
        value.kinds[5].value_class == -1); /* Slot numbers are redacted too. */
    for (int i = 0; i < 20; ++i) {
        event = (struct input_event){.type = EV_KEY, .code = (uint16_t)(100 + i), .value = 1};
        assert(!account(&value, &event));
    }
    assert(value.kind_count == MAX_KINDS && value.kind_overflow > 0);
    event = (struct input_event){.type = EV_SYN, .code = SYN_DROPPED};
    assert(account(&value, &event) && value.dropped == 1);
    value.records = 1000000;
    assert(account(&value, &event));

    int pipes[2];
    assert(!pipe(pipes));
    assert(fcntl(pipes[0], F_SETFL, O_NONBLOCK) != -1);
    value = (struct activity){.fd = pipes[0]};
    assert(!read_events(&value) && !value.records);
    event = (struct input_event){.type = EV_KEY, .code = KEY_POWER, .value = 1};
    assert(write(pipes[1], &event, sizeof(event)) == sizeof(event));
    assert(!read_events(&value) && value.keys == 1 && value.records == 1);
    assert(write(pipes[1], "x", 1) == 1);
    assert(read_events(&value) && value.records == 1);
    close(pipes[1]);
    assert(read_events(&value));
    close(pipes[0]);
    puts("Read-only evdev activity: real accounting, loss, short reads and EOF passed");
    return 0;
}
