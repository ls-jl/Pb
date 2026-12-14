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
 * Host -> configured Weston seat only. Never use this lease for media capture.
 */
#ifndef PEN_TOUCH_LEASE_H
#define PEN_TOUCH_LEASE_H
#include <stdbool.h>
#include <stdint.h>
#include <string.h>

#define PEN_TOUCH_LEASE_NS 300000000ULL
enum pen_focus_reason {
    PEN_FOCUS_HIDDEN=2, PEN_FOCUS_IME=3, PEN_FOCUS_PANEL=4,
    PEN_FOCUS_CLEAR=11, PEN_FOCUS_PANEL_UNKNOWN=13, PEN_FOCUS_UNKNOWN,
    PEN_FOCUS_LOST, PEN_FOCUS_POWER
};
struct pen_touch_lease {
    char session[32];
    uint32_t page, sequence, reason, version;
    uint64_t observed_ns, grant_ns;
};
static inline unsigned pen_focus_reason_for(bool visible, bool ime, int focus, int panel, bool power_blocked)
{
    if (ime) return PEN_FOCUS_IME;
    if (!visible) return PEN_FOCUS_HIDDEN;
    if (power_blocked) return PEN_FOCUS_POWER;
    if (panel == 1) return PEN_FOCUS_PANEL;
    if (focus != 1) return focus == 0 ? PEN_FOCUS_LOST : PEN_FOCUS_UNKNOWN;
    return panel == 0 ? PEN_FOCUS_CLEAR : PEN_FOCUS_PANEL_UNKNOWN;
}
static inline bool pen_focus_granted(unsigned reason)
{ return reason == PEN_FOCUS_CLEAR || reason == PEN_FOCUS_PANEL_UNKNOWN; }
static inline bool pen_touch_fresh(uint64_t then, uint64_t now)
{ return then && now >= then && now - then < PEN_TOUCH_LEASE_NS; }
static inline bool pen_touch_newer(const struct pen_touch_lease *old, uint32_t page, uint32_t seq)
{
    return page && seq && (page > old->page || (page == old->page && seq > old->sequence));
}
static inline bool pen_touch_issue(struct pen_touch_lease *last, const char *session,
    uint32_t page, uint32_t seq, unsigned reason, uint64_t now)
{
    if (!now || strlen(session)!=32 || now < last->observed_ns || !pen_touch_newer(last,page,seq)) return false;
    if (!pen_focus_granted(reason)) last->grant_ns=0;
    else if (last->page!=page || !last->grant_ns || !pen_touch_fresh(last->observed_ns,now)) last->grant_ns=now;
    memcpy(last->session,session,32);
    last->version=1; last->page=page; last->sequence=seq;
    last->reason=reason; last->observed_ns=now;
    return true;
}
static inline bool pen_touch_accept(const struct pen_touch_lease *lease, const struct pen_touch_lease *last,
    const char *session, uint64_t now)
{
    return session && strlen(session)==32 && !memcmp(lease->session,session,32) &&
        lease->version==1 && lease->page && lease->sequence && pen_touch_fresh(lease->observed_ns,now) &&
        lease->observed_ns>=last->observed_ns && (pen_touch_newer(last,lease->page,lease->sequence) ||
        !memcmp(last,lease,sizeof(*lease)));
}
#endif
