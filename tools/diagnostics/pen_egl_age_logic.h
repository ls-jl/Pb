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
#ifndef PEN_EGL_AGE_LOGIC_H
#define PEN_EGL_AGE_LOGIC_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define PEN_AGE_COLUMNS 8
#define PEN_AGE_ROWS 6
#define PEN_AGE_TILES (PEN_AGE_COLUMNS * PEN_AGE_ROWS)
#define PEN_AGE_ALL ((UINT64_C(1) << PEN_AGE_TILES) - 1)

/* Match the pinned Weston renderer's two entries of original damage. */
static inline uint64_t pen_age_repair(uint64_t dirty, int age,
                                      const uint64_t history[2], unsigned valid)
{
    if (age < 1 || age > 3 || (unsigned)(age - 1) > valid)
        return PEN_AGE_ALL;
    for (int i = 0; i < age - 1; ++i)
        dirty |= history[i];
    return dirty;
}

static inline uint64_t pen_age_dirty(unsigned frame)
{
    if (!frame)
        return PEN_AGE_ALL;
    unsigned first = (frame * 7) % PEN_AGE_TILES;
    unsigned second = (first + 19) % PEN_AGE_TILES;
    return (UINT64_C(1) << first) | (UINT64_C(1) << second);
}

static inline void pen_age_rgb(unsigned tile, unsigned version, uint8_t rgb[3])
{
    rgb[0] = 24 + (tile * 29 + version * 37) % 208;
    rgb[1] = 24 + (tile * 47 + version * 19) % 208;
    rgb[2] = 24 + (tile * 13 + version * 53) % 208;
}

static inline bool pen_age_pixels_match(const uint8_t *pixels, size_t stride,
                                        unsigned width, unsigned height,
                                        const unsigned versions[PEN_AGE_TILES],
                                        bool flipped)
{
    if (!pixels || !width || !height || width % PEN_AGE_COLUMNS ||
        height % PEN_AGE_ROWS || stride < (size_t)width * 4)
        return false;
    for (unsigned y = 0; y < height; ++y) {
        unsigned row = flipped ? height - 1 - y : y;
        for (unsigned x = 0; x < width; ++x) {
            unsigned tile = (row / (height / PEN_AGE_ROWS)) * PEN_AGE_COLUMNS +
                            x / (width / PEN_AGE_COLUMNS);
            uint8_t rgb[3];
            pen_age_rgb(tile, versions[tile], rgb);
            const uint8_t *pixel = pixels + (size_t)y * stride + x * 4;
            for (unsigned channel = 0; channel < 3; ++channel) {
                int difference = (int)pixel[2 - channel] - rgb[channel];
                if (difference < -1 || difference > 1)
                    return false;
            }
        }
    }
    return true;
}
#endif
