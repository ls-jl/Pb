/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_CAPTURE_H
#define PEN_CAPTURE_H
#include <stdint.h>
#define PEN_CAPTURE_MAGIC 0x50454e43u
enum pen_capture_op { PEN_CAPTURE_HOLD = 1, PEN_CAPTURE_RELEASE = 2, PEN_CAPTURE_STATS = 3,
    PEN_CAPTURE_TRACE_START = 4, PEN_CAPTURE_TRACE_STOP = 5, PEN_CAPTURE_TRACE_READ = 6 };
struct pen_capture_message {
    uint32_t magic, version, op, error, serial, plane, fb;
    uint32_t width, height, pitch, offset, format;
};
_Static_assert(sizeof(struct pen_capture_message) == 48, "Capture protocol layout changed");
#define PEN_FRAME_INTERVALS 128
struct pen_frame_stats {
    uint32_t magic, version, op, error;
    uint64_t sampled_ns, commits, last_ns, commit_total_ns, commit_max_ns, clock_errors;
    uint32_t interval_count, clock_ticks;
    uint64_t intervals_ns[PEN_FRAME_INTERVALS];
};
_Static_assert(sizeof(struct pen_frame_stats) == 1096, "Frame stats protocol layout changed");
#define PEN_TRACE_RECORDS 1024
#define PEN_TRACE_CHUNK 64
struct pen_frame_timing {
    uint64_t serial, client_serial, client_ns, repaint_ns, render_done_ns;
    uint64_t fence_armed_ns, fence_ready_ns, atomic_begin_ns, atomic_done_ns, finish_ns, target_ns;
};
_Static_assert(sizeof(struct pen_frame_timing) == 88, "Trace record layout changed");
struct pen_trace_chunk {
    uint32_t magic, version, op, error;
    uint32_t count, total, overwritten, incomplete;
    uint32_t gpu, first_serial;
    uint64_t started_ns, stopped_ns, clock_errors;
    struct pen_frame_timing records[PEN_TRACE_CHUNK];
};
_Static_assert(sizeof(struct pen_trace_chunk) == 5696, "Trace chunk layout changed");
#endif
