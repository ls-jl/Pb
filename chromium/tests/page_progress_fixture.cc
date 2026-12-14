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
// Real layout/initialization/loading methods; Views and Content are mock boundaries.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <memory>
#include <optional>
#include "pen_capsule.h"
#include "pen_page_canvas.h"
#include "pen_ui_model.h"
using SkColor = uint32_t;
constexpr SkColor SK_ColorTRANSPARENT = 0;
constexpr SkColor SkColorSetRGB(unsigned r,unsigned g,unsigned b) {
  return 0xff000000u | r<<16 | g<<8 | b;
}
namespace gfx {using Rect=pen::UiRect;struct RoundedCornersF {explicit RoundedCornersF(float){}};}
struct Layer {
  bool opaque=true;
  void SetFillsBoundsOpaquely(bool v){opaque=v;}
  void SetRoundedCornerRadius(gfx::RoundedCornersF){}
  void SetOpacity(float){}
};
namespace views {
bool IsPenSelectionHandleActive(){return false;}
struct View {
  pen::UiRect bounds{0,0,0,0};bool visible=true;
  View* content=nullptr;int preferred_height=0;
  struct PreferredSize {int value;int height()const{return value;}};
  View* contents(){return content;}
  PreferredSize GetPreferredSize()const{return {preferred_height};}
  int width()const{return bounds.width;}int height()const{return bounds.height;}
  bool GetVisible()const{return visible;}void SetVisible(bool v){visible=v;}
  void SetBounds(int x,int y,int w,int h){bounds={x,y,w,h};}
  void SetBoundsRect(pen::UiRect r){bounds=r;}
  pen::UiRect GetLocalBounds()const{return {0,0,width(),height()};}
  Layer* layer(){return nullptr;}
  void SchedulePaintInRect(pen::UiRect){}
  void SetCanProcessEventsWithinSubtree(bool){}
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
struct AddressView:views::View {
  struct Metrics {int domain=90,body=140,scheme=45,compact_domain=81;};
  Metrics MeasureAddress(){return {};}
  void SetPresentation(bool,double,double,bool,bool){}
};
struct ChromeLayout:views::LayoutManager {
  struct Viewport:views::View {
    int top=0;
    void SetCapsuleClearance(int y){top=y;}
    int capsule_clearance()const{return top;}
  } web;
  views::View toolbar,recovery,dismiss,header,tabs,dialog,capture,indicator,internal,chooser;
  views::View* chooser_=&chooser;
  views::View* internal_=&internal;
  views::View audio;views::View* audio_notice_=&audio;
  AddressView address;
  PermissionButton permission;views::ProgressBar progress;
  std::array<views::View,6> buttons;
  Viewport* web_=&web;
  views::View *toolbar_=&toolbar,*recovery_=&recovery;
  AddressView* address_=&address;
  views::View *dismiss_=&dismiss,*header_=&header,*tabs_=&tabs,*dialog_=&dialog,*capture_=&capture,*indicator_=&indicator;
  PermissionButton* permission_=&permission;views::ProgressBar* progress_=&progress;
  std::array<views::View*,6> buttons_{{&buttons[0],&buttons[1],&buttons[2],&buttons[3],&buttons[4],&buttons[5]}};
  Panel panel=Panel::kNone;Panel* panel_=&panel;
  CapsuleState capsule;CapsuleState* capsule_=&capsule;
  bool dark=false,forward=false;bool* dark_=&dark;bool* can_forward_=&forward;
  bool rounded_=false,tall_display_=false,fullscreen=false;
  int navigation_height=0;const int* navigation_height_=&navigation_height;
  bool* fullscreen_=&fullscreen;
  struct SyncTail { void Run() {} } sync_scroll_tail_;
  UiRect last_capsule_{};
  PRODUCTION_LAYOUT
};
PRODUCTION_STYLE
struct Contents {bool loading=false;bool IsLoading()const{return loading;}};
struct Root {
  std::unique_ptr<views::ProgressBar> value;
  void InvalidateLayout(){}
  views::ProgressBar* AddChildView(std::unique_ptr<views::ProgressBar> p){value=std::move(p);return value.get();}
};
struct Window {
  struct FileChooserBoundary {unsigned cancellations=0;void Cancel(){++cancellations;}} chooser;
  FileChooserBoundary* file_chooser_=&chooser;
  bool closing_=false,exiting_=false,recovery_needed_=false;
  Contents contents;Contents* contents_=&contents;Root owner;
  Root* root_=&owner;
  bool internal_visible=false;
  bool InternalPageVisible()const{return internal_visible;}
  views::View toolbar_surface;views::View* toolbar_=&toolbar_surface;
  views::ProgressBar* progress_=nullptr;
  int toolbar=0,extensions=0,recovery=0;
  struct Timer {int stops=0;void Stop(){++stops;}} toolbar_timer_;
  struct Observations {int removed=0;void RemoveAllObservations(){++removed;}}
      toolbar_input_,toolbar_widget_lifetime_;
  CapsuleState capsule_;bool capsule_web_gesture_=true;Timer capsule_animation_;
  CapsuleHorizontalSwipe capsule_direct_swipe_;bool capsule_direct_block_=false;
  PageHeadPull page_head_pull_;bool page_head_at_down_=false;
  bool capsule_controls_held_=false;
  const void* capsule_scroll_widget_=nullptr;
  int capsule_scroll_begin_=0,capsule_scroll_sent_=0,capsule_scroll_ack_=0,capsule_release_=0;
  struct Metadata {void Reset(){}}capsule_metadata_;void* capsule_metadata_widget_=nullptr;
  uint64_t toolbar_visibility_epoch_=0;
  void CancelToolbarVisibility();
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
    for(bool visible:{false,true})for(bool expanded:{false,true}) {
      ChromeLayout layout;views::View host;host.SetBounds(0,0,size[0],size[1]);
      layout.toolbar.visible=visible;layout.capsule.SetExpanded(expanded);
      layout.capsule.SetProgress(expanded?0:1);layout.Layout(&host);
      const bool large=size[1]>size[0];
      const auto g=CapsuleBounds(size[0],size[1],expanded?0:1,90,140,45,false,visible,false,false,large,0,81,large);
      assert(layout.progress.bounds.x==g.progress.x&&layout.progress.bounds.y==g.progress.y);
      assert(layout.progress.bounds.width==g.progress.width&&layout.progress.bounds.height==g.progress.height);
      if (visible) assert(layout.address.bounds.height==g.capsule.height-2);
      assert(layout.web.bounds.y==0&&layout.web.bounds.height==size[1]);
      assert(layout.web.capsule_clearance()==g.panel_top);
      assert(layout.internal.bounds.y==0&&layout.internal.bounds.height==size[1]);
      assert(layout.dismiss.bounds.y==0&&layout.dismiss.bounds.height==size[1]);
      for(auto kind:{Panel::kMenu,Panel::kTabs}) {
        layout.panel=kind;layout.Layout(&host);
        const auto r=layout.tabs.bounds;
        assert(r.y==g.panel_top);
        if(size[0]<size[1]) {
          assert(r.x==0&&r.width==size[0]);
          assert(r.y+r.height+layout.header.bounds.height==size[1]-size[1]/5);
        } else if(kind==Panel::kMenu)assert(r.x==0&&r.width==size[0]*2/3);
        else assert(r.x+r.width==size[0]&&r.width==size[0]/2);
      }
      if(size[0]<size[1])for(int preferred:{32,2000}) {
        views::View content;content.preferred_height=preferred;
        layout.tabs.content=&content;layout.panel=Panel::kMenu;layout.Layout(&host);
        auto panel=Geometry(size[0],size[1],visible);panel.toolbar_height=g.panel_top;
        assert(layout.tabs.bounds.height==std::min(panel.Panel(false).height,preferred+2));
        layout.tabs.content=nullptr;
      }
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
  w.contents.loading=true;w.DidStartLoading();w.LoadProgressChanged(.6);
  w.capsule_direct_swipe_.Begin(3,100,20,40,true);w.capsule_direct_block_=true;
  w.ResetContents();assert(!p.GetVisible()&&p.value==0);
  assert(!w.capsule_direct_swipe_.active()&&!w.capsule_direct_block_);
  assert(w.chooser.cancellations==1);
  assert(!w.capsule_web_gesture_ && w.capsule_animation_.stops==1 && w.toolbar_visibility_epoch_==1);
  assert(w.toolbar_input_.removed==1 && w.toolbar_widget_lifetime_.removed==1);
  w.DidStartLoading();w.LoadProgressChanged(1.1);assert(p.value==1&&!p.GetVisible());
  w.internal_visible=true;w.contents.loading=true;p.SetValue(.8);p.SetVisible(true);
  w.DidStartLoading();w.LoadProgressChanged(.4);w.DidStopLoading();
  assert(p.value==.8&&p.GetVisible());  // Background tab must not replace internal-page progress.
  for(bool closing:{false,true}) {
    pen::Window stopped;stopped.Init();stopped.contents.loading=true;
    stopped.closing_=closing;stopped.exiting_=!closing;
    stopped.DidStartLoading();stopped.LoadProgressChanged(.5);stopped.DidStopLoading();
    assert(!stopped.progress_->GetVisible()&&stopped.progress_->value==0);
    assert(stopped.toolbar==0&&stopped.extensions==0);
  }
}
int main(){GeometryAndLayer();LoadingLifecycle();}
