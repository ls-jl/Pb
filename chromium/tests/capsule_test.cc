// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_capsule.h"
#include <array>
#include <cassert>
#include <limits>

int main() {
  pen::CapsuleState state;
  assert(!state.expanded() && state.progress()==1);
  state.Begin(); assert(!state.Move(500)); // No reverse-scroll reveal mid-page.
  state.SetExpanded(true);state.SetProgress(0);state.Begin();
  assert(state.Move(48) && state.progress()==.5);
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
  state.Move(24);state.CancelDrag();assert(!state.End() && !state.Move(1));
  for (int i=0;i<100;++i) assert(pen::CapsuleState::Ease(i/100.)<=pen::CapsuleState::Ease((i+1)/100.));
  assert(pen::CapsuleState::Ease(0)==0 && pen::CapsuleState::Ease(1)==1);
  for (auto size : {std::array{936,280},std::array{280,936},std::array{960,266},
                   std::array{266,960},std::array{568,1210},std::array{1210,568}}) {
    for(bool forward:{false,true}) {
      const auto large=pen::CapsuleBounds(size[0],size[1],0,90,140,45,forward,true);
      const auto small=pen::CapsuleBounds(size[0],size[1],1,90,140,45,forward,true);
      assert(small.capsule.height==26 && small.compact_blend==1);
      assert(small.capsule.width>=112 && small.capsule.y==large.capsule.y-4);
      assert(large.capsule.height==40 && large.compact_blend==0);
      assert(large.menu.x<large.address.x && large.reload.x>=large.address.x+large.address.width-2);
      assert(large.back.x>=0 && large.tabs.x+large.tabs.width<=size[0]);
      assert(large.back.width==large.back.height && large.tabs.width==large.tabs.height);
      assert(large.progress.height==3 && large.progress.y+3==large.capsule.y+large.capsule.height);
      if(size[0]<=280)assert(!large.scheme_allowed);
      for(int step=0;step<=100;++step) {
        const auto g=pen::CapsuleBounds(size[0],size[1],step/100.,90,140,45,forward,true);
        assert(g.capsule.x>=0 && g.capsule.x+g.capsule.width<=size[0]);
        assert(g.capsule.width>=small.capsule.width && g.capsule.width<=large.capsule.width);
        assert(g.optional>=0 && g.optional<=1);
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
}
