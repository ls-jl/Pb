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
// Actual Window methods; Content/Views, clock and task dispatch are test seams.
#include <memory>
#include <algorithm>
#include <cassert>
#include <compare>
#include <cstdlib>
#include <cstdint>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <string>
#include <tuple>
#include <utility>
#include "pen_capsule.h"

#define FROM_HERE 0
#define LOG(level) std::clog
namespace base {
template<class T> using WeakPtr=T*;
struct Delta { double ms;double InSecondsF() const {return ms/1000;} };
struct TimeTicks {
  double ms=0;static double clock;static TimeTicks Now(){return {clock};}
  auto operator<=>(const TimeTicks&)const=default;
  bool is_null()const{return ms==0;}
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
enum class EventType {kGestureScrollBegin,kGestureScrollUpdate,kGestureScrollEnd,kScrollFlingStart,
                      kTouchPressed,kTouchMoved,kTouchReleased,kTouchCancelled,
                      kGestureLongPress,kGestureLongTap,kGestureTapCancel,kGestureEnd,kGestureTap};
struct Point {int px=0,py=0;int x()const{return px;}int y()const{return py;}};
struct GestureEvent {
  EventType value;double scroll;
  bool handled=false,stopped=false;
  void SetHandled(){handled=true;}
  void StopPropagation(){stopped=true;}
  EventType type() const {return value;}
  const GestureEvent& details() const {return *this;}
  double scroll_y() const {return scroll;}
  Point root_location() const {return {};}
  base::TimeTicks time_stamp() const {return base::TimeTicks::Now();}
};
struct TouchEvent {
  EventType value;
  int id=1;
  Point point{};
  EventType type() const {return value;}
  const TouchEvent& pointer_details() const {return *this;}
  Point root_location() const {return point;}
  base::TimeTicks time_stamp() const {return base::TimeTicks::Now();}
};
}
namespace content {
struct RenderWidgetHost {};struct RenderWidgetHostView {};
inline bool root_top=true;
std::optional<bool> PenRootScrollAtTop(RenderWidgetHostView*,base::TimeTicks){return root_top;}
bool PenRootTopOverscrollSince(RenderWidgetHostView*,base::TimeTicks){return false;}
}
using InputEventSource=int;
namespace blink {
enum class WebGestureDevice {kTouchscreen,kTouchpad};
struct WebInputEvent {
  enum class Type {kGestureScrollBegin,kGestureScrollUpdate,kGestureScrollEnd,kGestureFlingStart};
  Type type;
  base::TimeTicks timestamp;
  Type GetType()const{return type;}
  base::TimeTicks TimeStamp()const{return timestamp;}
};
struct WebGestureEvent:WebInputEvent {
  enum class InertialPhaseState {kNonMomentum,kMomentum};
  struct Data {
    struct Update {double delta_y=0;InertialPhaseState inertial_phase=InertialPhaseState::kNonMomentum;double delta_x=0;} scroll_update;
  } data{};
  WebGestureDevice device=WebGestureDevice::kTouchscreen;
  WebGestureDevice SourceDevice()const{return device;}
};
namespace mojom {
enum class InputEventResultSource {kCompositorThread,kMainThread};
enum class InputEventResultState {kConsumed,kNotConsumed,kNoConsumerExists};
}
}
namespace views {
struct View {
  bool visible=true;unsigned changes=0;
  bool GetVisible()const{return visible;}
  bool HasFocus()const{return false;}
  void SetVisible(bool v){visible=v;++changes;}
  void Cancel(){}
  void Close(){}
  struct Rect {bool Contains(ui::Point point)const{return point.x()==0;}};
  Rect bounds()const{return {};}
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
using Surface=views::View;
struct Layout {
  unsigned layouts=0;
  void InvalidateLayout(){++layouts;}
  void LayoutRootViewIfNecessary(){++layouts;}
  bool IsActive()const{return true;}
  int width()const{return 936;}
  int height()const{return 280;}
};
struct Timer {
  unsigned starts=0,stops=0;std::function<void()> callback;
  bool IsRunning()const{return bool(callback);}
  void Stop(){++stops;callback={};}
  template<class F> void Start(int,int,F f){++starts;callback=std::move(f);}
  void Fire(){auto f=std::move(callback);callback={};if(f)f();}
};
struct Departure {bool busy()const{return false;}};
struct Keyboard {bool open=false;bool IsLocalOpen()const{return open;}};
struct FileChooserBoundary {unsigned cancellations=0;void Cancel(){++cancellations;}};
struct PortalBoundary {bool enabled=true;void Suspend(){enabled=false;}void SetEnabled(bool value){enabled=value;}};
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
  unsigned local_install_cancellations=0;
  void CancelLocalExtensionInstall(){++local_install_cancellations;}
  Panel panel_=Panel::kNone;
  Surface surface,dialog,prompt;Surface* toolbar_=&surface;Surface* dialogs_=&dialog;Surface* capture_prompt_=&prompt;
  Surface* back_=&surface;Surface* forward_=&surface;Surface* tabs_button_=&surface;Surface* tabs_new_button_=&surface;
  Surface audio{false};Surface* audio_notice_=&audio;
  Layout layout;Layout* root_=&layout;Layout* widget_=&layout;
  struct {BrowserContext value;BrowserContext* get(){return &value;}} context_;
  Departure tab_departure_;
  Keyboard* keyboard_=nullptr;
  FileChooserBoundary chooser;FileChooserBoundary* file_chooser_=&chooser;
  std::unique_ptr<int> proxy_test_,portal_login_;
  PortalBoundary portal_state;PortalBoundary* portal_=&portal_state;
  Surface* extension_surface_=nullptr;
  Surface* extension_permission_prompt_=nullptr;
  Timer toolbar_timer_,capsule_animation_;
  CapsuleState capsule_;
  CapsuleHorizontalSwipe capsule_direct_swipe_;
  bool capsule_direct_block_=false;
  int navigation_height_=40;
  PageHeadPull page_head_pull_;
  bool page_head_at_down_=false,page_head_revealed_=false;
  int page_ratio_=0;
  bool canvas_at_top_=true;
  bool PageCanvasAtTop()const{return canvas_at_top_;}
  base::TimeTicks page_document_started_;
  struct Contents {
    content::RenderWidgetHostView view;
    auto* GetRenderWidgetHostView(){return &view;}
  } contents_storage;
  Contents* contents_=&contents_storage;
  void SetPageHeadRevealed(bool value,bool){page_head_revealed_=value;}
  bool capsule_web_gesture_=false;
  bool capsule_top_swipe_allowed_=false;
  bool capsule_controls_held_=false;
  base::TimeTicks capsule_scroll_begin_,capsule_scroll_sent_,capsule_scroll_ack_,capsule_release_;
  const content::RenderWidgetHost* capsule_scroll_widget_=nullptr;
  bool internal_=false;
  bool portrait_navigation_=false;
  bool page_at_top_=true;
  bool panel_closing_=false;
  // ClosePanel drops a running proxy test (dev: proxy diagnostics).
  ToolbarPresentation toolbar_presentation_;
  Surface* address_=&surface;
  unsigned animations=0;
  content::RenderWidgetHost* capsule_metadata_widget_=nullptr;
  struct Metadata {int resets=0;void Reset(){++resets;}}capsule_metadata_;
  struct Observation {
    int removed=0;
    bool IsObservingSource(content::RenderWidgetHost*) const{return true;}
    void RemoveObservation(content::RenderWidgetHost*){++removed;}
  }
      toolbar_input_,toolbar_widget_lifetime_;
  uint64_t toolbar_visibility_epoch_=0;
  std::set<int> contacts_;
  unsigned announcement_checks=0;
  void MaybeShowAnnouncements(){assert(contacts_.empty());++announcement_checks;}
  struct Capture {void Touch(ui::TouchEvent*,bool,size_t){}} *capture_sessions_=nullptr;
  struct {std::map<std::string,std::string> global;} state_;
  std::string status_;std::string Text(const char* s){return s;}
  struct WeakFactory {Window* owner;Window* GetWeakPtr(){return owner;}} weak_factory_{this};
  void RebuildPanel(){}void UpdateToolbar(){}
  void SetToolbarVisible(bool);
  void ExpandCapsuleManually();
  void QueueCapsuleSettle(base::TimeTicks);
  void RefreshCapsule(){root_->InvalidateLayout();}
  bool CaptureWebPoint(ui::Point)const{return true;}
  bool CanToggleToolbar()const{return !closing_&&!exiting_&&!pending_restart_&&
      !dialog.visible&&!prompt.visible&&(!keyboard_||!keyboard_->IsLocalOpen());}
  bool DisplaysScrollablePage()const{return !panel_closing_&&(panel_==Panel::kNone||internal_);}
  bool InternalPageVisible()const{return internal_;}
  bool CanDragCapsule()const;
  void AnimateCapsule(bool expanded){++animations;capsule_.SetExpanded(expanded);capsule_.SetProgress(expanded?0:1);}
  void CancelToolbarVisibility();
  void ResetToolbarTouchTracking();
  void OnInputEvent(const content::RenderWidgetHost&,const blink::WebInputEvent&,InputEventSource);
  void OnInputEventAck(const content::RenderWidgetHost&,blink::mojom::InputEventResultSource,
      blink::mojom::InputEventResultState,const blink::WebInputEvent&);
  void OnTouchEvent(ui::TouchEvent*);
  void OnGestureEvent(ui::GestureEvent*);
  void TraceGestureRoute(const ui::GestureEvent&){}
  bool inertia_ack_pending_=false;
  unsigned tab_document_epoch_=1,inertia_trace_count_=0;
  bool BeginRestart(int);
  void RenderWidgetHostDestroyed(content::RenderWidgetHost*);
  void StopUpdates() {}  // UpdateController is a boundary in this toolbar fixture.
};
PRODUCTION_METHODS
}

static void require(bool value,const char* detail) {
  if(!value){std::cerr<<"TOOLBAR_LIFECYCLE_FAILURE "<<detail<<'\n';std::exit(5);}
}
using Type=blink::WebInputEvent::Type;
using Ack=blink::mojom::InputEventResultState;
using Source=blink::mojom::InputEventResultSource;
static content::RenderWidgetHost page_widget;
static blink::WebGestureEvent event(Type type,double delta=0) {
  base::TimeTicks::clock+=10;
  return {{type,base::TimeTicks::Now()},{{delta}}};
}
static void begin(pen::Window& window) {
  window.dialog.visible=window.prompt.visible=false;
  window.surface.visible=true;
  window.capsule_.SetExpanded(true);window.capsule_.SetProgress(0);
  ui::TouchEvent press{ui::EventType::kTouchPressed};window.OnTouchEvent(&press);
  window.OnInputEvent(page_widget,event(Type::kGestureScrollBegin),0);
}
static void release(pen::Window& window) {
  base::TimeTicks::clock+=10;
  ui::TouchEvent up{ui::EventType::kTouchReleased};window.OnTouchEvent(&up);
}
static void arm(pen::Window& window) {
  begin(window);
  auto update=event(Type::kGestureScrollUpdate,-80);
  window.OnInputEvent(page_widget,update,0);
  release(window);
  window.OnInputEventAck(page_widget,Source::kCompositorThread,Ack::kConsumed,update);
}
int main(){
  {
    pen::Window window;
    ui::TouchEvent first{ui::EventType::kTouchPressed,1};
    ui::TouchEvent second{ui::EventType::kTouchPressed,2};
    window.OnTouchEvent(&first);window.OnTouchEvent(&second);
    ui::TouchEvent second_up{ui::EventType::kTouchReleased,2};window.OnTouchEvent(&second_up);
    require(window.announcement_checks==0,"announcement retried before all contacts ended");
    ui::TouchEvent first_up{ui::EventType::kTouchReleased,1};window.OnTouchEvent(&first_up);
    require(window.announcement_checks==1,"final contact did not wake deferred announcement");
  }
  unsigned cases=0;
  {
    pen::Window window;window.dialog.visible=window.prompt.visible=false;
    window.capsule_.SetExpanded(true);window.capsule_.SetProgress(0);
    ui::TouchEvent down{ui::EventType::kTouchPressed,1,{0,30}};
    window.OnTouchEvent(&down);require(window.capsule_direct_swipe_.active(),"capsule down not armed");
    ui::GestureEvent scroll{ui::EventType::kGestureScrollBegin,0};window.OnGestureEvent(&scroll);
    require(scroll.stopped,"capsule swipe reached address editor");
    ui::TouchEvent up{ui::EventType::kTouchReleased,1,{50,30}};
    window.OnTouchEvent(&up);require(window.capsule_direct_block_,"capsule release not consumed");
    ui::GestureEvent tap{ui::EventType::kGestureTap,0};window.OnGestureEvent(&tap);
    require(tap.stopped,"successful swipe produced a late tap");++cases;
  }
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
    window.proxy_test_=std::make_unique<int>(1);window.portal_login_=std::make_unique<int>(1);
    const auto stops=window.toolbar_timer_.stops;
    window.context_.value.extension_boundary.on_suspend=[&] {
      require(window.local_install_cancellations==1,"extension suspension preceded local install cancellation");
    };
    require(window.BeginRestart(code),"valid restart refused");
    require(!window.proxy_test_ && !window.portal_login_ && !window.portal_->enabled,
            "restart retained proxy test or portal ownership");
    require(window.local_install_cancellations==1,"restart did not cancel local extension installation exactly once");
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
    require(window.local_install_cancellations==0,"invalid restart cancelled local extension installation");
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
    if(condition==0){ui::TouchEvent press{ui::EventType::kTouchPressed,70};window.OnTouchEvent(&press);}
    if(condition==1)window.exiting_=true;
    if(condition==2)window.panel_=pen::Panel::kSettings;
    window.toolbar_timer_.Fire();require(window.animations==0,"existing contact/exit/panel guard regressed");++cases;
  }
  {
    pen::Window window;
    window.capsule_.SetExpanded(false);window.capsule_.SetProgress(.6);
    window.capsule_animation_.Start(0,16,[]{});
    ui::TouchEvent press{ui::EventType::kTouchPressed};window.OnTouchEvent(&press);
    require(window.capsule_controls_held_&&!window.capsule_animation_.IsRunning(),
        "a moving button did not hold its hit target during a tap");
    ui::TouchEvent release{ui::EventType::kTouchReleased};window.OnTouchEvent(&release);
    require(!window.capsule_controls_held_&&window.capsule_.progress()==1&&window.animations==1,
        "release stranded the animated capsule between endpoints");
    ++cases;
  }
  {
    pen::Window window;
    window.contacts_.insert(12);window.capsule_.SetExpanded(true);window.capsule_.SetProgress(.6);
    window.capsule_controls_held_=true;window.ResetToolbarTouchTracking();
    require(window.contacts_.empty()&&!window.capsule_controls_held_&&window.capsule_.CanEditAddress(),
        "modal transition retained a partial capsule or old contact");
    ++cases;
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
    pen::Window window;begin(window);
    for(double delta:{-96.,96.,-200.}){
      auto move=event(Type::kGestureScrollUpdate,delta);
      window.OnInputEvent(page_widget,move,0);
      window.OnInputEventAck(page_widget,Source::kCompositorThread,Ack::kNotConsumed,move);
      require(window.capsule_.progress()==0,"top-edge overscroll collapsed expanded capsule");
    }
    auto move=event(Type::kGestureScrollUpdate,-48);
    window.OnInputEvent(page_widget,move,0);
    release(window);
    const content::RenderWidgetHost background_widget;
    window.OnInputEventAck(background_widget,Source::kCompositorThread,Ack::kConsumed,move);
    require(window.capsule_.progress()==0,"background widget drove current capsule");
    window.OnInputEventAck(page_widget,Source::kCompositorThread,Ack::kConsumed,move);
    require(window.capsule_.progress()==.5,"pre-release scroll acknowledgement lost");
    auto late=event(Type::kGestureScrollUpdate,96);
    window.OnInputEvent(page_widget,late,0);
    window.OnInputEventAck(page_widget,Source::kCompositorThread,Ack::kConsumed,late);
    require(window.capsule_.progress()==.5,"post-release scroll acknowledgement reversed drag");
    window.toolbar_timer_.Fire();
    require(window.capsule_.progress()==1,"late acknowledgement left an intermediate capsule");
    ++cases;
  }
  {
    pen::Window window;window.internal_=true;window.panel_=pen::Panel::kSettings;
    arm(window);window.toolbar_timer_.Fire();
    require(window.capsule_.progress()==1,"internal scrolling did not use normal capsule settle");
    ++cases;
  }
  for (int variant=0;variant<10;++variant) {
    pen::Window window;
    content::RenderWidgetHost child;
    window.capsule_metadata_widget_=variant==1?&child:&page_widget;
    window.page_at_top_=variant!=2;
    window.portrait_navigation_=variant==9;
    begin(window);
    auto swipe=event(Type::kGestureScrollUpdate,variant==3?80:variant==7?-12:-80);
    if (variant==4) swipe.data.scroll_update.delta_x=96;
    if (variant==5) swipe.data.scroll_update.inertial_phase=
        blink::WebGestureEvent::InertialPhaseState::kMomentum;
    window.OnInputEvent(page_widget,swipe,0);
    if (variant==8) {
      ui::TouchEvent second_finger{ui::EventType::kTouchPressed,2};window.OnTouchEvent(&second_finger);
      ui::TouchEvent second_up{ui::EventType::kTouchReleased,2};window.OnTouchEvent(&second_up);
    }
    if (variant==6) {
      ui::TouchEvent cancel{ui::EventType::kTouchCancelled};window.OnTouchEvent(&cancel);
    } else {
      release(window);
    }
    window.OnInputEventAck(page_widget,Source::kCompositorThread,Ack::kNoConsumerExists,swipe);
    window.toolbar_timer_.Fire();
    require(window.capsule_.expanded()==(variant!=0),"top-edge swipe eligibility or settle");
    require(window.surface.visible && !window.toolbar_presentation_.hidden,
        "top-edge swipe hid the toolbar");
    ++cases;
  }
  for (int ratio : {0,1,2,3}) for (int variant=0;variant<7;++variant) {
    pen::Window window;window.capsule_metadata_widget_=&page_widget;
    window.page_ratio_=ratio;window.canvas_at_top_=variant!=6;
    content::root_top=variant!=1;
    begin(window);
    window.page_at_top_=true;content::root_top=true;
    auto pull=event(Type::kGestureScrollUpdate,variant==4?12:40);
    window.OnInputEvent(page_widget,pull,0);
    window.OnInputEventAck(page_widget,Source::kCompositorThread,
        variant==2?Ack::kConsumed:Ack::kNotConsumed,pull);
    if (variant==3) {
      ui::TouchEvent second{ui::EventType::kTouchPressed,2};window.OnTouchEvent(&second);
      ui::TouchEvent up{ui::EventType::kTouchReleased,2};window.OnTouchEvent(&up);
    }
    if (variant==5)window.CancelToolbarVisibility();
    require(!window.page_head_revealed_,"buffer moved before release");
    release(window);window.toolbar_timer_.Fire();
    require(window.page_head_revealed_==(variant==0),"fresh root pull eligibility");
    ++cases;
  }
  for (int ratio : {0,1,2,3}) for (bool canvas_top : {false,true}) {
    pen::Window window;window.dialog.visible=window.prompt.visible=false;
    window.page_ratio_=ratio;window.canvas_at_top_=canvas_top;
    window.ExpandCapsuleManually();
    require(window.page_head_revealed_==canvas_top,"manual expansion ignored canvas position");
    require(window.capsule_.expanded(),"manual expansion did not expand capsule");++cases;
  }
  std::cout<<"Actual toolbar lifecycle: "<<cases<<" timer/late callback/gesture/restart/control cases passed\n";
}
