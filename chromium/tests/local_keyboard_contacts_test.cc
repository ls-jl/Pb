// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// Full production contact/blur/activation methods are included unchanged below.
// Event delivery, Views effects, geometry, clock and timers are explicit fakes.
#include <cstdint>
#include <functional>
#include <iostream>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>

#define FROM_HERE 0

namespace fixture {
void Check(bool condition, const char* expression, int line) {
  if (!condition)
    throw std::runtime_error("line " + std::to_string(line) + ": " + expression);
}
#define CHECK(expression) ::fixture::Check(bool(expression), #expression, __LINE__)
}  // namespace fixture

namespace gfx {
struct Vector2d {
  int x = 0, y = 0;
  int LengthSquared() const { return x * x + y * y; }
};
struct Point {
  int x = 0, y = 0;
  Point operator+(Vector2d offset) const { return {x + offset.x, y + offset.y}; }
  Vector2d operator-(Point other) const { return {x - other.x, y - other.y}; }
  bool operator==(const Point&) const = default;
};
}  // namespace gfx

namespace base {
struct TimeTicks {
  static TimeTicks Now() { return {1000}; }
  int64_t value = 0;
};
struct TimeDelta { int64_t milliseconds; };
TimeDelta Milliseconds(int64_t value) { return {value}; }
class OneShotTimer {
 public:
  void Stop() { running = false; callback = {}; ++stops; }
  template <class T> void Start(int, TimeDelta delay, T* owner, void (T::*method)()) {
    running = true;
    delay_ms = delay.milliseconds;
    callback = [owner, method] { (owner->*method)(); };
    ++starts;
  }
  void Fire() {
    CHECK(running && callback);
    auto task = callback;
    running = false;
    callback = {};
    task();
  }
  bool running = false;
  int starts = 0, stops = 0;
  int64_t delay_ms = 0;
 private:
  std::function<void()> callback;
};
}  // namespace base

namespace ui {
enum class EventType { kTouchPressed, kTouchMoved, kTouchReleased, kTouchCancelled };
constexpr int EF_IS_SYNTHESIZED = 1 << 4;
struct PointerDetails { int id; };
class TouchEvent {
 public:
  TouchEvent(EventType type, int id, int flags, gfx::Point root)
      : type_(type), pointer_{id}, flags_(flags), root_(root) {}
  EventType type() const { return type_; }
  const PointerDetails& pointer_details() const { return pointer_; }
  int flags() const { return flags_; }
  gfx::Point root_location() const { return root_; }
  void StopPropagation() { stopped = true; }
  bool stopped = false;
 private:
  EventType type_;
  PointerDetails pointer_;
  int flags_;
  gfx::Point root_;
};
}  // namespace ui

namespace views {
struct Bounds {
  gfx::Vector2d OffsetFromOrigin() const { return {100, 200}; }
};
struct Widget {
  Bounds GetWindowBoundsInScreen() const { return {}; }
};
}  // namespace views

namespace pen {
// This is an effect sink, not the production Views press state machine.
struct LocalKeyboardView {
  bool HandleTouch(ui::TouchEvent*) { return false; }
  void CancelHeldKeys() { held = false; ++cancellations; }
  void SetTouchBlocked(bool value) {
    blocked = value;
    blocking_calls.push_back(value);
    if (value) CancelHeldKeys();
  }
  bool blocked = false, held = false;
  int cancellations = 0;
  std::vector<bool> blocking_calls;
};

class NativeKeyboard {
 public:
  void OnTouchEvent(ui::TouchEvent* event);
  void OnBlur();
  void Activate(gfx::Point point);
  void CompleteTap();
  void CancelTap();
  void TryOpen() { ++open_attempts; }  // End of the tested activation boundary.

