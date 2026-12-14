// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 以下双授权仅适用于 ls-jl 的 Pb 原创贡献。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// Only original Pb contributions by ls-jl are covered below.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
// Pb: ls-jl's original contributions only. Earlier PenChat Apache-2.0
// grants and third-party terms are unchanged. See docs/licensing/penchat-scope.md.
// Adapted from PenChat layout.hpp at 409c23e; see licenses/PenChat-UI-NOTICE.
// Modified for Chromium's native geometry and all four output orientations.
#ifndef PEN_BROWSER_SCREEN_SAFETY_H_
#define PEN_BROWSER_SCREEN_SAFETY_H_
#include <algorithm>
#include <cmath>

namespace pen {
struct ScreenRect { int x, y, width, height; };
// A provisional optical-mask calibration, not a viewport or touch transform.
// The platform must explicitly identify the capability; dimensions cannot.
struct ScreenSafety {
  int width = 0, height = 0;
  bool rounded = false;
  bool enabled() const { return rounded && width > 0 && height > 0; }
  int radius() const { return enabled() ? static_cast<int>(std::ceil(std::min(width,height)*.20)) : 0; }
  int margin() const { return enabled() ? static_cast<int>(std::ceil(std::min(width,height)*.015)) : 0; }
  int corner_inset() const { return enabled() ? static_cast<int>(std::ceil(std::min(width,height)*.08)) : 0; }
  int side_inset(int y, int h) const {
    if (!enabled()) return 0;
    const int r=radius(), m=margin();
    const int t=std::max(0,std::min(y,height-y-h));
    if (t>=r) return m;
    return static_cast<int>(std::ceil(r-std::sqrt(std::max(0.,double(r)*r-double(r-t)*(r-t)))+m));
  }
  template<class Rect> Rect Fit(Rect rect) const {
    if (!enabled() || rect.width<=0 || rect.height<=0) return rect;
    const int my=std::min(margin(),height/2);
    rect.height=std::min(rect.height,height-2*my);
    rect.y=std::clamp(rect.y,my,height-my-rect.height);
    const int side=std::min(side_inset(rect.y,rect.height),width/2);
    rect.width=std::min(rect.width,width-2*side);
    rect.x=std::clamp(rect.x,side,width-side-rect.width);
    return rect;
  }
};
}  // namespace pen
#endif
