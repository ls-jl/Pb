// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_PAGE_CANVAS_H_
#define PEN_BROWSER_PAGE_CANVAS_H_
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
namespace pen {
struct PageCanvasGeometry {
  int x=0, y=0, width=0, height=0, clip_width=0, rail=0, max_pan=0;
};
inline constexpr std::array<const char16_t*,5> kPageRatios = {
    u"",u"16:9",u"4:3",u"1:1",u"9:16"};
inline constexpr std::array<int,9> kPageZoomSteps = {50,60,75,90,100,110,125,140,150};
inline PageCanvasGeometry PageCanvasBounds(int width,int height,int ratio,int pan) {
  if (width<=0 || height<=0) return {};
  if (ratio<=0 || ratio>=static_cast<int>(kPageRatios.size()))
    return {0,0,width,height,width,0,0};
  constexpr std::array<double,5> ratios={0,16./9,4./3,1,9./16};
  const double aspect=ratios[ratio];
  const double budget=2. * width * height;
  const auto calculate=[&](int available) {
    const double w=std::min({double(available),2048.,2048.*aspect,std::sqrt(budget*aspect)});
    return std::array{std::max(1,int(w)),std::max(1,int(w/aspect))};
  };
  auto bounds=calculate(width);
  const int rail=bounds[1]>height && width>=120?36:0;
  if (rail) bounds=calculate(width-rail);
  const int maximum=std::max(0,bounds[1]-height);
  return {(width-rail-bounds[0])/2,maximum?-std::clamp(pan,0,maximum):
      (height-bounds[1])/2,bounds[0],bounds[1],width-rail,rail,maximum};
}
}  // namespace pen
#endif
