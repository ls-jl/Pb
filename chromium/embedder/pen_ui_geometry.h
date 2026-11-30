// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_UI_GEOMETRY_H_
#define PEN_BROWSER_UI_GEOMETRY_H_
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <utility>
#include "pen_screen_safety.h"

namespace pen {
inline constexpr int kPageProgressHeight = 3;
enum class ToolbarMode { kHidden, kCapsule, kExpanded };
struct ToolbarPresentation {
  ToolbarMode style = ToolbarMode::kCapsule;
  bool hidden = false;
  bool fullscreen_reveal = false;
  ToolbarMode Mode(bool fullscreen) const {
    return (fullscreen ? !fullscreen_reveal : hidden) ? ToolbarMode::kHidden : style;
  }
  void Toggle(bool fullscreen) {
    if (fullscreen) fullscreen_reveal = !fullscreen_reveal;
    else hidden = !hidden;
  }
};
struct UiRect { int x; int y; int width; int height; };
struct UiGeometry {
  int width;
  int height;
  int toolbar_height;
  int button_width;
  int button_count;
  bool portrait;
  ToolbarMode mode;
  bool rounded = false;
  int TopEdge() const { return std::max(8, std::min(width, height) / 25); }
  UiRect Capsule() const {
    int w = std::max(1, std::min(420, width - 16));
    return {(width - w) / 2, TopEdge(), w, 28};
  }
  UiRect Address() const {
    return portrait ? UiRect{4, TopEdge(), width - 8, 30} :
        UiRect{4, TopEdge(), width - button_count * button_width - 8, 32};
  }
  UiRect Permission(bool expanded) const {
    auto slot = Address();
    int available = std::max(28, slot.width - 100);
    return {slot.x, slot.y, expanded ? std::min(220, available) : 28, slot.height};
  }
  UiRect AddressWithPermission(bool expanded) const {
    auto slot = Address();
    int reserved = Permission(expanded).width + 4;
    return {slot.x + reserved, slot.y, std::max(1, slot.width - reserved), slot.height};
  }
  UiRect Button(int index) const {
    int start = portrait ? width * index / button_count : width - (button_count - index) * button_width;
    int end = portrait ? width * (index + 1) / button_count : start + button_width;
    return {start + 2, portrait ? TopEdge() + 32 : TopEdge(), end - start - 4, 32};
  }
  UiRect Content() const {
    if(!rounded)return {0,toolbar_height,width,height-toolbar_height};
    const ScreenSafety safety{width,height,rounded};
    const int top=std::min(height,std::max(toolbar_height,safety.corner_inset()));
    const int bottom=std::min(height-top,safety.corner_inset());
    return safety.Fit(UiRect{0,top,width,height-top-bottom});
  }
  UiRect Progress() const { return {0, toolbar_height, width, kPageProgressHeight}; }
  UiRect Panel(bool tabs) const {
    if (portrait) {
      int available = std::max(0, height - toolbar_height);
      return {0,toolbar_height,width,available-std::min(available,height/5)};
    }
    int panel_width = tabs ? width / 2 : width * 2 / 3;
    return {width-panel_width,toolbar_height,panel_width,std::max(0,height-toolbar_height)};
  }
  UiRect PanelContent(bool tabs) const {
    // The native ScrollView has a one-pixel border on each edge.
    const auto panel = Panel(tabs);
    return {panel.x + 1, panel.y + 1, std::max(0, panel.width - 2),
            std::max(0, panel.height - 2)};
  }
};
inline UiRect InsetPanelControl(ScreenSafety screen,UiRect control,int visible_top,int visible_bottom) {
  const int top=std::clamp(control.y,visible_top,visible_bottom);
  const int bottom=std::clamp(control.y+control.height,top,visible_bottom);
  const int inset=screen.side_inset(top,bottom-top);
  const int left=std::max(control.x,inset);
  const int right=std::min(control.x+control.width,screen.width-inset);
  return {left,control.y,std::max(0,right-left),control.height};
}
inline UiGeometry Geometry(int width, int height, ToolbarMode mode, int buttons = 5) {
  bool portrait = width < height;
  int top = std::max(8, std::min(width, height) / 25);
  int toolbar = mode == ToolbarMode::kHidden ? 0 : mode == ToolbarMode::kCapsule ?
      top + 31 : portrait ? std::max(80, top + 66) : std::max(44, top + 34);
  return {width, height, std::min(height, toolbar),
          std::clamp(width / 12, 1, 80), buttons, portrait, mode};
}
inline UiGeometry Geometry(int width, int height, bool toolbar, int buttons = 5) {
  return Geometry(width, height, toolbar ? ToolbarMode::kExpanded : ToolbarMode::kHidden, buttons);
}
inline int TabsContentHeight(size_t count) {
  constexpr int maximum = std::numeric_limits<int>::max();
  return count > static_cast<size_t>((maximum - 8) / 64) ? maximum :
      static_cast<int>(count) * 64 + 8;
}
inline std::pair<size_t, size_t> TabsVisibleRows(size_t count, int offset, int viewport) {
  const int64_t y = std::max(0, offset);
  const int64_t bottom = std::min<int64_t>(std::numeric_limits<int>::max() - 64,
                                           y + std::max(0, viewport));
  const size_t first = std::min(count, static_cast<size_t>(std::max<int64_t>(0, y / 64 - 2)));
  const size_t last = std::min(count, static_cast<size_t>(bottom / 64 + 3));
  return {std::min(first, last), last};
}
inline int TabsSelectionOffset(size_t count, size_t active, int viewport) {
  const int maximum = std::max(0, TabsContentHeight(count) - std::max(0, viewport));
  if (!count || !active) return 0;
  if (active >= count - 1) return maximum;
  const auto row = std::min(active, static_cast<size_t>(std::numeric_limits<int>::max() / 64));
  return static_cast<int>(std::clamp<int64_t>(8 + static_cast<int64_t>(row) * 64 + 28 -
      std::max(0, viewport) / 2, 0, maximum));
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
