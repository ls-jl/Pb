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
#include "../platform/pen-frame-trace.h"
#include <assert.h>
#include <stdlib.h>

static void frame(struct pen_frame_trace *t, uint64_t now)
{
    pen_trace_client(t, now);
    pen_trace_begin(t, now + 1, now);
    struct pen_frame_timing *p = pen_trace_current(t);
    assert(p);
    p->render_done_ns = now + 2; p->fence_armed_ns = now + 3;
    p->fence_ready_ns = now + 4; p->atomic_begin_ns = now + 5; p->atomic_done_ns = now + 6;
    pen_trace_finish(t, now + 7);
}
int main(void)
{
    uint64_t target;
    assert(pen_trace_target(10000020,10000000,20000000,20000010,&target) && target==20000025);
    assert(pen_trace_target(9999980,10000000,20000000,20000010,&target) && target==19999985);
    assert(pen_trace_target(0,10000000,20000000,20000010,&target) && !target);
    assert(!pen_trace_target(10,0,20,30,&target));
    assert(!pen_trace_target(10,10,30,20,&target));
    assert(!pen_trace_target(10,10,20,2000020,&target));
    assert(!pen_trace_target(UINT64_MAX,1,20,30,&target));
    struct pen_frame_trace *t = calloc(1, sizeof(*t));
    assert(t && !pen_trace_current(t));
    pen_trace_client(t, 100); pen_trace_begin(t, 101, 100); pen_trace_finish(t, 110);
    assert(!t->count && !t->serial);
    pen_trace_start(t, 100, true);
    unsigned phase;
    assert(!pen_trace_sample_phase(NULL, 100, 0, &phase));
    assert(!pen_trace_sample_phase(t, 99, 0, &phase));
    assert(!pen_trace_sample_phase(t, 100, 0, NULL));
    assert(pen_trace_sample_phase(t, 100, 0, &phase) && phase == 0);
    assert(!pen_trace_sample_phase(t, 101, 1, &phase));
    assert(pen_trace_sample_phase(t, UINT64_C(5000000099), 0, &phase) && phase == 0);
    assert(pen_trace_sample_phase(t, UINT64_C(5000000100), 1, &phase) && phase == 1);
    assert(!pen_trace_sample_phase(t, UINT64_C(7999999999), 3, &phase));
    assert(pen_trace_sample_phase(t, UINT64_C(8000000100), 3, &phase) && phase == 2);
    assert(!pen_trace_sample_phase(t, UINT64_MAX, 7, &phase));
    assert(pen_trace_sample_phase(t, UINT64_MAX, 0, &phase) && phase == 2); /* No catch-up samples. */
    for (uint64_t i = 0; i < PEN_TRACE_RECORDS + 20; ++i) frame(t, 1000 + i * 30);
    pen_trace_stop(t, 100000);
    assert(t->count == PEN_TRACE_RECORDS && t->overwritten == 20 && !t->clock_errors && !t->incomplete);
    uint32_t cursor = 0, seen = 0;
    while (seen < PEN_TRACE_RECORDS) {
        struct pen_trace_chunk out = pen_trace_snapshot(t, cursor);
        assert(out.count == PEN_TRACE_CHUNK && out.first_serial == 21 && out.overwritten == 20);
        assert(out.gpu && out.started_ns == 100 && out.stopped_ns == 100000);
        for (uint32_t i = 0; i < out.count; ++i) {
            assert(out.records[i].serial == 21 + seen++);
            cursor = (uint32_t)out.records[i].serial;
        }
    }
    assert(!pen_trace_snapshot(t, cursor).count);
    pen_trace_start(t, 100, false);
    frame(t, 200);
    pen_trace_begin(t, 300, 290);
    uint64_t original_client = t->pending.client_serial;
    pen_trace_client(t, 301);
    assert(t->pending.client_serial == original_client); /* Freeze the selected commit. */
    pen_trace_stop(t, 310);
    assert(t->count == 1 && t->incomplete == 1 && !pen_trace_current(t));
    pen_trace_client(t, 400); pen_trace_begin(t, 401, 400); pen_trace_finish(t, 410);
    assert(t->count == 1 && t->serial == 2 && t->stopped_ns == 310);
    pen_trace_stop(t, 500); assert(t->stopped_ns == 310);
    pen_trace_start(t, 100, false);
    pen_trace_client(t, 99); assert(t->clock_errors == 1 && !t->client_serial);
    pen_trace_begin(t, 200, 199);
    pen_trace_finish(t, 201); /* Missing render/fence/commit stages are not valid timing. */
    assert(t->clock_errors == 2 && t->count == 1);
    pen_trace_begin(t, 300, 299); pen_trace_begin(t, 301, 300);
    assert(t->incomplete == 1);
    pen_trace_stop(t, 302); assert(t->incomplete == 2);
    free(t);
    return 0;
}
