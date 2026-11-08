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
};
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
  Layout layout;Layout* root_=&layout;Layout* widget_=&layout;
  struct {BrowserContext value;BrowserContext* get(){return &value;}} context_;
  Departure tab_departure_;
  Keyboard* keyboard_=nullptr;
  Surface* extension_surface_=nullptr;
  Surface* extension_permission_prompt_=nullptr;
  Timer toolbar_timer_;double scroll_distance_=0;base::TimeTicks scroll_started_;
  std::optional<bool> pending_toolbar_visibility_;
  uint64_t toolbar_visibility_epoch_=0;
  struct {bool contact=false;bool empty()const{return !contact;}} contacts_;
  struct {std::map<std::string,std::string> global;} state_;
  std::string status_;std::string Text(const char* s){return s;}
  struct WeakFactory {Window* owner;Window* GetWeakPtr(){return owner;}} weak_factory_{this};
  void RebuildPanel(){}void UpdateToolbar(){}
  void SetToolbarVisible(bool);
  void QueueToolbarVisibility(bool);
  void CancelToolbarVisibility();
  void OnGestureEvent(ui::GestureEvent*);
  bool BeginRestart(int);
  void StopUpdates() {}  // UpdateController is a boundary in this toolbar fixture.
};
PRODUCTION_METHODS
}

static void require(bool value,const char* detail) {
  if(!value){std::cerr<<"TOOLBAR_LIFECYCLE_FAILURE "<<detail<<'\n';std::exit(5);}
}
static void arm(pen::Window& window,bool reveal=false) {
  window.dialog.visible=window.prompt.visible=false;
  window.surface.visible=reveal?false:true;
  for(auto type:{ui::EventType::kGestureScrollBegin,ui::EventType::kGestureScrollUpdate,ui::EventType::kGestureScrollEnd}) {
    if(type==ui::EventType::kGestureScrollEnd)base::TimeTicks::clock+=100;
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
    require(window.BeginRestart(code),"valid restart refused");
    require(window.context_.value.extension_boundary.suspended,"restart kept extension management admitted");
    require(!window.toolbar_timer_.callback && window.toolbar_timer_.stops==1,"restart did not cancel timer");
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
  std::cout<<"Actual toolbar lifecycle: "<<cases<<" timer/late callback/gesture/restart/control cases passed\n";
}
