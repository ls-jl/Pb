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
#ifndef PEN_MPP_ENCODER_LIMITS_H_
#define PEN_MPP_ENCODER_LIMITS_H_
#include "pen_mpp_encoder.h"
#include <algorithm>
#include <limits>

namespace pen {
inline bool EncoderRates(uint32_t bitrate, uint32_t fps,uint32_t peak=0) {
  return bitrate>=16000 && bitrate<=20000000 && fps>=1 && fps<=60 &&
      (!peak || (peak>=bitrate && peak<=20000000));
}
inline bool EncoderLevelFits(uint32_t level,uint32_t bitrate,uint32_t fps,uint32_t mbs) {
  // H.264 Table A-1, Baseline MaxFS / MaxMBPS / MaxBR (kbit/s).
  // Validate at the native boundary too: MPP only raises level for frame size.
  struct Limit { uint32_t level,fs,mbps,kbps; };
  constexpr Limit limits[]={{10,99,1485,64},{11,396,3000,192},
      {12,396,6000,384},{13,396,11800,768},{20,396,11880,2000},
      {21,792,19800,4000},{22,1620,20250,4000},{30,1620,40500,10000},
      {31,3600,108000,14000},{32,5120,216000,20000},
      {40,8192,245760,20000},{41,8192,245760,50000},{42,8704,522240,50000}};
  for (auto limit : limits)
    if (level==limit.level)
      return mbs<=limit.fs && uint64_t{mbs}*fps<=limit.mbps && bitrate<=limit.kbps*1000;
  return false;
}
inline bool EncoderConfig(const PenEncodeConfig* c) {
  return c && c->size==sizeof(*c) && EncoderRates(c->bitrate,c->framerate,c->peak_bitrate) &&
      c->width>=16 && c->height>=16 && c->width<=1920 && c->height<=1080 &&
      !((c->width|c->height)&1) && c->gop && c->gop<=65535 &&
      EncoderLevelFits(c->level,c->peak_bitrate ? c->peak_bitrate : c->bitrate,c->framerate,
          ((c->width+15)/16)*((c->height+15)/16));
}
inline size_t EncoderCapacity(const PenEncodeConfig& c) {
  return std::max(size_t{256*1024},size_t{c.width}*c.height*3/2+65536);
}
inline bool EncoderPlane(const uint8_t* data, size_t bytes, uint32_t stride,
    uint32_t width, uint32_t rows) {
  return data && stride>=width && stride<=16384 && rows &&
      uint64_t{rows-1}*stride+width<=bytes;
}
inline bool EncoderInput(const PenEncodeConfig& c, const PenEncodeInput* in) {
  return in && in->size==sizeof(*in) && in->force_keyframe<=1 &&
      in->color_range<=2 && in->color_primaries>=1 && in->color_primaries<=22 && in->color_primaries!=3 &&
      in->color_transfer>=1 && in->color_transfer<=18 && in->color_transfer!=3 &&
      in->color_matrix>=1 && in->color_matrix<=14 && in->color_matrix!=3 &&
      in->pts_us>=0 && in->pts_us<std::numeric_limits<int64_t>::max()-1000000 &&
      EncoderPlane(in->y,in->y_bytes,in->y_stride,c.width,c.height) &&
      EncoderPlane(in->uv,in->uv_bytes,in->uv_stride,c.width,c.height/2);
}
}
#endif