  bool local_open_ = true;
  LocalKeyboardView* local_view_ = nullptr;
  views::Widget* widget_ = nullptr;
  std::set<int> activation_contacts_;
  std::string id_;
  base::TimeTicks activated_;
  gfx::Point activation_point_;
  uint64_t activation_ = 0, consumed_activation_ = 0;
  bool activation_pending_ = false;
  base::OneShotTimer activation_timer_;
  int open_attempts = 0;
};
#include "keyboard-contacts-production.inc"
}  // namespace pen

namespace fixture {
using ui::EventType;
struct Harness {
  pen::LocalKeyboardView view;
  views::Widget widget;
  pen::NativeKeyboard keyboard;
  Harness() {
    keyboard.local_view_ = &view;
    keyboard.widget_ = &widget;
  }
  void Touch(EventType type, int id, int flags = 0, gfx::Point root = {10, 20}) {
    ui::TouchEvent event(type, id, flags, root);
    keyboard.OnTouchEvent(&event);
  }
  void FreshLocalSingleWorks() {
    CHECK(keyboard.activation_contacts_.empty() && !view.blocked);
    const int cancellations = view.cancellations;
    const int timer_starts = keyboard.activation_timer_.starts;
    Touch(EventType::kTouchPressed, 31);
    CHECK(keyboard.activation_contacts_ == std::set<int>{31});
    CHECK(!view.blocked && view.cancellations == cancellations);
    view.held = true;
    Touch(EventType::kTouchReleased, 31);
    CHECK(keyboard.activation_contacts_.empty() && !view.blocked);
    CHECK(view.held && view.cancellations == cancellations);
    CHECK(!keyboard.activation_pending_ && keyboard.activation_timer_.starts == timer_starts);
    CHECK(keyboard.open_attempts == 0);
  }
};

void CancelContacts(bool synthetic) {
  Harness h;
  h.Touch(EventType::kTouchPressed, 4);
  h.view.held = true;
  h.Touch(EventType::kTouchPressed, 9);
  CHECK(h.view.blocked && !h.view.held);
  const int cancellations = h.view.cancellations;
  const int flags = synthetic ? ui::EF_IS_SYNTHESIZED : 0;
  h.Touch(EventType::kTouchCancelled, 4, flags);
  CHECK(h.keyboard.activation_contacts_ == std::set<int>{9});
  CHECK(h.view.blocked && h.view.cancellations == cancellations + 1);
  h.Touch(EventType::kTouchCancelled, 9, flags);
  CHECK(h.keyboard.activation_contacts_.empty() && !h.view.blocked);
  CHECK(h.view.cancellations == cancellations + 2);
  h.FreshLocalSingleWorks();
}

void SinglePhysicalCancelStopsHeld() {
  Harness h;
  h.Touch(EventType::kTouchPressed, 7);
  h.view.held = true;
  h.Touch(EventType::kTouchCancelled, 7);
  CHECK(!h.view.held && h.view.cancellations == 1);
  CHECK(h.keyboard.activation_contacts_.empty() && !h.view.blocked);
  h.FreshLocalSingleWorks();
}
void StaleTerminalPreservesNewContact() {
  Harness h;
  h.Touch(EventType::kTouchPressed,1);h.Touch(EventType::kTouchReleased,1);
  h.Touch(EventType::kTouchPressed,2);h.view.held=true;
  const auto cancellations=h.view.cancellations;
  h.Touch(EventType::kTouchCancelled,1,ui::EF_IS_SYNTHESIZED);
  h.Touch(EventType::kTouchReleased,1);
  CHECK(h.view.held && h.view.cancellations==cancellations);
  CHECK(h.keyboard.activation_contacts_==std::set<int>{2});
  h.Touch(EventType::kTouchCancelled,2);
  CHECK(!h.view.held && h.keyboard.activation_contacts_.empty());
}

void MultitouchLatchesUntilAllUp() {
  Harness h;
  h.Touch(EventType::kTouchPressed, 2);
  h.view.held = true;
  h.Touch(EventType::kTouchPressed, 6);
  CHECK(h.view.blocked && !h.view.held);
  h.Touch(EventType::kTouchReleased, 6);
  CHECK(h.keyboard.activation_contacts_ == std::set<int>{2});
  CHECK(h.view.blocked);  // One remaining contact does not lift the latch.
  h.Touch(EventType::kTouchMoved, 2);
  CHECK(h.view.blocked);
  h.Touch(EventType::kTouchPressed, 8);
  h.Touch(EventType::kTouchReleased, 2);
  CHECK(h.keyboard.activation_contacts_ == std::set<int>{8});
  CHECK(h.view.blocked);
  for (bool blocked : h.view.blocking_calls) CHECK(blocked);
  h.Touch(EventType::kTouchReleased, 8);
  CHECK(h.keyboard.activation_contacts_.empty() && !h.view.blocked);
  h.FreshLocalSingleWorks();
}

void BlurClearsContactsAndStopsHeld() {
  for (const bool multitouch : {false, true}) {
    Harness h;
    h.keyboard.id_ = "same-local-session";
    h.Touch(EventType::kTouchPressed, 3);
    h.view.held = true;
    if (multitouch) h.Touch(EventType::kTouchPressed, 5);
    CHECK(h.view.blocked == multitouch && h.view.held == !multitouch);
    h.keyboard.activation_timer_.Start(FROM_HERE, base::Milliseconds(80),
                                      &h.keyboard, &pen::NativeKeyboard::TryOpen);
    const int cancellations = h.view.cancellations;
    h.keyboard.OnBlur();
    CHECK(h.keyboard.activation_contacts_.empty());
    CHECK(!h.view.blocked && !h.view.held);
    CHECK(h.view.cancellations == cancellations + 1);
    CHECK(!h.keyboard.activation_timer_.running);
    CHECK(h.keyboard.local_open_ && h.keyboard.id_ == "same-local-session");
    h.keyboard.OnBlur();
    CHECK(h.keyboard.activation_contacts_.empty() && !h.view.blocked);
    h.Touch(EventType::kTouchReleased, 3);  // Late terminal events stay harmless.
    h.Touch(EventType::kTouchCancelled, 5, ui::EF_IS_SYNTHESIZED);
    h.FreshLocalSingleWorks();
  }
}

void MissingViewAndNonlocalBlur() {
  Harness h;
  h.keyboard.local_view_ = nullptr;
  h.Touch(EventType::kTouchPressed, 1);
  h.Touch(EventType::kTouchPressed, 2);
  h.Touch(EventType::kTouchCancelled, 1, ui::EF_IS_SYNTHESIZED);
  h.Touch(EventType::kTouchReleased, 2);
  CHECK(h.keyboard.activation_contacts_.empty());
  h.keyboard.OnBlur();
  CHECK(h.keyboard.activation_timer_.stops == 1);
  h.keyboard.local_view_ = &h.view;
  h.keyboard.local_open_ = false;
  h.view.held = true;
  h.keyboard.OnBlur();
  CHECK(h.view.held && h.view.cancellations == 0);
}

void NonlocalSyntheticFilteringAndCancel() {
  Harness h;
  h.keyboard.local_open_ = false;
  const int synthetic = ui::EF_IS_SYNTHESIZED;
  h.Touch(EventType::kTouchPressed, 10, synthetic);
  CHECK(h.keyboard.activation_contacts_.empty());
  CHECK(h.keyboard.activation_ == 0 && !h.keyboard.activation_pending_);
  CHECK(h.keyboard.activated_.value == 0);
  h.Touch(EventType::kTouchPressed, 10);
  CHECK(h.keyboard.activation_contacts_ == std::set<int>{10});
  CHECK(h.keyboard.activation_ == 1 && h.keyboard.activation_pending_);
  CHECK(h.keyboard.activation_point_ == (gfx::Point{110, 220}));
  CHECK(h.keyboard.activated_.value == 1000);
  h.Touch(EventType::kTouchMoved, 10, synthetic, {100, 100});
  h.Touch(EventType::kTouchReleased, 10, synthetic);
  CHECK(h.keyboard.activation_pending_ && h.keyboard.activation_timer_.starts == 0);
  CHECK(h.keyboard.activation_contacts_ == std::set<int>{10});
  h.Touch(EventType::kTouchCancelled, 10, synthetic);
  CHECK(h.keyboard.activation_contacts_.empty() && !h.keyboard.activation_pending_);
  CHECK(h.keyboard.consumed_activation_ == 1 && !h.keyboard.activation_timer_.running);
  CHECK(h.view.cancellations == 0 && h.view.blocking_calls.empty());
  h.Touch(EventType::kTouchPressed, 11);
  h.Touch(EventType::kTouchReleased, 11);
  CHECK(h.keyboard.activation_contacts_.empty() && !h.keyboard.activation_pending_);
  CHECK(h.keyboard.activation_ == 2 && h.keyboard.activation_timer_.starts == 1);
  CHECK(h.keyboard.activation_timer_.running && h.keyboard.activation_timer_.delay_ms == 80);
  h.keyboard.OnBlur();
  CHECK(!h.keyboard.activation_timer_.running && h.keyboard.open_attempts == 0);
}

void NonlocalMultitouchAndMovement() {
  Harness h;
  h.keyboard.local_open_ = false;
  h.Touch(EventType::kTouchPressed, 1);
  h.Touch(EventType::kTouchPressed, 2);
  CHECK(!h.keyboard.activation_pending_ && h.keyboard.consumed_activation_ == 1);
  h.Touch(EventType::kTouchReleased, 1);
  h.Touch(EventType::kTouchReleased, 2);
  CHECK(h.keyboard.activation_contacts_.empty() && h.keyboard.activation_timer_.starts == 0);
  h.Touch(EventType::kTouchPressed, 3);
  h.Touch(EventType::kTouchMoved, 3, 0, {18, 20});
  CHECK(h.keyboard.activation_pending_);
  h.Touch(EventType::kTouchMoved, 3, 0, {19, 20});
  CHECK(!h.keyboard.activation_pending_ && h.keyboard.consumed_activation_ == 2);
  h.Touch(EventType::kTouchReleased, 3);
  CHECK(h.keyboard.activation_timer_.starts == 0);
  h.Touch(EventType::kTouchPressed, 4);
  h.Touch(EventType::kTouchReleased, 4);
  CHECK(h.keyboard.activation_timer_.running);
  h.keyboard.activation_timer_.Fire();
  CHECK(h.keyboard.open_attempts == 1 && !h.keyboard.activation_timer_.running);
}
}  // namespace fixture

