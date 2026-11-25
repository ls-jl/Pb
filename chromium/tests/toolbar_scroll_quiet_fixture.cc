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
struct WebInputEvent {
  enum class Type { kGestureScrollBegin, kGestureScrollUpdate, kGestureScrollEnd,
                    kGestureFlingStart, kGestureFlingCancel, kMouseMove };
  Type type;
  Type GetType() const { return type; }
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
  uint64_t toolbar_visibility_epoch_ = 0;
  Observations toolbar_input_, toolbar_widget_lifetime_;
  struct Factory { Window* value; Window* GetWeakPtr() { return value; } } weak_factory_{this};
  std::vector<bool> changes;
  void SetToolbarVisible(bool show) { changes.push_back(show); }
  void QueueToolbarVisibility(bool);
  void CancelToolbarVisibility();
  void DeferToolbarVisibility(const blink::WebInputEvent&);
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
  const blink::WebInputEvent scroll{Type::kGestureScrollUpdate};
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
                   Type::kGestureScrollEnd, Type::kGestureFlingStart, Type::kGestureFlingCancel}) {
    window.QueueToolbarVisibility(true);
    now_ms += 100;
    window.OnInputEvent(widget, {type}, 0);
    window.toolbar_timer_.Advance(now_ms + 119);
    assert(window.changes.size() == 1);
    window.CancelToolbarVisibility();
    assert(!window.pending_toolbar_visibility_ && !window.toolbar_timer_.callback);
    window.OnInputEvent(widget, scroll, 0);
    window.toolbar_timer_.Advance(now_ms + 1000);
    assert(window.changes.size() == 1);
  }

  window.QueueToolbarVisibility(true);
  now_ms += 100;
  window.OnInputEvent(widget, {Type::kMouseMove}, 0);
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
