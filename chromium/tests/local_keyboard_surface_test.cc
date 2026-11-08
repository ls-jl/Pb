// Production presentation + NativeKeyboard layout methods, with Views boundaries
// mocked. Matrix/hit round trips are not device event-routing acceptance.
#include "pen_local_keyboard_surface.h"
#include "pen_local_keyboard_layout.h"
#include <cassert>
#include <cmath>
#include <vector>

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
  gfx::Transform transform{{1,0,0,1,0,0}};
  gfx::Rect GetLocalBounds() const { return {0,0,bounds.w,bounds.h}; }
  void SetBoundsRect(gfx::Rect r) { bounds=r; }
  void SetTransform(gfx::Transform t) { transform=t; }
};
struct Widget { View root; View* GetContentsView() { return &root; } };
}
namespace pen {
struct NativeKeyboard {
  views::Widget* widget_;
  views::View* local_view_ = nullptr;
  bool local_landscape_in_portrait_ = false;
  void SetLocalLandscape(bool);
  void LayoutLocal();
  void OnWidgetBoundsChanged(views::Widget*,const gfx::Rect&);
};
#include "keyboard-surface-methods.inc"
}
int main() {
  for (const auto dimensions : {gfx::Size{280,936}, {266,960}, {568,1210},
                                {936,280}, {960,266}, {300,300}, {1,900}, {0,0}}) {
    views::Widget widget;
    widget.root.bounds={0,0,dimensions.w,dimensions.h};
    views::View keyboard_view;
    pen::NativeKeyboard keyboard{&widget};
    keyboard.SetLocalLandscape(true); // Preference may arrive before view creation.
    keyboard.local_view_=&keyboard_view;
    keyboard.LayoutLocal();
    const auto initial=pen::LocalKeyboardPresentation(dimensions.w,dimensions.h,true);
    assert(keyboard_view.bounds.w==initial.width && keyboard_view.bounds.h==initial.height);
    for(bool enabled : {false,true,false,true}) {
      keyboard.SetLocalLandscape(enabled);
      keyboard.OnWidgetBoundsChanged(&widget,{});
      const auto surface=pen::LocalKeyboardPresentation(dimensions.w,dimensions.h,enabled);
      assert(keyboard_view.bounds.w==surface.width && keyboard_view.bounds.h==surface.height);
      assert(widget.root.bounds.w==dimensions.w && widget.root.bounds.h==dimensions.h);
      assert(keyboard_view.transform.m==surface.affine);
      assert(surface.rotated==(enabled && dimensions.w>0 && dimensions.h>dimensions.w));
      if(!surface.width || !surface.height)continue;
      const auto& m=keyboard_view.transform.m;
      const double determinant=m[0]*m[3]-m[1]*m[2];
      assert(determinant==1);
      for(int layout=0;layout<3;++layout) for(int page=0;page<3;++page) {
        const auto geometry=pen::LocalKeyboardBounds(surface.width,surface.height,layout,page);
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
}
