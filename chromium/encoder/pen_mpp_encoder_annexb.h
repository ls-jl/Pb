// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_MPP_ENCODER_ANNEXB_H_
#define PEN_MPP_ENCODER_ANNEXB_H_
#include <cstddef>
#include <cstdint>
namespace pen {
struct EncoderNals { bool valid=false, picture=false, idr=false; unsigned headers=0; };
inline EncoderNals EncoderAnnexB(const uint8_t* data,size_t size) {
  EncoderNals result; unsigned count=0;
  if (!data || !size || size>4*1024*1024) return result;
  for (size_t i=0;i+3<size;++i) {
    if (data[i] || data[i+1]) continue;
    const size_t start=data[i+2]==1 ? i+3 : data[i+2]==0 && data[i+3]==1 ? i+4 : size;
    if (start>=size) continue;
    const auto type=data[start]&31;
    if ((data[start]&0x80) || !type || type>=24 || ++count>512) return {};
    result.picture|=type==1 || type==5; result.idr|=type==5;
    if (type==7 || type==8) result.headers|=1u<<(type-7);
    i=start;
  }
  result.valid=count && result.picture;
  return result;
}
}
#endif
