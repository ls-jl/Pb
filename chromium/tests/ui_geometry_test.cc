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
#include "pen_ui_geometry.h"
#include "pen_overflow_paging.h"
#include "pen_capsule.h"
#include <algorithm>
#include <cstring>
#include <vector>
#include <array>
#include <cassert>
#include <limits>

int main() {
  assert(pen::TabsContentHeight(12)==776);
  assert(pen::TabsSelectionOffset(12,0,222)==0);
  assert(pen::TabsSelectionOffset(12,6,222)==309);
  assert(pen::TabsSelectionOffset(12,11,222)==554);
  assert(pen::TabsSelectionOffset(1,0,222)==0);
  assert(pen::TabsContentHeight(std::numeric_limits<size_t>::max())==std::numeric_limits<int>::max());
  assert(pen::TabsSelectionOffset(std::numeric_limits<size_t>::max(),
      std::numeric_limits<size_t>::max(),222)==std::numeric_limits<int>::max()-222);
  for (const size_t count : {8, 50, 100}) {
    for (const int viewport : {222, 880}) {
      for (size_t active : {size_t{0}, count / 2, count - 1}) {
        auto [first, last] = pen::TabsVisibleRows(count,
            pen::TabsSelectionOffset(count, active, viewport), viewport);
        assert(first <= active && active < last && last <= count);
        assert(last - first <= (static_cast<size_t>(viewport) + 63) / 64 + 5);
      }
    }
  }
  {
    pen::OverflowPaging paging;
    paging.Begin();paging.Move(-100,640);paging.End(640,.2);paging.Advance(.25);
    assert(paging.page()==1 && paging.offset()>0);
    const float visible=paging.offset()-paging.page()*640;
    paging.Begin();
    assert(paging.offset()-paging.page()*640==visible && "Interrupting a snap must preserve visible content");
    paging.Advance(.9);
    assert(paging.offset()-paging.page()*640==visible && "A cancelled tick must not overwrite the drag");
  }
  for(int width:{177,378,640,806}) {
    pen::OverflowPaging paging;
    paging.Move(-100,width);assert(paging.offset()==0);
    assert(!paging.End(width,.01));
    paging.Begin();paging.Move(-10,width);paging.End(width,.1);
    assert(paging.page()==0);
    paging.Advance(1);assert(paging.offset()==0 && !paging.animating());
    paging.Begin();paging.Move(-10,width);paging.End(width,.01);
    assert(paging.page()==1 && paging.animating());
    paging.Advance(.25);
    float offset=paging.offset();
    paging.Begin();paging.Move(2,width);
    assert(paging.offset()==offset+2);
    paging.End(width,1);
    assert(paging.page()==1 && "An old offset must not synthesize a new fling");
    const float old=paging.offset();
    assert(!paging.End(width,.001) && paging.page()==1 && paging.offset()==old && paging.animating());
    paging.Advance(.25);offset=paging.offset();
    paging.Begin();paging.Move(60,width);
    const float visible=-width+paging.offset();
    paging.End(width,.2);
    assert(paging.page()==0 && std::abs(paging.offset()-visible)<.001);
    paging.Advance(1);assert(paging.offset()==0);
    paging.Begin();paging.Move(5000,width);assert(paging.offset()==0);
    paging.Move(std::numeric_limits<float>::quiet_NaN(),width);assert(paging.offset()==0);
    assert(!paging.End(width,1));
    paging.Begin();paging.Move(-5000,width);paging.End(width,1);
    assert(paging.page()==1 && paging.offset()==0 && !paging.animating());
    paging.Begin();paging.Move(-100,width);assert(paging.offset()==0);
    paging.End(width,.01);assert(paging.page()==1);
    for(int i=0;i<100;++i) {
      paging.Begin();paging.Move(i%2?100:-100,width);paging.End(width,.1);paging.Advance(.25);
      const float position=paging.offset()-paging.page()*width;
      paging.Begin();assert(paging.offset()-paging.page()*width==position);
      paging.Advance(.75);assert(paging.offset()-paging.page()*width==position);
      paging.Move(i%2?-20:20,width);paging.End(width,.1);paging.Advance(1);
      assert(paging.offset()==0 && paging.page()>=0 && paging.page()<=1);
    }
  }
  for (auto size : {std::array{960,266}, std::array{266,960}, std::array{568,1210},
                   std::array{1210,568}, std::array{280,936}, std::array{936,280}}) {
    for (int buttons : {4,5}) {
      auto geometry = pen::Geometry(size[0], size[1], true, buttons);
      auto capsule = pen::Geometry(size[0], size[1], pen::ToolbarMode::kCapsule, buttons);
      assert(capsule.Capsule().y >= capsule.TopEdge());
      assert(capsule.Capsule().y + capsule.Capsule().height <= capsule.toolbar_height);
      assert(capsule.toolbar_height < geometry.toolbar_height);
      assert(geometry.Address().y >= geometry.TopEdge());
      auto content = geometry.Content();
      auto recovery=pen::RecoveryBounds(content.width,content.height);
      for(auto rect:{recovery.title,recovery.message,recovery.retry,recovery.home}) {
        assert(rect.x>=0 && rect.y>=0 && rect.width>0 && rect.height>0);
        assert(rect.x+rect.width<=content.width && rect.y+rect.height<=content.height);
      }
      assert(recovery.title.y+recovery.title.height<=recovery.message.y);
      assert(recovery.message.y+recovery.message.height<=recovery.retry.y);
      assert(recovery.retry.height==44 && recovery.home.height==44);
      assert(recovery.retry.x+recovery.retry.width<recovery.home.x);
      assert(content.y == geometry.toolbar_height && content.height + content.y == size[1]);
      auto address = geometry.Address();
      assert(address.x >= 0 && address.width > 0 && address.x + address.width <= size[0]);
      for (bool expanded : {false,true}) {
        const auto permission = geometry.Permission(expanded);
        const auto url = geometry.AddressWithPermission(expanded);
        assert(permission.x == address.x && permission.y == address.y);
        assert(permission.height == address.height && url.height == address.height);
        assert(permission.width == (expanded ? std::min(220,std::max(28,address.width-100)) : 28));
        assert(url.width > 0 && permission.x + permission.width + 4 == url.x);
        assert(url.y == address.y && url.x + url.width == address.x + address.width);
        assert(permission.y + permission.height <= geometry.toolbar_height);
        for (int i = 0; i < buttons; ++i) {
          const auto button = geometry.Button(i);
          for (auto rect : {permission,url})
            assert(rect.x + rect.width <= button.x || button.x + button.width <= rect.x ||
                   rect.y + rect.height <= button.y || button.y + button.height <= rect.y);
        }
        // Adding/expanding the status only subdivides the old URL slot.
        const auto web = geometry.Content();
        assert(web.x == 0 && web.y == geometry.toolbar_height);
        assert(web.width == size[0] && web.height == size[1] - web.y);
        assert(web.y == content.y && web.height == content.height);
      }
      for (int i = 0; i < buttons; ++i) {
        auto button = geometry.Button(i);
        assert(button.x >= 0 && button.x + button.width <= size[0]);
        assert(button.y >= 0 && button.y + button.height <= geometry.toolbar_height);
        if (i) assert(geometry.Button(i - 1).x + geometry.Button(i - 1).width <= button.x);
      }
      auto tabs = geometry.Panel(true);
      auto menu = geometry.Panel(false);
      auto rounded=geometry;
      rounded.rounded=true;
      for (bool is_tabs : {false, true}) {
        auto outer = geometry.Panel(is_tabs);
        auto rounded_outer=rounded.Panel(is_tabs);
        assert(rounded_outer.x==outer.x && rounded_outer.y==outer.y &&
               rounded_outer.width==outer.width && rounded_outer.height==outer.height);
        auto inside = geometry.PanelContent(is_tabs);
        assert(inside.x == outer.x + 1 && inside.y == outer.y + 1);
        assert(inside.width == outer.width - 2 && inside.height == outer.height - 2);
      }
      if (geometry.portrait) {
        for (auto panel : {tabs, menu}) {
          assert(panel.x == 0 && panel.width == size[0]);
          assert(panel.y == content.y && panel.height == content.height - size[1] / 5);
          assert(size[1] - panel.y - panel.height == size[1] / 5);
        }
      } else {
        assert(tabs.width == size[0] / 2 && tabs.x + tabs.width == size[0]);
        assert(menu.width == size[0] * 2 / 3 && menu.x + menu.width == size[0]);
        assert(tabs.y == content.y && menu.height == content.height);
      }
      auto hidden = pen::Geometry(size[0], size[1], false, buttons);
      assert(hidden.Content().y == 0 && hidden.Content().height == size[1]);
      if (hidden.portrait) {
        for (auto panel : {hidden.Panel(true), hidden.Panel(false)})
          assert(panel.x == 0 && panel.y == 0 && panel.width == size[0] &&
              panel.height == size[1] - size[1] / 5);
      }
    }
  }
  const pen::ScreenSafety rounded_phone{568,1210,true};
  const auto lower=pen::InsetPanelControl(rounded_phone,{8,1146,552,56},80,1210);
  const auto middle=pen::InsetPanelControl(rounded_phone,{8,600,552,56},80,1210);
  assert(lower.x>middle.x && lower.width<middle.width && lower.height==middle.height);
  assert(pen::RecoveryBounds(0,0).retry.width==0);
  // Pen UI scale follows the navigation bar's physical size, never below a
  // 320px-wide logical panel, and drives internal-page arrangement.
  assert(pen::UiScale(40,936,280)==1 && pen::UiScale(0,936,280)==1);
  assert(pen::UiScale(pen::NavigationHeightForDpi(244,false),936,280)==1.2);
  assert(pen::UiScale(72,4096,4096)==1.8 && pen::UiScale(34,4096,4096)==.85);
  assert(pen::UiScale(60,280,936)==.875 && pen::UiScale(60,568,1210)==1.5);
  assert(pen::UiScale(72,936,280)<=280/220.);
  assert(pen::UiTouch(.85)==44 && pen::UiTouch(1.5)==72 && pen::UiDp(13,1.5)==20);
  assert(!std::strcmp(pen::InternalPageLayout(936,280,1),"compact"));
  assert(!std::strcmp(pen::InternalPageLayout(1280,720,1),"wide"));
  assert(!std::strcmp(pen::InternalPageLayout(568,1210,1.5),"single"));
  assert(!std::strcmp(pen::InternalPageLayout(0,0,1),"single"));
  // Overflow sheet: everything reachable without paging, at every density.
  struct Case {int screen_w,screen_h;bool rounded;};
  for (const auto& c:{Case{936,280,false},Case{960,266,true},Case{568,1210,false},Case{568,1210,true},
                      Case{280,936,false}}) {
    for (int navigation:{34,40,48,60,72}) {
      const bool portrait=c.screen_w<c.screen_h;
      const double scale=pen::UiScale(navigation,c.screen_w,c.screen_h);
      const int top=navigation+8;
      const auto panel=portrait ? pen::UiRect{0,top,c.screen_w,c.screen_h-top-(c.screen_h-top)/5}
                                : pen::UiRect{0,top,c.screen_w*2/3,c.screen_h-top};
      const pen::ScreenSafety screen{c.screen_w,c.screen_h,c.rounded};
      const auto sheet=pen::LayoutMenuSheet(panel.width,panel.height,portrait,scale,screen,panel.x,panel.y);
      std::vector<pen::UiRect> rects{sheet.card,sheet.power};
      rects.insert(rects.end(),sheet.tiles.begin(),sheet.tiles.end());
      for (const auto& r:rects) {
        assert(r.x>=0 && r.y>=0 && r.width>0 && r.height>=44 && r.x+r.width<=panel.width);
        assert(r.y+r.height<=sheet.content_height);
        const auto safe=pen::InsetPanelControl(screen,{panel.x+r.x,panel.y+r.y,r.width,r.height},
                                               panel.y,panel.y+sheet.content_height);
        assert(safe.x==panel.x+r.x && safe.width==r.width);
      }
      for (size_t i=0;i<rects.size();++i)
        for (size_t j=i+1;j<rects.size();++j) {
          const auto& a=rects[i];const auto& b=rects[j];
          assert(a.x+a.width<=b.x || b.x+b.width<=a.x || a.y+a.height<=b.y || b.y+b.height<=a.y);
        }
      for (const auto& chip:{sheet.bookmark,sheet.permissions}) {
        assert(chip.height>=44 && chip.width>0);
        assert(chip.x>=sheet.card.x && chip.x+chip.width<=sheet.card.x+sheet.card.width);
        assert(chip.y>=sheet.card.y && chip.y+chip.height<=sheet.card.y+sheet.card.height);
      }
      assert(sheet.title.y+sheet.title.height<=sheet.bookmark.y);
      if (!portrait) assert(sheet.content_height==panel.height);
      {
        // No grid has an empty cell: a 3x3 grid (landscape, narrow portrait)
        // whose last cell is power, or 4x2 tiles over a full-width power row.
        std::vector<int> xs,ys;
        for (const auto& r:rects) if (&r!=&rects[0]) {xs.push_back(r.x);ys.push_back(r.y);}
        std::sort(xs.begin(),xs.end());std::sort(ys.begin(),ys.end());
        xs.erase(std::unique(xs.begin(),xs.end()),xs.end());ys.erase(std::unique(ys.begin(),ys.end()),ys.end());
        assert(ys.size()==3 && (xs.size()==3 || (portrait && xs.size()==4)));
        if (xs.size()==3) {
          assert(sheet.power.y==sheet.tiles[6].y && sheet.power.height==sheet.tiles[6].height);
        } else {
          assert(sheet.power.x==sheet.tiles[0].x && sheet.power.y>sheet.tiles[7].y);
          assert(sheet.power.x+sheet.power.width==sheet.tiles[3].x+sheet.tiles[3].width);
        }
        if (!portrait) assert(sheet.card.height==sheet.power.y+sheet.power.height-sheet.card.y);
        // Portrait panels are sized to the content; nothing below power.
        if (portrait) assert(sheet.content_height==sheet.power.y+sheet.power.height+pen::UiDp(12,scale) ||
                             sheet.content_height==sheet.power.y+sheet.power.height+static_cast<int>(12*scale+.5));
      }
    }
  }
}
