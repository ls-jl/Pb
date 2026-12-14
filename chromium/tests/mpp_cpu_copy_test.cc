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
#include "../embedder/pen_mpp_cpu_copy.h"
#include "../../chromium/shared/DMABufCPUAccess.h"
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
  for (uint32_t width : {2856u, 3840u}) {
    PenMppFrameInfo wide{};wide.size=sizeof(wide);wide.width=width;wide.height=720;
    wide.stride=(width+63)&~63u;wide.vertical_stride=720;
    wide.uv_offset=uint64_t(wide.stride)*wide.vertical_stride;
    wide.buffer_size=wide.uv_offset*3/2;
    std::vector<uint8_t> pixels(wide.buffer_size,0x5a),copied(wide.buffer_size,0xcc);
    assert(pen::CopyMppVisibleNV12(wide,pixels,copied));
    for(uint32_t row=0;row<1080;++row) {
      assert(copied[row*wide.stride]==0x5a);
      assert(copied[row*wide.stride+width-1]==0x5a);
      if(width<wide.stride)assert(copied[row*wide.stride+width]==0);
    }
    wide.width=3841;
    assert(!pen::MppCpuLayoutValid(wide));
  }
  struct Trace { std::vector<uint64_t> flags; bool fail_end = true; } trace;
  Pen::DRM::DMABufCPUAccess access([](int fd, uint64_t flags, void* opaque) {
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
