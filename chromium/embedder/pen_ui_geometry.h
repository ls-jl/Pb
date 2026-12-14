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
#ifndef PEN_BROWSER_UI_GEOMETRY_H_
#define PEN_BROWSER_UI_GEOMETRY_H_
#include <algorithm>
#include <array>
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
// The overflow menu sheet: a current-page card with two chips, eight
// destinations and a separate power control. Rects are sheet-relative;
// `origin` places the sheet on screen for rounded-corner avoidance. Landscape
// puts the card beside a 3x3 grid whose last cell is power (never a 2x5
// fallback, which would leave a hole); portrait stacks
// the card over a 4x2 grid and a full-width power row, or on narrow sheets a
// 3x3 grid whose last cell is power. The panel is sized to content_height.
struct MenuSheetLayout {
  UiRect card, title, bookmark, permissions;
  std::array<UiRect,8> tiles;
  UiRect power;
  int content_height;
};
inline MenuSheetLayout LayoutMenuSheet(int width,int height,bool portrait,double scale,
                                       ScreenSafety screen,int origin_x,int origin_y) {
  const auto dp=[scale](int pixels){return static_cast<int>(pixels*scale+.5);};
  const int pad=dp(12),gap=dp(8),touch=std::max(44,dp(48));
  // Horizontal limits of a band after the rounded mask, in sheet coordinates.
  const auto band=[&](int x,int y,int w,int h) {
    const auto safe=InsetPanelControl(screen,{origin_x+x,origin_y+y,w,h},origin_y,
                                      origin_y+std::max(height,y+h));
    return UiRect{safe.x-origin_x,y,safe.width,h};
  };
  MenuSheetLayout out{};
  if (!portrait) {
    // Always 3x3 (eight destinations and power), so no cell is ever empty.
    // Short screens shrink the vertical padding, then the rows, down to the
    // 44 px touch minimum; tiles then lay out their icon beside the label.
    const int pad_y=std::clamp((height-3*44-2*gap)/2,4,pad);
    const int cell_h=std::max(44,(height-2*pad_y-2*gap)/3);
    const int grid_h=3*cell_h+2*gap;
    const int card_width=std::max(touch*2+gap*3,(width-3*pad)*38/100);
    out.card=band(pad,pad_y,card_width,grid_h);
    const int chips_y=out.card.y+out.card.height-gap-touch;
    out.title={out.card.x+gap+dp(4),out.card.y+gap,std::max(1,out.card.width-2*gap-dp(8)),
               std::max(1,chips_y-out.card.y-2*gap)};
    const int chip=(out.card.width-3*gap)/2;
    out.bookmark={out.card.x+gap,chips_y,chip,touch};
    out.permissions={out.card.x+2*gap+chip,chips_y,out.card.width-3*gap-chip,touch};
    const int grid_x=out.card.x+out.card.width+pad;
    const int grid_w=std::max(1,width-pad-grid_x);
    for (int i=0;i<9;++i) {
      const int row=i/3,column=i%3;
      const int y=pad_y+row*(cell_h+gap);
      const auto safe=band(grid_x,y,grid_w,cell_h);
      const int left=safe.x+(safe.width+gap)*column/3;
      const int right=safe.x+(safe.width+gap)*(column+1)/3-gap;
      const UiRect cell{left,y,std::max(1,right-left),cell_h};
      if (i<8) out.tiles[i]=cell; else out.power=cell;
    }
    out.content_height=std::max(height,pad_y+grid_h+pad_y);
    return out;
  }
  const int title_h=dp(56);
  const int card_h=gap+title_h+gap+touch+gap;
  out.card=band(pad,pad,std::max(1,width-2*pad),card_h);
  out.title={out.card.x+gap+dp(4),out.card.y+gap,std::max(1,out.card.width-2*gap-dp(8)),title_h};
  const int chip=(out.card.width-3*gap)/2;
  const int chips_y=out.card.y+gap+title_h+gap;
  out.bookmark={out.card.x+gap,chips_y,chip,touch};
  out.permissions={out.card.x+2*gap+chip,chips_y,out.card.width-3*gap-chip,touch};
  const int columns=width/scale<360 ? 3 : 4;
  const int cell_h=std::max(touch,dp(84));
  int y=out.card.y+out.card.height+pad;
  for (int i=0;i<8;++i) {
    const int row=i/columns,column=i%columns;
    const int cell_y=y+row*(cell_h+gap);
    const auto safe=band(pad,cell_y,std::max(1,width-2*pad),cell_h);
    const int left=safe.x+(safe.width+gap)*column/columns;
    const int right=safe.x+(safe.width+gap)*(column+1)/columns-gap;
    out.tiles[i]={left,cell_y,std::max(1,right-left),cell_h};
  }
  if (columns==3) {
    // Eight tiles leave the ninth cell of a 3x3 grid free: power takes it
    // instead of an extra row, so the grid has no hole.
    const int cell_y=y+2*(cell_h+gap);
    const auto safe=band(pad,cell_y,std::max(1,width-2*pad),cell_h);
    const int left=safe.x+(safe.width+gap)*2/3;
    out.power={left,cell_y,std::max(1,safe.x+safe.width-left),cell_h};
    out.content_height=cell_y+cell_h+pad;
    return out;
  }
  y+=2*(cell_h+gap);
  out.power=band(pad,y,std::max(1,width-2*pad),touch);
  out.content_height=y+touch+pad;
  return out;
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
