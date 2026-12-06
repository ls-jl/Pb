// Copyright 2026 The Chromium Authors
// SPDX-License-Identifier: Apache-2.0
// Only external boundaries are mocked. The production class, including its
// lifetime-sensitive press methods and private fields, is included unchanged
// apart from unrelated color/paint/font methods. This is not a Views ABI test.
#include <algorithm>
#include <cstdint>
#include <functional>
#include <iostream>
#include <memory>
#include <optional>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

#define FROM_HERE 0
#define METADATA_HEADER(...)

namespace fixture {
void Check(bool condition, const char* expression, int line) {
  if (!condition)
    throw std::runtime_error("line " + std::to_string(line) + ": " + expression);
}
#define CHECK(expression) ::fixture::Check(bool(expression), #expression, __LINE__)

struct TimerState {
  uint64_t generation = 0;
  bool running = false;
  std::function<void()> callback;
};
struct Task {
  int64_t due;
  uint64_t serial, generation;
  std::weak_ptr<TimerState> timer;
};
class Clock {
 public:
  static inline int64_t now = 0;
  static inline uint64_t serial = 0;
  static inline std::vector<Task> tasks;

  static void Advance(int64_t milliseconds) {
    CHECK(milliseconds >= 0);
    const auto end = now + milliseconds;
    size_t iterations = 0;
    while (!tasks.empty()) {
      CHECK(++iterations < 10000);
      auto next = std::min_element(tasks.begin(), tasks.end(), [](const Task& a, const Task& b) {
        return a.due < b.due || (a.due == b.due && a.serial < b.serial);
      });
      if (next->due > end) break;
      const auto task = *next;
      tasks.erase(next);
      auto timer = task.timer.lock();
      if (!timer || !timer->running || timer->generation != task.generation) continue;
      now = task.due;
      timer->running = false;
      // Move out before calling: the callback may destroy/restart its timer.
      auto callback = std::move(timer->callback);
      callback();
    }
    now = end;
  }
  static size_t Pending() {
    size_t count = 0;
    for (const auto& task : tasks) {
      auto timer = task.timer.lock();
      if (timer && timer->running && timer->generation == task.generation) ++count;
    }
    return count;
  }
};
}  // namespace fixture

namespace base {
struct RepeatingClosure {
  std::function<void()> callback;
  explicit operator bool() const { return bool(callback); }
  void Run() const { callback(); }
};
struct TimeDelta { int64_t milliseconds; };
inline TimeDelta Milliseconds(int64_t milliseconds) { return {milliseconds}; }

// Unlike the other controller fixtures, these weak pointers really invalidate
// on destruction so a raw `this` access after a destructive callback is exposed.
template <class T> class WeakPtr {
 public:
  WeakPtr(T* owner, std::weak_ptr<int> token) : owner_(owner), token_(std::move(token)) {}
  T* get() const { return token_.expired() ? nullptr : owner_; }
  T* operator->() const { return get(); }
  explicit operator bool() const { return get() != nullptr; }
 private:
  T* owner_;
  std::weak_ptr<int> token_;
};
template <class T> class WeakPtrFactory {
 public:
  explicit WeakPtrFactory(T* owner) : owner_(owner) {}
  WeakPtrFactory(const WeakPtrFactory&) = delete;
  WeakPtrFactory& operator=(const WeakPtrFactory&) = delete;
  WeakPtr<T> GetWeakPtr() { return {owner_, token_}; }
 private:
  T* owner_;
  std::shared_ptr<int> token_ = std::make_shared<int>(0);
};

class OneShotTimer {
 public:
  OneShotTimer() = default;
  OneShotTimer(const OneShotTimer&) = delete;
  OneShotTimer& operator=(const OneShotTimer&) = delete;
  ~OneShotTimer() { Stop(); }
  void Stop() {
    ++state_->generation;
    state_->running = false;
    state_->callback = {};
  }
  bool IsRunning() const { return state_->running; }
  template <class T> void Start(int, TimeDelta delay, T* owner, void (T::*method)()) {
    CHECK(delay.milliseconds > 0);
    Stop();
    state_->running = true;
    state_->callback = [owner, method] { (owner->*method)(); };
    fixture::Clock::tasks.push_back({fixture::Clock::now + delay.milliseconds,
        ++fixture::Clock::serial, state_->generation, state_});
  }
 private:
  std::shared_ptr<fixture::TimerState> state_ = std::make_shared<fixture::TimerState>();
};
}  // namespace base

