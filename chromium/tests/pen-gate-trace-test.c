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
#include "../platform/pen-gate-trace.h"
#include <assert.h>
#include <stdlib.h>

int main(void)
{
    struct pen_gate_trace *trace = calloc(1, sizeof(*trace));
    assert(trace);
    pen_gate_trace_record(NULL, 1, 2, 0, PEN_GATE_TIMER, 0, true);
    pen_gate_trace_record(trace, 1, 2, 0, PEN_GATE_TIMER, 0, true);
    assert(!trace->count);
    pen_gate_trace_idle(NULL);pen_gate_trace_idle(trace);assert(!trace->idle_skips);
    pen_gate_trace_start(trace, 100);
    pen_gate_trace_idle(trace);assert(trace->idle_skips==1);
    for (unsigned i = 0; i < PEN_GATE_TRACE_CAPACITY + 2; ++i)
        pen_gate_trace_record(trace, 100 + i*10, 105 + i*10, 3, PEN_GATE_TIMER, 0, true);
    assert(trace->count == PEN_GATE_TRACE_CAPACITY && trace->dropped == 2 && !trace->clock_errors);
    pen_gate_trace_stop(trace, 10000);
    pen_gate_trace_idle(trace);assert(trace->idle_skips==1);
    pen_gate_trace_record(trace, 10001, 10002, 0, PEN_GATE_EVDEV, 0, false);
    pen_gate_trace_stop(trace, 10003);
    assert(trace->stopped_ns == 10000 && trace->count == PEN_GATE_TRACE_CAPACITY);
    pen_gate_trace_start(trace, 100);
    assert(!trace->count && !trace->dropped && !trace->clock_errors && !trace->idle_skips);
    pen_gate_trace_record(trace, 99, 110, 0, PEN_GATE_TIMER, 0, true);
    pen_gate_trace_record(trace, 120, 119, 0, PEN_GATE_TIMER, 0, true);
    pen_gate_trace_record(trace, 120, 121, 2, PEN_GATE_TIMER, 0, true);
    pen_gate_trace_record(trace, 120, 121, 0, 0, 0, true);
    assert(trace->clock_errors == 4 && !trace->count);
    pen_gate_trace_record(trace, 120, 130, 8, PEN_GATE_EVDEV, 1, false);
    pen_gate_trace_record(trace, 129, 140, 1, PEN_GATE_GESTURE, 0, true);
    assert(trace->clock_errors == 5 && trace->count == 1);
    assert(trace->records[0].source == PEN_GATE_EVDEV && !trace->records[0].allowed);
    pen_gate_trace_stop(trace, 125);
    assert(trace->clock_errors == 6);
    pen_gate_trace_start(trace, 0); assert(trace->clock_errors == 1);
    trace->idle_skips=UINT32_MAX;pen_gate_trace_idle(trace);
    assert(trace->idle_skips==UINT32_MAX && trace->clock_errors==2);
    free(trace);
    return 0;
}
