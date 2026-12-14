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
#ifndef PEN_TOUCH_IDS_H
#define PEN_TOUCH_IDS_H
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

/* Internal contact generations remain unique. Aura's MotionEvent/velocity
 * tracker requires pointer IDs <= 31; the Pen clock reserves zero. Do not
 * recycle an UP's wire ID within the same source report. This also separates
 * queued/replayed UP and replacement DOWN lifetimes. The pinned Chromium path
 * dispatches touch immediately; enabling client frame batching is a separate
 * protocol qualification, not something this mapping assumes. */
#define PEN_TOUCH_WIRE_IDS 31
struct pen_touch_ids {
    int contacts[PEN_TOUCH_WIRE_IDS];
    uint32_t retired;
    bool failed;
};
static inline void pen_touch_ids_cancel(struct pen_touch_ids *ids)
{ memset(ids, 0, sizeof(*ids)); }
static inline void pen_touch_ids_frame(struct pen_touch_ids *ids)
{ ids->retired = 0; }
static inline int pen_touch_ids_find(const struct pen_touch_ids *ids, int contact)
{
    if (contact > 0)
        for (int i = 0; i < PEN_TOUCH_WIRE_IDS; ++i)
            if (ids->contacts[i] == contact) return i;
    return -1;
}
static inline int pen_touch_ids_invalid(struct pen_touch_ids *ids)
{ ids->failed = true; return -1; }
/* -1: cancel once; zero: already failed, suppress until explicit cancellation. */
static inline int pen_touch_ids_down(struct pen_touch_ids *ids, int contact)
{
    if (ids->failed) return 0;
    if (contact <= 0 || pen_touch_ids_find(ids, contact) >= 0)
        return pen_touch_ids_invalid(ids);
    for (int i = 0; i < PEN_TOUCH_WIRE_IDS; ++i)
        if (!ids->contacts[i] && !(ids->retired & (UINT32_C(1) << i))) {
            ids->contacts[i] = contact; return i + 1;
        }
    return pen_touch_ids_invalid(ids);
}
static inline int pen_touch_ids_point(struct pen_touch_ids *ids, int contact, bool up)
{
    if (ids->failed) return 0;
    const int i = pen_touch_ids_find(ids, contact);
    if (i < 0) return pen_touch_ids_invalid(ids);
    if (up) { ids->contacts[i] = 0; ids->retired |= UINT32_C(1) << i; }
    return i + 1;
}
#endif
