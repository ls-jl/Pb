// Execute the production Window methods with deterministic timer/Content API
// boundaries. This is not a renderer, frame-presentation or physical-input test.
#include <cassert>
#include <cstdint>
#include <functional>
#include <optional>
#include <set>
#include <tuple>
#include <vector>

#define FROM_HERE 0
int now_ms = 0;
namespace base {
template<class T> using WeakPtr = T*;
int Milliseconds(int value) { return value; }
struct TimeTicks {static int Now(){return now_ms;}};
template<class F, class... A> auto BindOnce(F callback, A... arguments) {
  return [callback, arguments = std::make_tuple(arguments...)] {
    std::apply(callback, arguments);
  };
}
}
namespace content { struct RenderWidgetHost {}; }
namespace blink {
namespace mojom {
enum class InputEventResultSource { kCompositor };
enum class InputEventResultState { kConsumed };
}
enum class WebGestureDevice { kTouchscreen, kTouchpad };
struct WebInputEvent {
  enum class Type { kGestureScrollBegin, kGestureScrollUpdate, kGestureScrollEnd,
                    kGestureFlingStart, kGestureFlingCancel, kMouseMove };
  Type type;
  int stamp;
  static bool IsGestureEventType(Type type) { return type!=Type::kMouseMove; }
  Type GetType() const { return type; }
  int TimeStamp() const { return stamp; }
};
struct WebGestureEvent:WebInputEvent {
  enum class InertialPhaseState { kUnknownMomentumPhase, kMomentum };
  struct { struct { InertialPhaseState inertial_phase; } scroll_end; } data;
  WebGestureDevice source;
  WebGestureEvent(Type kind,int time=0,
      InertialPhaseState phase=InertialPhaseState::kUnknownMomentumPhase,
      WebGestureDevice source=WebGestureDevice::kTouchscreen):
      WebInputEvent{kind,time},data{{phase}},source(source) {}
  WebGestureDevice SourceDevice()const{return source;}
};
}
struct Timer {
  std::function<void()> callback;
  int deadline = 0;
  void Start(int, int delay, std::function<void()> task) {
    deadline = now_ms + delay; callback = std::move(task);
  }
  void Stop() { callback = {}; }
  void Advance(int value) {
    now_ms = value;
    if (callback && deadline <= now_ms) {
      auto task = std::move(callback); callback = {}; task();
    }
  }
};
struct Observations {
  std::set<content::RenderWidgetHost*> sources;
  void RemoveObservation(content::RenderWidgetHost* source) {
    assert(sources.erase(source) == 1);
  }
};
bool PreferenceEnabled(int,const char*){return true;}
struct Window {
  using InputEventSource = int;
  bool closing_ = false, exiting_ = false;
  bool fullscreen_=false,scroll_tracking_=false,scroll_confirmed_top_=false;
  int scroll_reveal_deadline_=10000;
  struct {int global=0;} state_;
  bool ScrollReachedTop() const{return true;}
  int pending_restart_ = 0;
  std::set<int> contacts_;
  Timer toolbar_timer_;
  std::optional<bool> pending_toolbar_visibility_;
  const content::RenderWidgetHost* toolbar_fling_widget_=nullptr;
  int toolbar_fling_start_=0;
  uint64_t toolbar_visibility_epoch_ = 0;
  Observations toolbar_input_, toolbar_widget_lifetime_;
  struct Factory { Window* value; Window* GetWeakPtr() { return value; } } weak_factory_{this};
  std::vector<bool> changes;
  void SetToolbarVisible(bool show) { changes.push_back(show); }
  void QueueToolbarVisibility(bool);
  void CancelToolbarVisibility();
  void DeferToolbarVisibility(const content::RenderWidgetHost&,const blink::WebInputEvent&,bool);
  void RenderWidgetHostDestroyed(content::RenderWidgetHost*);
  void OnInputEvent(const content::RenderWidgetHost&, const blink::WebInputEvent&, InputEventSource);
  void OnInputEventAck(const content::RenderWidgetHost&, blink::mojom::InputEventResultSource,
      blink::mojom::InputEventResultState, const blink::WebInputEvent&);
};

// PRODUCTION_METHODS

