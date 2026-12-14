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
#include "mpp_codec_probe_logic.h"
#include <array>
#include <cassert>
#include <limits>

int main() {
  const std::array<uint8_t, 16> avc{{0,0,0,1,0x67,3,0,0,1,0x68,3,0,0,1,0x65,3}};
  auto value=pen::ProbeAnnexB(avc.data(),avc.size(),false);
  assert(value.valid&&value.picture&&value.parameters==3&&value.count==3);
  const std::array<uint8_t, 24> hevc{{0,0,0,1,0x40,1,0,0,0,1,0x42,1,
      0,0,0,1,0x44,1,0,0,0,1,0x26,1}};
  value=pen::ProbeAnnexB(hevc.data(),hevc.size(),true);
  assert(value.valid&&value.picture&&value.parameters==7&&value.count==4);
  assert(pen::ProbeAnnexB(hevc.data(),hevc.size(),false).parameters!=3);
  assert(!pen::ProbeAnnexB(nullptr,1,false).valid);
  for(size_t length=0;length<5;++length)assert(!pen::ProbeAnnexB(hevc.data(),length,true).valid);
  auto corrupt=hevc;corrupt[5]=0;assert(!pen::ProbeAnnexB(corrupt.data(),corrupt.size(),true).valid);
  corrupt=hevc;corrupt[4]=0xc0;assert(!pen::ProbeAnnexB(corrupt.data(),corrupt.size(),true).valid);
  assert(!pen::ProbeAnnexB(avc.data(),1024*1024+1,false).valid);
  assert(pen::ProbeNV12Layout(320,240,320,240,320*240*3/2));
  assert(pen::ProbeNV12Layout(320,240,384,256,384*256*3/2));
  assert(!pen::ProbeNV12Layout(320,240,320,240,320*240));
  assert(!pen::ProbeNV12Layout(320,240,319,240,320*240*3/2));
  assert(!pen::ProbeNV12Layout(320,240,320,241,1024*1024));
  assert(!pen::ProbeNV12Layout(320,240,320,240,std::numeric_limits<size_t>::max()));
  assert(!pen::ProbeNV12Layout(321,240,384,256,384*256*3/2));
  assert(pen::ProbeMarker(0)==32&&pen::ProbeMarker(11)==164);
}
