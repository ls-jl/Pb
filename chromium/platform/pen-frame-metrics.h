/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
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
