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
#ifndef PEN_PRESENTATION_H
#define PEN_PRESENTATION_H
#include <stdbool.h>
#include <stdint.h>
#include <xf86drmMode.h>

enum pen_presentation_source { PEN_PRESENTATION_ERROR = -1, PEN_PRESENTATION_SOFTWARE, PEN_PRESENTATION_DRM };

struct pen_presentation_clock {
    uint64_t reported_ns, kernel_ns, sequence;
    uint64_t hardware_frames, software_frames, invalid_samples, old_samples, query_errors;
    bool kernel_seen;
};

/* A scheduling preference, not a modeset or proof of physical presentation. */
static inline int32_t pen_active_refresh_millihz(const drmModeModeInfo *mode)
{
    if (mode->clock && mode->htotal && mode->vtotal) {
        uint64_t numerator = (uint64_t)mode->clock * 1000000u;
        uint64_t denominator = (uint64_t)mode->htotal * mode->vtotal;
        if (mode->flags & DRM_MODE_FLAG_INTERLACE) numerator *= 2;
        if (mode->flags & DRM_MODE_FLAG_DBLSCAN) denominator *= 2;
        if (mode->vscan > 1) denominator *= mode->vscan;
        uint64_t rate = (numerator + denominator / 2) / denominator;
        if (rate >= 1000 && rate <= 1000000) return (int32_t)rate;
    }
    return mode->vrefresh >= 1 && mode->vrefresh <= 1000 ? (int32_t)mode->vrefresh * 1000 : 0;
}

static inline bool pen_refresh_60_supported(int32_t refresh)
{
    return refresh >= 58000 && refresh <= 62000;
}

static inline int32_t pen_mode_refresh_millihz(const drmModeModeInfo *mode)
{
    int32_t active = pen_active_refresh_millihz(mode);
    return active ? active : 60000;
}

/* Caller guarantees kernel timestamps and now use CLOCK_MONOTONIC. Without
 * that capability, queried is false and now stays in the compositor's clock.
 * A failed query never changes the framebuffer's commit/release ownership. */
static inline enum pen_presentation_source pen_presentation_select(
    struct pen_presentation_clock *clock, bool queried, uint64_t sequence,
    uint64_t timestamp, uint64_t now, uint64_t max_age, uint64_t not_before, uint64_t *selected)
{
    *selected = 0;
    if (!now || now < clock->reported_ns) return PEN_PRESENTATION_ERROR;
    bool valid = queried && timestamp && timestamp <= now && now - timestamp <= max_age;
    if (valid && clock->kernel_seen) {
        valid = sequence >= clock->sequence && timestamp >= clock->kernel_ns &&
            ((sequence == clock->sequence) == (timestamp == clock->kernel_ns));
    }
    if (queried && !valid) ++clock->invalid_samples;
    if (valid) {
        clock->kernel_seen = true; clock->sequence = sequence; clock->kernel_ns = timestamp;
        if (timestamp >= clock->reported_ns && timestamp >= not_before) {
            clock->reported_ns = *selected = timestamp;
            ++clock->hardware_frames;
            return PEN_PRESENTATION_DRM;
        }
        ++clock->old_samples;
    }
    clock->reported_ns = *selected = now;
    ++clock->software_frames;
    return PEN_PRESENTATION_SOFTWARE;
}
#endif
