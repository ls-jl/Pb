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
#ifndef PEN_BROWSER_PEN_OVERFLOW_PAGING_H_
#define PEN_BROWSER_PEN_OVERFLOW_PAGING_H_

#include <algorithm>
#include <cmath>

namespace pen {
// The two six-item pages share this state between Views layout and gestures.
class OverflowPaging {
 public:
  int page() const { return page_; }
  float offset() const { return offset_; }
  bool animating() const { return animating_; }
  void Begin() {
    dragging_ = true;
    animating_ = false;
    gesture_start_ = offset_;
  }
  void Move(float delta, int width) {
    if (!dragging_ || width <= 0 || !std::isfinite(delta)) return;
    offset_ = std::clamp(offset_ + delta, -static_cast<float>(width), static_cast<float>(width));
    if ((page_ == 0 && offset_ > 0) || (page_ == 1 && offset_ < 0)) offset_ = 0;
  }
  bool End(int width, double seconds) {
    if (!dragging_) return false;
    dragging_ = false;
    if (width <= 0) return false;
    // An interrupted snap's residual offset is not movement by the new finger.
    float travel = offset_ - gesture_start_;
    if (travel != 0 && (std::abs(travel) >= std::min(48.f, width * .2f) ||
        std::abs(travel) / std::max(.001, seconds) >= 600)) {
      int next = std::clamp(page_ + (travel < 0 ? 1 : -1), 0, 1);
      offset_ += (next - page_) * width;
      page_ = next;
    }
    animation_start_ = offset_;
    animating_ = offset_ != 0;
    return animating_;
  }
  void Advance(double fraction) {
    if (!animating_ || !std::isfinite(fraction)) return;
    double remaining = 1 - std::clamp(fraction, 0., 1.);
    offset_ = animation_start_ * static_cast<float>(remaining * remaining * remaining);
    if (fraction >= 1) animating_ = false;
  }
 private:
  int page_ = 0;
  float offset_ = 0;
  float animation_start_ = 0;
  float gesture_start_ = 0;
  bool dragging_ = false;
  bool animating_ = false;
};
}  // namespace pen
#endif  // PEN_BROWSER_PEN_OVERFLOW_PAGING_H_
