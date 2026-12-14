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
#ifndef PEN_GPU_RESET_SEQUENCE_H_
#define PEN_GPU_RESET_SEQUENCE_H_
#include <array>
#include <cstdint>
#include <cstdlib>

namespace pen::diagnostic {
inline void ResetColor(unsigned sequence,uint8_t* color) {
  color[0]=static_cast<uint8_t>((sequence+1)*32);
  color[1]=static_cast<uint8_t>((sequence+2)*32);
  color[2]=static_cast<uint8_t>(192-sequence*16);color[3]=255;
}
inline bool ResetPixels(unsigned sequence,const uint8_t* pixel) {
  if(sequence>3)return false;
  uint8_t expected[4];ResetColor(sequence,expected);
  for(unsigned i=0;i<4;++i)if(std::abs(static_cast<int>(pixel[i])-expected[i])>3)return false;
  return true;
}
struct ResetOperations {
  virtual ~ResetOperations()=default;
  virtual bool Admit()=0;
  virtual bool Draw(unsigned)=0;
  virtual bool Counter(uint32_t&)=0;
  virtual bool ResetAndWait()=0;
};
struct ResetRound {uint32_t before=0,after=0;bool returned=false,drawn=false;};
struct ResetResult {
  std::array<ResetRound,3> rounds{};
  unsigned completed=0;bool initial=false,reset_error=false;
  bool success() const {return initial && completed==3 && !reset_error;}
};
inline ResetResult RunResetSequence(ResetOperations& io) {
  ResetResult result;
  if(!io.Admit() || !io.Draw(0))return result;
  result.initial=true;
  for(unsigned i=0;i<3;++i) {
    auto& round=result.rounds[i];
    if(!io.Admit() || !io.Counter(round.before))return result;
    round.returned=io.ResetAndWait();
    if(!round.returned) {result.reset_error=true;return result;}
    if(!io.Admit() || !io.Counter(round.after))return result;
    const uint32_t delta=round.after-round.before;
    if(delta<2 || delta>1000000)return result;
    round.drawn=io.Draw(i+1);
    if(!round.drawn)return result;
    ++result.completed;
  }
  return result;
}
}  // namespace pen::diagnostic
#endif
