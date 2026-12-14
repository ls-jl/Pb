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
#include "../platform/pen-admission.h"
#include "../platform/pen-gesture.h"
#include <assert.h>
#include <inttypes.h>
#include <stdio.h>
#include <string.h>

#define BASE INT64_C(1000000)
#define BURSTS 64
#define CAPACITY 1024

struct event {
    enum pen_touch_event kind;
    int id;
    double x, y;
    int64_t source, stamp, callback;
};
struct fixture {
    struct pen_gesture *gesture;
    struct pen_admission *admission;
    struct event expected[CAPACITY], actual[CAPACITY];
    unsigned expected_count, actual_count, toggles, cancels, held;
    bool live[CAPACITY], use_admission, enabled, record_input;
    int64_t now;
};

static struct timespec stamp(int64_t us)
{
    return (struct timespec){us / 1000000, us % 1000000 * 1000};
}

static int64_t micros(const struct timespec *time)
{
    return (int64_t)time->tv_sec * 1000000 + time->tv_nsec / 1000;
}

static void receive(void *data, enum pen_touch_event kind, int id,
                    double x, double y, const struct timespec *time)
{
    struct fixture *f = data;
    if (kind == PEN_TOUCH_FRAME)
        return;
    if (kind == PEN_TOUCH_CANCEL) {
        ++f->cancels;
        memset(f->live, 0, sizeof(f->live));
        f->held = 0;
        return;
    }
    assert(id > 0 && id < CAPACITY && f->actual_count < CAPACITY);
    if (kind == PEN_TOUCH_DOWN) {
        assert(!f->live[id]);
        f->live[id] = true;
        ++f->held;
    } else {
        assert(f->live[id]);
        if (kind == PEN_TOUCH_UP) {
            f->live[id] = false;
            --f->held;
        }
    }
    struct event event = {kind, id, x, y, 0, micros(time), f->now};
    if (f->actual_count) {
        const struct event *last = &f->actual[f->actual_count - 1];
        assert(event.stamp >= last->stamp && event.callback >= last->callback);
    }
    f->actual[f->actual_count++] = event;
}

static void toggle(void *data, const struct timespec *time)
{
    struct fixture *f = data;
    assert(micros(time) <= f->now && !f->held);
    ++f->toggles;
}

static void admitted(void *data, enum pen_touch_event kind, int id,
                     double x, double y, const struct timespec *source,
                     const struct timespec *delivery)
{
    struct fixture *f = data;
    pen_gesture_feed_at(f->gesture, kind, id, x, y, source, delivery, f->enabled);
}

static void init(struct fixture *f, bool admission, bool enabled)
{
    memset(f, 0, sizeof(*f));
    f->use_admission = admission;
    f->enabled = enabled;
    f->record_input = true;
    f->now = BASE;
    f->gesture = pen_gesture_create(receive, toggle, f);
    f->admission = pen_admission_create(admitted, f);
    assert(f->gesture && f->admission);
}

static void destroy(struct fixture *f)
{
    pen_admission_destroy(f->admission);
    pen_gesture_destroy(f->gesture);
}

static void tick(struct fixture *f, int64_t now, bool allowed)
{
    f->now = now;
    pen_admission_tick(f->admission, now, allowed);
    int64_t oldest = pen_admission_oldest_us(f->admission);
    pen_gesture_tick_at(f->gesture, oldest ? oldest : now, now, f->enabled);
}

static void send(struct fixture *f, enum pen_touch_event kind, int id,
                 double x, double y)
{
    struct timespec time = stamp(f->now);
    if (f->record_input && kind != PEN_TOUCH_FRAME) {
        assert(f->expected_count < CAPACITY);
        f->expected[f->expected_count++] =
            (struct event){kind, id, x, y, f->now, 0, 0};
    }
    if (f->use_admission)
        assert(pen_admission_push(f->admission, kind, id, x, y, &time));
    else
        pen_gesture_feed(f->gesture, kind, id, x, y, &time, f->enabled);
}

static void frame(struct fixture *f)
{
    send(f, PEN_TOUCH_FRAME, 0, 0, 0);
}

static void ordinary(struct fixture *f, int64_t elapsed, int64_t start, int first_id)
{
    int64_t offset = elapsed - start;
    if (offset < 0 || offset >= BURSTS * 20000)
        return;
    int id = first_id + (int)(offset / 20000);
    switch (offset % 20000) {
    case 0: send(f, PEN_TOUCH_DOWN, id, 100, 100); frame(f); break;
    case 5000: send(f, PEN_TOUCH_MOVE, id, 104, 100); frame(f); break;
    case 10000: send(f, PEN_TOUCH_UP, id, 104, 100); frame(f); break;
    }
}

