// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// main/clicks
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_page_canvas.h"
#include <cassert>
#include <functional>
#include <map>
#include <memory>
#include <string>
#include <tuple>
#include <vector>

#define FROM_HERE 0
#define METADATA_HEADER(...)
static int64_t clock_ms=1000;
namespace base {
inline int64_t Milliseconds(int64_t value) { return value; }
struct Duration { int64_t value; int64_t InMilliseconds() const { return value; } };
struct TimeTicks {
  static TimeTicks Now() { return {}; }
  Duration since_origin() const { return {clock_ms}; }
};
template<class Signature> class RepeatingCallback;
template<class... Args> class RepeatingCallback<void(Args...)> {
 public:
  RepeatingCallback()=default;
  template<class F> RepeatingCallback(F f):callback_(std::move(f)) {}
  void Run(Args... args) const { auto copy=callback_;copy(args...); }
 private: std::function<void(Args...)> callback_;
};
using RepeatingClosure=RepeatingCallback<void()>;
template<class T> struct WeakPtr {
  T* pointer;std::weak_ptr<int> life;
  explicit operator bool() const { return !life.expired(); }
  T* operator->() const { assert(!life.expired());return pointer; }
};
template<class T> struct WeakPtrFactory {
  T* pointer;std::shared_ptr<int> life=std::make_shared<int>(0);
  WeakPtr<T> GetWeakPtr() { return {pointer,life}; }
};
template<class F,class... Args> auto BindOnce(F f,Args... args) {
  return [f,values=std::make_tuple(args...)](auto... rest) mutable {
    return std::apply([&](auto&... value) { return f(value...,rest...); },values);
  };
}
inline bool StringToDouble(const std::string& value,double* out) {
  *out=std::stod(value);return true;
}
inline std::u16string NumberToString16(int value) {
  auto text=std::to_string(value);return {text.begin(),text.end()};
}
class OneShotTimer {
 public:
  OneShotTimer() { timers.push_back(this); }
  ~OneShotTimer() { std::erase(timers,this); }
  template<class T> void Start(int,int64_t delay,T* owner,void(T::*method)()) {
    callback=[owner,method] { (owner->*method)(); };due=clock_ms+delay;running=true;
  }
  bool IsRunning() const { return running; }
  void Stop() { running=false;callback={}; }
  static void Advance(int64_t delta) {
    const auto end=clock_ms+delta;
    for (;;) {
      OneShotTimer* next=nullptr;
      for (auto* timer:timers)
        if(timer->running && timer->due<=end && (!next || timer->due<next->due))next=timer;
      if (!next) break;
      clock_ms=next->due;auto callback=next->callback;next->Stop();callback();
    }
    clock_ms=end;
  }
 private:
  bool running=false;int64_t due=0;std::function<void()> callback;
  inline static std::vector<OneShotTimer*> timers;
};
}
namespace ui {
enum class EventType { kGestureTapDown,kGestureLongPress,kGestureTapCancel,kGestureEnd,
  kGestureLongTap,kGestureScrollBegin,kGesturePinchBegin,kGestureTap,kTouchCancelled,
  kTouchMoved,kMousePressed };
constexpr int EF_FROM_TOUCH=1,EF_IS_SYNTHESIZED=2;
struct Point { bool inside=true; };
struct GestureDetails { int points=1;int touch_points() const { return points; } };
struct GestureEvent {
  EventType value;GestureDetails detail;Point point;bool handled=false;
  EventType type() const { return value; }
  const GestureDetails& details() const { return detail; }
  Point location() const { return point; }
  void SetHandled() { handled=true; }
};
struct TouchEvent { EventType value;Point point;
  EventType type() const { return value; } Point location() const { return point; } };
struct MouseEvent { int bits=0;Point point;bool left=true;
  int flags() const { return bits; } bool IsOnlyLeftMouseButton() const { return left; }
  Point location() const { return point; } };
}
namespace views {
class View {
 public:
  virtual ~View()=default;
  bool GetEnabled() const { return enabled; }
  bool IsDrawn() const { return drawn && (!parent_ || parent_->IsDrawn()); }
  virtual bool GetCanProcessEventsWithinSubtree() const { return accepts; }
  View* parent() const { return parent_; }
  bool HitTestPoint(ui::Point point) const { return point.inside; }
  void SetEnabled(bool value) { enabled=value;OnEnabledChanged(); }
  virtual void OnEnabledChanged() {}
  virtual void OnTouchEvent(ui::TouchEvent*) final { assert(false && "Views consume gestures, not raw touches"); }
  virtual void VisibilityChanged(View*,bool value) { drawn=value; }
  bool enabled=true,drawn=true,accepts=true;View* parent_=nullptr;
};
class ImageButton:public View {
 public:
  enum State { STATE_NORMAL,STATE_PRESSED };
  explicit ImageButton(base::RepeatingClosure action):action_(std::move(action)) {}
  virtual void OnGestureEvent(ui::GestureEvent* e) {
    if(e->type()==ui::EventType::kGestureTapDown)SetState(STATE_PRESSED);
    else if(e->type()==ui::EventType::kGestureTap)action_.Run();
  }
  virtual bool OnMousePressed(const ui::MouseEvent&) { SetState(STATE_PRESSED);return true; }
  virtual bool OnMouseDragged(const ui::MouseEvent&) { return true; }
  virtual void OnMouseReleased(const ui::MouseEvent& e) {
    if(GetEnabled() && HitTestPoint(e.location()))action_.Run();
  }
  virtual void OnMouseCaptureLost() { SetState(STATE_NORMAL); }
  void SetState(State value) { state=value; }
  State state=STATE_NORMAL;
 private:base::RepeatingClosure action_;
};
}
struct Frame {
  int id=1;bool live=true;std::vector<std::function<void(bool)>> replies;
  int GetGlobalId() const { return id; }
  bool IsRenderFrameLive() const { return live; }
  void InsertVisualStateCallback(std::function<void(bool)> reply) { replies.push_back(std::move(reply)); }
  void Complete(bool success=true) { auto reply=std::move(replies.front());replies.erase(replies.begin());reply(success); }
};
struct Contents;
namespace content {
struct HostZoomMap {
  std::map<int,double> temporary;double host=0;int writes=0;
  static HostZoomMap* GetForWebContents(Contents*);
  static double GetZoomLevel(Contents*);
  static void SetZoomLevel(Contents*,double);
  bool UsesTemporaryZoomLevel(int id) { return temporary.contains(id); }
  void SetTemporaryZoomLevel(int id,double level) { temporary[id]=level;++writes; }
  void ClearTemporaryZoomLevel(int id) { if(temporary.erase(id))++writes; }
};
}
struct Contents {
  Frame frame;content::HostZoomMap map;bool crashed=false;
  Frame* GetPrimaryMainFrame() { return &frame; }
  bool IsCrashed() const { return crashed; }
};
content::HostZoomMap* content::HostZoomMap::GetForWebContents(Contents* c) { return &c->map; }
double content::HostZoomMap::GetZoomLevel(Contents* c) {
  auto it=c->map.temporary.find(c->frame.id);return it==c->map.temporary.end()?c->map.host:it->second;
}
void content::HostZoomMap::SetZoomLevel(Contents* c,double level) { c->map.host=level;++c->map.writes; }
namespace blink {
double ZoomFactorToZoomLevel(double factor) { return std::log(factor)/std::log(1.2); }
bool ZoomValuesEqual(double a,double b) { return std::abs(a-b)<1e-6; }
}
namespace pen {
enum class Panel { kNone,kPageTools };
enum class SiteMode { kMobile,kDesktop };
std::string Preference(const std::map<std::string,std::string>& values,const char* key) { return values.at(key); }
struct CounterButton {
  bool enabled=true;std::u16string text;
  void SetEnabled(bool value) { enabled=value; }
  void SetText(std::u16string value) { text=std::move(value); }
};
struct PageZoomControls {
  int current_,profile_;base::RepeatingCallback<void(int)> request_;
  CounterButton minus{},plus{},value{};CounterButton* minus_=&minus;CounterButton* plus_=&plus;CounterButton* value_=&value;
  void Preview();void Step(int direction);void Reset();
};
struct Window {
  explicit Window(Contents* c):contents_(c),weak_factory_{this} {}
  struct Root { int w=980,h=480;int width() const{return w;}int height() const{return h;} } root;
  struct Canvas { void SetCanvasLayout(int,bool) {} } canvas;
  struct { struct { std::map<std::string,std::string> settings={{"page_zoom","1"}}; } profile; } state_;
  Root* root_=&root;Canvas* page_canvas_=&canvas;
  struct Pointer { Contents* pointer;Contents* get() const{return pointer;}Contents* operator->()const{return pointer;}
    explicit operator bool()const{return pointer;} } contents_;
  Panel panel_=Panel::kPageTools;SiteMode mode=SiteMode::kMobile;
  int temporary_page_zoom_=0,page_ratio_=0;bool page_canvas_fit_=false;
  PageZoomUpdate page_zoom_update_;uint64_t page_zoom_epoch_=0;base::OneShotTimer page_zoom_timer_;
  bool closing_=false,exiting_=false,pending_restart_=false,toggle=true;
  base::WeakPtrFactory<Window> weak_factory_;
  bool CanToggleToolbar() const { return toggle; }
  SiteMode EffectiveSiteMode() const { return mode; }
  int PageToolsRightInset() const { return 0; }
  void SetPageHeadRevealed(bool,bool) {}void SyncPageScrollTail() {}void ClosePanel() {panel_=Panel::kNone;}
  bool ApplyPageZoom();void RequestPageZoom(int);void FlushPageZoom();void ResetPageTools();
};
#define private public
#define protected public
#include "page-zoom-production.inc"
#undef protected
#undef private
}