int main() {
  Window window;
  content::RenderWidgetHost widget;
  using Type = blink::WebInputEvent::Type;
  using Gesture=blink::WebGestureEvent;
  using Phase=Gesture::InertialPhaseState;
  const Gesture scroll{Type::kGestureScrollUpdate};
  auto ack=[&](const content::RenderWidgetHost& source,const Gesture& event) {
    window.OnInputEventAck(source,blink::mojom::InputEventResultSource::kCompositor,
        blink::mojom::InputEventResultState::kConsumed,event);
  };
  window.QueueToolbarVisibility(false);
  window.toolbar_timer_.Advance(100);
  window.OnInputEvent(widget, scroll, 0);
  window.toolbar_timer_.Advance(200);
  assert(window.changes.empty());
  now_ms = 210;
  window.OnInputEventAck(widget, blink::mojom::InputEventResultSource::kCompositor,
      blink::mojom::InputEventResultState::kConsumed, scroll);
  window.toolbar_timer_.Advance(329);
  assert(window.changes.empty());
  window.toolbar_timer_.Advance(330);
  assert(window.changes == std::vector<bool>{false});
  assert(!window.pending_toolbar_visibility_);
  window.OnInputEvent(widget, scroll, 0);
  assert(!window.toolbar_timer_.callback);

  for (auto type : {Type::kGestureScrollBegin, Type::kGestureScrollUpdate,
                   Type::kGestureScrollEnd}) {
    window.QueueToolbarVisibility(true);
    now_ms += 100;
    window.OnInputEvent(widget, Gesture{type}, 0);
    window.toolbar_timer_.Advance(now_ms + 119);
    assert(window.changes.size() == 1);
    window.CancelToolbarVisibility();
    assert(!window.pending_toolbar_visibility_ && !window.toolbar_timer_.callback);
    window.OnInputEvent(widget, scroll, 0);
    window.toolbar_timer_.Advance(now_ms + 1000);
    assert(window.changes.size() == 1);
  }

  // A long compositor fling can have no observer traffic for many timers.
  content::RenderWidgetHost other;
  window.QueueToolbarVisibility(false);
  auto beforeFling=window.toolbar_timer_.callback;
  const int fling_start=now_ms+30;
  window.OnInputEvent(widget,Gesture{Type::kGestureFlingStart,fling_start},0);
  beforeFling();
  window.toolbar_timer_.Advance(now_ms+800);
  assert(window.changes.size()==1 && window.pending_toolbar_visibility_==false);
  ack(other,Gesture{Type::kGestureScrollEnd,now_ms,Phase::kMomentum});
  ack(widget,Gesture{Type::kGestureScrollEnd,fling_start-1,Phase::kMomentum});
  assert(window.toolbar_fling_widget_==&widget && !window.toolbar_timer_.callback);
  auto momentum_end=Gesture{Type::kGestureScrollEnd,now_ms,Phase::kMomentum};
  window.OnInputEvent(widget,momentum_end,0);
  assert(!window.toolbar_timer_.callback);
  ack(widget,momentum_end);
  window.toolbar_timer_.Advance(now_ms+120);
  assert(window.changes.size()==2 && window.changes.back()==false && !window.toolbar_fling_widget_);
  window.changes.pop_back();

  window.QueueToolbarVisibility(true);
  now_ms += 100;
  window.OnInputEvent(widget, Gesture{Type::kMouseMove}, 0);
  window.toolbar_timer_.Advance(now_ms + 20);
  assert(window.changes == (std::vector<bool>{false, true}));
  window.QueueToolbarVisibility(false);
  window.contacts_.insert(1);
  window.toolbar_timer_.Advance(now_ms + 120);
  assert(window.changes.size() == 2 && !window.pending_toolbar_visibility_);
  window.contacts_.clear();

  window.QueueToolbarVisibility(false);
  auto stale = window.toolbar_timer_.callback;
  window.CancelToolbarVisibility();
  window.QueueToolbarVisibility(true);
  stale();
  assert(window.changes.size() == 2 && window.pending_toolbar_visibility_ == true);
  window.CancelToolbarVisibility();

  window.QueueToolbarVisibility(false);
  window.toolbar_input_.sources.insert(&widget);
  window.toolbar_widget_lifetime_.sources.insert(&widget);
  window.RenderWidgetHostDestroyed(&widget);
  assert(window.toolbar_input_.sources.empty() && window.toolbar_widget_lifetime_.sources.empty());
  assert(!window.pending_toolbar_visibility_ && !window.toolbar_timer_.callback);
  window.OnInputEventAck(widget, blink::mojom::InputEventResultSource::kCompositor,
      blink::mojom::InputEventResultState::kConsumed, scroll);
  assert(!window.toolbar_timer_.callback);
  for (bool* flag : {&window.closing_, &window.exiting_}) {
    *flag = true; window.QueueToolbarVisibility(true);
    assert(!window.toolbar_timer_.callback); *flag = false;
  }
  window.pending_restart_ = 72;
  window.QueueToolbarVisibility(true);
  assert(!window.toolbar_timer_.callback);
}
