// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
inline bool EncoderConfig(const PenEncodeConfig* c) {
  if (!c || c->size!=sizeof(*c) || !EncoderRates(c->bitrate,c->framerate,c->peak_bitrate) ||
      c->width<16 || c->height<16 || c->width>1920 || c->height>1080 ||
      ((c->width|c->height)&1) || !c->gop || c->gop>65535) return false;
  for (auto level : {10u,11u,12u,13u,20u,21u,22u,30u,31u,32u,40u,41u,42u})
    if (c->level==level) return true;
  return false;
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
