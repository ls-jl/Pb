// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "../embedder/pen_mpp_cpu_copy.h"
#include "../../wpe-drm/DMABufCPUAccess.h"
#include <cassert>
#include <cerrno>
#include <vector>

int main() {
  PenMppFrameInfo info{};
  info.size = sizeof(info); info.width = 3; info.height = 3;
  info.stride = 8; info.vertical_stride = 6; info.offset_x = 2; info.offset_y = 2;
  info.uv_offset = 48; info.buffer_size = 88;
  std::vector<uint8_t> source(88), target(88, 0xcc), expected(88, 0);
  for (unsigned index = 0; index < source.size(); ++index) source[index] = index + 1;
  for (unsigned y : {2,3,4}) for (unsigned x : {2,3,4}) expected[y*8+x] = source[y*8+x];
  for (unsigned y : {1,2}) for (unsigned x : {2,3,4,5}) expected[48+y*8+x] = source[48+y*8+x];
  assert(pen::CopyMppVisibleNV12(info, source, target));
  assert(target == expected);
  for (unsigned test = 0; test < 9; ++test) {
    auto invalid = info;
    if (test == 0) invalid.size = 0;
    if (test == 1) invalid.width = 0;
    if (test == 2) invalid.offset_x = 3;
    if (test == 3) invalid.offset_y = 3;
    if (test == 4) invalid.stride = 0xffffffff;
    if (test == 5) invalid.vertical_stride = 0xffffffff;
    if (test == 6) invalid.uv_offset = 0xffffffffffffffff;
    if (test == 7) invalid.buffer_size = 71;
    if (test == 8) invalid.buffer_size = 12*1024*1024+1;
    target.assign(88, 0xcc);
    assert(!pen::CopyMppVisibleNV12(invalid, source, target));
    assert(target == std::vector<uint8_t>(88, 0xcc));
  }
  assert(!pen::CopyMppVisibleNV12(info, std::span(source).first(87), target));
  assert(!pen::CopyMppVisibleNV12(info, source, std::span(target).first(87)));
  struct Trace { std::vector<uint64_t> flags; bool fail_end = true; } trace;
  WPE::DRM::DMABufCPUAccess access([](int fd, uint64_t flags, void* opaque) {
    assert(fd == 3); auto& value = *static_cast<Trace*>(opaque); value.flags.push_back(flags);
    return value.fail_end && (flags & DMA_BUF_SYNC_END) ? EIO : 0;
  }, &trace);
  assert(access.begin(3, DMA_BUF_SYNC_READ));
  assert(!access.finish() && access.active());
  trace.fail_end = false;
  assert(access.finish() && !access.active());
  assert((trace.flags == std::vector<uint64_t>{DMA_BUF_SYNC_READ|DMA_BUF_SYNC_START,
      DMA_BUF_SYNC_READ|DMA_BUF_SYNC_END,DMA_BUF_SYNC_READ|DMA_BUF_SYNC_END}));
}
