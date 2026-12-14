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
#ifndef PEN_BROWSER_PAGE_CANVAS_H_
#define PEN_BROWSER_PAGE_CANVAS_H_
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include "pen-page-tools-edge.h"
#include "pen_capsule.h"
#include "pen_screen_safety.h"
namespace pen {
struct PageCanvasGeometry {
  int x=0, y=0, width=0, height=0, clip_width=0, rail=0, max_pan=0;
};
inline constexpr std::array<const char16_t*,4> kPageRatios = {
    u"",u"16:9",u"4:3",u"9:16"};
inline constexpr size_t kPageToolsRatioCells = kPageRatios.size()+1;
inline constexpr int kPageToolsPadding = 8;
inline constexpr int kPageToolsGap = 8;
inline constexpr int kPageToolsButtonHeight = 44;
inline constexpr int kPageToolsAddressRowHeight = 48;
inline constexpr int kPageToolsBorder = 1;
inline constexpr int kPageToolsColumnGap = 4;
inline constexpr int kPageCanvasRailHitWidth = 32;
int PageToolsRightInset();
inline int PageToolsRatioColumns(int panel_width) {
  return panel_width < 296 ? 3 : 5;
}
inline int PageToolsContentHeight(int panel_width) {
  const int columns=PageToolsRatioColumns(panel_width);
  const int ratio_rows=(static_cast<int>(kPageToolsRatioCells)+columns-1)/columns;
  return 2*kPageToolsPadding+kPageToolsAddressRowHeight+
      (3+ratio_rows)*(kPageToolsGap+kPageToolsButtonHeight);
}
inline int PageToolsContentWidth(int panel_width) {
  return std::max(0,panel_width-2*kPageToolsBorder);
}
inline int PageToolsCellWidth(int panel_width,int column,int span=1) {
  const int columns=PageToolsRatioColumns(panel_width);
  const int available=std::max(0,PageToolsContentWidth(panel_width)-2*kPageToolsPadding-
      (columns-1)*kPageToolsColumnGap);
  return available*(column+span)/columns-available*column/columns+
      (span-1)*kPageToolsColumnGap;
}
inline ScreenRect PageToolsBounds(ScreenSafety screen,bool phone=false,int navigation_height=0) {
  if (screen.width<=0 || screen.height<=0) return {};
  const int toolbar_bottom=CapsuleBounds(screen.width,screen.height,0,0,0,0,
      false,true,screen.rounded,false,UsesLargeNavigation(screen.width,screen.height,phone),
      navigation_height,-1,screen.height>screen.width).panel_top;
  const int edge=std::max(8,screen.corner_inset());
  const int top=std::clamp(std::max(toolbar_bottom,edge),0,screen.height);
  const int available=std::max(0,screen.height-top-edge);
  const int safe_side=std::max(8,screen.side_inset(top,available));
  const int width=std::max(0,std::min(336,screen.width-2*safe_side));
  const int height=std::min(available,PageToolsContentHeight(width)+2*kPageToolsBorder);
  return {std::max(0,screen.width-safe_side-width),top,width,height};
}
inline ScreenRect PageToolsAudioBounds(ScreenSafety screen,ScreenRect anchor,int rows) {
  if (rows<=0 || anchor.width<=0 || anchor.height<=0) return {};
  const int edge=std::max(8,screen.corner_inset());
  const int down=std::max(0,screen.height-edge-anchor.y-anchor.height-4);
  const int up=std::max(0,anchor.y-edge-4);
  const int desired=std::min(rows,screen.height/kPageToolsButtonHeight+1)*kPageToolsButtonHeight+2;
  const bool below=down>=desired || (up<desired && down>=up);
  const int height=std::min(desired,below?down:up);
  const int top=below?anchor.y+anchor.height+4:anchor.y-height-4;
  return screen.Fit(ScreenRect{anchor.x,top,anchor.width,height});
}
inline ScreenRect PageCanvasRailBounds(ScreenSafety screen,int rail,int right_inset=0) {
  if (rail<=0) return {};
  const int top=std::max(52,screen.radius());
  const int bottom=std::max(12,screen.radius());
  const int edge=std::max(screen.margin(),
      pen_tools_edge_lane(screen.width,screen.height,right_inset));
  return {screen.width-rail,top,std::max(0,rail-edge),
          std::max(0,screen.height-top-bottom)};
}

struct PageCanvasThumb {
  int top=0, length=0, travel=0;
  int PanForDrag(int y,int grab,int max_pan) const {
    if (!travel) return 0;
    return static_cast<int>((int64_t{std::clamp(y-grab,0,travel)}*max_pan+
                             travel/2)/travel);
  }
};
inline PageCanvasThumb PageCanvasThumbBounds(int track,int viewport,
                                             int max_pan,int pan) {
  if (track<2 || viewport<=0 || max_pan<=0) return {};
  const int length=std::clamp(track*viewport/(viewport+max_pan),
                              std::min(32,track-1),track-1);
  const int travel=track-length;
  const int top=static_cast<int>((int64_t{std::clamp(pan,0,max_pan)}*travel+
                                 max_pan/2)/max_pan);
  return {top,length,travel};
}

inline PageCanvasGeometry PageCanvasBounds(int width,int height,int ratio,int pan,
                                          bool fit=false,int right_inset=0) {
  if (width<=0 || height<=0) return {};
  if (ratio<=0 || ratio>=static_cast<int>(kPageRatios.size()))
    return {0,0,width,height,width,0,0};
  constexpr std::array<std::array<int,2>,4> units={{{0,0},{16,9},{4,3},{9,16}}};
  const auto [x_unit,y_unit]=units[ratio];
  if (fit) {
    const int scale=std::min(std::min(width,2048)/x_unit,std::min(height,2048)/y_unit);
    if (!scale) return {0,0,width,height,width,0,0};
    const int w=scale*x_unit,h=scale*y_unit;
    return {(width-w)/2,(height-h)/2,w,h,width,0,0};
  }
  const double aspect=static_cast<double>(x_unit)/y_unit;
  const double budget=2. * width * height;
  const auto calculate=[&](int available) {
    const double w=std::min({double(available),2048.,2048.*aspect,std::sqrt(budget*aspect)});
    return std::array{std::max(1,int(w)),std::max(1,int(w/aspect))};
  };
  auto bounds=calculate(width);
  int rail=0;
  if (bounds[1]>height) {
    const int lane=kPageCanvasRailHitWidth+
        pen_tools_edge_lane(width,height,right_inset);
    const auto narrower=calculate(width-lane);
    if (width>=120 && narrower[1]>height) {
      rail=lane;
      bounds=narrower;
    } else {
      // Near a perfect fit, do not reserve space for an unusable pan control.
      bounds=calculate(std::min(width,std::max(1,int(height*aspect))));
    }
  }
  const int maximum=std::max(0,bounds[1]-height);
  return {(width-rail-bounds[0])/2,maximum?-std::clamp(pan,0,maximum):
      (height-bounds[1])/2,bounds[0],bounds[1],width-rail,rail,maximum};
}

inline constexpr int kPageZoomMin=25,kPageZoomMax=175,kPageZoomStep=5;
inline constexpr int64_t kPageZoomCadenceMs=200;
inline int StepPageZoom(int percent,int direction) {
  return std::clamp(std::clamp(percent,kPageZoomMin,kPageZoomMax)+
                    (direction<0?-kPageZoomStep:direction>0?kPageZoomStep:0),
                    kPageZoomMin,kPageZoomMax);
}
struct PageZoomUpdate {
  int pending=-1;
  int64_t next_allowed=0;
  bool in_flight=false;
  int64_t delay(int64_t now) const { return std::max<int64_t>(0,next_allowed-now); }
  void Request(int value) { pending=value; }
  int Take(int64_t now) {
    if (pending<0 || in_flight || delay(now)) return -1;
    const int value=pending;
    pending=-1;
    next_allowed=now+kPageZoomCadenceMs;
    return value;
  }
};
}  // namespace pen
#endif
