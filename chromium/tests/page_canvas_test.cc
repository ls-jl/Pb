// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "../embedder/pen_page_canvas.h"
#include <cassert>

int main() {
  for (const auto [w,h] : std::array<std::array<int,2>,8>{{
      {960,266},{266,960},{936,280},{280,936},{568,1210},{1210,568},{640,260},{2048,600}}}) {
    auto actual=pen::PageCanvasBounds(w,h,0,100);
    assert(actual.width==w && actual.height==h && actual.y==0 && !actual.rail);
    for (int ratio=1;ratio<=4;++ratio) {
      const auto top=pen::PageCanvasBounds(w,h,ratio,0);
      const auto bottom=pen::PageCanvasBounds(w,h,ratio,99999);
      assert(top.width<=top.clip_width && top.width<=2048 && top.height<=2048);
      assert(top.width*top.height<=2*w*h);
      assert(top.width==bottom.width && top.height==bottom.height);
      assert(top.x==bottom.x && top.x>=0 && top.x+top.width<=top.clip_width);
      assert(top.max_pan==(std::max(0,top.height-h)));
      if (top.max_pan>0) {
        assert(top.rail>0 && top.y==0 && bottom.height+bottom.y==h);
      } else {
        assert(top.y==bottom.y && top.y>=0 && top.y+top.height<=h);
      }
    }
  }
  const auto constrained=pen::PageCanvasBounds(936,280,4,0);
  assert(constrained.height>280 && constrained.width<936);
}