int main() {
  struct Case { const char* name; void (*run)(); };
  const Case cases[] = {
      {"stale-terminal-preserves-new-contact", fixture::StaleTerminalPreservesNewContact},
      {"synthetic-cancel-removes-contacts-and-unblocks", [] { fixture::CancelContacts(true); }},
      {"physical-cancel-removes-contacts-and-unblocks", [] { fixture::CancelContacts(false); }},
      {"single-physical-cancel-stops-held", fixture::SinglePhysicalCancelStopsHeld},
      {"multitouch-latches-until-all-up", fixture::MultitouchLatchesUntilAllUp},
      {"blur-clears-contacts-stops-held-and-recovers", fixture::BlurClearsContactsAndStopsHeld},
      {"missing-view-and-nonlocal-blur", fixture::MissingViewAndNonlocalBlur},
      {"nonlocal-synthetic-filtering-and-cancel", fixture::NonlocalSyntheticFilteringAndCancel},
      {"nonlocal-multitouch-movement-and-fresh-tap", fixture::NonlocalMultitouchAndMovement},
  };
  int failures = 0;
  for (const auto& test : cases) {
    try {
      test.run();
      std::cout << "PASS " << test.name << '\n';
    } catch (const std::exception& error) {
      ++failures;
      std::cerr << "FAIL " << test.name << ": " << error.what() << '\n';
    }
  }
  return failures ? 1 : 0;
}
