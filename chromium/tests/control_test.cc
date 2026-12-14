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
#include "pen_control.h"
#include <cassert>
int main() {
  using Result=pen::ControlDecoder::Result;
  const std::string session(32,'a');
  const auto message=pen::StopMessage(session,19);
  pen::ControlDecoder decoder(session,19);
  for(size_t index=0;index<message.size();++index)
    assert(decoder.Feed(message[index])==(index+1==message.size()?Result::kStop:Result::kPending));
  for(char byte:message) assert(decoder.Feed(byte)==Result::kPending);
  for(auto stale:{pen::StopMessage(std::string(32,'b'),19),pen::StopMessage(session,18),pen::ControlMessage{}}) {
    pen::ControlDecoder parser(session,19);
    Result last=Result::kPending;
    for(char byte:stale) last=parser.Feed(byte);
    assert(last==Result::kRejected);
    for(char byte:message) last=parser.Feed(byte);
    assert(last==Result::kStop);
  }
  for(const auto& invalid:{std::string(),std::string(32,'Z'),std::string(33,'a')}) {
    pen::ControlDecoder parser(invalid,1);
    Result last=Result::kPending;
    for(char byte:pen::ControlMessage{}) last=parser.Feed(byte);
    assert(last==Result::kRejected);
  }
}
