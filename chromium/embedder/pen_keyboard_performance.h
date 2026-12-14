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
#ifndef PEN_BROWSER_KEYBOARD_PERFORMANCE_H_
#define PEN_BROWSER_KEYBOARD_PERFORMANCE_H_
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <functional>
#include <optional>

namespace pen {
// UI-sequence counters only. The controller emits bounded summaries outside
// the key/paint path; no input text, allocations or file IO belong here.
class KeyboardPerformance {
 public:
  enum Stage { kEdit, kRead, kState, kPreview, kPaint, kLayout, kQuery, kCaret, kGlyphs, kStages };
  struct Sample {
    uint64_t count=0,total_us=0,max_us=0;
    std::array<uint64_t,65> histogram{};
    uint64_t P95() const {
      if(!count)return 0;
      uint64_t seen=0;
      for(size_t i=0;i<histogram.size();++i) {
        seen+=histogram[i];
        if(seen>=(count*95+99)/100)return i==64?max_us:(i+1)*1000;
      }
      return 0;
    }
  };
  static uint64_t Now() {
    return std::chrono::duration_cast<std::chrono::microseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count();
  }
  void Record(Stage stage,uint64_t us) {
    auto& value=samples_[stage];++value.count;value.total_us+=us;
    value.max_us=std::max(value.max_us,us);
    ++value.histogram[std::min<uint64_t>(64,us/1000)];
  }
  std::array<Sample,kStages> Take() {
    auto result=samples_;samples_={};return result;
  }
  class Scope {
   public:
    Scope(KeyboardPerformance* owner,Stage stage)
        : owner_(owner?std::optional(std::ref(*owner)):std::nullopt),
          stage_(stage),start_(owner?Now():0) {}
    ~Scope(){if(owner_)owner_->get().Record(stage_,Now()-start_);}
   private:
    std::optional<std::reference_wrapper<KeyboardPerformance>> owner_;
    Stage stage_;
    uint64_t start_;
  };
 private:
  std::array<Sample,kStages> samples_{};
};
}  // namespace pen
#endif
