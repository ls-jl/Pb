// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