namespace gfx {
struct Point { int x = 10, y = 10; };
struct FontList { explicit FontList(const char*) {} };
}  // namespace gfx
namespace ui {
enum class EventType {
  kTouchPressed, kTouchMoved, kTouchReleased, kTouchCancelled,
  kGestureTapDown, kGestureTap, kGestureLongTap, kGestureLongPress,
  kGestureTapCancel, kGestureScrollBegin, kGestureScrollUpdate,
  kGesturePinchBegin, kGestureBegin, kGestureEnd,
};
struct GestureDetails {
  int contacts = 1;
  int touch_points() const { return contacts; }
};
class GestureEvent {
 public:
  explicit GestureEvent(EventType type, int contacts = 1) : type_(type), details_{contacts} {}
  EventType type() const { return type_; }
  const GestureDetails& details() const { return details_; }
  gfx::Point location() const { return {}; }
  void SetHandled() { handled = true; }
  bool handled = false;
 private:
  EventType type_;
  GestureDetails details_;
};
constexpr int EF_LEFT_MOUSE_BUTTON = 1;
constexpr int EF_RIGHT_MOUSE_BUTTON = 2;
constexpr int EF_IS_SYNTHESIZED = 4;
constexpr int EF_FROM_TOUCH = 8;
class TouchEvent {
 public:
  TouchEvent(EventType type, int id = 1, gfx::Point point = {})
      : type_(type), pointer_{id}, point_(point) {}
  EventType type() const { return type_; }
  struct Pointer { int id; };
  const Pointer& pointer_details() const { return pointer_; }
  gfx::Point location() const { return point_; }
  void SetHandled() { handled = true; }
  bool handled = false;
 private:
  EventType type_;
  Pointer pointer_;
  gfx::Point point_;
};
class MouseEvent {
 public:
  MouseEvent(gfx::Point point = {}, int flags = EF_LEFT_MOUSE_BUTTON)
      : point_(point), flags_(flags) {}
  int flags() const { return flags_; }
  bool IsSynthesized() const { return flags_ & EF_IS_SYNTHESIZED; }
  bool IsOnlyLeftMouseButton() const {
    return (flags_ & (EF_LEFT_MOUSE_BUTTON | EF_RIGHT_MOUSE_BUTTON)) == EF_LEFT_MOUSE_BUTTON;
  }
  gfx::Point location() const { return point_; }
 private:
  gfx::Point point_;
  int flags_;
};
}  // namespace ui