static void verify_order(struct fixture *f)
{
    assert(!f->held && !f->toggles && !f->cancels);
    assert(f->actual_count == f->expected_count);
    assert(!pen_admission_count(f->admission));
    for (unsigned i = 0; i < f->actual_count; ++i) {
        const struct event *got = &f->actual[i], *want = &f->expected[i];
        assert(got->kind == want->kind && got->id == want->id);
        assert(got->x == want->x && got->y == want->y);
        assert(got->callback >= want->source && got->stamp <= got->callback);
        if (got->kind == PEN_TOUCH_DOWN && i + 2 < f->actual_count
            && f->actual[i + 1].kind == PEN_TOUCH_MOVE
            && f->actual[i + 2].kind == PEN_TOUCH_UP
            && f->actual[i + 2].id == got->id) {
            for (unsigned j = 1; j <= 2; ++j)
                assert(f->actual[i + j].callback - got->callback
                    == f->expected[i + j].source - want->source);
        }
    }
}

static int short_drags(void)
{
    const int64_t durations[] = {10000, 60000, 158000, 160000, 200000};
    const double distances[] = {4, 28, 29, 60};
    unsigned cases = 0;
    for (unsigned mode = 0; mode < 3; ++mode) {
        for (unsigned d = 0; d < sizeof(durations) / sizeof(durations[0]); ++d) {
            for (unsigned x = 0; x < sizeof(distances) / sizeof(distances[0]); ++x) {
                struct fixture f;
                init(&f, mode == 2, mode != 1);
                for (int64_t elapsed = 0; elapsed <= durations[d] + 200000; elapsed += 1000) {
                    tick(&f, BASE + elapsed, true);
                    if (!elapsed) {
                        send(&f, PEN_TOUCH_DOWN, 1, 100, 100);
                        frame(&f);
                    } else if (elapsed == durations[d] / 2) {
                        send(&f, PEN_TOUCH_MOVE, 1, 100 + distances[x], 100);
                        frame(&f);
                    } else if (elapsed == durations[d]) {
                        send(&f, PEN_TOUCH_UP, 1, 100 + distances[x], 100);
                        frame(&f);
                    }
                    tick(&f, f.now, true);
                }
                verify_order(&f);
                assert(f.actual_count == 3);
                for (unsigned i = 0; i < f.actual_count; ++i)
                    assert(f.actual[i].callback == f.expected[i].source
                        && f.actual[i].stamp == f.expected[i].source);
                destroy(&f);
                ++cases;
            }
        }
    }
    printf("short_drag_cases=%u callback_lag_us=0 move_px=4,28,29,60 duration_us=10000..200000\n", cases);
    return 0;
}

/* Current intentional pacing: admission uses started+(source-origin), and
 * gesture replay uses replay_start+(source-replay_origin), including new frames
 * appended while replay is pending. With this synthetic 50ms seed and 10ms idle
 * gaps, all 64 contacts retain the same offset until the queue drains. Check
 * exact pacing, not a proposed catch-up policy. This fixture's punctual 1ms
 * clock does not model hardware, event-loop cost, Aura slop or first scroll. */
