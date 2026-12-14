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
#include "../../tools/diagnostics/pen_egl_age_logic.h"
#include <assert.h>
#include <stdlib.h>

int main(void)
{
    uint64_t history[2] = {UINT64_C(1) << 9, UINT64_C(1) << 21};
    uint64_t dirty = UINT64_C(1) << 4;
    assert(pen_age_repair(dirty, 0, history, 2) == PEN_AGE_ALL);
    assert(pen_age_repair(dirty, -1, history, 2) == PEN_AGE_ALL);
    assert(pen_age_repair(dirty, 4, history, 2) == PEN_AGE_ALL);
    assert(pen_age_repair(dirty, 3, history, 1) == PEN_AGE_ALL);
    assert(pen_age_repair(dirty, 1, history, 0) == dirty);
    assert(pen_age_repair(dirty, 2, history, 1) == (dirty | history[0]));
    assert(pen_age_repair(dirty, 3, history, 2) == (dirty | history[0] | history[1]));
    assert(pen_age_dirty(0) == PEN_AGE_ALL);
    for (unsigned frame = 1; frame < 1024; ++frame)
        assert(__builtin_popcountll(pen_age_dirty(frame)) == 2);

    /* Read the whole exported front buffer, not just changed tiles. Padding
     * and XRGB's unused byte must not influence the RGB oracle. */
    for (unsigned portrait = 0; portrait < 2; ++portrait) {
        unsigned width = portrait ? 96 : 128, height = portrait ? 144 : 96;
        size_t stride = width * 4 + 16;
        uint8_t *pixels = calloc(height, stride);
        assert(pixels);
        unsigned versions[PEN_AGE_TILES];
        for (unsigned tile = 0; tile < PEN_AGE_TILES; ++tile) versions[tile] = tile + 1;
        for (unsigned flipped = 0; flipped < 2; ++flipped) {
            for (unsigned y = 0; y < height; ++y) {
                unsigned row = flipped ? height - 1 - y : y;
                for (unsigned x = 0; x < width; ++x) {
                    unsigned tile = row / (height / PEN_AGE_ROWS) * PEN_AGE_COLUMNS +
                                    x / (width / PEN_AGE_COLUMNS);
                    uint8_t rgb[3]; pen_age_rgb(tile, versions[tile], rgb);
                    uint8_t *pixel = pixels + y * stride + x * 4;
                    pixel[0] = rgb[2]; pixel[1] = rgb[1]; pixel[2] = rgb[0]; pixel[3] = 17;
                }
            }
            assert(pen_age_pixels_match(pixels, stride, width, height, versions, flipped));
            assert(!pen_age_pixels_match(pixels, stride, width, height, versions, !flipped));
            pixels[stride * (height / 2) + width * 2] ^= 64;
            assert(!pen_age_pixels_match(pixels, stride, width, height, versions, flipped));
        }
        assert(!pen_age_pixels_match(pixels, width * 4 - 1, width, height, versions, false));
        assert(!pen_age_pixels_match(pixels, stride, width - 1, height, versions, false));
        assert(!pen_age_pixels_match(NULL, stride, width, height, versions, false));
        free(pixels);
    }
    return 0;
}
