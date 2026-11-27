// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Actual Window methods; Content/Views, clock and task dispatch are test seams.
#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstdint>
#include <functional>
#include <iostream>
#include <map>
#include <optional>
#include <string>
#include <tuple>
#include <utility>
#include "pen_ui_geometry.h"

#define FROM_HERE 0
#define LOG(level) std::clog
namespace base {
template<class T> using WeakPtr=T*;
struct Delta { double ms;double InSecondsF() const {return ms/1000;} };
struct TimeTicks {
  double ms=0;static double clock;static TimeTicks Now(){return {clock};}
  bool is_null()const{return ms==0;}
  bool operator>(const TimeTicks& other)const{return ms>other.ms;}
  TimeTicks operator+(int delta)const{return {ms+delta};}
};
double TimeTicks::clock=1000;
Delta operator-(TimeTicks a,TimeTicks b){return {a.ms-b.ms};}
int Milliseconds(int n){return n;}
template<class F,class... Args> auto BindOnce(F function,Args... args) {
  return [function,bound=std::make_tuple(std::move(args)...)]() mutable {
    return std::apply(function,bound);
  };
}
}
namespace ui {
enum class EventType {kGestureScrollBegin,kGestureScrollUpdate,kGestureScrollEnd,kScrollFlingStart};
struct GestureEvent {
  EventType value;double scroll;double horizontal=0;
  EventType type() const {return value;}
  const GestureEvent& details() const {return *this;}
  double scroll_y() const {return scroll;}
  double scroll_x() const {return horizontal;}
  int root_location()const{return 0;}
};
}
namespace content {
template<class T> std::optional<bool> PenRootScrollAtTop(T* view,base::TimeTicks since) {
  return view ? view->PenRootScrollAtTop(since) : std::nullopt;
}
template<class T> bool PenRootTopOverscrollSince(T* view,base::TimeTicks since) {
  return view && view->PenRootTopOverscrollSince(since);
}
}
namespace pen {
enum class UpdateStage {kIdle,kInstalling};
struct UpdateControllerBoundary {
  struct State {UpdateStage stage=UpdateStage::kIdle;} state;
  const State& snapshot()const{return state;}
  void Cancel(){}
};
enum class Panel {kNone,kSettings};
struct Surface {
  bool visible=true;unsigned changes=0;
  bool GetVisible()const{return visible;}
  void SetVisible(bool v){visible=v;++changes;}
  void Cancel(){}
  void Close(){}
};
struct Layout {unsigned layouts=0;void InvalidateLayout(){++layouts;}void LayoutRootViewIfNecessary(){++layouts;}};
struct Timer {
  unsigned starts=0,stops=0;std::function<void()> callback;
  void Stop(){++stops;callback={};}
  template<class F> void Start(int,int,F f){++starts;callback=std::move(f);}
  void Fire(){auto f=std::move(callback);callback={};if(f)f();}
};
struct Departure {bool pending=false;bool busy()const{return pending;}};
struct Keyboard {
  bool open=false,system=false;
  bool IsLocalOpen()const{return open;}
  bool IsSystemOpen()const{return system;}
  bool IsAddressEditing()const{return false;}
};
struct Contents {
  bool crashed=false,history=true;
  std::optional<bool> top=false;
  bool overscroll=false,fresh=true;
  bool IsCrashed()const{return crashed;}
  const Contents& GetController()const{return *this;}
  bool CanGoBack()const{return history;}
  Contents* GetRenderWidgetHostView(){return this;}
  std::optional<bool> PenRootScrollAtTop(base::TimeTicks since)const{
    return !fresh && since.ms ? std::nullopt : top;
  }
  bool PenRootTopOverscrollSince(base::TimeTicks)const{return overscroll;}
};
struct Permissions {void RevokeAll(){}};
struct ExtensionBoundary {
  bool suspended=false;std::function<void()> on_suspend;
  void SetSuspended(bool value){suspended=value;if(value&&on_suspend)on_suspend();}
};
struct BrowserContext {
  Permissions permissions;ExtensionBoundary extension_boundary;
  Permissions& capture_permissions(){return permissions;}
  ExtensionBoundary* extensions(){return &extension_boundary;}
};
bool PreferenceEnabled(const std::map<std::string,std::string>&,const char*){return true;}
struct Window {
  bool closing_=false,exiting_=false,fullscreen_=false,recovery_needed_=false;int pending_restart_=0;
  UpdateControllerBoundary* update_controller_=nullptr;
  bool updates_stopped_=false;
  Panel panel_=Panel::kNone;
  Surface surface,dialog,prompt,notice{false};
  Surface* toolbar_=&surface;Surface* dialogs_=&dialog;Surface* capture_prompt_=&prompt;Surface* audio_notice_=&notice;
  Contents contents;Contents* contents_=&contents;
  Layout layout;Layout* root_=&layout;Layout* widget_=&layout;
  struct {BrowserContext value;BrowserContext* get(){return &value;}} context_;
  Departure tab_departure_;
  Keyboard* keyboard_=nullptr;
  Surface* extension_surface_=nullptr;
  Surface* extension_permission_prompt_=nullptr;
  Timer toolbar_timer_;double scroll_distance_=0,scroll_horizontal_=0;base::TimeTicks scroll_started_;
  base::TimeTicks scroll_document_start_,scroll_reveal_deadline_;
  bool scroll_tracking_=false,scroll_began_at_top_=false,scroll_confirmed_top_=false;
  ToolbarPresentation toolbar_presentation_;
  ToolbarMode toolbar_mode_=ToolbarMode::kExpanded;
  std::optional<bool> pending_toolbar_visibility_;
  const void* toolbar_fling_widget_=nullptr;
  uint64_t toolbar_visibility_epoch_=0;
  struct {bool contact=false;bool empty()const{return !contact;}unsigned size()const{return contact?1:0;}} contacts_;
  struct {std::map<std::string,std::string> global;} state_;
  std::string status_;std::string Text(const char* s){return s;}
  struct WeakFactory {Window* owner;Window* GetWeakPtr(){return owner;}} weak_factory_{this};
  void RebuildPanel(){}void UpdateToolbar(){}
  void ClosePanel(){panel_=Panel::kNone;}
  bool CaptureWebPoint(int)const{return true;}
  void SyncToolbarPresentation(){
    toolbar_mode_=toolbar_presentation_.Mode(fullscreen_);
    toolbar_->SetVisible(toolbar_mode_!=ToolbarMode::kHidden);
    root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();
  }
  bool CanToggleToolbar() const;
  void ToggleToolbarManually();
  bool ScrollReachedTop() const;
  void SetToolbarVisible(bool);
  void QueueToolbarVisibility(bool);
  void CancelToolbarVisibility();
  void OnGestureEvent(ui::GestureEvent*);
  bool CanSwipeBack() const;
  bool BeginRestart(int);
  void StopUpdates() {}  // UpdateController is a boundary in this toolbar fixture.
};
PRODUCTION_METHODS
}

