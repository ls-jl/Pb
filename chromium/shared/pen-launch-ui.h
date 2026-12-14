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
#pragma once
#include <string>

namespace pen { namespace launch_ui {
inline bool Id(const std::string& value) {
  return value.size()==32 && value.find_first_not_of("0123456789abcdef")==value.npos;
}
inline bool Action(const std::string& value) {
  return value=="enable" || value=="disable" || value=="manualUpload" || value=="cancelManual";
}
struct Request {std::string session,id,action;};
inline bool Decode(const std::string& bytes,Request& result) {
  if(bytes.size()>112)return false;
  const auto a=bytes.find('\n'),b=bytes.find('\n',a==bytes.npos?bytes.size():a+1);
  if(a==bytes.npos || b==bytes.npos)return false;
  Request next{bytes.substr(0,a),bytes.substr(a+1,b-a-1),bytes.substr(b+1)};
  if(!Id(next.session) || !Id(next.id) || !Action(next.action))return false;
  result=next;return true;
}
inline std::string Encode(const Request& request) {
  return request.session+"\n"+request.id+"\n"+request.action;
}
inline bool Accept(const std::string& bytes,const std::string& session,
    const std::string& stopped,const std::string& last,Request& result) {
  return Id(session) && stopped!=session && Decode(bytes,result) &&
      result.session==session && result.id!=last;
}
}} // namespace pen::launch_ui
