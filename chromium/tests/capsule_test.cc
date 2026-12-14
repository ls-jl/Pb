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
#include "pen_capsule.h"
#include <array>
#include <cassert>
#include <limits>

static void FreshTopPullOnly() {
  pen::PageHeadPull pull;
  pull.Begin(false);pull.Move(0,80,true);assert(!pull.End());
  pull.Begin(true);pull.Move(1,12,true);pull.Move(0,12,true);assert(pull.End());
  pull.Begin(true);pull.Move(0,25,true);pull.Move(0,-20,true);assert(!pull.End());
  pull.Begin(true);pull.Move(0,80,false);assert(!pull.End());
  pull.Begin(true);pull.Move(16,25,true);assert(!pull.End());
  pull.Begin(true);pull.Move(0,40,true);pull.Cancel();assert(!pull.End());
  pull.Begin(true);pull.Move(0,std::numeric_limits<double>::quiet_NaN(),true);assert(!pull.End());
}

static void DirectHorizontalSwipe() {
  pen::CapsuleHorizontalSwipe swipe;
  for(int height:{34,40,60,72})for(int direction:{-1,1}) {
    const double threshold=std::ceil(24.*height/40.);
    swipe.Begin(3,100,50,height,true);
    assert(!swipe.End(3,100+direction*(threshold-.01),50));
    swipe.Begin(3,100,50,height,true);
    assert(swipe.End(3,100+direction*threshold,50+threshold/2));
    swipe.Begin(3,100,50,height,true);
    assert(!swipe.End(3,100+direction*threshold,50+threshold));
    swipe.Begin(3,100,50,height,true);swipe.Move(3,100+direction*threshold*2,50);
    assert(!swipe.End(3,100,50)); // Reversal before release.
  }
  swipe.Begin(3,100,50,40,false);assert(!swipe.End(3,200,50));
  swipe.Begin(3,100,50,40,true);swipe.Cancel();assert(!swipe.End(3,200,50));
  swipe.Begin(3,100,50,40,true);assert(!swipe.End(4,200,50));
  swipe.Begin(3,100,50,40,true);
  assert(!swipe.End(3,std::numeric_limits<double>::quiet_NaN(),50));
}

static void PageViewportCommitsOnlyAtEndpoints() {
  for (const auto [w,h]:std::array<std::array<int,2>,8>{{
      {266,960},{960,266},{280,936},{936,280},{568,1210},{1210,568},{280,936},{936,280}}}) {
    const bool rounded=w==568 || h==568;
    pen::CapsuleState state;
    auto commit=[&](int old,bool visible=true,bool full=false,bool handle=false) {
      return pen::CommitPageViewportTop(old,h,visible,full,handle,state,
          pen::CapsuleBounds(w,h,state.progress(),90,180,40,false,visible,rounded,false,rounded));
    };
    state.SetExpanded(true);state.SetProgress(0);
    const int expanded=commit(0);
    assert(expanded>0);
    state.Begin();state.Move(-96);
    assert(commit(expanded)==expanded);
    state.End();
    state.SetProgress(.7);
    assert(commit(expanded)==expanded);
    state.SetProgress(1);
    assert(commit(expanded,true,false,true)==expanded);
    const int small=commit(expanded);
    assert(small>0 && small<expanded);
    assert(commit(small,false)==0 && commit(small,true,true)==0);
    state.SetExpanded(true);state.SetProgress(0);
    assert(commit(small)==expanded);
  }
}

