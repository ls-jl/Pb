// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_screen_safety.h"
#include "pen_capsule.h"
#include "pen_local_keyboard_layout.h"
#include "../platform/pen-display-profile.h"
#include <cassert>
#include <cmath>
#include <fstream>
#include <iostream>
#include <string>
#include <unistd.h>

bool Visible(pen::ScreenSafety s,pen::ScreenRect r) {
  if(!r.width || !r.height)return true;
  if(r.x<0 || r.y<0 || r.x+r.width>s.width || r.y+r.height>s.height)return false;
  return !s.enabled() || (r.x>=s.side_inset(r.y,r.height) && r.x+r.width<=s.width-s.side_inset(r.y,r.height));
}
template<class Rect> void Check(pen::ScreenSafety s,Rect r) {
  if(!Visible(s,{r.x,r.y,r.width,r.height}))std::cerr<<s.width<<"x"<<s.height<<" unsafe rect "<<r.x<<","<<r.y<<","<<r.width<<","<<r.height<<" side="<<s.side_inset(r.y,r.height)<<"\n";
  assert(Visible(s,{r.x,r.y,r.width,r.height}));
}
int main(int argc,char**argv) {
  assert(argc==2);
  using pen::platform::ReadDisplayUiProfile;
  using pen::platform::RoundedDisplayModel;
  assert(RoundedDisplayModel("Rockchip RK3562 Y07 DDR4 Board"));
  for(auto text:{"RK3562 Y02 DDR4","RK3562 Y02-1 DDR4","RK3562 Orange DDR4","Y07","RK3562 Y07Pro DDR4",""})
    assert(!RoundedDisplayModel(text));
  const std::string path=std::string(argv[1])+"/model";
  assert(!ReadDisplayUiProfile(path.c_str()).rounded);
  {std::ofstream f(path,std::ios::binary);f<<"Rockchip RK3562 Y07 DDR4 Board"<<'\0';}
  assert(ReadDisplayUiProfile(path.c_str()).rounded);
  const auto link=path+"-link";assert(!symlink(path.c_str(),link.c_str()));
  assert(!ReadDisplayUiProfile(link.c_str()).rounded);
  {std::ofstream f(path);f<<"RK3562 Y07 "<<std::string(4097,'x');}
  assert(!ReadDisplayUiProfile(path.c_str()).rounded);
  unlink(path.c_str());unlink(link.c_str());
  for(auto size:{std::pair{568,1210},std::pair{1210,568}}) {
    pen::ScreenSafety safety{size.first,size.second,true};
    assert(safety.radius()==114 && safety.corner_inset()==46 && safety.margin()==9);
    for(int layout=0;layout<3;++layout)for(int page=0;page<3;++page)
      for(bool expanded:{false,true}) {
        const auto g=pen::LocalKeyboardBounds(size.first,size.second,layout,page,true,false,expanded,true);
        for(auto r:g.keys)Check(safety,r);
        for(auto r:{g.preview,g.exact,g.candidates,g.preedit,g.finish[0],g.finish[1],g.official,g.clipboard,g.candidate_expand})Check(safety,r);
        for(auto kind:{pen::LocalKeyboardPopup::kLayout,pen::LocalKeyboardPopup::kPunctuation}) {
          const auto popup=pen::LocalKeyboardPopupBounds(g,kind);
          Check(safety,popup.panel);
          for(auto r:popup.items)Check(safety,r);
        }
      }
    for(bool forward:{false,true})for(int i=0;i<=100;++i) {
      const auto g=pen::CapsuleBounds(size.first,size.second,i/100.,80,200,50,forward,true,true,false,true);
      for(auto r:{g.capsule,g.address,g.back,g.forward,g.tabs,g.new_tab,g.reload,g.menu,g.progress})Check(safety,r);
      auto ui=pen::Geometry(size.first,size.second,true);ui.rounded=true;ui.toolbar_height=g.panel_top;
      Check(safety,ui.Content());
      for (bool tabs:{false,true}) {
        const auto panel=ui.Panel(tabs);
        Check(pen::ScreenSafety{size.first,size.second,false},panel);
        if (ui.portrait) assert(panel.x==0 && panel.width==size.first);
        for (int y:{panel.y,panel.y+panel.height-56}) {
          const pen::UiRect row{panel.x+8,y,panel.width-16,56};
          Check(safety,pen::InsetPanelControl(safety,row,panel.y,panel.y+panel.height));
        }
      }
    }
    const auto original=pen::LocalKeyboardBounds(size.first,size.second,0,0);
    assert(!original.safety.enabled());
  }
  for(auto size:{std::pair{266,960},std::pair{280,936},std::pair{936,280},std::pair{960,266}}) {
    const auto g=pen::LocalKeyboardBounds(size.first,size.second,0,0);
    assert(g.penchat && !g.safety.enabled());
    assert(g.overlay.width==size.first && g.overlay.height==size.second);
  }
}
