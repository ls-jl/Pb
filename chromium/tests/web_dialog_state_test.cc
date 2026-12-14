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
#include "pen_web_dialog_state.h"
#include "pen_capsule.h"
#include <array>
#include <cassert>
#include <functional>
#include <memory>

int main(){
  for(auto size:{std::array{960,266},std::array{266,960},std::array{568,1210},std::array{200,180}}){
    // The reference layout and the Pen UI scale of a 5mm and a 9mm navigation bar.
    for(double scale:{1.,pen::UiScale(40,size[0],size[1]),pen::UiScale(72,size[0],size[1])})
    for(bool prompt:{false,true})for(bool cancel:{false,true}){
      auto g=pen::WebDialogBounds(size[0],size[1],prompt,cancel,scale);
      auto inside=[&](pen::UiRect r){assert(r.width>0&&r.height>0&&r.x>=g.card.x&&r.y>=g.card.y);
        assert(r.x+r.width<=g.card.x+g.card.width&&r.y+r.height<=g.card.y+g.card.height);};
      inside(g.title);inside(g.origin);inside(g.message);inside(g.accept);
      if(cancel){inside(g.cancel);assert(g.cancel.x+g.cancel.width<=g.accept.x);}
      if(prompt){inside(g.prompt);assert(g.message.y+g.message.height<=g.prompt.y&&g.prompt.y+g.prompt.height<=g.accept.y);}
      else assert(g.message.y+g.message.height<=g.accept.y);
      // Buttons stay touchable when the screen allows it.
      if(size[1]>=256)assert(g.accept.height>=44);
    }
  }
  std::u16string long_text(8191,u'a');long_text+=u"\U0001f600tail";
  auto shown=pen::WebDialogMessage(long_text);
  assert(shown==std::u16string(8191,u'a')+u"\n...");
  assert(pen::WebDialogMessage(u"unchanged")==u"unchanged");
  using Callback=std::function<void()>;
  int closed=0,completed=0,replacement=0;
  uint64_t generation=1;
  Callback pending=[&]{++completed;};
  auto run=[](Callback callback){callback();};
  assert(!pen::CompleteWebDialog(0,generation,pending,[&]{++closed;},run));
  assert(pending&&closed==0&&completed==0);
  assert(pen::CompleteWebDialog(1,generation,pending,[&]{
    ++closed;
    assert(!pending);
    ++generation;pending=[&]{++replacement;};
    assert(!pen::CompleteWebDialog(1,generation,pending,[]{assert(false);},run));
  },run));
  assert(completed==1&&replacement==0&&closed==1&&pending);
  assert(pen::CompleteWebDialog(2,generation,pending,[&]{++closed;},run));
  assert(replacement==1&&!pending);
  assert(!pen::CompleteWebDialog(2,generation,pending,[]{assert(false);},run));
  auto owner=std::make_unique<Callback>([&]{++completed;});
  assert(pen::CompleteWebDialog(3,3,*owner,[&]{owner.reset();},run));
  assert(!owner&&completed==2);
}
