// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_BROWSER_MPP_CPU_COPY_H_
#define PEN_BROWSER_MPP_CPU_COPY_H_

#include <algorithm>
#include <span>
#include "pen_mpp.h"

namespace pen {
// Preserve the native linear layout, but never publish padding left by a
// previous picture. All arithmetic is bounded before forming either subspan.
inline bool MppCpuLayoutValid(const PenMppFrameInfo& info) {
  if (info.size != sizeof(info) || !info.width || !info.height ||
      info.width > 1920 || info.height > 1088 || !info.stride || !info.vertical_stride ||
      info.stride > 4096 || info.vertical_stride > 2176 ||
      ((info.stride | info.vertical_stride | info.offset_x | info.offset_y) & 1) ||
      uint64_t(info.width) + info.offset_x > info.stride ||
      uint64_t(info.height) + info.offset_y > info.vertical_stride ||
      info.uv_offset != uint64_t(info.stride) * info.vertical_stride ||
      info.buffer_size < info.uv_offset + info.uv_offset / 2 ||
      info.buffer_size > 12 * 1024 * 1024)
    return false;
  return true;
}
inline bool CopyMppVisibleNV12(const PenMppFrameInfo& info,
    std::span<const uint8_t> source, std::span<uint8_t> destination) {
  if (!MppCpuLayoutValid(info) || source.size() < info.buffer_size || destination.size() < info.buffer_size)
    return false;
  std::fill(destination.begin(), destination.end(), 0);
  for (uint32_t plane = 0; plane < 2; ++plane) {
    const uint64_t base = plane ? info.uv_offset : 0;
    const uint32_t top = plane ? info.offset_y / 2 : info.offset_y;
    const uint32_t rows = plane ? (info.height + 1) / 2 : info.height;
    const uint32_t width = plane ? (info.width + 1) & ~1u : info.width;
    for (uint32_t row = 0; row < rows; ++row) {
      const uint64_t offset = base + uint64_t(top + row) * info.stride + info.offset_x;
      auto input = source.subspan(offset, width);
      std::copy(input.begin(), input.end(), destination.subspan(offset, width).begin());
    }
  }
  return true;
}
}
#endif
