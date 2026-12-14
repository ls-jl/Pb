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
/*
 * Versioned, little-endian browser evidence. No native struct layout on disk.
 */
#ifndef PEN_RENDERER_STATE_H
#define PEN_RENDERER_STATE_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <string.h>

/* Fixed-size C ABI: encode/decode validate the complete 96-byte span first.
 * Keep the C++11 MiniApp and C consumers free of Chromium-only span types. */
#if defined(__clang__)
#pragma clang unsafe_buffer_usage begin
#endif

#define PEN_RENDERER_WIRE_SIZE 96u
enum pen_renderer_kind {
    PEN_RENDERER_PENDING = 0, PEN_RENDERER_GPU, PEN_RENDERER_MALI,
    PEN_RENDERER_CPU_OFF, PEN_RENDERER_CPU_FALLBACK,
    PEN_RENDERER_CPU_UNAVAILABLE, PEN_RENDERER_UNKNOWN
};
enum pen_renderer_flag {
    PEN_RENDERER_DISABLED = 1u, PEN_RENDERER_ESSENTIAL = 2u,
    PEN_RENDERER_HARDWARE = 4u, PEN_RENDERER_FEATURE_KNOWN = 8u,
    PEN_RENDERER_COMPOSITING = 16u, PEN_RENDERER_DRIVER_KNOWN = 32u,
    PEN_RENDERER_DRIVER_MALI = 64u, PEN_RENDERER_DRIVER_G52 = 128u,
    PEN_RENDERER_PRESENTED = 256u, PEN_RENDERER_CONTEXT_LOST = 512u,
    PEN_RENDERER_REASON_FALLBACK = 1024u, PEN_RENDERER_REASON_UNAVAILABLE = 2048u
};
struct pen_renderer_state {
    uint32_t kind, flags, generation, browser_pid, supervisor_pid, presentation_epoch;
    uint64_t browser_birth, supervisor_birth, sequence, observed_us;
    char session[32];
};
static inline uint32_t pen_renderer_classify(uint32_t flags)
{
    if (flags & PEN_RENDERER_DISABLED) {
        if (flags & PEN_RENDERER_REASON_FALLBACK) return PEN_RENDERER_CPU_FALLBACK;
        if (flags & PEN_RENDERER_REASON_UNAVAILABLE) return PEN_RENDERER_CPU_UNAVAILABLE;
        return PEN_RENDERER_CPU_OFF;
    }
    if ((flags & PEN_RENDERER_CONTEXT_LOST) || !(flags & PEN_RENDERER_ESSENTIAL))
        return PEN_RENDERER_PENDING;
    if (!(flags & PEN_RENDERER_HARDWARE) || !(flags & PEN_RENDERER_COMPOSITING))
        return PEN_RENDERER_CPU_FALLBACK;
    if (!(flags & PEN_RENDERER_DRIVER_KNOWN)) return PEN_RENDERER_PENDING;
    if (flags & PEN_RENDERER_DRIVER_G52) return PEN_RENDERER_GPU;
    if (flags & PEN_RENDERER_DRIVER_MALI) return PEN_RENDERER_MALI;
    return PEN_RENDERER_UNKNOWN;
}
static inline const char* pen_renderer_name(uint32_t kind)
{
    switch (kind) {
    case PEN_RENDERER_PENDING: return "busy";
    case PEN_RENDERER_GPU: return "gpu";
    case PEN_RENDERER_MALI: return "gpu-mali";
    case PEN_RENDERER_CPU_OFF: return "cpu-off";
    case PEN_RENDERER_CPU_FALLBACK: return "cpu-fallback";
    case PEN_RENDERER_CPU_UNAVAILABLE: return "cpu-unavailable";
    case PEN_RENDERER_UNKNOWN: return "renderer-unknown";
    default: return "invalid";
    }
}
static inline bool pen_renderer_valid(const struct pen_renderer_state* state)
{
    uint32_t f = state->flags;
    if ((f & ~4095u) || !(f & PEN_RENDERER_PRESENTED) || !state->generation ||
        state->browser_pid <= 1 || state->browser_pid > 2147483647u ||
        state->supervisor_pid <= 1 || state->supervisor_pid > 2147483647u ||
        state->browser_pid == state->supervisor_pid || !state->browser_birth ||
        !state->supervisor_birth || !state->presentation_epoch || !state->sequence ||
        !state->observed_us || state->kind != pen_renderer_classify(f)) return false;
    if ((f & PEN_RENDERER_DRIVER_G52) && !(f & PEN_RENDERER_DRIVER_MALI)) return false;
    if ((f & PEN_RENDERER_DRIVER_MALI) && !(f & PEN_RENDERER_DRIVER_KNOWN)) return false;
    if ((f & PEN_RENDERER_COMPOSITING) && !(f & PEN_RENDERER_FEATURE_KNOWN)) return false;
    if ((f & (PEN_RENDERER_REASON_FALLBACK | PEN_RENDERER_REASON_UNAVAILABLE)) &&
        !(f & PEN_RENDERER_DISABLED)) return false;
    if ((f & PEN_RENDERER_REASON_FALLBACK) && (f & PEN_RENDERER_REASON_UNAVAILABLE)) return false;
    for (unsigned i = 0; i < 32; ++i)
        if (!((state->session[i] >= '0' && state->session[i] <= '9') ||
              (state->session[i] >= 'a' && state->session[i] <= 'f'))) return false;
    return true;
}
static inline void pen_renderer_put(unsigned char* p, uint64_t value, unsigned bytes)
{
    for (unsigned i = 0; i < bytes; ++i) p[i] = (unsigned char)(value >> (8 * i));
}
static inline uint64_t pen_renderer_get(const unsigned char* p, unsigned bytes)
{
    uint64_t value = 0;
    for (unsigned i = 0; i < bytes; ++i) value |= (uint64_t)p[i] << (8 * i);
    return value;
}
static inline bool pen_renderer_encode(const struct pen_renderer_state* s, unsigned char* out, size_t size)
{
    if (size != PEN_RENDERER_WIRE_SIZE || !pen_renderer_valid(s)) return false;
    memset(out, 0, size);
    memcpy(out, "PNRS", 4);
    pen_renderer_put(out + 4, 1, 2); pen_renderer_put(out + 6, size, 2);
    pen_renderer_put(out + 8, s->kind, 4); pen_renderer_put(out + 12, s->flags, 4);
    pen_renderer_put(out + 16, s->generation, 4); pen_renderer_put(out + 20, s->browser_pid, 4);
    pen_renderer_put(out + 24, s->browser_birth, 8); pen_renderer_put(out + 32, s->supervisor_pid, 4);
    pen_renderer_put(out + 36, s->presentation_epoch, 4); pen_renderer_put(out + 40, s->supervisor_birth, 8);
    memcpy(out + 48, s->session, 32);
    pen_renderer_put(out + 80, s->sequence, 8); pen_renderer_put(out + 88, s->observed_us, 8);
    return true;
}
static inline bool pen_renderer_decode(const void* bytes, size_t size, struct pen_renderer_state* result)
{
    const unsigned char* p = (const unsigned char*)bytes;
    if (size != PEN_RENDERER_WIRE_SIZE || memcmp(p, "PNRS", 4) ||
        pen_renderer_get(p + 4, 2) != 1 || pen_renderer_get(p + 6, 2) != size) return false;
    struct pen_renderer_state s;
    memset(&s, 0, sizeof(s));
    s.kind = (uint32_t)pen_renderer_get(p + 8, 4); s.flags = (uint32_t)pen_renderer_get(p + 12, 4);
    s.generation = (uint32_t)pen_renderer_get(p + 16, 4); s.browser_pid = (uint32_t)pen_renderer_get(p + 20, 4);
    s.browser_birth = pen_renderer_get(p + 24, 8); s.supervisor_pid = (uint32_t)pen_renderer_get(p + 32, 4);
    s.presentation_epoch = (uint32_t)pen_renderer_get(p + 36, 4); s.supervisor_birth = pen_renderer_get(p + 40, 8);
    memcpy(s.session, p + 48, 32);
    s.sequence = pen_renderer_get(p + 80, 8); s.observed_us = pen_renderer_get(p + 88, 8);
    if (!pen_renderer_valid(&s)) return false;
    *result = s;
    return true;
}
#if defined(__clang__)
#pragma clang unsafe_buffer_usage end
#endif
#endif
