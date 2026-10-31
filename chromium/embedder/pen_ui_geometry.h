// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_UI_GEOMETRY_H_
#define PEN_BROWSER_UI_GEOMETRY_H_
#include <algorithm>

namespace pen {
struct UiRect { int x; int y; int width; int height; };
struct UiGeometry {
  int width;
  int height;
  int toolbar_height;
  int button_width;
  int button_count;
  bool portrait;
  UiRect Address() const {
    return portrait ? UiRect{4, 4, width - 8, 32} :
        UiRect{4, 4, width - button_count * button_width - 8, 36};
  }
  UiRect Button(int index) const {
    int start = portrait ? width * index / button_count : width - (button_count - index) * button_width;
    int end = portrait ? width * (index + 1) / button_count : start + button_width;
    return {start + 2, portrait ? 42 : 4, end - start - 4, portrait ? 34 : 36};
  }
  UiRect Content() const { return {0, toolbar_height, width, height - toolbar_height}; }
  UiRect Panel(bool tabs) const {
    int panel_width = tabs ? width / 2 : width * 2 / 3;
    return {width - panel_width, toolbar_height, panel_width, height - toolbar_height};
  }
};
inline UiGeometry Geometry(int width, int height, bool toolbar, int buttons = 5) {
  bool portrait = width < height;
  return {width, height, toolbar ? (portrait ? 80 : 44) : 0,
          std::clamp(width / 12, 1, 80), buttons, portrait};
}
struct RecoveryGeometry { UiRect title, message, retry, home; };
inline RecoveryGeometry RecoveryBounds(int width,int height) {
  if(width<160 || height<120)return {};
  int w=std::min(480,width-32),h=std::min(180,height-16);
  int x=(width-w)/2,y=(height-h)/2,buttons=y+h-44,half=(w-12)/2;
  return {{x,y,w,24},{x,y+32,w,buttons-y-44},
          {x,buttons,half,44},{x+half+12,buttons,w-half-12,44}};
}
}  // namespace pen
#endif