static void require(bool value,const char* detail) {
  if(!value){std::cerr<<"TOOLBAR_LIFECYCLE_FAILURE "<<detail<<'\n';std::exit(5);}
}
static void arm(pen::Window& window,bool reveal=false,bool drag_to_top=true) {
  window.dialog.visible=window.prompt.visible=false;
  window.toolbar_presentation_.style=window.toolbar_mode_=reveal?pen::ToolbarMode::kCapsule:pen::ToolbarMode::kExpanded;
  window.surface.visible=true;
  window.contacts_.contact=true;
  for(auto type:{ui::EventType::kGestureScrollBegin,ui::EventType::kGestureScrollUpdate,ui::EventType::kGestureScrollEnd}) {
    if(type==ui::EventType::kGestureScrollEnd) {
      base::TimeTicks::clock+=100;
      window.contacts_.contact=false;
      if(reveal && drag_to_top)window.contents.top=true;
    }
    ui::GestureEvent event{type,reveal?240.0:-80.0};window.OnGestureEvent(&event);
  }
}
int main(){
  unsigned cases=0;
  {
    pen::Window window;pen::Keyboard keyboard;keyboard.open=true;window.keyboard_=&keyboard;
    arm(window);require(window.toolbar_timer_.starts==0,"keyboard touches scheduled toolbar resize");++cases;
  }
  for(int state:{0,1,2,72,73,75}) {
    pen::Window window;arm(window);require(window.toolbar_timer_.starts==1,"normal hide not scheduled");
    if(state==1)window.exiting_=true;
    else if(state==2)window.closing_=true;
    else window.pending_restart_=state;
    window.toolbar_timer_.Fire();
    require(window.surface.changes==unsigned(state==0),"late hide resized terminal/restarting view");
    require(window.layout.layouts==2*unsigned(state==0),"late hide performed layout");++cases;
  }
  for(int state:{1,2,72,73,75}) {
    pen::Window window;
    if(state==1)window.exiting_=true;else if(state==2)window.closing_=true;else window.pending_restart_=state;
    arm(window);require(window.toolbar_timer_.starts==0,"new gesture scheduled during terminal/restart");++cases;
  }
  for(int code:{72,73,75}) {
    pen::Window window;arm(window);auto late=window.toolbar_timer_.callback;
    const auto stops=window.toolbar_timer_.stops;
    require(window.BeginRestart(code),"valid restart refused");
    require(window.context_.value.extension_boundary.suspended,"restart kept extension management admitted");
    require(!window.toolbar_timer_.callback && window.toolbar_timer_.stops==stops+1,"restart did not cancel timer");
    late();require(window.surface.changes==0 && window.layout.layouts==0,"already-dispatched callback escaped restart gate");++cases;
  }
  for (int condition : {0, 1, 2}) {
    pen::Window window;
    window.context_.value.extension_boundary.on_suspend = [&] {
      if (condition == 0) window.exiting_ = true;
      if (condition == 1) window.closing_ = true;
      if (condition == 2) window.pending_restart_ = 0;
    };
    require(!window.BeginRestart(75), "extension cancellation admitted restart after lifecycle changed");
    ++cases;
  }
  {
    pen::Window window;arm(window);require(!window.BeginRestart(99),"invalid restart accepted");
    require(!window.context_.value.extension_boundary.suspended,"rejected restart suspended extension management");
    require(bool(window.toolbar_timer_.callback),"invalid restart changed pending timer");
    window.toolbar_timer_.Fire();require(window.surface.changes==1,"normal hide lost after rejected restart");++cases;
  }
  {
    pen::Window window;arm(window,true);window.toolbar_timer_.Fire();
    require(window.surface.visible && window.surface.changes==1,"normal reveal lost");++cases;
  }
  for(int condition:{0,1,2}) {
    pen::Window window;arm(window);
    if(condition==0)window.contacts_.contact=true;
    if(condition==1)window.fullscreen_=true;
    if(condition==2)window.panel_=pen::Panel::kSettings;
    window.toolbar_timer_.Fire();require(window.surface.changes==0,"existing contact/fullscreen/panel guard regressed");++cases;
  }
  {
    using enum pen::ToolbarMode;
    pen::Window window;
    arm(window,true,false);window.toolbar_timer_.Fire();
    require(window.toolbar_mode_==kCapsule,"mid-page drag expanded the toolbar");
    window.contents.top=true;
    arm(window,true);window.toolbar_timer_.Fire();
    require(window.toolbar_mode_==kCapsule,"a nested scroller became the root");
    window.contents.overscroll=true;
    arm(window,true);window.toolbar_timer_.Fire();
    require(window.toolbar_mode_==kExpanded,"verified root overscroll did not expand");
    window.ToggleToolbarManually();
    require(window.toolbar_mode_==kHidden,"manual hide did not hide the full bar");
    window.ToggleToolbarManually();
    require(window.toolbar_mode_==kExpanded,"manual show lost expanded state");
    window.fullscreen_=true;window.SyncToolbarPresentation();
    require(window.toolbar_mode_==kHidden,"fullscreen did not hide chrome");
    window.ToggleToolbarManually();
    require(window.toolbar_mode_==kExpanded && window.fullscreen_,"manual show left fullscreen");
    ++cases;
  }
  for(int condition=0;condition<14;++condition) {
    pen::Window window;pen::Keyboard keyboard;window.keyboard_=&keyboard;
    window.dialog.visible=window.prompt.visible=false;
    require(window.CanSwipeBack(),"ordinary page with history cannot swipe back");
    switch(condition) {
      case 0:window.contents.history=false;break;
      case 1:window.closing_=true;break;
      case 2:window.exiting_=true;break;
      case 3:window.pending_restart_=72;break;
      case 4:window.tab_departure_.pending=true;break;
      case 5:window.panel_=pen::Panel::kSettings;break;
      case 6:window.fullscreen_=true;break;
      case 7:window.recovery_needed_=true;break;
      case 8:window.contents.crashed=true;break;
      case 9:keyboard.open=true;break;
      case 10:keyboard.system=true;break;
      case 11:window.dialog.visible=true;break;
      case 12:window.prompt.visible=true;break;
      case 13:window.notice.visible=true;break;
    }
    require(!window.CanSwipeBack(),"swipe back escaped navigation/overlay guard");++cases;
  }
  std::cout<<"Actual toolbar lifecycle: "<<cases<<" timer/late callback/gesture/restart/control cases passed\n";
}
