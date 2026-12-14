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
#ifndef PEN_FRAME_TRACE_H
#define PEN_FRAME_TRACE_H
#include "pen-capture.h"
#include <stdbool.h>
#include <string.h>

struct weston_compositor;
struct weston_surface;
struct weston_view;
#define PEN_FRAME_TRACE_API "pen_frame_trace_v2"
struct pen_frame_trace_api {
    void (*client_commit)(struct weston_compositor *, int32_t width, int32_t height);
    void (*source_commit)(struct weston_compositor *, struct weston_surface *, struct weston_view *);
};

struct pen_frame_trace {
    bool active, gpu;
    uint32_t count, next, overwritten, incomplete, source_samples, scene_samples;
    uint32_t source_sample_mask, scene_sample_mask;
    uint64_t started_ns, stopped_ns, clock_errors, serial, client_serial, client_ns;
    struct pen_frame_timing pending, records[PEN_TRACE_RECORDS];
};

static inline bool pen_trace_sample_phase(const struct pen_frame_trace *t, uint64_t now,
                                         uint32_t mask, unsigned *phase)
{
    if (!t || !t->active || !now || !phase || now < t->started_ns) return false;
    uint64_t elapsed = now - t->started_ns;
    *phase = elapsed >= UINT64_C(8000000000) ? 2 : elapsed >= UINT64_C(5000000000) ? 1 : 0;
    return !(mask & (1u << *phase));
}

static inline struct pen_frame_timing *pen_trace_current(struct pen_frame_trace *t)
{
    return t && t->active && t->pending.serial ? &t->pending : NULL;
}

static inline bool pen_trace_target(uint64_t target, uint64_t native_now,
                                   uint64_t before, uint64_t after, uint64_t *translated)
{
    *translated = 0;
    if (!native_now || !before || after < before || after - before > 1000000u) return false;
    if (!target) return true;
    uint64_t middle = before + (after - before) / 2;
    if (target >= native_now) {
        if (target - native_now > UINT64_MAX - middle) return false;
        *translated = middle + (target - native_now);
    } else {
        if (native_now - target >= middle) return false;
        *translated = middle - (native_now - target);
    }
    return true;
}

static inline void pen_trace_start(struct pen_frame_trace *t, uint64_t now, bool gpu)
{
    memset(t, 0, sizeof(*t));
    t->active = true; t->started_ns = now; t->gpu = gpu;
    if (!now) ++t->clock_errors;
}
static inline void pen_trace_client(struct pen_frame_trace *t, uint64_t now)
{
    if (!t || !t->active) return;
    if (!now || now < t->started_ns || now < t->client_ns) { ++t->clock_errors; return; }
    t->client_ns = now; ++t->client_serial;
}
static inline void pen_trace_begin(struct pen_frame_trace *t, uint64_t now, uint64_t target)
{
    if (!t || !t->active) return;
    if (t->pending.serial) ++t->incomplete;
    t->pending = (struct pen_frame_timing){ .serial = ++t->serial, .client_serial = t->client_serial,
        .client_ns = t->client_ns, .repaint_ns = now, .target_ns = target };
}
static inline void pen_trace_finish(struct pen_frame_trace *t, uint64_t now)
{
    if (!t || !t->active || !t->pending.serial) return;
    struct pen_frame_timing *p = &t->pending;
    p->finish_ns = now;
    if (!p->repaint_ns || p->repaint_ns < t->started_ns ||
        (p->client_ns && p->client_ns > p->repaint_ns) ||
        p->render_done_ns < p->repaint_ns || p->fence_armed_ns < p->render_done_ns ||
        p->fence_ready_ns < p->fence_armed_ns ||
        p->atomic_begin_ns < p->fence_ready_ns || p->atomic_done_ns < p->atomic_begin_ns ||
        p->finish_ns < p->atomic_done_ns) ++t->clock_errors;
    t->records[t->next] = *p;
    t->next = (t->next + 1) % PEN_TRACE_RECORDS;
    if (t->count < PEN_TRACE_RECORDS) ++t->count;
    else ++t->overwritten;
    memset(p, 0, sizeof(*p));
}
static inline void pen_trace_stop(struct pen_frame_trace *t, uint64_t now)
{
    if (!t || !t->active) return;
    if (!now || now < t->started_ns) ++t->clock_errors;
    if (t->pending.serial) ++t->incomplete;
    memset(&t->pending, 0, sizeof(t->pending));
    t->stopped_ns = now; t->active = false;
}
static inline struct pen_trace_chunk pen_trace_snapshot(const struct pen_frame_trace *t, uint32_t after)
{
    struct pen_trace_chunk out = { .magic = PEN_CAPTURE_MAGIC, .version = 1, .op = PEN_CAPTURE_TRACE_READ,
        .total = t->count, .overwritten = t->overwritten, .incomplete = t->incomplete, .gpu = t->gpu,
        .started_ns = t->started_ns, .stopped_ns = t->stopped_ns, .clock_errors = t->clock_errors };
    uint32_t first = (t->next + PEN_TRACE_RECORDS - t->count) % PEN_TRACE_RECORDS;
    if (t->count) out.first_serial = (uint32_t)t->records[first].serial;
    for (uint32_t i = 0; i < t->count && out.count < PEN_TRACE_CHUNK; ++i) {
        const struct pen_frame_timing *row = &t->records[(first + i) % PEN_TRACE_RECORDS];
        if (row->serial > after) out.records[out.count++] = *row;
    }
    return out;
}
#endif
