// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_LOCAL_KEYBOARD_SURFACE_H_
#define PEN_BROWSER_LOCAL_KEYBOARD_SURFACE_H_
#include <algorithm>
#include <array>
#include <cmath>
#include <string_view>
#include "pen_local_keyboard_layout.h"

namespace pen {
inline int LocalKeyboardRefreshMilliseconds(double rate) {
  if(!std::isfinite(rate) || rate<1 || rate>1000)rate=60;
  return std::clamp(static_cast<int>(std::ceil(1000./rate)),1,1000);
}
inline bool LocalKeyboardDockedLayout(int width,int height,bool landscape_in_portrait,
                                     bool calibrated_tall=false) {
  if(height>width && landscape_in_portrait && LocalKeyboardStripPanel(width,height))return false;
  return calibrated_tall || LocalKeyboardUsesWideDock(width,height) ||
      (height>width && LocalKeyboardUsesPenChat(width,height));
}
struct LocalKeyboardSurface {
  int width, height;
  bool rotated;
  // gfx::Transform::Affine(a, b, c, d, e, f), local view -> physical host.
  std::array<double, 6> affine;
  int y = 0;
};
inline LocalKeyboardSurface LocalKeyboardPresentation(int width, int height,
    bool landscape_in_portrait,bool docked=false,bool rounded=false,
    std::string_view browser_mode="native") {
  width = std::max(0, width);
  height = std::max(0, height);
  if (docked) {
    const int dock_height=LocalKeyboardUsesWideDock(width,height)
        ? std::max(std::min(300,(height*45+50)/100),std::min(168,height*2/3))
        : std::min(300,(height*45+50)/100);
    const int landscape_top=width>height?height-dock_height:0;
    const auto legacy=LocalKeyboardBounds(width,height,0,0,false,false,false,rounded,landscape_top);
    const int top=std::clamp(legacy.candidates.y,0,height);
    return {width,height-top,false,{1,0,0,1,0,0},top};
  }
  if (landscape_in_portrait && width > 0 && height > width) {
    // Counter the browser's relative rotation, so the keyboard keeps the
    // firmware's native orientation in either portrait mode. Views uses this
    // same transform for painting and inverse event targeting.
    if(browser_mode=="rotate90")
      return {height,width,true,{0,-1,1,0,0,static_cast<double>(height)}};
    if(browser_mode=="rotate270")
      return {height,width,true,{0,1,-1,0,static_cast<double>(width),0}};
  }
  return {width, height, false, {1, 0, 0, 1, 0, 0}};
}
}  // namespace pen
#endif
