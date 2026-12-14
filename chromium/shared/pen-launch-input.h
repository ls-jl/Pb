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
 * Optional, one-minute observation. No coordinates, contact IDs or input
 * authority travel through this mapping. Counters survive Weston restarts.
 */
#ifndef PEN_LAUNCH_INPUT_H
#define PEN_LAUNCH_INPUT_H
#include <stdint.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>
#include <time.h>

enum pen_launch_counter { PEN_SEAT_READY, PEN_DISCONNECT, PEN_RAW_DOWN, PEN_RAW_UP,
    PEN_RAW_GAP, PEN_NOTIFY_DOWN, PEN_NOTIFY_UP, PEN_NOTIFY_CANCEL, PEN_EDGE_CONTACT,
    PEN_HOLE_START, PEN_HOLE_END, PEN_HOLE_CANCEL, PEN_COUNTERS };
enum pen_launch_denial { PEN_NO_DENIAL, PEN_PAGE_DENIED, PEN_SCENE_MISSING,
    PEN_SCENE_UNSUPPORTED, PEN_SCENE_BLOCKED, PEN_DRM_COVERED, PEN_DRM_UNKNOWN,
    PEN_AUTH_CHANGED, PEN_CLOCK_INVALID, PEN_LEASE_EXPIRED, PEN_WINDOW_UNKNOWN,
    PEN_WINDOW_UNFOCUSED, PEN_PANEL_VISIBLE, PEN_POWER_BLOCKED, PEN_OFFICIAL_IME };
struct pen_launch_input {
    uint64_t deadline_ns;
    uint32_t active, first_denial, last_denial, first_blocked_down, host_reason, counts[PEN_COUNTERS];
    int32_t panel_width,panel_height,drm_width,drm_height,output_rotation,touch_rotation,output_x,output_y;
};
static inline struct pen_launch_input *pen_launch_map(const char *path)
{
    int fd=open(path,O_RDWR|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
    if(fd<0)return NULL;
    struct stat st;
    void *p=MAP_FAILED;
    if(!fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_uid==geteuid() &&
        (st.st_mode&0777)==0600 && st.st_size==(off_t)sizeof(struct pen_launch_input))
        p=mmap(NULL,sizeof(struct pen_launch_input),PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);
    close(fd);
    return p==MAP_FAILED?NULL:(struct pen_launch_input *)p;
}
static inline int pen_launch_active(const struct pen_launch_input *p,uint64_t ns)
{
    return p && ns && __atomic_load_n(&p->active,__ATOMIC_ACQUIRE)==1 &&
        ns<p->deadline_ns && p->deadline_ns-ns<=60000000000ULL;
}
static inline void pen_launch_count(struct pen_launch_input *p,uint64_t ns,enum pen_launch_counter c)
{
    if(pen_launch_active(p,ns))__atomic_fetch_add(&p->counts[c],1,__ATOMIC_RELAXED);
}
static inline void pen_launch_deny(struct pen_launch_input *p,uint64_t ns,enum pen_launch_denial why)
{
    if(!pen_launch_active(p,ns) || !why)return;
    uint32_t none=PEN_NO_DENIAL;
    __atomic_compare_exchange_n(&p->first_denial,&none,(uint32_t)why,0,__ATOMIC_RELAXED,__ATOMIC_RELAXED);
    __atomic_store_n(&p->last_denial,(uint32_t)why,__ATOMIC_RELAXED);
}
#endif
