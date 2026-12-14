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
#define main pen_kms_event_probe_main
#include "../../tools/diagnostics/pen_kms_event_probe.c"
#undef main
#include <assert.h>

static struct flip pending(int fd)
{
    return (struct flip){ .fd = fd, .crtc = 50, .began = monotonic_ns() - 10000000u };
}
static void callback(struct flip *flip, int fd, unsigned crtc, uint64_t timestamp)
{
    flip_complete(fd, 12, timestamp / 1000000000u,
        timestamp % 1000000000u / 1000u, crtc, flip);
}
int main(void)
{
    int parsed;
    assert(number("120", 3, 120, &parsed) && parsed == 120);
    const char *bad[] = {"", "0", "121", "-1", "3x", "999999999999999999999999999"};
    for (size_t i = 0; i < sizeof(bad)/sizeof(bad[0]); ++i)
        assert(!number(bad[i], 3, 120, &parsed));
    uint64_t now = monotonic_ns();
    struct flip flip = pending(7);
    callback(&flip, 7, 50, now);
    assert(flip.done && flip.valid && flip.sequence == 12);
    callback(&flip, 7, 50, now);
    assert(!flip.valid);
    for (int fault = 0; fault < 5; ++fault) {
        flip = pending(7);
        callback(&flip, fault == 0 ? 8 : 7, fault == 1 ? 51 : 50,
            fault == 2 ? now + 1000000000u : fault == 3 ? flip.began - 1000000u : now);
        if (fault == 4) {
            flip = pending(7);
            flip_complete(7, 12, now / 1000000000u, 1000000, 50, &flip);
        }
        assert(flip.done && !flip.valid);
    }
    int fds[2]; assert(!pipe(fds));
    flip = pending(fds[0]);
    struct drm_event_vblank event = { .base = { DRM_EVENT_FLIP_COMPLETE, sizeof(event) },
        .user_data = (uintptr_t)&flip, .tv_sec = now / 1000000000u,
        .tv_usec = now % 1000000000u / 1000u, .sequence = 99, .crtc_id = 50 };
    assert(write(fds[1], &event, sizeof(event)) == sizeof(event));
    assert(!wait_flip(&flip) && flip.done && flip.valid && flip.sequence == 99);
    close(fds[1]);
    flip = pending(fds[0]);
    assert(wait_flip(&flip) < 0 && errno == EIO && !flip.done);
    flip.began = monotonic_ns() - 2100000000u;
    assert(wait_flip(&flip) < 0 && errno == ETIMEDOUT && !flip.done);
    interrupted = 1;
    flip = pending(fds[0]);
    assert(wait_flip(&flip) < 0 && errno == EINTR && !flip.done);
    close(fds[0]);
    puts("KMS event probe: real libdrm dispatch, callback ownership, time, HUP and cancellation passed");
    return 0;
}
