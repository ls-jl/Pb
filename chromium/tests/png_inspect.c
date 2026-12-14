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
#include <png.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv)
{
    if (argc != 2) return 2;
    png_image image = { .version = PNG_IMAGE_VERSION };
    if (!png_image_begin_read_from_file(&image, argv[1])) return 2;
    if (!image.width || !image.height || image.width > 4096 || image.height > 4096) {
        png_image_free(&image); return 2;
    }
    image.format = PNG_FORMAT_RGBA;
    uint8_t *pixels = malloc(PNG_IMAGE_SIZE(image));
    if (!pixels || !png_image_finish_read(&image, NULL, pixels, 0, NULL)) {
        free(pixels); png_image_free(&image); return 2;
    }
    size_t total = (size_t)image.width * image.height, transparent = 0, non_black = 0;
    size_t header_blue = 0;
    uint32_t min_x = image.width, min_y = image.height, max_x = 0, max_y = 0;
    for (size_t i = 0; i < total; ++i) {
        transparent += pixels[4 * i + 3] == 0;
        non_black += pixels[4 * i] || pixels[4 * i + 1] || pixels[4 * i + 2];
        if (pixels[4 * i] == 22 && pixels[4 * i + 1] == 121 && pixels[4 * i + 2] == 232) {
            uint32_t x = i % image.width, y = i / image.width;
            ++header_blue;
            if (x < min_x) min_x = x;
            if (y < min_y) min_y = y;
            if (x > max_x) max_x = x;
            if (y > max_y) max_y = y;
        }
    }
    printf("{\"width\":%u,\"height\":%u,\"transparent_pixels\":%zu,\"non_black_pixels\":%zu,\"total_pixels\":%zu,"
           "\"header_blue_pixels\":%zu,\"header_blue_bounds\":[%u,%u,%u,%u]}\n",
           image.width, image.height, transparent, non_black, total, header_blue, min_x, min_y, max_x, max_y);
    free(pixels); png_image_free(&image);
    return 0;
}