namespace views {
class View {
 public:
  virtual ~View() = default;
  bool GetEnabled() const { return enabled_; }
  bool IsDrawn() const { return visible_ && ancestor_visible_; }
  bool HitTestPoint(gfx::Point point) const {
    return point.x >= 0 && point.y >= 0 && point.x < 80 && point.y < 50;
  }
  void SetVisible(bool value) {
    visible_ = value;
    VisibilityChanged(this, value);
  }
  void SetAncestorVisible(bool value) {
    ancestor_visible_ = value;
    VisibilityChanged(this, value);
  }
  void SetEnabled(bool value) { enabled_ = value; OnEnabledChanged(); }
  virtual void VisibilityChanged(View*, bool) {}
  virtual void OnEnabledChanged() {}
 private:
  bool enabled_ = true, visible_ = true, ancestor_visible_ = true;
};

// Minimal platform click semantics: down arms; an accepted release clicks once.
// No repeat, suppression, synthetic-event filtering or cancellation recovery is
// implemented here. In particular, synthetic-stream tests assume both streams
// reach this View; they do not assert Chromium's upstream routing delivers them.
class MdTextButton : public View {
 public:
  struct Label { void SetFontList(gfx::FontList) {} };
  Label* label() { return &label_; }
  using PressedCallback = base::RepeatingClosure;
  enum ButtonState { STATE_NORMAL, STATE_PRESSED, STATE_DISABLED };
  MdTextButton(PressedCallback callback, const std::u16string&) : callback_(std::move(callback)) {}
  void SetState(ButtonState state) { state_ = state; }
  ButtonState GetState() const { return state_; }
  void SetHasInkDropActionOnClick(bool value) { ink_drop_on_click = value; }
  virtual void UpdateColors() {}
  bool ink_drop_on_click = true;
  Label label_;
  virtual void OnTouchEvent(ui::TouchEvent*) {}
  void NotifyClick(const ui::TouchEvent&) {
    auto callback = callback_;
    if (callback) callback.Run();
  }
  virtual void OnGestureEvent(ui::GestureEvent* event) {
    if (!GetEnabled() || !IsDrawn()) return;
    if (event->type() == ui::EventType::kGestureTapDown) {
      gesture_down_ = true;
      SetState(STATE_PRESSED);
    } else if (event->type() == ui::EventType::kGestureTap ||
               event->type() == ui::EventType::kGestureLongTap) {
      const bool click = std::exchange(gesture_down_, false);
      SetState(STATE_NORMAL);
      event->SetHandled();
      auto callback = callback_;
      if (click && callback) callback.Run();
    }
  }
  virtual bool OnMousePressed(const ui::MouseEvent& event) {
    mouse_down_ = GetEnabled() && IsDrawn() && event.IsOnlyLeftMouseButton() &&
                  HitTestPoint(event.location());
    if (mouse_down_) SetState(STATE_PRESSED);
    return mouse_down_;
  }
  virtual bool OnMouseDragged(const ui::MouseEvent&) { return mouse_down_; }
  virtual void OnMouseReleased(const ui::MouseEvent& event) {
    const bool click = std::exchange(mouse_down_, false) && GetEnabled() && IsDrawn() &&
        event.IsOnlyLeftMouseButton() && HitTestPoint(event.location());
    SetState(STATE_NORMAL);
    auto callback = callback_;
    if (click && callback) callback.Run();
  }
  virtual void OnMouseCaptureLost() { mouse_down_ = false; SetState(STATE_NORMAL); }
  void VisibilityChanged(View*, bool visible) override {
    if (!visible) { mouse_down_ = gesture_down_ = false; SetState(STATE_NORMAL); }
  }
  void OnEnabledChanged() override {
    if (!GetEnabled()) { mouse_down_ = gesture_down_ = false; SetState(STATE_DISABLED); }
  }
 private:
  PressedCallback callback_;
  ButtonState state_ = STATE_NORMAL;
  bool mouse_down_ = false, gesture_down_ = false;
};
// PenChat keys disable Material ink drops in the production constructor.
struct InkDropHost {
  enum class InkDropMode { OFF, ON };
  void SetMode(InkDropMode value) { mode = value; }
  InkDropMode mode = InkDropMode::ON;
};
struct InkDrop {
  static InkDropHost* Get(View*) { static InkDropHost host; return &host; }
};
}  // namespace views

namespace pen {
#include "keyboard-press-production.inc"
}  // namespace pen

namespace fixture {
using ui::EventType;
using Button = pen::LocalKeyboardButton;
struct Harness {
  std::vector<int64_t> clicks, repeats, long_presses;
  std::function<void()> on_click, on_repeat, on_long_press;
  std::unique_ptr<Button> button;

