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
#include "../platform/pen-alpha-scan.h"
#include "../platform/pen-visibility.h"
#include "../shared/pen-host-scene.h"
#include <assert.h>
#include <stdio.h>
struct pen_kms {int x,y,width,height;};
#include "production-scan.inc"
static uint32_t seed=47;
static uint32_t next(void){seed=seed*1664525u+1013904223u;return seed;}
int main(void)
{
    uint32_t pixels[80*48+4];
    for(unsigned test=0;test<8192;++test){
    struct pen_alpha_request r={.magic=PEN_ALPHA_MAGIC,.version=PEN_ALPHA_VERSION,.sequence=1,.format=PEN_COPY_FORMAT};
        r.width=16+next()%49;r.height=16+next()%25;r.pitch=(r.width+next()%8)*4;r.offset=(next()%4)*4;
        r.x=next()%r.width;r.y=next()%r.height;r.w=1+next()%(r.width-r.x);r.h=1+next()%(r.height-r.y);
        struct pen_host_scene scene={.state=PEN_HOST_CLEAR};
        if(next()%2){
            r.skip_x=next()%r.width;r.skip_y=next()%r.height;
            r.skip_w=1+next()%(r.width-r.skip_x);r.skip_h=1+next()%(r.height-r.skip_y);
            scene.count=scene.opacity_count=1;
            scene.reserved[0]=(struct pen_host_rect){r.skip_x,r.skip_y,r.skip_w,r.skip_h};
        }
        for(unsigned i=0;i<sizeof(pixels)/sizeof(*pixels);++i)pixels[i]=next()&0x00ffffffu;
        if(test%3)pixels[r.offset/4+(next()%r.height)*(r.pitch/4)+next()%r.width]|=1u<<24;
        assert(pen_alpha_valid(&r));
        struct pen_kms kms={(int)r.x,(int)r.y,(int)r.w,(int)r.h};
        bool expected=scan_alpha(&kms,(uint8_t *)pixels+r.offset,r.pitch,&scene)==PEN_VISIBLE_COVERED;
        assert(expected==pen_alpha_covered(&r,(uint8_t *)pixels));
    }
    puts("8192 actual production scan/candidate equivalence cases passed; no hardware authority inferred");
}
