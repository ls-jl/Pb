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
 * Private full-coverage scan experiment. No DRM or input authority is granted
 * by this result; the caller must still validate the source and current scene.
 */
#ifndef PEN_ALPHA_WIRE_H
#define PEN_ALPHA_WIRE_H
#include "pen-copy-wire.h" /* Bounded SCM_RIGHTS transport only, not copy ABI. */
#define PEN_ALPHA_MAGIC 0x50415332u
#define PEN_ALPHA_VERSION 2u
#define PEN_ALPHA_CPU_UNKNOWN UINT64_MAX
#define PEN_ALPHA_MAX_BYTES (64u*1024*1024)
struct pen_alpha_request {
    uint32_t magic,version,width,height,pitch,offset,format,reserved;
    uint32_t x,y,w,h,skip_x,skip_y,skip_w,skip_h;
    uint64_t sequence;
};
struct pen_alpha_timing {
    uint64_t received_ns,mapped_ns,synced_ns,scanned_ns,ended_ns,completed_ns,cpu_ns;
};
struct pen_alpha_reply {
    uint32_t magic,version;
    uint64_t sequence;
    uint32_t covered,reserved;
    uint64_t scan_ns;
    struct pen_alpha_timing timing;
};
/* Parent-only diagnostic record, not a wire packet or authority decision. */
struct pen_alpha_observation {
    uint64_t sequence,sent_ns,observed_ns;
    struct pen_alpha_timing worker;
    bool expired;
};
_Static_assert(sizeof(struct pen_alpha_request)==72 && sizeof(struct pen_alpha_reply)==88,"Alpha ABI changed");
static inline bool pen_alpha_timing_valid(const struct pen_alpha_timing *t,uint64_t scan,uint64_t sent,uint64_t observed)
{
    return sent>=1000 && t->received_ns>=sent && t->mapped_ns>=t->received_ns &&
        t->synced_ns>=t->mapped_ns && t->scanned_ns>=t->synced_ns && t->ended_ns>=t->scanned_ns &&
        t->completed_ns>=t->ended_ns && observed>=t->completed_ns && scan==t->scanned_ns-t->synced_ns &&
        (t->cpu_ns==PEN_ALPHA_CPU_UNKNOWN || t->cpu_ns<=t->completed_ns-t->received_ns);
}
static inline bool pen_alpha_rect(uint32_t x,uint32_t y,uint32_t w,uint32_t h,uint32_t width,uint32_t height)
{return w && h && w<=width && h<=height && x<=width-w && y<=height-h;}
static inline uint64_t pen_alpha_bytes(const struct pen_alpha_request *r)
{return (uint64_t)r->offset+(uint64_t)(r->height-1)*r->pitch+(uint64_t)r->width*4;}
static inline bool pen_alpha_valid(const struct pen_alpha_request *r)
{
    return r->magic==PEN_ALPHA_MAGIC && r->version==PEN_ALPHA_VERSION && r->sequence && !r->reserved &&
        r->format==PEN_COPY_FORMAT && r->width>=16 && r->width<=4096 && r->height>=16 && r->height<=4096 &&
        r->pitch>=r->width*4 && r->pitch<=65536 && !(r->pitch%4) && !(r->offset%4) &&
        pen_alpha_bytes(r)<=PEN_ALPHA_MAX_BYTES && pen_alpha_rect(r->x,r->y,r->w,r->h,r->width,r->height) &&
        ((!r->skip_x && !r->skip_y && !r->skip_w && !r->skip_h) ||
         pen_alpha_rect(r->skip_x,r->skip_y,r->skip_w,r->skip_h,r->width,r->height));
}
#endif
