/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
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
