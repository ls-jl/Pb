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
#define _GNU_SOURCE
#include "pen-time.h"
#include "../shared/pen-touch-lease.h"
#include <assert.h>
#include <linux/input.h>
#include <stdio.h>
struct pen_input {
    bool display_visible,allowed;
    uint64_t display_grant_ns,last_clock_ns,geometry_grant_ns;
    const char *lease_path;
    struct {bool monotonic;}decoder;
    struct pen_touch_lease lease;
};
static uint64_t clock_ns=2000000;
static bool clock_valid=true;
static unsigned cancels;
static bool input_clock(struct pen_input *i,struct timespec *t)
{if(!clock_valid)return false;i->last_clock_ns=clock_ns;*t=pen_time_stamp(clock_ns);return true;}
static void revoke_input(struct pen_input *i){i->allowed=false;++cancels;}
#include "display-input.inc"
int main(void)
{
    struct pen_input input={.lease_path="owned",.decoder={.monotonic=true},.lease={.grant_ns=1000000}};
    struct input_event event={.time={.tv_sec=0,.tv_usec=1500}};
    pen_input_set_display_visible(&input,true);
    assert(input.display_visible&&input.display_grant_ns==clock_ns&&!input.allowed);
    assert(!event_after_grant(&input,&event));
    event.time.tv_usec=2000;assert(event_after_grant(&input,&event));
    pen_input_set_display_visible(&input,false);
    assert(cancels==1&&!event_after_grant(&input,&event));
    clock_ns=4000000;pen_input_set_display_visible(&input,true);
    assert(!event_after_grant(&input,&event));
    event.time.tv_usec=4000;assert(event_after_grant(&input,&event));
    input.lease.grant_ns=5000000;assert(!event_after_grant(&input,&event));
    event.time.tv_usec=5000;assert(event_after_grant(&input,&event));
    input.geometry_grant_ns=5500000;assert(!event_after_grant(&input,&event));
    event.time.tv_usec=5500;assert(event_after_grant(&input,&event));
    event.time.tv_usec=1000000;assert(!event_after_grant(&input,&event));
    event.time.tv_usec=-1;assert(!event_after_grant(&input,&event));
    pen_input_set_display_visible(&input,false);clock_valid=false;
    pen_input_set_display_visible(&input,true);assert(!input.display_visible);
    clock_valid=true;clock_ns=6000000;pen_input_set_display_visible(&input,true);
    assert(input.display_visible&&input.lease.grant_ns==5000000&&!input.allowed);
    puts("Actual input restoration: stale queued events, independent authority and failed clocks passed");
}