static int burst_test(bool admission, bool seed_delay, bool enabled)
{
    struct fixture f;
    init(&f, admission, enabled);
    int first_id = admission || !seed_delay ? 1 : 3;
    int64_t start = admission && seed_delay ? 0 : 80000;
    for (int64_t elapsed = 0; elapsed <= 1500000; elapsed += 1000) {
        bool allowed = !seed_delay || !admission || elapsed >= 50000;
        tick(&f, BASE + elapsed, allowed);
        if (!admission && seed_delay) {
            if (elapsed == 0) {
                send(&f, PEN_TOUCH_DOWN, 1, 300, 120);
                send(&f, PEN_TOUCH_DOWN, 2, 360, 120);
                frame(&f);
            } else if (elapsed == 50000) {
                send(&f, PEN_TOUCH_MOVE, 1, 350, 120);
                frame(&f);
            } else if (elapsed == 60000) {
                send(&f, PEN_TOUCH_UP, 1, 350, 120);
                send(&f, PEN_TOUCH_UP, 2, 360, 120);
                frame(&f);
            }
        }
        if (admission && seed_delay && elapsed >= 50000 && elapsed < BURSTS * 20000) {
            struct timespec time = stamp(f.now);
            /* The production routing predicate also requires queueing here;
             * this is not an artifact of unconditionally pushing live input. */
            assert(pen_admission_needs_queue(f.admission, &time));
        }
        ordinary(&f, elapsed, start, first_id);
        tick(&f, BASE + elapsed, allowed);
    }
    verify_order(&f);
    assert(f.actual_count == BURSTS * 3u + (first_id == 3 ? 5u : 0u));
    if (first_id == 3) {
        assert(f.actual[0].callback == BASE + 50000);
        assert(f.actual[2].callback == BASE + 100000);
        assert(f.actual[3].callback == BASE + 110000);
    }
    int64_t expected_lag = seed_delay ? 50000 : 0;
    int64_t max_lag = 0;
    for (unsigned i = first_id == 3 ? 5u : 0u; i < f.actual_count; ++i) {
        int64_t lag = f.actual[i].callback - f.expected[i].source;
        if (lag > max_lag)
            max_lag = lag;
        assert(lag == expected_lag);
        assert(f.actual[i].stamp == f.expected[i].source + expected_lag);
    }
    unsigned last = f.actual_count - 1;
    int64_t tail_lag = f.actual[last].callback - f.expected[last].source;
    assert(max_lag == expected_lag && tail_lag == expected_lag);
    printf("events=%u expected_callback_lag_us=%" PRId64
           " max_callback_lag_us=%" PRId64 " tail_callback_lag_us=%" PRId64
           " tail_source_us=%" PRId64 " tail_callback_us=%" PRId64
           " ordered=1 balanced=1\n", f.actual_count, expected_lag, max_lag, tail_lag,
           f.expected[last].source, f.actual[last].callback);
    /* With the replay queue drained, an isolated ordinary short drag is live. */
    unsigned before = f.actual_count;
    for (int64_t elapsed = 0; elapsed <= 10000; elapsed += 5000) {
        tick(&f, BASE + 1600000 + elapsed, true);
        ordinary(&f, elapsed, 0, first_id + BURSTS);
        tick(&f, f.now, true);
    }
    verify_order(&f);
    assert(f.actual_count == before + 3);
    for (unsigned i = before; i < f.actual_count; ++i)
        assert(f.actual[i].callback == f.expected[i].source
            && f.actual[i].stamp == f.expected[i].source);
    destroy(&f);
    return 0;
}

static int triple_test(bool staggered, bool admission)
{
    struct fixture f;
    init(&f, admission, true);
    f.record_input = false;
    for (int64_t elapsed = 0; elapsed <= 1410000; elapsed += 1000) {
        bool allowed = !admission || elapsed >= 50000;
        tick(&f, BASE + elapsed, allowed);
        for (int tap = 0; tap < 3; ++tap) {
            int64_t start = tap * 400000;
            int first = tap * 2 + 1;
            if (elapsed == start) {
                send(&f, PEN_TOUCH_DOWN, first, 300, 120);
                if (!staggered)
                    send(&f, PEN_TOUCH_DOWN, first + 1, 360, 120);
                frame(&f);
            }
            if (staggered && elapsed == start + 40000) {
                send(&f, PEN_TOUCH_DOWN, first + 1, 360, 120);
                frame(&f);
            }
            if (elapsed == start + 100000) {
                send(&f, PEN_TOUCH_UP, first, 300, 120);
                send(&f, PEN_TOUCH_UP, first + 1, 360, 120);
                frame(&f);
            }
        }
        tick(&f, f.now, allowed);
        if (elapsed < 1400000)
            assert(!f.toggles);
    }
    assert(f.toggles == 1 && !f.held && !pen_admission_count(f.admission));
    assert(f.actual_count == (staggered ? 1u : 0u));
    assert(f.cancels == (staggered ? 1u : 0u));
    puts("double-finger-triple-tap=1 quiet_us=500000 speculative_cancel_balanced=1");
    destroy(&f);
    return 0;
}

int main(int argc, char **argv)
{
    assert(argc == 2);
    if (!strcmp(argv[1], "short-drags")) return short_drags();
    if (!strcmp(argv[1], "ordinary")) return burst_test(false, false, true);
    if (!strcmp(argv[1], "ordinary-disabled")) return burst_test(false, false, false);
    if (!strcmp(argv[1], "admission-live")) return burst_test(true, false, true);
    if (!strcmp(argv[1], "admission-retained-offset")) return burst_test(true, true, true);
    if (!strcmp(argv[1], "failed-pair-retained-offset")) return burst_test(false, true, true);
    if (!strcmp(argv[1], "triple")) return triple_test(false, false);
    if (!strcmp(argv[1], "triple-staggered")) return triple_test(true, false);
    if (!strcmp(argv[1], "triple-admitted")) return triple_test(false, true);
    if (!strcmp(argv[1], "triple-staggered-admitted")) return triple_test(true, true);
    return 2;
}
