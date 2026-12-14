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
#ifndef PEN_ALPHA_SCAN_H
#define PEN_ALPHA_SCAN_H
#include "pen-alpha-wire.h"
#include "pen-visibility-scan.h"
/* Only a validated request and a completed source READ lease may reach this.
 * Every non-reserved pixel is checked; no sampled or cached CLEAR decision. */
static inline bool pen_alpha_covered(const struct pen_alpha_request *r,const uint8_t *pixels)
{
    for(uint32_t y=r->y;y<r->y+r->h;++y){
        const uint32_t *row=(const void *)(pixels+r->offset+(size_t)y*r->pitch);
        uint32_t first=r->x,end=r->x+r->w;
        uint32_t a=r->skip_x>first?r->skip_x:first;
        uint32_t b=r->skip_x+r->skip_w<end?r->skip_x+r->skip_w:end;
        uint32_t combined=r->skip_w && y>=r->skip_y && y<r->skip_y+r->skip_h && a<b?
            row_pixels(row,first,a)|row_pixels(row,b,end):row_pixels(row,first,end);
        if(combined&0xff000000u)return true;
    }
    return false;
}
#endif
