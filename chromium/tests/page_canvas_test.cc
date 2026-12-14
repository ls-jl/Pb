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
#include "../embedder/pen_page_canvas.h"
#include <cassert>
#include <string_view>

int main() {
  assert(pen::StepPageZoom(100,-1)==95 && pen::StepPageZoom(100,1)==105);
  for(int percent=25;percent<=175;percent+=5) {
    assert(pen::StepPageZoom(percent,-1)==std::max(25,percent-5));
    assert(pen::StepPageZoom(percent,1)==std::min(175,percent+5));
    assert(pen::StepPageZoom(percent,0)==percent);
  }
  assert(pen::StepPageZoom(-100,-1)==25 && pen::StepPageZoom(1000,1)==175);
  pen::PageZoomUpdate zoom;
  zoom.Request(25);assert(zoom.Take(1000)==25);
  for(int i=1;i<200;++i) {
    zoom.Request(25+5*(i%31));
    assert(zoom.Take(1000+i)==-1 && zoom.delay(1000+i)==200-i);
  }
  zoom.Request(175);
  assert(zoom.Take(1200)==175);  // Release follows the same rate limit.
  zoom.Request(0);assert(zoom.Take(1399)==-1);
  assert(zoom.Take(1400)==0);
  zoom.in_flight=true;
  zoom.Request(105);zoom.Request(110);zoom.Request(125);
  assert(zoom.Take(2000)==-1 && zoom.pending==125);
  zoom.in_flight=false;assert(zoom.Take(2000)==125);
  zoom.Request(125);zoom={};assert(zoom.Take(2240)==-1);  // New document.
  assert(pen::kPageRatios[3]==std::u16string_view(u"9:16"));
  assert(pen::kPageToolsRatioCells==5);
  for (const auto [w,h] : std::array<std::array<int,2>,8>{{
      {960,266},{266,960},{936,280},{280,936},{568,1210},{1210,568},{640,260},{2048,600}}}) {
    auto actual=pen::PageCanvasBounds(w,h,0,100);
    assert(actual.width==w && actual.height==h && actual.y==0 && !actual.rail);
    for (const bool rounded : {false,true}) {
      const pen::ScreenSafety screen{w,h,rounded};
        const auto panel=pen::PageToolsBounds(screen);
        const int safe_side=screen.side_inset(panel.y,panel.height);
        assert(panel.x>=safe_side && panel.x+panel.width<=w-safe_side);
        for (const double progress : {0.,.5,1.}) {
          for (const bool visible : {false,true}) {
            const auto capsule=pen::CapsuleBounds(w,h,progress,200,400,50,true,visible,rounded,
                false,pen::UsesLargeNavigation(w,h,false),0,-1,h>w);
            assert(panel.y>=capsule.panel_top);
          }
        }
        assert(panel.y+panel.height<=h-8);
        const int columns=pen::PageToolsRatioColumns(panel.width);
        assert(pen::PageToolsContentWidth(panel.width)+2*pen::kPageToolsBorder==panel.width);
        // Allow at least 52 px per button after border, padding and gaps.
        assert((panel.width-2*(pen::kPageToolsBorder+pen::kPageToolsPadding)-
                4*(columns-1))/columns>=52);
        int grid_width=(columns-1)*pen::kPageToolsColumnGap;
        for(int column=0;column<columns;++column)
          grid_width+=pen::PageToolsCellWidth(panel.width,column);
        assert(grid_width==pen::PageToolsContentWidth(panel.width)-2*pen::kPageToolsPadding);
        const int selector=pen::PageToolsCellWidth(panel.width,0,columns-1);
        const int mute=pen::PageToolsCellWidth(panel.width,columns-1);
        assert(selector+pen::kPageToolsColumnGap+mute==grid_width);
        const int content=pen::PageToolsContentHeight(panel.width);
        assert(panel.height>0 && panel.height<=content+2*pen::kPageToolsBorder);
    }
    const auto native_fit=pen::PageCanvasBounds(w,h,0,100,true);
    assert(native_fit.width==w && native_fit.height==h && native_fit.y==0 && !native_fit.rail);
    constexpr std::array<std::array<int,2>,4> units={{{0,0},{16,9},{4,3},{9,16}}};
    for (int ratio=1;ratio<static_cast<int>(pen::kPageRatios.size());++ratio) {
      const auto top=pen::PageCanvasBounds(w,h,ratio,0);
      const auto bottom=pen::PageCanvasBounds(w,h,ratio,99999);
      const auto fit=pen::PageCanvasBounds(w,h,ratio,99999,true);
      const auto [u,v]=units[ratio];
      assert(fit.width+fit.x*2<=w && fit.height+fit.y*2<=h);
      assert(fit.x==(w-fit.width)/2 && fit.y==(h-fit.height)/2);
      assert(fit.width*v==fit.height*u && fit.width<=2048 && fit.height<=2048);
      assert(fit.width+u>std::min(w,2048) || fit.height+v>std::min(h,2048));
      assert(fit.clip_width==w && fit.max_pan==0 && fit.rail==0);
      assert(top.width<=top.clip_width && top.width<=2048 && top.height<=2048);
      assert(top.width*top.height<=2*w*h);
      assert(top.width==bottom.width && top.height==bottom.height);
      assert(top.x==bottom.x && top.x>=0 && top.x+top.width<=top.clip_width);
      assert(top.max_pan==(std::max(0,top.height-h)));
      if (top.max_pan>0) {
        assert(top.rail>0 && top.y==0 && bottom.height+bottom.y==h);
        const auto rail=pen::PageCanvasRailBounds({w,h,false},top.rail);
        assert(rail.x==top.clip_width && rail.width==pen::kPageCanvasRailHitWidth);
        assert(rail.x+rail.width<=w-pen_tools_edge_strip(std::min(w,h)));
        const int track=rail.height;
        assert(track>h/2);
        const auto thumb=pen::PageCanvasThumbBounds(track,h,top.max_pan,0);
        const int grab=thumb.length/2;
        assert(thumb.length>=32 && thumb.travel>0 && thumb.top==0);
        assert(thumb.PanForDrag(grab,grab,top.max_pan)==0);
        const int mid=thumb.PanForDrag(grab+thumb.travel/2,grab,top.max_pan);
        assert(mid>0 && mid<top.max_pan);
        assert(pen::PageCanvasBounds(w,h,ratio,mid).y==-mid);
        const int end=thumb.PanForDrag(grab+track+23,grab,top.max_pan);
        assert(end==top.max_pan);
        assert(pen::PageCanvasThumbBounds(track,h,end,end).top+thumb.length==track);
      } else {
        assert(top.rail==0 && top.clip_width==w);
        assert(top.y==bottom.y && top.y>=0 && top.y+top.height<=h);
      }
    }
  }
  const auto constrained=pen::PageCanvasBounds(936,280,3,0);
  assert(constrained.height>280 && constrained.width<936);
  const auto fitted=pen::PageCanvasBounds(936,280,3,300,true);
  assert(fitted.width==153 && fitted.height==272 && fitted.rail==0);
  const auto near_fit=pen::PageCanvasBounds(375,266,2,0);
  assert(near_fit.width<=375 && near_fit.height<=266 && near_fit.rail==0);
  assert(pen::PageCanvasThumbBounds(1,280,100,0).length==0);
  const auto rotated=pen::PageCanvasBounds(1210,568,3,0,false,21);
  auto rail=pen::PageCanvasRailBounds({1210,568,true},rotated.rail,21);
  assert(rail.width==pen::kPageCanvasRailHitWidth);
  assert(rail.x+rail.width==1210-pen_tools_edge_lane(1210,568,21));
  assert(pen_tools_edge_contains(280,936,21,pen_tools_edge_marker(280,936,21)+1,280));
  assert(!pen_tools_edge_contains(280,936,21,276,280));
  const auto down=pen::PageToolsAudioBounds({568,1210,true},{320,280,190,44},4);
  assert(down.y>=324 && down.height==4*pen::kPageToolsButtonHeight+2 && down.width==190);
  const auto up=pen::PageToolsAudioBounds({936,280,false},{680,210,190,44},3);
  assert(up.y+up.height<210 && up.height==3*pen::kPageToolsButtonHeight+2);
  const auto clipped=pen::PageToolsAudioBounds({280,280,false},{60,126,180,44},20);
  assert(clipped.height>0 && clipped.height<20*pen::kPageToolsButtonHeight);
}