  Harness() { Make(); }
  void Make(bool repeat = true, bool long_press = false) {
    base::RepeatingClosure click{[this] {
      clicks.push_back(Clock::now);
      if (on_click) on_click();
    }};
    base::RepeatingClosure repeated;
    if (repeat) repeated.callback = [this] {
      repeats.push_back(Clock::now);
      if (on_repeat) on_repeat();
    };
    base::RepeatingClosure held;
    if (long_press) held.callback = [this] {
      long_presses.push_back(Clock::now);
      if (on_long_press) on_long_press();
    };
    button = std::make_unique<Button>(std::move(click), u"Backspace", true,
                                     std::move(held), std::move(repeated));
  }
  views::MdTextButton* view() const { CHECK(button); return button.get(); }
  bool Gesture(EventType type, int contacts = 1) {
    ui::GestureEvent event(type, contacts);
    view()->OnGestureEvent(&event);
    return event.handled;
  }
  void Down() { Gesture(EventType::kGestureTapDown); }
  void Raw(EventType type, int id = 1, gfx::Point point = {},bool tap_only=false) {
    ui::TouchEvent event(type, id, point);
    button->HandleTouch(&event,tap_only);
    CHECK(event.handled);
  }
  void Tap() { Gesture(EventType::kGestureTap); Gesture(EventType::kGestureEnd); }
  bool MouseDown(int flags = ui::EF_LEFT_MOUSE_BUTTON) {
    return view()->OnMousePressed({{}, flags});
  }
  void MouseUp(int flags = ui::EF_LEFT_MOUSE_BUTTON) {
    view()->OnMouseReleased({{}, flags});
  }
  void NextTouchWorks() {
    const auto before = clicks.size();
    Down(); Clock::Advance(449); CHECK(Clock::Pending() == 1);
    Tap(); CHECK(clicks.size() == before + 1);
    CHECK(Clock::Pending() == 0);
  }
};

void ShortTouch() {
  Harness h;
  h.Down(); Clock::Advance(449);
  CHECK(h.clicks.empty() && h.repeats.empty());
  h.Tap(); CHECK(h.clicks == std::vector<int64_t>{449});
  Clock::Advance(2000); CHECK(h.clicks.size() == 1 && h.repeats.empty());
  h.NextTouchWorks();
}

void EdgeTapHasNoHoldOrRepeat() {
  Harness h;
  for(int i=0;i<2;++i) {
    const auto clicks=h.clicks.size();
    h.Raw(EventType::kTouchPressed,1,{},true);
    CHECK(Clock::Pending()==0);
    Clock::Advance(600);
    CHECK(h.repeats.empty() && h.long_presses.empty());
    h.Raw(EventType::kTouchReleased,1,{},true);
    CHECK(h.clicks.size()==clicks+1);
  }
}
void ShortMouse() {
  Harness h;
  CHECK(h.MouseDown()); Clock::Advance(449); h.MouseUp();
  CHECK(h.clicks == std::vector<int64_t>{449});
  Clock::Advance(2000); CHECK(h.repeats.empty());
  CHECK(!h.MouseDown(ui::EF_RIGHT_MOUSE_BUTTON));
  Clock::Advance(1000); h.MouseUp(ui::EF_RIGHT_MOUSE_BUTTON);
  CHECK(h.clicks.size() == 1 && Clock::Pending() == 0);
  CHECK(h.MouseDown()); Clock::Advance(20); h.MouseUp(); CHECK(h.clicks.size() == 2);
}
void Acceleration(bool mouse) {
  Harness h;
  if (mouse) CHECK(h.MouseDown()); else h.Down();
  const std::vector<int64_t> expected{450, 610, 750, 870, 970, 1050, 1110, 1170, 1230};
  for (const auto deadline : expected) {
    const auto count = h.repeats.size();
    Clock::Advance(deadline - Clock::now - 1);
    CHECK(h.repeats.size() == count);
    Clock::Advance(1);
    CHECK(h.repeats.size() == count + 1);
    CHECK(h.repeats.back() == deadline);
    CHECK(Clock::Pending() == 1);
  }
  CHECK(h.repeats == expected && h.clicks.empty());
  if (mouse) h.MouseUp();
  else { h.Gesture(EventType::kGestureLongPress); h.Gesture(EventType::kGestureLongTap);
         h.Gesture(EventType::kGestureEnd); }
  Clock::Advance(2000);
  CHECK(h.repeats == expected && h.clicks.empty() && Clock::Pending() == 0);
  h.NextTouchWorks();
}
void GestureCancellation(EventType cancel, int contacts = 1) {
  for (const auto elapsed : {100, 700}) {
    Harness h;
    h.Down(); Clock::Advance(elapsed);
    const auto count = h.repeats.size();
    CHECK(h.Gesture(cancel, contacts));
    CHECK(Clock::Pending() == 0);
    Clock::Advance(2000); h.Tap();
    CHECK(h.repeats.size() == count && h.clicks.empty());
    h.NextTouchWorks();
    Clock::Advance(1000); CHECK(h.repeats.size() == count);
  }
}
void PlatformCancellation(const std::string& reason) {
  for (const bool mouse : {false, true}) {
    for (const auto elapsed : {100, 700}) {
      Harness h;
      if (mouse) CHECK(h.MouseDown()); else h.Down();
      Clock::Advance(elapsed);
      const auto count = h.repeats.size();
      if (reason == "hide") h.view()->SetVisible(false);
      else if (reason == "ancestor-hide") h.view()->SetAncestorVisible(false);
      else if (reason == "disable") h.view()->SetEnabled(false);
      else if (reason == "capture") h.view()->OnMouseCaptureLost();
      else throw std::runtime_error("unknown cancellation");
      CHECK(Clock::Pending() == 0);
      // Restoring visibility/enabled before release must not revive this press.
      h.view()->SetVisible(true); h.view()->SetAncestorVisible(true); h.view()->SetEnabled(true);
      Clock::Advance(2000);
      if (mouse) h.MouseUp(); else h.Tap();
      CHECK(h.repeats.size() == count && h.clicks.empty());
      h.NextTouchWorks();
      CHECK(h.MouseDown()); Clock::Advance(10); h.MouseUp(); CHECK(h.clicks.size() == 2);
    }
  }
}
void MouseDragCancellation() {
  for (const auto elapsed : {100, 700}) {
    Harness h;
    CHECK(h.MouseDown()); Clock::Advance(elapsed);
    const auto count = h.repeats.size();
    h.view()->OnMouseDragged({{81, 10}, ui::EF_LEFT_MOUSE_BUTTON});
    h.view()->OnMouseDragged({{10, 10}, ui::EF_LEFT_MOUSE_BUTTON});
    Clock::Advance(2000); h.MouseUp();
    CHECK(h.repeats.size() == count && h.clicks.empty() && Clock::Pending() == 0);
    CHECK(h.MouseDown()); Clock::Advance(30); h.MouseUp(); CHECK(h.clicks.size() == 1);
  }
}
void ExplicitCancelRepeat(bool mouse) {
  for (const auto elapsed : {0, 100, 449, 450, 700}) {
    Harness h;
    if (mouse) CHECK(h.MouseDown()); else h.Down();
    Clock::Advance(elapsed);
    const auto repeats = h.repeats;
    h.button->CancelPendingPress();
    h.button->CancelPendingPress();  // Duplicate host notifications are harmless.
    CHECK(Clock::Pending() == 0);
    CHECK(h.view()->GetState() == views::MdTextButton::STATE_NORMAL);
    Clock::Advance(2000);
    if (mouse) h.MouseUp();
    else {
      CHECK(h.Gesture(EventType::kGestureLongPress));
      h.Gesture(EventType::kGestureLongTap);
      h.Tap();
    }
    CHECK(h.clicks.empty() && h.repeats == repeats && h.long_presses.empty());
    CHECK(Clock::Pending() == 0);
    h.NextTouchWorks();
    CHECK(h.MouseDown());
    Clock::Advance(449); CHECK(h.repeats == repeats);
    Clock::Advance(1); CHECK(h.repeats.size() == repeats.size() + 1);
    h.MouseUp(); Clock::Advance(1000);
    CHECK(h.clicks.size() == 1 && h.repeats.size() == repeats.size() + 1);
  }
}
void ExplicitCancelOrdinaryTouch(bool language) {
  for (const auto elapsed : {100, 500}) {
    Harness h;
    h.Make(false, language);
    h.Down(); Clock::Advance(elapsed);
    h.button->CancelPendingPress();
    CHECK(h.view()->GetState() == views::MdTextButton::STATE_NORMAL);
    CHECK(h.Gesture(EventType::kGestureLongPress));
    h.Gesture(EventType::kGestureLongTap); h.Tap();
    Clock::Advance(1000);
    CHECK(h.clicks.empty() && h.repeats.empty() && h.long_presses.empty());
    h.Down(); Clock::Advance(20); h.Tap();
    CHECK(h.clicks.size() == 1 && Clock::Pending() == 0);
    // An ordinary mouse press/release still follows the base Views path.
    CHECK(h.MouseDown()); Clock::Advance(20); h.MouseUp();
    CHECK(h.clicks.size() == 2 && h.repeats.empty());
    if (language) {
      h.Down(); Clock::Advance(500); h.Gesture(EventType::kGestureLongPress);
      h.Gesture(EventType::kGestureLongTap); h.Tap();
      CHECK(h.long_presses.size() == 1 && h.clicks.size() == 2);
    }
  }
}
void ExplicitCancelWhileDisabled() {
  Harness h;
  h.Down(); Clock::Advance(100); h.view()->SetEnabled(false);
  CHECK(h.view()->GetState() == views::MdTextButton::STATE_DISABLED);
  h.button->CancelPendingPress();
  CHECK(h.view()->GetState() == views::MdTextButton::STATE_DISABLED);
  Clock::Advance(1000); h.Tap();
  CHECK(h.clicks.empty() && h.repeats.empty() && Clock::Pending() == 0);
  h.view()->SetEnabled(true); h.NextTouchWorks();
}

void ExplicitCancelOrdinaryMouse(bool language) {
  for (const auto elapsed : {100, 500}) {
    Harness h;
    h.Make(false, language);
    CHECK(h.MouseDown()); Clock::Advance(elapsed);
    h.button->CancelPendingPress();
    h.MouseUp(); Clock::Advance(1000);
    CHECK(h.clicks.empty() && h.repeats.empty() && Clock::Pending() == 0);
    CHECK(h.MouseDown()); Clock::Advance(20); h.MouseUp();
    CHECK(h.clicks.size() == 1);
  }
}
void LongPressDoesNotClick() {
  Harness h;
  h.Down(); Clock::Advance(450);
  CHECK(h.Gesture(EventType::kGestureLongPress));
  Clock::Advance(160); CHECK(h.repeats == (std::vector<int64_t>{450, 610}));
  h.Tap(); Clock::Advance(1000);
  CHECK(h.clicks.empty() && h.repeats.size() == 2);
}
void NonRepeatButtons() {
  Harness h;
  h.Make(false, true);
  h.Down(); Clock::Advance(500);
  CHECK(h.Gesture(EventType::kGestureLongPress));
  CHECK(h.Gesture(EventType::kGestureLongPress));
  h.Gesture(EventType::kGestureLongTap); h.Tap();
  CHECK(h.long_presses.size() == 1 && h.clicks.empty() && h.repeats.empty());
  h.Down(); Clock::Advance(10); h.Tap(); CHECK(h.clicks.size() == 1);
  CHECK(Clock::Pending() == 0);
  h.Make(false, false);
  h.Down(); Clock::Advance(1000); h.Tap();
  CHECK(h.clicks.size() == 2 && h.repeats.empty());
}
void ReentrantRepeat(const std::string& action) {
  Harness h;
  h.on_repeat = [&] {
    if (action == "delete") h.button.reset();
    else if (action == "hide") h.view()->SetVisible(false);
    else if (action == "ancestor-hide") h.view()->SetAncestorVisible(false);
    else if (action == "disable") h.view()->SetEnabled(false);
    else if (action == "replace") h.Make();
    else if (action == "cancel") h.button->CancelPendingPress();
    else throw std::runtime_error("unknown callback");
  };
  h.Down(); Clock::Advance(450);
  CHECK(h.repeats == std::vector<int64_t>{450});
  CHECK(Clock::Pending() == 0);
  Clock::Advance(3000); CHECK(h.repeats.size() == 1 && h.clicks.empty());
  h.on_repeat = {};
  if (!h.button) h.Make();
  h.view()->SetVisible(true); h.view()->SetAncestorVisible(true); h.view()->SetEnabled(true);
  h.NextTouchWorks();
  h.Down(); Clock::Advance(450); CHECK(h.repeats.size() == 2);
  h.Tap(); Clock::Advance(1000); CHECK(h.repeats.size() == 2);
}
void DestructionBeforeDeadline() {
  Harness h;
  h.Down(); Clock::Advance(449); h.button.reset();
  CHECK(Clock::Pending() == 0);
  Clock::Advance(1000); CHECK(h.repeats.empty() && h.clicks.empty());
  h.Make(); h.NextTouchWorks();
}
void DestructiveShortClick(bool mouse) {
  Harness h;
  h.on_click = [&] { h.button.reset(); };
  if (mouse) CHECK(h.MouseDown()); else h.Down();
  Clock::Advance(20);
  if (mouse) h.MouseUp(); else h.Gesture(EventType::kGestureTap);
  CHECK(!h.button && h.clicks.size() == 1 && Clock::Pending() == 0);
  Clock::Advance(1000); CHECK(h.repeats.empty());
}
void MixedIndependentStreams() {
  Harness h;
  h.Down(); Clock::Advance(20); h.Tap();
  // A stray mouse release without a mouse press must not duplicate the tap.
  h.MouseUp(); CHECK(h.clicks.size() == 1);
  CHECK(h.MouseDown()); Clock::Advance(20); h.MouseUp();
  h.Gesture(EventType::kGestureEnd);
  CHECK(h.clicks.size() == 2 && h.repeats.empty() && Clock::Pending() == 0);
  h.NextTouchWorks();
}
void DeliveredSyntheticMouseDoesNotDuplicate() {
  Harness h;
  h.Down(); Clock::Advance(20); h.Tap();
  const auto flags = ui::EF_LEFT_MOUSE_BUTTON | ui::EF_IS_SYNTHESIZED;
  h.MouseDown(flags); h.MouseUp(flags);
  CHECK(h.clicks.size() == 1 && h.repeats.empty() && Clock::Pending() == 0);
  h.NextTouchWorks();
}
void DeliveredSyntheticMouseDoesNotRestartTimer() {
  Harness h;
  h.Down(); Clock::Advance(200);
  h.MouseDown(ui::EF_LEFT_MOUSE_BUTTON | ui::EF_IS_SYNTHESIZED);
  Clock::Advance(250);
  CHECK(h.repeats == std::vector<int64_t>{450});
  h.Tap(); h.MouseUp(ui::EF_LEFT_MOUSE_BUTTON | ui::EF_IS_SYNTHESIZED);
  Clock::Advance(1000); CHECK(h.repeats.size() == 1 && h.clicks.empty());
}

struct Case { const char* name; std::function<void()> run; };
void RawRapidKeys() {
  Harness h; h.Make(false);
  for (int i = 0; i < 30; ++i) {
    h.Raw(EventType::kTouchPressed, i);
    Clock::Advance(15);
    h.Raw(EventType::kTouchReleased, i);
    CHECK(h.clicks.size() == size_t(i + 1));
    h.Down(); h.Tap();  // Gesture recognizer echo cannot duplicate a key.
    h.MouseDown(ui::EF_LEFT_MOUSE_BUTTON | ui::EF_FROM_TOUCH);
    h.MouseUp(ui::EF_LEFT_MOUSE_BUTTON | ui::EF_FROM_TOUCH);
    CHECK(h.clicks.size() == size_t(i + 1));
    Clock::Advance(10);
  }
}
void RawCancelAndRecovery() {
  Harness h; h.Make(false);
  for (int reason = 0; reason < 5; ++reason) {
    h.Raw(EventType::kTouchPressed);
    if (reason == 0) h.Raw(EventType::kTouchCancelled);
    if (reason == 1) h.Raw(EventType::kTouchMoved, 1, {100, 100});
    if (reason == 2) h.button->CancelPendingPress();  // Host multi-contact gate.
    if (reason == 3) { h.button->SetVisible(false); h.button->SetVisible(true); }
    if (reason == 4) { h.button->SetEnabled(false); h.button->SetEnabled(true); }
    h.Raw(EventType::kTouchReleased);
    CHECK(h.clicks.size() == size_t(reason));
    h.Raw(EventType::kTouchPressed); h.Raw(EventType::kTouchReleased);
    CHECK(h.clicks.size() == size_t(reason + 1));
  }
}
void RawLongPressAndRepeat() {
  Harness h; h.Make(false, true);
  h.Raw(EventType::kTouchPressed);
  Clock::Advance(500); CHECK(h.long_presses.size() == 1);
  h.Raw(EventType::kTouchReleased); CHECK(h.clicks.empty());
  h.Make(); h.Raw(EventType::kTouchPressed); Clock::Advance(610);
  CHECK(h.repeats.size() == 2);
  h.Raw(EventType::kTouchReleased); Clock::Advance(1000);
  CHECK(h.clicks.empty() && h.repeats.size() == 2);
}
void RawDestructiveClick() {
  Harness h; h.Make(false); h.on_click = [&] { h.button.reset(); };
  h.Raw(EventType::kTouchPressed); h.Raw(EventType::kTouchReleased);
  CHECK(!h.button && h.clicks.size() == 1);
}
void RawTouchIgnoresMouseCaptureLoss() {
  Harness h;
  h.Raw(EventType::kTouchPressed);
  Clock::Advance(100);h.view()->OnMouseCaptureLost();
  Clock::Advance(50);h.Raw(EventType::kTouchReleased);
  CHECK(h.clicks.size()==1 && Clock::Pending()==0);
}
std::vector<Case> Cases() {
  return {
      {"raw-rapid-keys-no-gesture-delay-or-echo", RawRapidKeys},
      {"edge-tap-has-no-repeat-or-long-press", EdgeTapHasNoHoldOrRepeat},
      {"raw-cancel-recovery", RawCancelAndRecovery},
      {"raw-long-press-and-repeat", RawLongPressAndRepeat},
      {"raw-click-deletes-button", RawDestructiveClick},
      {"raw-touch-independent-mouse-capture-loss", RawTouchIgnoresMouseCaptureLoss},
      {"short-touch-once", ShortTouch},
      {"short-mouse-once-and-right-button", ShortMouse},
      {"touch-450-160-140-120-100-80-60-release", [] { Acceleration(false); }},
      {"mouse-450-160-140-120-100-80-60-release", [] { Acceleration(true); }},
      {"tap-cancel-and-recovery", [] { GestureCancellation(EventType::kGestureTapCancel); }},
      {"scroll-and-recovery", [] { GestureCancellation(EventType::kGestureScrollBegin); }},
      {"pinch-and-recovery", [] { GestureCancellation(EventType::kGesturePinchBegin); }},
      {"multitouch-and-recovery", [] { GestureCancellation(EventType::kGestureBegin, 2); }},
      {"gesture-end-and-recovery", [] { GestureCancellation(EventType::kGestureEnd); }},
      {"hide-and-recovery", [] { PlatformCancellation("hide"); }},
      {"ancestor-hide-and-recovery", [] { PlatformCancellation("ancestor-hide"); }},
      {"disable-and-recovery", [] { PlatformCancellation("disable"); }},
      {"lost-capture-and-recovery", [] { PlatformCancellation("capture"); }},
      {"mouse-slide-out-return-and-recovery", MouseDragCancellation},
      {"explicit-cancel-repeat-touch-release-and-recovery", [] { ExplicitCancelRepeat(false); }},
      {"explicit-cancel-repeat-mouse-release-and-recovery", [] { ExplicitCancelRepeat(true); }},
      {"explicit-cancel-letter-touch-release-and-recovery", [] { ExplicitCancelOrdinaryTouch(false); }},
      {"explicit-cancel-language-touch-release-and-recovery", [] { ExplicitCancelOrdinaryTouch(true); }},
      {"explicit-cancel-letter-mouse-release-and-recovery", [] { ExplicitCancelOrdinaryMouse(false); }},
      {"explicit-cancel-language-mouse-release-and-recovery", [] { ExplicitCancelOrdinaryMouse(true); }},
      {"explicit-cancel-preserves-disabled-state", ExplicitCancelWhileDisabled},
      {"long-press-no-extra-click", LongPressDoesNotClick},
      {"nonrepeat-and-language-long-press", NonRepeatButtons},
      {"repeat-callback-deletes-button", [] { ReentrantRepeat("delete"); }},
      {"repeat-callback-hides-button", [] { ReentrantRepeat("hide"); }},
      {"repeat-callback-hides-ancestor", [] { ReentrantRepeat("ancestor-hide"); }},
      {"repeat-callback-disables-button", [] { ReentrantRepeat("disable"); }},
      {"repeat-callback-replaces-button", [] { ReentrantRepeat("replace"); }},
      {"repeat-callback-cancels-pending-press", [] { ReentrantRepeat("cancel"); }},
      {"destruction-before-deadline", DestructionBeforeDeadline},
      {"short-touch-callback-deletes-button", [] { DestructiveShortClick(false); }},
      {"short-mouse-callback-deletes-button", [] { DestructiveShortClick(true); }},
      {"mouse-touch-independent-no-extra-release", MixedIndependentStreams},
      {"delivered-synthetic-mouse-no-duplicate", DeliveredSyntheticMouseDoesNotDuplicate},
      {"delivered-synthetic-mouse-no-timer-restart", DeliveredSyntheticMouseDoesNotRestartTimer},
  };
}
}  // namespace fixture

int main(int argc, char** argv) {
  const auto cases = fixture::Cases();
  if (argc == 2 && std::string(argv[1]) == "--list") {
    for (const auto& test : cases) std::cout << test.name << '\n';
    return 0;
  }
  if (argc != 2) { std::cerr << "Pass --list or one case name\n"; return 2; }
  for (const auto& test : cases) {
    if (test.name != std::string(argv[1])) continue;
    try {
      test.run();
      CHECK(fixture::Clock::Pending() == 0);
      std::cout << "PASS " << test.name << '\n';
      return 0;
    } catch (const std::exception& error) {
      std::cerr << "FAIL " << test.name << ": " << error.what() << '\n';
      return 1;
    }
  }
  std::cerr << "Unknown press case: " << argv[1] << '\n';
  return 2;
}
