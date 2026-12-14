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
#include <sstream>

namespace pen {
enum class BackgroundMode { kClose, kFreeze, kSlow };
inline const char* BackgroundName(BackgroundMode mode) {
  return mode == BackgroundMode::kFreeze ? "freeze" :
      mode == BackgroundMode::kSlow ? "slow" : "close";
}
inline bool ParseBackgroundMode(const std::string& text, BackgroundMode& mode) {
  if (text == "close") mode = BackgroundMode::kClose;
  else if (text == "freeze") mode = BackgroundMode::kFreeze;
  else if (text == "slow") mode = BackgroundMode::kSlow;
  else return false;
  return true;
}
struct PerformancePolicy {
  bool release_npu = false;
  BackgroundMode background = BackgroundMode::kClose;
};
inline std::string PerformanceText(const PerformancePolicy& policy) {
  return std::string("performance-v1\n") + (policy.release_npu ? "1\n" : "0\n") +
      BackgroundName(policy.background) + "\n";
}
inline bool ParsePerformancePolicy(const std::string& text, PerformancePolicy& policy) {
  for (bool npu : {false, true}) {
    for (auto mode : {BackgroundMode::kClose, BackgroundMode::kFreeze, BackgroundMode::kSlow}) {
      PerformancePolicy candidate; candidate.release_npu = npu; candidate.background = mode;
      if (text == PerformanceText(candidate)) { policy = candidate; return true; }
    }
  }
  return false;
}
struct PerformanceState {
  std::string session, phase;
  BackgroundMode background=BackgroundMode::kClose;
  bool active=false, supported=false;
};
struct BackgroundDecision {bool hidden=false,frozen=false,close=false;};
inline BackgroundDecision DecideBackground(BackgroundMode mode,bool foreground_seen,bool active,
                                           long long hidden_ms) {
  BackgroundDecision result;
  if(!foreground_seen || active)return result;
  result.hidden=true;result.frozen=mode==BackgroundMode::kFreeze;
  result.close=mode==BackgroundMode::kClose && hidden_ms>=1000;
  return result;
}
inline bool ParsePerformanceState(const std::string& text, PerformanceState& result) {
  if(text.size()>256)return false;
  std::istringstream stream(text);std::string marker,active,supported,extra;
  PerformanceState value;
  std::string background;
  if(!std::getline(stream,marker) || marker!="performance-state-v1" ||
     !std::getline(stream,value.session) || value.session.size()!=32 ||
     value.session.find_first_not_of("0123456789abcdef")!=std::string::npos ||
     !std::getline(stream,background) || !ParseBackgroundMode(background,value.background) ||
     !std::getline(stream,active) || (active!="active" && active!="hidden") ||
     !std::getline(stream,supported) || (supported!="0" && supported!="1") ||
     !std::getline(stream,value.phase) || std::getline(stream,extra))return false;
  bool known=false;
  for(const char* phase:{"waiting","idle","draining","released","restoring","stopping",
      "unsupported","release-failed","restore-failed","busy"})known|=value.phase==phase;
  if(!known)return false;
  value.active=active=="active";value.supported=supported=="1";result=value;return true;
}
}  // namespace pen
