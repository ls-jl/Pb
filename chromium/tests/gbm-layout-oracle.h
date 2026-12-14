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
#ifndef PEN_GBM_LAYOUT_ORACLE_H
#define PEN_GBM_LAYOUT_ORACLE_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

static inline void layout_color(uint32_t x, uint32_t y, unsigned seed, uint8_t rgba[4])
{
    rgba[0] = (uint8_t)(((x / 32 + seed) % 4) * 85);
    rgba[1] = (uint8_t)(((y / 16 + seed * 2) % 4) * 85);
    rgba[2] = (uint8_t)(((x / 64 + y / 64 + seed) % 4) * 85);
    rgba[3] = 255;
}

static inline bool layout_verify_ordered(const uint8_t *pixels, uint32_t pitch,
    uint32_t width, uint32_t height, unsigned seed, unsigned rotation, bool flipped, bool bgra)
{
    if (!pixels || !width || !height || rotation > 3) return false;
    uint32_t out_width = rotation % 2 ? height : width;
    uint32_t out_height = rotation % 2 ? width : height;
    if ((uint64_t)out_width * 4 > pitch) return false;
    for (uint32_t y = 0; y < out_height; ++y) {
        for (uint32_t x = 0; x < out_width; ++x) {
            uint32_t sx, sy;
            switch (rotation) {
            case 0: sx=x; sy=y; break;
            case 1: sx=y; sy=height-1-x; break;
            case 2: sx=width-1-x; sy=height-1-y; break;
            default: sx=width-1-y; sy=x; break;
            }
            if (flipped) sy=height-1-sy;
            uint8_t expected[4];layout_color(sx,sy,seed,expected);
            const uint8_t *value=pixels+(size_t)y*pitch+(size_t)x*4;
            for (unsigned channel=0;channel<4;++channel)
                if (value[channel]!=expected[bgra && channel<3 ? 2-channel : channel]) return false;
        }
    }
    return true;
}

static inline bool layout_verify(const uint8_t *pixels, uint32_t pitch,
    uint32_t width, uint32_t height, unsigned seed, unsigned rotation, bool flipped)
{
    return layout_verify_ordered(pixels,pitch,width,height,seed,rotation,flipped,false);
}
#endif
