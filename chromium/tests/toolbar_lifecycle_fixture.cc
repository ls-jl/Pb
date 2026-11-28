// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Actual Window methods; Content/Views, clock and task dispatch are test seams.
#include <algorithm>
#include <cstdlib>
#include <cstdint>
#include <functional>
#include <iostream>
#include <map>
#include <optional>
#include <string>
#include <tuple>
#include <utility>
#include "pen_capsule.h"

#define FROM_HERE 0
#define LOG(level) std::clog
namespace base {
template<class T> using WeakPtr=T*;
struct Delta { double ms;double InSecondsF() const {return ms/1000;} };
struct TimeTicks {double ms=0;static double clock;static TimeTicks Now(){return {clock};}};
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
  EventType value;double scroll;
  EventType type() const {return value;}
  const GestureEvent& details() const {return *this;}
  double scroll_y() const {return scroll;}
  int root_location() const {return 0;}
};
}
namespace content {struct RenderWidgetHost {};}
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
  bool HasFocus()const{return false;}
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
struct Departure {bool busy()const{return false;}};
struct Keyboard {bool open=false;bool IsLocalOpen()const{return open;}};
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
  bool closing_=false,exiting_=false,fullscreen_=false;int pending_restart_=0;
  UpdateControllerBoundary* update_controller_=nullptr;
  bool updates_stopped_=false;
  Panel panel_=Panel::kNone;
  Surface surface,dialog,prompt;Surface* toolbar_=&surface;Surface* dialogs_=&dialog;Surface* capture_prompt_=&prompt;
  Surface audio{false};Surface* audio_notice_=&audio;
  Layout layout;Layout* root_=&layout;Layout* widget_=&layout;
  struct {BrowserContext value;BrowserContext* get(){return &value;}} context_;
  Departure tab_departure_;
  Keyboard* keyboard_=nullptr;
  Surface* extension_surface_=nullptr;
  Surface* extension_permission_prompt_=nullptr;
  Timer toolbar_timer_,capsule_animation_;
  CapsuleState capsule_;
  bool capsule_web_gesture_=false;
  bool page_at_top_=false;
  bool panel_closing_=false;
  ToolbarPresentation toolbar_presentation_;
  double capsule_top_pull_=0;
  Surface* address_=&surface;
  unsigned animations=0;
  content::RenderWidgetHost* capsule_metadata_widget_=nullptr;
  struct Metadata {int resets=0;void Reset(){++resets;}}capsule_metadata_;
  struct Observation {int removed=0;void RemoveObservation(content::RenderWidgetHost*){++removed;}}
      toolbar_input_,toolbar_widget_lifetime_;
  uint64_t toolbar_visibility_epoch_=0;
  struct {bool contact=false;bool empty()const{return !contact;}} contacts_;
  struct {std::map<std::string,std::string> global;} state_;
  std::string status_;std::string Text(const char* s){return s;}
  struct WeakFactory {Window* owner;Window* GetWeakPtr(){return owner;}} weak_factory_{this};
  void RebuildPanel(){}void UpdateToolbar(){}
  void SetToolbarVisible(bool);
  void QueueCapsuleSettle();
  void RefreshCapsule(){root_->InvalidateLayout();}
  bool CaptureWebPoint(int)const{return true;}
  bool CanToggleToolbar()const{return !closing_&&!exiting_&&!pending_restart_&&!dialog.visible&&!prompt.visible;}
  void AnimateCapsule(bool expanded){++animations;capsule_.SetExpanded(expanded);capsule_.SetProgress(expanded?0:1);}
  void CancelToolbarVisibility();
  void OnGestureEvent(ui::GestureEvent*);
  void TraceGestureRoute(const ui::GestureEvent&) {}  // Diagnostic-only boundary.
  bool BeginRestart(int);
  void RenderWidgetHostDestroyed(content::RenderWidgetHost*);
  void StopUpdates() {}  // UpdateController is a boundary in this toolbar fixture.
};
PRODUCTION_METHODS
}

static void require(bool value,const char* detail) {
  if(!value){std::cerr<<"TOOLBAR_LIFECYCLE_FAILURE "<<detail<<'\n';std::exit(5);}
}
static void arm(pen::Window& window) {
  window.dialog.visible=window.prompt.visible=false;
  window.surface.visible=true;
  window.capsule_.SetExpanded(true);window.capsule_.SetProgress(0);
  for(auto type:{ui::EventType::kGestureScrollBegin,ui::EventType::kGestureScrollUpdate,ui::EventType::kGestureScrollEnd}) {
    if(type==ui::EventType::kGestureScrollEnd)base::TimeTicks::clock+=100;
    ui::GestureEvent event{type,-80.0};window.OnGestureEvent(&event);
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
    require(window.animations==unsigned(state==0),"late snap animated terminal/restarting view");
    require(window.surface.changes==0,"scroll snap changed toolbar visibility or viewport");++cases;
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
    late();require(window.animations==0 && window.surface.changes==0,"already-dispatched callback escaped restart gate");++cases;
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
    window.toolbar_timer_.Fire();require(window.animations==1,"normal snap lost after rejected restart");++cases;
  }
  {
    pen::Window window;window.dialog.visible=window.prompt.visible=false;window.surface.visible=false;window.SetToolbarVisible(true);
    require(window.surface.visible && window.surface.changes==1,"explicit reveal lost");++cases;
  }
  for(int condition:{0,1,2}) {
    pen::Window window;arm(window);
    if(condition==0)window.contacts_.contact=true;
    if(condition==1)window.exiting_=true;
    if(condition==2)window.panel_=pen::Panel::kSettings;
    window.toolbar_timer_.Fire();require(window.animations==0,"existing contact/exit/panel guard regressed");++cases;
  }
  {
    pen::Window window;content::RenderWidgetHost primary,iframe;
    window.capsule_metadata_widget_=&primary;
    arm(window);auto late=window.toolbar_timer_.callback;
    window.RenderWidgetHostDestroyed(&iframe);
    require(bool(window.toolbar_timer_.callback)&&window.capsule_metadata_.resets==0,
        "unrelated iframe destruction interrupted current chrome");
    window.RenderWidgetHostDestroyed(&primary);
    require(!window.toolbar_timer_.callback&&window.capsule_metadata_.resets==1&&
        !window.capsule_metadata_widget_,"primary metadata ownership outlived its widget");
    late();require(window.animations==0,"destroyed primary revived old animation");++cases;
  }
  {
    pen::Window window;window.dialog.visible=window.prompt.visible=false;
    window.surface.visible=true;window.capsule_.SetExpanded(true);window.capsule_.SetProgress(0);
    window.page_at_top_=true;
    ui::GestureEvent begin{ui::EventType::kGestureScrollBegin,0};window.OnGestureEvent(&begin);
    for(double delta:{-96.,96.,-200.}){
      ui::GestureEvent move{ui::EventType::kGestureScrollUpdate,delta};window.OnGestureEvent(&move);
      require(window.capsule_.progress()==0,"top-edge overscroll collapsed expanded capsule");
    }
    window.page_at_top_=false;
    ui::GestureEvent move{ui::EventType::kGestureScrollUpdate,-48};window.OnGestureEvent(&move);
    require(window.capsule_.progress()==.5,"leaving page top did not restore normal shrink");++cases;
  }
  std::cout<<"Actual toolbar lifecycle: "<<cases<<" timer/late callback/gesture/restart/control cases passed\n";
}
