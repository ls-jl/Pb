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
#ifndef PEN_BROWSER_RENDERER_STATUS_H_
#define PEN_BROWSER_RENDERER_STATUS_H_
#include "pen-renderer-state.h"
#include <string_view>
namespace pen {
inline uint32_t RendererFlags(bool disabled,std::string_view cpu_reason,bool essential,
    bool hardware,std::string_view compositing,std::string_view driver) {
  uint32_t flags=0;
  if(disabled) {
    flags|=PEN_RENDERER_DISABLED;
    if(cpu_reason=="cpu-fallback")flags|=PEN_RENDERER_REASON_FALLBACK;
    if(cpu_reason=="cpu-unavailable")flags|=PEN_RENDERER_REASON_UNAVAILABLE;
  }
  if(essential)flags|=PEN_RENDERER_ESSENTIAL;
  if(hardware)flags|=PEN_RENDERER_HARDWARE;
  if(compositing!="pending")flags|=PEN_RENDERER_FEATURE_KNOWN;
  if(compositing=="enabled")flags|=PEN_RENDERER_COMPOSITING;
  if(!driver.empty())flags|=PEN_RENDERER_DRIVER_KNOWN;
  if(driver.find("Mali")!=std::string_view::npos)flags|=PEN_RENDERER_DRIVER_MALI;
  if(driver.find("Mali-G52")!=std::string_view::npos)flags|=PEN_RENDERER_DRIVER_G52;
  return flags;
}
inline const char* RendererStatus(bool disabled,std::string_view cpu_reason,bool essential,
    bool hardware,std::string_view compositing,std::string_view driver) {
  return pen_renderer_name(pen_renderer_classify(RendererFlags(disabled,cpu_reason,essential,hardware,compositing,driver)));
}
class RendererPresentation {
 public:
  uint32_t epoch() const { return epoch_; }
  bool presented() const { return presented_; }
  bool lost() const { return lost_; }
  void Crash() { lost_=true; if(epoch_!=UINT32_MAX)++epoch_; else exhausted_=true; }
  bool Presented(uint32_t epoch) {
    if(exhausted_||epoch!=epoch_)return false;
    presented_=true;lost_=false;return true;
  }
 private:
  uint32_t epoch_=1;
  bool presented_=false,lost_=false,exhausted_=false;
};
}  // namespace pen
#endif
