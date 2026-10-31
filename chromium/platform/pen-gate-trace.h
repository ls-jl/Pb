/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_GATE_TRACE_H
#define PEN_GATE_TRACE_H
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
#include "pen-alpha-trace.h"

#define PEN_GATE_TRACE_CAPACITY 512
enum pen_gate_source { PEN_GATE_TIMER = 1, PEN_GATE_EVDEV = 2, PEN_GATE_GESTURE = 3, PEN_GATE_COMPLETION = 4 };
struct pen_gate_timing {
    uint64_t begin_ns, end_ns, visibility_ns;
    uint32_t source, state, allowed;
};
struct pen_gate_trace {
    bool active;
    uint32_t count, dropped, clock_errors, idle_skips;
    uint64_t started_ns, stopped_ns;
    struct pen_gate_timing records[PEN_GATE_TRACE_CAPACITY];
    struct pen_alpha_trace alpha;
};
static inline void pen_gate_trace_start(struct pen_gate_trace *trace, uint64_t now)
{
    memset(trace, 0, sizeof(*trace));
    trace->active = true; trace->started_ns = now;
    trace->alpha.started_ns=now;
    if (!now) ++trace->clock_errors;
}
static inline void pen_gate_trace_record(struct pen_gate_trace *trace, uint64_t begin, uint64_t end,
    uint64_t visibility, enum pen_gate_source source, uint32_t state, bool allowed)
{
    if (!trace || !trace->active) return;
    if (!begin || begin < trace->started_ns || end < begin || visibility > end - begin ||
        (trace->count && begin < trace->records[trace->count-1].end_ns) ||
        source < PEN_GATE_TIMER || source > PEN_GATE_COMPLETION) { ++trace->clock_errors; return; }
    if (trace->count == PEN_GATE_TRACE_CAPACITY) { ++trace->dropped; return; }
    trace->records[trace->count++] = (struct pen_gate_timing){begin, end, visibility, source, state, allowed};
}
static inline void pen_gate_trace_stop(struct pen_gate_trace *trace, uint64_t now)
{
    if (!trace || !trace->active) return;
    if (!now || now < trace->started_ns ||
        (trace->count && now < trace->records[trace->count-1].end_ns)) ++trace->clock_errors;
    trace->stopped_ns = now; trace->active = false;
    trace->alpha.stopped_ns=now;
}
static inline void pen_gate_trace_idle(struct pen_gate_trace *trace)
{
    if (!trace || !trace->active) return;
    if (trace->idle_skips == UINT32_MAX) ++trace->clock_errors;
    else ++trace->idle_skips;
}
#endif