int main() {
  using namespace pen;using E=ui::EventType;
  auto gesture=[](PageZoomButton& b,E type,int points=1,bool inside=true) {
    ui::GestureEvent e{type,{points},{inside}};b.OnGestureEvent(&e);
  };
  {
    int clicks=0;PageZoomButton button([&]{++clicks;});
    gesture(button,E::kGestureTapDown);gesture(button,E::kGestureTap);gesture(button,E::kGestureEnd);
    base::OneShotTimer::Advance(1000);assert(clicks==1);
    gesture(button,E::kGestureTapDown);gesture(button,E::kGestureTapCancel);gesture(button,E::kGestureLongPress);
    gesture(button,E::kGestureLongPress);assert(clicks==2);
    base::OneShotTimer::Advance(400);assert(clicks==4);
    gesture(button,E::kGestureLongTap);gesture(button,E::kGestureEnd);gesture(button,E::kGestureTap);
    base::OneShotTimer::Advance(1000);assert(clicks==4);
    ui::MouseEvent echo{ui::EF_FROM_TOUCH,{},true};assert(!button.OnMousePressed(echo));button.OnMouseReleased(echo);assert(clicks==4);
    gesture(button,E::kGestureTapDown);gesture(button,E::kGestureTap);assert(clicks==5);
  }
  for (E cancel:{E::kGestureScrollBegin,E::kGesturePinchBegin,E::kGestureTapCancel,E::kGestureEnd}) {
    int clicks=0;PageZoomButton button([&]{++clicks;});
    gesture(button,E::kGestureTapDown);gesture(button,E::kGestureLongPress);assert(clicks==1);
    gesture(button,cancel);base::OneShotTimer::Advance(500);assert(clicks==1);
  }
  {
    int clicks=0;PageZoomButton button([&]{++clicks;});
    gesture(button,E::kGestureTapDown);gesture(button,E::kGestureLongPress);gesture(button,E::kGestureLongPress,2);
    base::OneShotTimer::Advance(500);assert(clicks==1);
    gesture(button,E::kGestureTapDown);gesture(button,E::kGestureEnd);
    gesture(button,E::kGestureLongPress);assert(clicks==1);
    gesture(button,E::kGestureTapDown);gesture(button,E::kGestureLongPress,1,false);assert(clicks==1);
  }
  {
    int clicks=0;PageZoomButton button([&]{++clicks;});ui::MouseEvent mouse;
    assert(button.OnMousePressed(mouse));base::OneShotTimer::Advance(449);button.OnMouseReleased(mouse);assert(clicks==1);
    button.OnMousePressed(mouse);base::OneShotTimer::Advance(850);assert(clicks==4);
    button.OnMouseReleased(mouse);base::OneShotTimer::Advance(1000);assert(clicks==4);
    button.OnMousePressed(mouse);button.OnMouseCaptureLost();base::OneShotTimer::Advance(1000);assert(clicks==4);
    button.OnMousePressed(mouse);ui::MouseEvent outside{0,{false}};button.OnMouseDragged(outside);
    button.OnMouseReleased(mouse);assert(clicks==4);
  }
  {
    int clicks=0;views::View parent;PageZoomButton button([&]{++clicks;});button.parent_=&parent;
    gesture(button,E::kGestureTapDown);gesture(button,E::kGestureLongPress);parent.accepts=false;
    base::OneShotTimer::Advance(400);assert(clicks==1);parent.accepts=true;base::OneShotTimer::Advance(400);assert(clicks==1);
    gesture(button,E::kGestureTapDown);gesture(button,E::kGestureLongPress);button.VisibilityChanged(&button,false);
    base::OneShotTimer::Advance(400);assert(clicks==2);button.VisibilityChanged(&button,true);
    gesture(button,E::kGestureTapDown);gesture(button,E::kGestureLongPress);button.SetEnabled(false);
    base::OneShotTimer::Advance(400);assert(clicks==3);
  }
  {
    std::unique_ptr<PageZoomButton> button;button=std::make_unique<PageZoomButton>([&]{button.reset();});
    gesture(*button,E::kGestureTapDown);gesture(*button,E::kGestureLongPress);
    assert(!button);base::OneShotTimer::Advance(1000);
  }
  {
    std::vector<int> requests;PageZoomControls controls{30,100,[&](int value){requests.push_back(value);}};
    controls.Preview();controls.Step(-1);controls.Step(-1);assert(controls.current_==25 && !controls.minus.enabled);
    for(int i=0;i<40;++i)controls.Step(1);
    assert(controls.current_==175 && !controls.plus.enabled && requests.size()==31);
    controls.Reset();assert(controls.current_==100 && controls.value.text==u"100%" && requests.back()==0);
  }
  {
    Contents c;Window window(&c);window.RequestPageZoom(105);
    assert(c.map.writes==1 && c.frame.replies.size()==1 && window.page_zoom_update_.in_flight);
    for(int i=0;i<100;++i)window.RequestPageZoom(i%2?125:150);
    assert(c.map.writes==1 && window.page_zoom_update_.pending==125 && !window.page_zoom_timer_.IsRunning());
    c.frame.Complete();assert(window.page_zoom_timer_.IsRunning());
    base::OneShotTimer::Advance(200);assert(c.map.writes==2 && window.temporary_page_zoom_==125);
    c.frame.Complete();assert(!window.ApplyPageZoom() && c.map.writes==2);
    window.RequestPageZoom(0);base::OneShotTimer::Advance(200);
    assert(window.temporary_page_zoom_==0 && c.map.temporary.empty() && c.map.writes==3);
    c.frame.Complete();assert(!window.ApplyPageZoom() && c.map.writes==3);
  }
  {
    Contents c;Window window(&c);window.RequestPageZoom(105);window.ResetPageTools();
    window.panel_=Panel::kPageTools;window.RequestPageZoom(110);window.RequestPageZoom(115);
    assert(c.frame.replies.size()==2 && window.page_zoom_update_.in_flight);
    c.frame.Complete();assert(window.page_zoom_update_.in_flight && window.page_zoom_update_.pending==115);
    c.frame.Complete();base::OneShotTimer::Advance(200);
    assert(window.temporary_page_zoom_==115);c.frame.Complete(false);
    assert(!window.page_zoom_update_.in_flight && window.page_zoom_update_.pending==-1);
  }
  {
    Contents c;auto window=std::make_unique<Window>(&c);window->RequestPageZoom(105);
    window.reset();c.frame.Complete();base::OneShotTimer::Advance(1000);
  }
  {
    Contents c;Window window(&c);window.RequestPageZoom(105);window.RequestPageZoom(125);
    window.panel_=Panel::kNone;window.RequestPageZoom(150);assert(window.page_zoom_update_.pending==125);
    base::OneShotTimer::Advance(2000);assert(c.map.writes==1 && !window.page_zoom_timer_.IsRunning());
    c.frame.Complete();assert(window.temporary_page_zoom_==125 && c.map.writes==2);c.frame.Complete();
    window.mode=SiteMode::kDesktop;window.root.w=490;assert(window.ApplyPageZoom());
    assert(blink::ZoomValuesEqual(content::HostZoomMap::GetZoomLevel(&c),blink::ZoomFactorToZoomLevel(.625)));
  }
}