int main() {
  FreshTopPullOnly();
  DirectHorizontalSwipe();
  PageViewportCommitsOnlyAtEndpoints();
  pen::CapsuleState state;
  assert(!state.expanded() && state.progress()==1 && !state.CanEditAddress());
  state.Begin(); assert(!state.Move(500)); // No reverse-scroll reveal mid-page.
  state.SetExpanded(true);state.SetProgress(.5);assert(!state.CanEditAddress());
  state.SetProgress(0);assert(state.CanEditAddress());state.Begin();
  assert(state.Move(48) && state.progress()==.5);
  assert(!state.CanEditAddress());
  state.Move(-24);assert(state.progress()==.25);
  assert(state.End() && state.expanded());
  assert(!state.Move(500)); // Released/inertial input cannot begin another drag.
  state.SetProgress(0);state.Begin();state.Move(-96);assert(state.progress()==1);
  state.Move(48);assert(state.progress()==.5); // Reversible even at compact size.
  state.End();assert(!state.expanded());
  state.SetExpanded(true);state.SetProgress(0);state.Begin();state.Move(28.8);
  state.End();assert(!state.expanded()); // Exact 30% snap boundary.
  state.SetExpanded(true);state.SetProgress(0);state.Begin();
  assert(!state.Move(std::numeric_limits<double>::quiet_NaN()));
  state.Move(24);state.Move(-24);assert(state.progress()==0 && !state.CanEditAddress());
  state.SnapToTarget();assert(!state.End() && !state.Move(1) && state.CanEditAddress());
  state.SetExpanded(false);state.SetProgress(.5);state.SnapToTarget();
  assert(state.progress()==1 && !state.CanEditAddress());
  for (int i=0;i<100;++i) assert(pen::CapsuleState::Ease(i/100.)<=pen::CapsuleState::Ease((i+1)/100.));
  assert(pen::CapsuleState::Ease(0)==0 && pen::CapsuleState::Ease(1)==1);
  for (auto size : {std::array{936,280},std::array{280,936},std::array{960,266},
                   std::array{266,960},std::array{568,1210},std::array{1210,568}}) {
    for(bool forward:{false,true}) {
      const auto large=pen::CapsuleBounds(size[0],size[1],0,90,140,45,forward,true);
      const auto small=pen::CapsuleBounds(size[0],size[1],1,90,140,45,forward,true);
      assert(small.capsule.height==26 && small.compact_blend==1);
      assert(small.capsule.width==106 && small.capsule.y==large.capsule.y-4);
      assert(large.capsule.height<=40 && large.compact_blend==0);
      assert(large.menu.x<large.address.x && large.reload.x>=large.address.x+large.address.width-2);
      assert(large.back.x>=0 && large.tabs.x+large.tabs.width<=size[0]);
      assert(large.back.width==large.back.height && large.tabs.width==large.tabs.height);
      assert(large.back.height==large.capsule.height && large.tabs.height==large.capsule.height);
      assert(large.progress.height==3 && large.progress.y+3==large.capsule.y+large.capsule.height);
      if(size[0]<=280)assert(!large.scheme_allowed);
      for(int step=0;step<=100;++step) {
        const auto g=pen::CapsuleBounds(size[0],size[1],step/100.,90,140,45,forward,true);
        assert(g.capsule.x>=0 && g.capsule.x+g.capsule.width<=size[0]);
        assert(g.capsule.width>=small.capsule.width && g.capsule.width<=large.capsule.width);
        assert(g.optional>=0 && g.optional<=1);
        if(step<100) assert(g.back.height==g.capsule.height && g.tabs.height==g.capsule.height);
      }
      assert(pen::CapsuleBounds(size[0],size[1],0,90,140,45,forward,false).panel_top==0);
      for(int domain:{0,90,240,1000,1000000})for(int tick=0;tick<=1000;++tick){
        const auto g=pen::CapsuleBounds(size[0],size[1],tick/1000.,domain,domain+80,45,forward,true);
        assert(g.capsule.x>=0 && g.capsule.x+g.capsule.width<=size[0]);
        assert(g.back.x>=0 && g.back.x+g.back.width<=g.capsule.x);
        if(forward)assert(g.forward.x>=g.back.x+g.back.width && g.forward.x+g.forward.width<=g.capsule.x);
        assert(g.tabs.x>=g.capsule.x+g.capsule.width && g.tabs.x+g.tabs.width<=size[0]);
        assert(g.address.x>=g.capsule.x && g.address.x+g.address.width<=g.capsule.x+g.capsule.width);
      }
    }
  }
  const auto short_url=pen::CapsuleBounds(936,280,0,90,145,45,false,true);
  const auto phone_bar=pen::CapsuleBounds(1210,568,0,135,217,67,false,true,true,false,true);
  const auto phone_compact=pen::CapsuleBounds(1210,568,1,135,217,67,false,true,true,false,true);
  assert(phone_bar.capsule.height==60 && phone_compact.capsule.height==39);
  assert(phone_bar.back.height==60 && phone_bar.tabs.height==60 && phone_bar.progress.height==5);
  const auto long_url=pen::CapsuleBounds(936,280,0,90,650,45,false,true);
  const auto tabs_open=pen::CapsuleBounds(936,280,0,90,650,45,false,true,false,true);
  assert(short_url.new_tab.width == short_url.tabs.width && short_url.new_tab.width > 0);
  assert(long_url.capsule.width > short_url.capsule.width && !long_url.new_tab.width);
  assert(tabs_open.new_tab.width && tabs_open.capsule.width < long_url.capsule.width);
  // 936 px has 920 px usable, with 96 reserved for back/tabs on a long URL.
  const auto maximum=pen::CapsuleBounds(936,280,0,90,5000,45,false,true);
  assert(maximum.capsule.width==(920-96)*95/100);
  assert(pen::NavigationHeightForDpi(0,false)==40 && pen::NavigationHeightForDpi(0,true)==60);
  assert(pen::NavigationHeightForDpi(99,true)==60 && pen::NavigationHeightForDpi(651,false)==40);
  assert(pen::NavigationHeightForDpi(100,false)==34 && pen::NavigationHeightForDpi(650,true)==72);
  assert(pen::NavigationHeightForDpi(254,false)==50 && pen::NavigationHeightForDpi(254,true)==50);
  for (bool dark : {false,true}) {
    assert(pen::CapsuleBackplateOpacity(dark,0)==1.);
    assert(std::abs(pen::CapsuleBackplateOpacity(dark,1)*pen::CapsuleFillAlpha(dark)-89)<.001);
  }
  for (auto size : {std::array{266,960},std::array{280,936},std::array{568,1210}}) {
    assert(pen::UsesLargeNavigation(size[0],size[1],false));
    assert(!pen::UsesLargeNavigation(size[1],size[0],false));
    assert(pen::UsesLargeNavigation(size[1],size[0],true));
    for (bool forward : {false,true}) for (bool rounded : {false,true}) {
      const auto narrow=pen::CapsuleBounds(size[0],size[1],0,98,320,45,forward,true,rounded,false,true,60,82,true);
      const auto open=pen::CapsuleBounds(size[0],size[1],0,98,320,45,forward,true,rounded,true,true,60,82,true);
      const auto no_forward=pen::CapsuleBounds(size[0],size[1],0,98,320,45,false,true,rounded,false,true,60,82,true);
      assert(open.capsule.height==narrow.capsule.height && open.panel_top==no_forward.panel_top);
      assert(!narrow.new_tab.width && open.new_tab.width && open.address.width > 0);
      assert(open.new_tab.width == open.tabs.width && open.new_tab.width == open.new_tab.height);
      assert(open.new_tab.width == open.capsule.height && open.back.y == open.capsule.y);
      for (int tick=0;tick<=100;++tick) {
        const auto g=pen::CapsuleBounds(size[0],size[1],tick/100.,98,320,45,forward,true,rounded,true,true);
        assert(g.back.x>=0 && g.back.x+g.back.width<=g.capsule.x);
        assert(g.tabs.x+g.tabs.width<=g.new_tab.x && g.new_tab.x+g.new_tab.width<=size[0]);
        if (tick==100) assert(!g.new_tab.width);
      }
    }
  }
}
