// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Real layout/initialization/loading methods; Views and Content are mock boundaries.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <memory>
#include <optional>
#include "pen_ui_geometry.h"
#include "pen_ui_model.h"
using SkColor = uint32_t;
constexpr SkColor SK_ColorTRANSPARENT = 0;
constexpr SkColor SkColorSetRGB(unsigned r,unsigned g,unsigned b) {
  return 0xff000000u | r<<16 | g<<8 | b;
}
struct Layer { bool opaque=true; void SetFillsBoundsOpaquely(bool v){opaque=v;} };
namespace views {
struct View {
  pen::UiRect bounds{0,0,0,0};bool visible=true;
  int width()const{return bounds.width;}int height()const{return bounds.height;}
  bool GetVisible()const{return visible;}void SetVisible(bool v){visible=v;}
  void SetBounds(int x,int y,int w,int h){bounds={x,y,w,h};}
  void SetBoundsRect(pen::UiRect r){bounds=r;}
};
struct ProgressBar:View {
  Layer own_layer;bool layered=false,events=true,rounded=true;
  int preferred_height=5;SkColor foreground=0,background=0xffffffff;double value=0;
  void SetPaintToLayer(){layered=true;}Layer* layer(){return &own_layer;}
  void SetCanProcessEventsWithinSubtree(bool v){events=v;}
  void SetForegroundColor(SkColor v){foreground=v;}
  void SetBackgroundColor(SkColor v){background=v;}
  void SetPreferredHeight(int v){preferred_height=v;}
  void SetPreferredCornerRadii(std::optional<int> v){rounded=v.has_value();}
  void SetValue(double v){value=v;}
};
struct LayoutManager { virtual ~LayoutManager()=default;virtual void Layout(View*)=0; };
}
namespace pen {
UiRect Rect(UiRect r){return r;}
struct PermissionButton:views::View {bool expanded_=false;bool expanded()const{return expanded_;}};
struct ChromeLayout:views::LayoutManager {
  views::View toolbar,address,web,recovery,dismiss,header,tabs,dialog,capture,indicator,audio,capsule,label;
  PermissionButton permission;views::ProgressBar progress;
  std::array<views::View,5> buttons;
  views::View *toolbar_=&toolbar,*address_=&address,*web_=&web,*recovery_=&recovery;
  views::View *dismiss_=&dismiss,*header_=&header,*tabs_=&tabs,*dialog_=&dialog,*capture_=&capture,*indicator_=&indicator;
  views::View *audio_notice_=&audio,*capsule_surface_=&capsule,*capsule_button_=&label;
  ToolbarMode mode=ToolbarMode::kExpanded;
  const ToolbarMode* mode_=&mode;
  PermissionButton* permission_=&permission;views::ProgressBar* progress_=&progress;
  std::array<views::View*,5> buttons_{{&buttons[0],&buttons[1],&buttons[2],&buttons[3],&buttons[4]}};
  Panel panel=Panel::kNone;Panel* panel_=&panel;
  PRODUCTION_LAYOUT
};
PRODUCTION_STYLE
struct Contents {bool loading=false;bool IsLoading()const{return loading;}};
struct Root {
  std::unique_ptr<views::ProgressBar> value;
  views::ProgressBar* AddChildView(std::unique_ptr<views::ProgressBar> p){value=std::move(p);return value.get();}
};
struct Window {
  bool closing_=false,exiting_=false,recovery_needed_=false;
  bool scroll_tracking_=false,scroll_confirmed_top_=false;
  ToolbarMode toolbar_mode_=ToolbarMode::kExpanded;
  Contents contents;Contents* contents_=&contents;Root owner;
  views::ProgressBar* progress_=nullptr;
  int toolbar=0,extensions=0,recovery=0;
  struct Timer {int stops=0;void Stop(){++stops;}} toolbar_timer_;
  struct Observations {int removed=0;void RemoveAllObservations(){++removed;}}
      toolbar_input_,toolbar_widget_lifetime_;
  std::optional<bool> pending_toolbar_visibility_=false;
  uint64_t toolbar_visibility_epoch_=0;
  void CancelToolbarVisibility();
  void ResetToolbarScrollDocument(){CancelToolbarVisibility();}
  void CancelDeferredPopup(){}
  void UpdateToolbar(){++toolbar;}void NotifyExtensionTabsChanged(){++extensions;}
  void InstallRecoveryView(){++recovery;}
  void Init(){auto* root=&owner;PRODUCTION_INIT}
  void ResetContents(){PRODUCTION_RESET}
  void LoadProgressChanged(double);
  void DidStartLoading();void DidStopLoading();
};
PRODUCTION_CALLBACKS
}
static void GeometryAndLayer() {
  using namespace pen;
  for(auto size:std::array<std::array<int,2>,6>{{{936,280},{280,936},{568,1210},{1210,568},{960,266},{266,960}}})
    for(auto mode:{ToolbarMode::kHidden,ToolbarMode::kCapsule,ToolbarMode::kExpanded}) {
      ChromeLayout layout;views::View host;host.SetBounds(0,0,size[0],size[1]);
      layout.mode=mode;layout.Layout(&host);
      int inset=Geometry(size[0],size[1],mode).toolbar_height;
      assert(layout.progress.bounds.x==0&&layout.progress.bounds.y==inset);
      assert(layout.progress.bounds.width==size[0]&&layout.progress.bounds.height==3);
      assert(layout.web.bounds.y==inset&&layout.web.bounds.height==size[1]-inset);
      assert(layout.label.visible==(mode==ToolbarMode::kCapsule));
      assert(layout.address.visible==(mode==ToolbarMode::kExpanded));
    }
  Window w;w.Init();auto& p=*w.progress_;
  assert(p.layered&&!p.own_layer.opaque&&!p.events);
  assert(p.preferred_height==3&&!p.rounded&&!p.GetVisible());
  assert(p.foreground==SkColorSetRGB(26,115,232)&&p.background==SK_ColorTRANSPARENT);
}
static void LoadingLifecycle() {
  pen::Window w;w.Init();auto& p=*w.progress_;
  w.contents.loading=true;w.DidStartLoading();assert(p.GetVisible()&&p.value==0);
  assert(w.toolbar==1&&w.extensions==1);
  w.LoadProgressChanged(.35);assert(p.GetVisible()&&p.value==.35);
  w.LoadProgressChanged(std::nan(""));assert(p.GetVisible()&&p.value==.35);
  w.LoadProgressChanged(INFINITY);assert(p.value==.35);
  w.LoadProgressChanged(1);assert(!p.GetVisible()&&p.value==1);
  w.contents.loading=false;w.DidStopLoading();assert(!p.GetVisible());
  w.recovery_needed_=true;w.DidStopLoading();assert(w.recovery==1&&!p.GetVisible());
  w.recovery_needed_=false;
  w.LoadProgressChanged(.75);assert(!p.GetVisible());
  w.contents.loading=true;w.DidStartLoading();assert(p.GetVisible()&&p.value==0);
  w.LoadProgressChanged(.5);w.contents.loading=false;w.DidStopLoading();assert(!p.GetVisible());
  w.LoadProgressChanged(.2);assert(!p.GetVisible());
  w.toolbar_mode_=pen::ToolbarMode::kHidden;w.contents.loading=true;
  w.DidStartLoading();w.LoadProgressChanged(.3);assert(!p.GetVisible());
  w.contents.loading=true;w.DidStartLoading();w.LoadProgressChanged(.6);
  w.ResetContents();assert(!p.GetVisible()&&p.value==0);
  assert(!w.pending_toolbar_visibility_ && w.toolbar_visibility_epoch_==1);
  assert(w.toolbar_input_.removed==1 && w.toolbar_widget_lifetime_.removed==1);
  w.DidStartLoading();w.LoadProgressChanged(1.1);assert(p.value==1&&!p.GetVisible());
  for(bool closing:{false,true}) {
    pen::Window stopped;stopped.Init();stopped.contents.loading=true;
    stopped.closing_=closing;stopped.exiting_=!closing;
    stopped.DidStartLoading();stopped.LoadProgressChanged(.5);stopped.DidStopLoading();
    assert(!stopped.progress_->GetVisible()&&stopped.progress_->value==0);
    assert(stopped.toolbar==0&&stopped.extensions==0);
  }
}
int main(){GeometryAndLayer();LoadingLifecycle();}
