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
#ifndef PEN_MPP_CODEC_PROBE_LOGIC_H_
#define PEN_MPP_CODEC_PROBE_LOGIC_H_
#include <cstddef>
#include <cstdint>

namespace pen {
struct ProbeNals { unsigned parameters = 0, count = 0; bool picture = false, valid = false; };
inline ProbeNals ProbeAnnexB(const uint8_t* data, size_t size, bool hevc) {
  ProbeNals result;
  if (!data || size > 1024 * 1024) return result;
  for (size_t i = 0; i + 3 < size; ++i) {
    if (data[i] || data[i + 1]) continue;
    size_t start = data[i + 2] == 1 ? i + 3 :
        data[i + 2] == 0 && data[i + 3] == 1 ? i + 4 : size;
    if (start >= size) continue;
    if ((data[start] & 0x80) || (hevc && (start + 1 >= size || !(data[start + 1] & 7))) || ++result.count > 256)
      return {};
    const unsigned type = hevc ? (data[start] >> 1) & 63 : data[start] & 31;
    if (hevc && type >= 32 && type <= 34) result.parameters |= 1u << (type - 32);
    if (!hevc && (type == 7 || type == 8)) result.parameters |= 1u << (type - 7);
    result.picture |= hevc ? type <= 31 : type == 1 || type == 5;
    i = start;
  }
  result.valid = result.count != 0;
  return result;
}
inline uint8_t ProbeMarker(unsigned frame) { return static_cast<uint8_t>(32 + frame * 12); }
inline bool ProbeNV12Layout(unsigned width, unsigned height, unsigned stride,
    unsigned rows, size_t capacity) {
  return width == 320 && height == 240 && stride >= width && stride <= 1024 &&
      rows >= height && rows <= 1024 && !(stride & 1) && !(rows & 1) &&
      capacity <= 2 * 1024 * 1024 && uint64_t{stride} * rows * 3 / 2 <= capacity;
}
}
#endif
