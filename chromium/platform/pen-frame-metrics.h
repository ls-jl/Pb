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
#ifndef PEN_FRAME_METRICS_H
#define PEN_FRAME_METRICS_H
#include "pen-capture.h"

struct pen_frame_metrics {
    uint64_t commits, last_ns, commit_total_ns, commit_max_ns, clock_errors;
    uint32_t next, count;
    uint64_t intervals_ns[PEN_FRAME_INTERVALS];
};

static inline void pen_frame_record(struct pen_frame_metrics *metrics, uint64_t start, uint64_t end)
{
    uint64_t interval = 0;
    ++metrics->commits;
    if (!start || end < start || end < metrics->last_ns) ++metrics->clock_errors;
    else {
        uint64_t duration = end - start;
        metrics->commit_total_ns += duration;
        if (duration > metrics->commit_max_ns) metrics->commit_max_ns = duration;
        if (metrics->last_ns) interval = end - metrics->last_ns;
        metrics->last_ns = end;
    }
    metrics->intervals_ns[metrics->next] = interval;
    metrics->next = (metrics->next + 1) % PEN_FRAME_INTERVALS;
    if (metrics->count < PEN_FRAME_INTERVALS) ++metrics->count;
}

static inline struct pen_frame_stats pen_frame_snapshot(const struct pen_frame_metrics *metrics, uint64_t now)
{
    struct pen_frame_stats reply = { .magic = PEN_CAPTURE_MAGIC, .version = 1, .op = PEN_CAPTURE_STATS,
        .sampled_ns = now, .commits = metrics->commits, .last_ns = metrics->last_ns,
        .commit_total_ns = metrics->commit_total_ns, .commit_max_ns = metrics->commit_max_ns,
        .clock_errors = metrics->clock_errors, .interval_count = metrics->count };
    uint32_t first = (metrics->next + PEN_FRAME_INTERVALS - metrics->count) % PEN_FRAME_INTERVALS;
    for (uint32_t i = 0; i < metrics->count; ++i)
        reply.intervals_ns[i] = metrics->intervals_ns[(first + i) % PEN_FRAME_INTERVALS];
    return reply;
}
#endif
