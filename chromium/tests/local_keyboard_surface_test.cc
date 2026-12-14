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
// Production presentation + NativeKeyboard layout methods, with Views boundaries
// mocked. Matrix/hit round trips are not device event-routing acceptance.
#include "pen_local_keyboard_surface.h"
#include "pen_local_keyboard_layout.h"
#include <cassert>
#include <cmath>
#include <vector>
#include <string_view>
#include <string>

namespace base {
struct CommandLine {
  static inline std::string mode="native";
  static const CommandLine* ForCurrentProcess() { static CommandLine value; return &value; }
  bool HasSwitch(std::string_view name) const { return name=="pen-rounded-display"; }
  std::string GetSwitchValueASCII(std::string_view name) const {return name=="pen-browser-mode"?mode:std::string();}
};
}

namespace gfx {
struct Size { int w, h; int width() const { return w; } int height() const { return h; } };
struct Rect {
  int x=0,y=0,w=0,h=0;
  Rect()=default;
  Rect(int x,int y,int w,int h):x(x),y(y),w(w),h(h) {}
  Size size() const { return {w,h}; }
};
struct Transform {
  std::array<double,6> m;
  static Transform Affine(double a,double b,double c,double d,double e,double f) { return {{a,b,c,d,e,f}}; }
};
}
namespace views {
struct View {
  gfx::Rect bounds;
  int dock_top=0;
  gfx::Transform transform{{1,0,0,1,0,0}};
  gfx::Rect GetLocalBounds() const { return {0,0,bounds.w,bounds.h}; }
  void SetBoundsRect(gfx::Rect r) { bounds=r; }
  void SetDockTop(int top) { dock_top=top; }
  void SetTransform(gfx::Transform t) { transform=t; }
};
struct Widget {
  View root;gfx::Rect screen_bounds;
  View* GetContentsView() { return &root; }
  gfx::Rect GetWindowBoundsInScreen()const{return screen_bounds.w>0?screen_bounds:root.bounds;}
};
}
namespace pen {
struct NativeKeyboard {
  views::Widget* widget_;
  views::View* local_view_ = nullptr;
  bool local_landscape_in_portrait_ = false;
  bool phone_=false;
  bool local_open_=false;
  struct Callback {explicit operator bool()const{return false;}void Run(){}} local_changed_{};
  struct WeakFactory {bool GetWeakPtr()const{return true;}} weak_factory_{};
  void RefreshLocalState(bool) {}
  int inset_updates=0;
  std::string CurrentBrowserMode() const { return base::CommandLine::mode; }
  bool IsDockedOpen() const { return phone_&&local_open_; }
  void ApplyPhoneInsets(bool visible) { if(visible)++inset_updates; }
  void SetLocalLandscape(bool);
  void LayoutLocal();
  void OnWidgetBoundsChanged(views::Widget*,const gfx::Rect&);
};
#include "keyboard-surface-methods.inc"
}
int main() {
  {
    views::Widget unlaid;
    unlaid.screen_bounds={0,0,280,936};
    pen::NativeKeyboard keyboard{&unlaid};
    keyboard.SetLocalLandscape(true);
    assert(keyboard.local_landscape_in_portrait_&&!keyboard.phone_);
  }
  for (auto size : {gfx::Size{266,960},{280,936},{320,1024},{360,1280}}) {
    for(auto dimensions : {size,gfx::Size{size.h,size.w}}) {
      assert(pen::LocalKeyboardStripPanel(dimensions.w,dimensions.h));
      assert(pen::LocalKeyboardLandscapePreference(dimensions.w,dimensions.h,""));
      assert(!pen::LocalKeyboardLandscapePreference(dimensions.w,dimensions.h,"0"));
      assert(pen::LocalKeyboardLandscapePreference(dimensions.w,dimensions.h,"1"));
    }
  }
  for(auto size : {gfx::Size{568,1210},{600,1280},{800,1280},{1096,400}}) {
    assert(!pen::LocalKeyboardStripPanel(size.w,size.h));
    assert(!pen::LocalKeyboardLandscapePreference(size.w,size.h,""));
    assert(!pen::LocalKeyboardLandscapePreference(size.h,size.w,"invalid"));
  }
  assert(!pen::LocalKeyboardStripPanel(0,936));
  assert(pen::LocalKeyboardUsesWideDock(1210,568));
  assert(!pen::LocalKeyboardUsesWideDock(936,280));
  assert(pen::LocalKeyboardUsesWideDock(1096,400));
  assert(!pen::LocalKeyboardUsesWideDock(1097,400));
  for (const int w : {266,280}) {
    const int h=w==266?960:936;
    const auto dock=pen::LocalKeyboardPresentation(w,h,true,true,false);
    assert(!dock.rotated && dock.width==w && dock.y>0 && dock.y+dock.height==h);
    const auto keys=pen::LocalKeyboardBounds(w,h,1,0,false,false,false,false,dock.y);
    assert(keys.keys.front().x==0 && keys.candidates.y==dock.y);
    assert(keys.keys[9].x+keys.keys[9].width==w);
    for (const int inset : {21,33,65}) {
      for (int layout=0;layout<3;++layout) for (int page=0;page<3;++page) {
        const auto safe=pen::LocalKeyboardBounds(w,h,layout,page,true,false,false,false,dock.y,inset);
        assert(safe.penchat && !safe.landscape && safe.overlay.width==w-inset);
        const auto usable=[&](pen::LocalKeyboardRect rect) {
          return rect.x>=0 && rect.width>0 && rect.x+rect.width<=w-inset;
        };
        assert(safe.candidates.y==dock.y);
        assert(safe.preedit.y==safe.candidates.y+pen::kLocalKeyboardCandidateHeight);
        assert(safe.preedit.height==pen::kLocalKeyboardPortraitPreeditHeight);
        assert(safe.preedit.x==safe.candidates.x && safe.preedit.width==safe.overlay.width);
        assert(safe.preedit.y+safe.preedit.height==safe.keyboard.y-8);
        for (auto rect : {safe.finish[0],safe.finish[1],safe.official,safe.clipboard,safe.candidates})
          assert(usable(rect));
        for (const auto popup : {pen::LocalKeyboardPopup::kLayout,pen::LocalKeyboardPopup::kPunctuation}) {
          auto popup_bounds=pen::LocalKeyboardPopupBounds(safe,popup);
          assert(usable(popup_bounds.panel));
          for (auto item : popup_bounds.items) assert(usable(item));
        }
        for (auto rect : pen::LocalKeyboardEmojiKeyBounds(safe)) assert(usable(rect));
        size_t index=0;
        for (const auto& row : pen::LocalKeyboardKeys(layout,page,false,false))
          for (const auto& key : row) {
            if (key.action=="text:p" || key.action=="backspace" || key.action=="enter")
              assert(usable(safe.keys[index]));
            ++index;
          }
      }
    }
  }
  for (const auto [w,h] : {gfx::Size{568,1210},{1210,568}}) {
    views::Widget widget;
    widget.root.bounds={0,0,w,h};
    views::View view;
    pen::NativeKeyboard keyboard{&widget,&view};
    keyboard.phone_=true;
    keyboard.local_open_=true;
    keyboard.OnWidgetBoundsChanged(&widget,{});
    const auto surface=pen::LocalKeyboardPresentation(w,h,false,true,true);
    assert(view.dock_top==surface.y && view.bounds.y==surface.y && view.bounds.h==surface.height);
    assert(view.bounds.y+view.bounds.h==h && keyboard.inset_updates==1 && !surface.rotated);
    const auto geometry=pen::LocalKeyboardBounds(w,h,0,0,false,false,false,true,surface.y);
    assert(geometry.penchat && geometry.landscape==(w>h));
    assert(geometry.wide_dock==(w>h) && geometry.shared_candidate_actions==(h>w));
    assert(geometry.candidates.y==surface.y);
    if(h>w) {
      assert(geometry.preedit.y==surface.y+pen::kLocalKeyboardCandidateHeight);
      assert(geometry.preedit.height==pen::kLocalKeyboardPortraitPreeditHeight);
      assert(geometry.preedit.y+geometry.preedit.height==geometry.keyboard.y-8);
    }
    for(const auto& key:geometry.keys)
      assert(key.y>=surface.y && key.y+key.height<=h);
  }
  for (int inset : {0,21,65}) for (int layout : {0,1,2}) for (int page : {0,1,2}) {
    const auto surface=pen::LocalKeyboardPresentation(1210,568,false,true,true);
    const auto g=pen::LocalKeyboardBounds(1210,568,layout,page,true,false,false,true,surface.y,inset);
    assert(g.keyboard.x==0 && g.keyboard.width==1210-inset && g.preview.height==0);
    const auto end=[](pen::LocalKeyboardRect r){return r.x+r.width;};
    int right=0;
    for (auto r : {g.finish[0],g.preedit,g.candidates,g.candidate_expand,g.official,g.clipboard,g.finish[1]}) {
      assert(r.y==surface.y && r.y+r.height<=g.keyboard.y && r.x>=right);
      right=end(r);
    }
    assert(right<=g.overlay.width && g.language.y==g.keys.back().y);
    for (auto r : g.keys) {
      assert(r.y>=g.keyboard.y && r.width>0 && r.height>0 && end(r)<=g.overlay.width);
      assert(r.x>=g.safety.side_inset(r.y,r.height));
    }
    auto available=g;
    available.overlay.y=surface.y;available.overlay.height=surface.height;
    const auto popup=pen::LocalKeyboardPopupBounds(available,pen::LocalKeyboardPopup::kLayout,true);
    assert(popup.panel.y>=surface.y && popup.panel.y+popup.panel.height<=g.language.y);
  }
  for (const auto dimensions : {gfx::Size{280,936}, {266,960}, {568,1210},
                                {936,280}, {960,266}, {300,300}, {1,900}, {0,0}})
    for(const auto mode:{"native","rotate90","rotate180","rotate270","","invalid"}) {
    base::CommandLine::mode=mode;
    views::Widget widget;
    widget.root.bounds={0,0,dimensions.w,dimensions.h};
    views::View keyboard_view;
    pen::NativeKeyboard keyboard{&widget};
    keyboard.SetLocalLandscape(true); // Preference may arrive before view creation.
    keyboard.local_view_=&keyboard_view;
    keyboard.LayoutLocal();
    const bool prefer=pen::LocalKeyboardStripPanel(dimensions.w,dimensions.h);
    const bool docked=pen::LocalKeyboardDockedLayout(dimensions.w,dimensions.h,prefer);
    const auto initial=pen::LocalKeyboardPresentation(dimensions.w,dimensions.h,prefer,docked,true,mode);
    assert(keyboard_view.bounds.w==initial.width && keyboard_view.bounds.h==initial.height);
    for(bool enabled : {false,true,false,true}) {
      keyboard.SetLocalLandscape(enabled);
      keyboard.OnWidgetBoundsChanged(&widget,{});
      const bool wanted=enabled&&pen::LocalKeyboardStripPanel(dimensions.w,dimensions.h);
      const bool dock=pen::LocalKeyboardDockedLayout(dimensions.w,dimensions.h,wanted);
      const auto surface=pen::LocalKeyboardPresentation(dimensions.w,dimensions.h,wanted,dock,true,mode);
      assert(keyboard_view.bounds.w==surface.width && keyboard_view.bounds.h==surface.height);
      assert(widget.root.bounds.w==dimensions.w && widget.root.bounds.h==dimensions.h);
      assert(keyboard_view.transform.m==surface.affine);
      const bool quarter=std::string_view(mode)=="rotate90" || std::string_view(mode)=="rotate270";
      assert(surface.rotated==(wanted && dimensions.h>dimensions.w && quarter));
      if(!surface.width || !surface.height)continue;
      const auto& m=keyboard_view.transform.m;
      const double determinant=m[0]*m[3]-m[1]*m[2];
      assert(determinant==1);
      for(int layout=0;layout<3;++layout) for(int page=0;page<3;++page) {
        const auto geometry=pen::LocalKeyboardBounds(surface.width,surface.height+surface.y,layout,page,
            false,false,false,true,surface.y);
        std::vector<pen::LocalKeyboardRect> targets=geometry.keys;
        targets.push_back(geometry.preview);
        targets.insert(targets.end(),geometry.finish.begin(),geometry.finish.end());
        targets.push_back(geometry.language);
        for (auto kind : {pen::LocalKeyboardPopup::kLayout, pen::LocalKeyboardPopup::kPunctuation}) {
          const auto popup = pen::LocalKeyboardPopupBounds(geometry, kind);
          targets.push_back(popup.panel);
          targets.insert(targets.end(), popup.items.begin(), popup.items.end());
          if (kind == pen::LocalKeyboardPopup::kLayout && popup.panel.height) {
            assert(popup.panel.y + popup.panel.height < geometry.language.y);
            const double center = geometry.language.x + geometry.language.width / 2.;
            assert(popup.panel.x <= center && center <= popup.panel.x + popup.panel.width);
          }
        }
        for(auto r:targets) {
          if(!r.width || !r.height)continue;
          const double x=r.x+r.width/2.,y=r.y+r.height/2.;
          const double host_x=m[0]*x+m[2]*y+m[4], host_y=m[1]*x+m[3]*y+m[5];
          assert(host_x>=0 && host_x<=dimensions.w && host_y>=0 && host_y<=dimensions.h);
          const double returned_x=(m[3]*(host_x-m[4])-m[2]*(host_y-m[5]))/determinant;
          const double returned_y=(-m[1]*(host_x-m[4])+m[0]*(host_y-m[5]))/determinant;
          assert(std::abs(returned_x-x)<1e-9 && std::abs(returned_y-y)<1e-9);
        }
      }
    }
  }
  // Compare actual keyboard output with an unrotated native keyboard on the
  // same panel. Absolute firmware rotation must not change the result.
  const auto scanout=[](double x,double y,int w,int h,int rotation) -> std::array<double,2> {
    if(rotation==90)return {h-y,x};
    if(rotation==180)return {w-x,h-y};
    if(rotation==270)return {y,w-x};
    return {x,y};
  };
  for(const auto size:{gfx::Size{266,960},{280,936},{320,1024},{360,1280}})
    for(const auto delta:{90,270}) {
      base::CommandLine::mode=delta==90?"rotate90":"rotate270";
      views::Widget widget;widget.root.bounds={0,0,size.w,size.h};
      views::View view;pen::NativeKeyboard keyboard{&widget,&view};
      keyboard.SetLocalLandscape(true);keyboard.LayoutLocal();
      assert(view.bounds.w==size.h && view.bounds.h==size.w);
      const auto& m=view.transform.m;
      for(const auto native_rotation:{0,90,180,270})for(int layout=0;layout<3;++layout)
        for(int page=0;page<3;++page) {
          const auto g=pen::LocalKeyboardBounds(size.h,size.w,layout,page);
          auto targets=g.keys;
          targets.push_back(g.preview);targets.push_back(g.candidates);
          targets.insert(targets.end(),g.finish.begin(),g.finish.end());
          targets.push_back(g.language);targets.push_back(g.clipboard);targets.push_back(g.official);
          for(const auto r:targets) {
            if(!r.width || !r.height)continue;
            const double x=r.x+r.width/2.,y=r.y+r.height/2.;
            const auto host=std::array<double,2>{m[0]*x+m[2]*y+m[4],m[1]*x+m[3]*y+m[5]};
            const auto actual=scanout(host[0],host[1],size.w,size.h,(native_rotation+delta)%360);
            const auto expected=scanout(x,y,size.h,size.w,native_rotation);
            assert(std::abs(actual[0]-expected[0])<1e-9 && std::abs(actual[1]-expected[1])<1e-9);
          }
        }
    }
}
