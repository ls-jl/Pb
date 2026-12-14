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
#ifndef PEN_PM_DEVICE_TRANSACTION_H_
#define PEN_PM_DEVICE_TRANSACTION_H_
#include <sstream>
#include <string>

namespace pen::diagnostic {
enum class PmFile { Test,Times,Control,State };
struct PmOperations {
  virtual ~PmOperations()=default;
  virtual bool Admit()=0;
  virtual std::string Read(PmFile)=0;
  virtual bool Write(PmFile,const std::string&)=0;
};
inline std::string SelectedPmTest(const std::string& text) {
  std::istringstream words(text);std::string word,selected;
  while(words>>word)if(word.front()=='[' || word.back()==']') {
    if(word.size()<3 || word.front()!='[' || word.back()!=']' || !selected.empty())return {};
    selected=word.substr(1,word.size()-2);
  }
  return selected;
}
struct PmResult {
  bool attempted=false,kernel_returned=false,restored=false;
  bool success() const {return attempted && kernel_returned && restored;}
};
inline PmResult RunDevicePmTest(PmOperations& io) {
  PmResult result;
  if(!io.Admit())return result;
  const auto original_test=SelectedPmTest(io.Read(PmFile::Test));
  const auto times=io.Read(PmFile::Times),control=io.Read(PmFile::Control);
  std::istringstream states(io.Read(PmFile::State));std::string state;bool mem=false;
  while(states>>state)if(state=="mem")mem=true;
  if(original_test!="none" || (times!="0" && times!="1") ||
      (control!="auto" && control!="on") || !mem)return result;
  // Even a failed write may have taken effect. Always restore all admitted settings.
  if(io.Write(PmFile::Times,"1") && io.Read(PmFile::Times)=="1" &&
      io.Write(PmFile::Test,"devices") && SelectedPmTest(io.Read(PmFile::Test))=="devices" &&
      io.Write(PmFile::Control,"on") && io.Read(PmFile::Control)=="on" && io.Admit()) {
    result.attempted=true;
    result.kernel_returned=io.Write(PmFile::State,"mem");
  }
  // If another owner changed a setting, report uncertainty instead of overwriting it.
  const auto now_control=io.Read(PmFile::Control);
  const bool control_back=(now_control=="on" || now_control==control) && io.Write(PmFile::Control,control);
  const auto now_test=SelectedPmTest(io.Read(PmFile::Test));
  const bool test_back=(now_test=="devices" || now_test==original_test) && io.Write(PmFile::Test,original_test);
  const auto now_times=io.Read(PmFile::Times);
  const bool times_back=(now_times=="1" || now_times==times) && io.Write(PmFile::Times,times);
  result.restored=control_back && test_back && times_back &&
      io.Read(PmFile::Control)==control && SelectedPmTest(io.Read(PmFile::Test))==original_test &&
      io.Read(PmFile::Times)==times;
  return result;
}
}  // namespace pen::diagnostic
#endif
