// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// MenuContactDoesNotReopenEditor, ProtectedEdgeNeverReachesPage
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Production contact/retirement/activation methods and TryOpen are included.
// TryOpen's definition is renamed only to wrap an attempt counter. Native IME,
// received input-state snapshots, Views/backend effects and timing are fakes.
#include <cstdint>
#include <compare>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <stdexcept>
#include <string>
#include <vector>
#include "pen_keyboard_edge_contacts.h"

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
  int px = 0, py = 0;
  int x() const { return px; }
  int y() const { return py; }
  Point operator+(Vector2d offset) const { return {px + offset.x, py + offset.y}; }
  Vector2d operator-(Point other) const { return {px - other.px, py - other.py}; }
  bool operator==(const Point&) const = default;
};
}  // namespace gfx

namespace base {
struct TimeDelta {
  int64_t milliseconds;
  int64_t InMicroseconds() const { return milliseconds * 1000; }
  auto operator<=>(const TimeDelta&) const = default;
};
struct TimeTicks {
  static inline int64_t now = 1000;
  static TimeTicks Now() { return {now}; }
  bool is_null() const { return value == 0; }
  TimeDelta since_origin() const { return {value}; }
  TimeDelta operator-(TimeTicks other) const { return {value - other.value}; }
  int64_t value = 0;
};
template <class T> struct Pointer {
  T* value = nullptr;
  Pointer& operator=(T* pointer) { value = pointer; return *this; }
  T* get() const { return value; }
  T* operator->() const { return value; }
  explicit operator bool() const {return value!=nullptr;}
};
template<class T> struct WeakFactory {
  T* owner;
  T* GetWeakPtr() const {return owner;}
};
struct CommandLine {
  static CommandLine* ForCurrentProcess() { static CommandLine command; return &command; }
  std::string backend;
  std::string GetSwitchValueASCII(const char*) const { return backend; }
};
struct Uuid {
  static Uuid GenerateRandomV4() { return {}; }
  std::string AsLowercaseString() const { return "new-request"; }
};
enum class TerminationStatus { kGone };
TimeDelta Milliseconds(int64_t value) { return {value}; }
class OneShotTimer {
 public:
  bool IsRunning() const { return running; }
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
enum class EventType { kTouchPressed, kTouchMoved, kTouchReleased, kTouchCancelled,
                       kMousePressed, kMouseReleased, kMouseDragged };
enum TextInputType { TEXT_INPUT_TYPE_NONE, TEXT_INPUT_TYPE_NULL, TEXT_INPUT_TYPE_TEXT,
                     TEXT_INPUT_TYPE_NUMBER, TEXT_INPUT_TYPE_TELEPHONE,
                     TEXT_INPUT_TYPE_URL, TEXT_INPUT_TYPE_EMAIL };
enum TextInputMode { TEXT_INPUT_MODE_DEFAULT, TEXT_INPUT_MODE_NUMERIC, TEXT_INPUT_MODE_DECIMAL };
struct TextInputClient {
  TextInputType type = TEXT_INPUT_TYPE_TEXT;
  TextInputMode mode = TEXT_INPUT_MODE_DEFAULT;
  TextInputType GetTextInputType() const { return type; }
  TextInputMode GetTextInputMode() const { return mode; }
  TextInputClient* AsWeakPtr() { return this; }
};
struct InputMethod {
  TextInputClient* client = nullptr;
  TextInputClient* GetTextInputClient() { return client; }
};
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
  base::TimeTicks time_stamp() const { return stamp_; }
  void StopPropagation() { stopped = true; }
  bool stopped = false;
 private:
  EventType type_;
  PointerDetails pointer_;
  int flags_;
  gfx::Point root_;
  base::TimeTicks stamp_ = base::TimeTicks::Now();
};
using MouseEvent = TouchEvent;
struct TouchSelectionMenuRunner {
  static inline bool running=false;
  static TouchSelectionMenuRunner* GetInstance(){static TouchSelectionMenuRunner runner;return &runner;}
  bool IsRunning()const{return running;}
};
}  // namespace ui

namespace views {
struct TouchSelectionMenuRunnerViews {
  static bool IsPointInRunningMenu(gfx::Point p){return ui::TouchSelectionMenuRunner::running && p.x()<400;}
};
struct Bounds {
  bool enabled=true;
  gfx::Vector2d OffsetFromOrigin() const { return {100, 200}; }
  bool Contains(gfx::Point point) const { return enabled && point.x() >= 500 && point.y() >= 200; }
  int width() const { return 936; }
};
struct Textfield : ui::TextInputClient {
  Bounds GetBoundsInScreen() const { return {}; }
  void DestroyTouchSelection() {}
};
struct Widget {
  Bounds GetWindowBoundsInScreen() const { return {}; }
};
}  // namespace views

namespace content {
using GlobalRenderFrameHostId = int;
using FrameTreeNodeId = int;
struct RenderFrameHost {
  int id = 7;
  bool live = true;
  RenderFrameHost* parent = nullptr;
  int GetGlobalId() const { return id; }
  int GetFrameTreeNodeId() const { return id; }
  RenderFrameHost* GetParentOrOuterDocument() const { return parent; }
  bool IsRenderFrameLive() const { return live; }
  static RenderFrameHost* FromID(int) { return nullptr; }
};
struct PenTextInputConstraint {
  int frame = 7, node_id = 10, max_length = -1;
  int64_t pointer_time_us = 0, focus_time_us = 0;
  bool pointer_hit = false;
};
struct WebContents {
  RenderFrameHost frame;
  std::optional<PenTextInputConstraint> constraint = PenTextInputConstraint{};
  RenderFrameHost* GetFocusedFrame() { return &frame; }
  const RenderFrameHost* GetFocusedFrame() const { return &frame; }
};
std::optional<PenTextInputConstraint> GetPenTextInputConstraint(const WebContents* contents) {
  return contents->constraint;
}
struct NavigationHandle {
  bool same_document = false, primary = true;
  int node = 7;
  bool IsSameDocument() const { return same_document; }
  bool IsInPrimaryMainFrame() const { return primary; }
  int GetFrameTreeNodeId() const { return node; }
};
}  // namespace content

namespace pen {
int test_edge_inset=0;
int PageToolsRightInset() { return test_edge_inset; }
// This is an effect sink, not the production Views press state machine.
struct LocalKeyboardView {
  bool HandleTouch(ui::TouchEvent*) { ++touches;return handle; }
  views::Bounds GetBoundsInScreen() const { return {}; }
  bool ProtectedEdgeReady() const { return edge_ready; }
  void SetEdgeTapOnly(bool) {}
  void CancelHeldKeys() { held = false; ++cancellations; }
  void SetTouchBlocked(bool value) {
    blocked = value;
    blocking_calls.push_back(value);
    if (value) CancelHeldKeys();
  }
  bool blocked = false, held = false;
  bool edge_ready=false,handle=false;
  int touches=0;
  int cancellations = 0;
  std::vector<bool> blocking_calls;
};

class NativeKeyboard {
 public:
  void OnTouchEvent(ui::TouchEvent* event);
  views::Bounds DockedInputBounds() const { return {phone_ && local_open_}; }
  void OnMouseEvent(ui::MouseEvent* event);
  void OnBlur();
  void Activate(gfx::Point point, base::TimeTicks event_time);
  void CompleteTap(base::TimeTicks);
  void CancelTap();
  void RetireTapFrame(content::FrameTreeNodeId);
  void TryOpen() { ++open_attempts; TryOpenActual(); }
  void TryOpenActual();
  void DidStartNavigation(content::NavigationHandle*);
  void RenderFrameDeleted(content::RenderFrameHost*);
  void PrimaryMainFrameRenderProcessGone(base::TerminationStatus);
  content::WebContents* web_contents() { return &contents_; }
  const content::WebContents* web_contents() const { return &contents_; }
  void SchedulePhoneFocusCheck();
  void CheckPhoneFocus();
  bool CurrentTarget() const;
  void OpenLocal(bool, bool, bool replacing) {
    ++local_opens;
    if (replacing) ++local_replacements;
  }
  bool IsDockedOpen() const { return phone_ && local_open_; }
  void OpenSystem() { ++system_opens; }
  void Finish(const char*, const char*) {
    CancelTap();phone_focus_timer_.Stop();id_.clear();local_open_=false;
  }

  content::WebContents contents_;
  ui::InputMethod* input_method_ = nullptr;
  base::Pointer<views::Textfield> address_;
  base::Pointer<ui::TextInputClient> editor_, target_;
  std::string session_;
  int frame_ = 0, web_node_id_ = 0;
  bool address_target_ = false, editor_target_ = false, web_input_blocked_ = false;
  bool local_handoff_ = false;
  int local_opens = 0, system_opens = 0;
  int local_replacements = 0;

  bool local_open_ = true;
  bool phone_ = false, key_contact_phone_ = false;
  uint64_t local_default_revision_=0, clipboard_read_epoch_=0;
  LocalKeyboardView* local_view_ = nullptr;
  views::Widget* widget_ = nullptr;
  std::set<int> activation_contacts_;
  KeyboardEdgeContacts edge_contacts_;
  std::set<int> menu_contacts_;
  bool menu_mouse_contact_=false;
  std::set<content::FrameTreeNodeId> retired_tap_frames_;
  std::string id_;
  base::TimeTicks activated_;
  int64_t activation_release_us_ = 0;
  int evidence_retries_ = 0;
  int64_t activation_event_time_us_ = 0;
  gfx::Point activation_point_;
  uint64_t activation_ = 0, consumed_activation_ = 0;
  bool activation_pending_ = false;
  base::OneShotTimer activation_timer_;
  base::OneShotTimer phone_focus_timer_;
  base::WeakFactory<NativeKeyboard> weak_factory_{this};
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
    base::TimeTicks::now = 1000;
    base::CommandLine::ForCurrentProcess()->backend.clear();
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
    h.keyboard.local_default_revision_=42;
    const auto clipboard_epoch=h.keyboard.clipboard_read_epoch_;
    h.keyboard.OnBlur();
    CHECK(h.keyboard.local_default_revision_==0 && h.keyboard.clipboard_read_epoch_!=clipboard_epoch);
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

// Only the platform/IPC snapshot is fake here. The physical contact gate and
// complete TryOpen body above are production code, including its backend call.
struct WebHarness : Harness {
  ui::TextInputClient client;
  ui::InputMethod ime;
  views::Textfield address;
  WebHarness() {
    keyboard.local_open_ = false;
    keyboard.input_method_ = &ime;
    keyboard.address_ = &address;
    keyboard.session_ = "bound-host-session";
    ime.client = &client;
  }
  content::PenTextInputConstraint& State() { return keyboard.contents_.constraint.value(); }
  void Down(int id = 1) { Touch(EventType::kTouchPressed, id); }
  void Up(int id = 1) {
    base::TimeTicks::now += 10;
    Touch(EventType::kTouchReleased, id);
  }
  void Settle() {
    base::TimeTicks::now += 80;
    keyboard.TryOpen();
  }
  void Routed(bool hit = false) {
    State().pointer_time_us = keyboard.activation_event_time_us_;
    State().pointer_hit = hit;
  }
};

void RetainedFocusOutsideDoesNotOpen() {
  WebHarness h;
  h.Down(); h.Routed(); h.Up(); h.Settle();
  CHECK(h.keyboard.local_opens == 0 && h.keyboard.system_opens == 0);
  CHECK(h.keyboard.id_.empty());
  CHECK(h.keyboard.activation_ != h.keyboard.consumed_activation_);
}

void DirectAndRepeatTapOpen() {
  for (const bool system : {false, true}) {
    WebHarness h;
    if (system) base::CommandLine::ForCurrentProcess()->backend = "system";
    h.Down(); h.Routed(true);
    h.keyboard.TryOpen();  // A hit cannot bypass the DOWN-only gate.
    CHECK(h.keyboard.local_opens == 0 && h.keyboard.system_opens == 0);
    h.Up(); h.Settle();
    CHECK(h.keyboard.local_opens == (system ? 0 : 1));
    CHECK(h.keyboard.system_opens == (system ? 1 : 0));
    CHECK(h.keyboard.web_node_id_ == h.State().node_id);
    CHECK(h.keyboard.frame_ == h.State().frame);
    h.keyboard.TryOpen();
    CHECK(h.keyboard.local_opens + h.keyboard.system_opens == 1);
    // Dismissal does not blur the input. A new native hit can reopen it.
    h.keyboard.id_.clear();
    h.Down(); h.Routed(true); h.Up(); h.Settle();
    CHECK(h.keyboard.local_opens + h.keyboard.system_opens == 2);
  }
}

void WrapperAndAsyncFocusOpen() {
  for (const int phase : {0, 1, 2}) {
    WebHarness h;
    h.Down(); h.Routed();
    if (phase == 0) h.State().focus_time_us = base::TimeTicks::now * 1000;
    h.Up();
    if (phase == 1) h.State().focus_time_us = base::TimeTicks::now * 1000;
    h.Settle();
    if (phase == 2) {
      CHECK(h.keyboard.local_opens == 0);
      base::TimeTicks::now += 300;
      h.State().focus_time_us = base::TimeTicks::now * 1000;
      h.keyboard.TryOpen();  // Real text-input notification retries TryOpen.
    }
    CHECK(h.keyboard.local_opens == 1);
  }
}

void AdjustedGestureTapAndDelayedState() {
  WebHarness h;
  h.Down(); h.Up();
  base::TimeTicks::now += 80;
  h.keyboard.activation_timer_.Fire();
  CHECK(!h.keyboard.local_opens && h.keyboard.activation_timer_.running);
  h.State().pointer_time_us = h.keyboard.activation_release_us_;
  h.State().focus_time_us = h.keyboard.activation_event_time_us_ + 1;
  base::TimeTicks::now += 180;
  h.keyboard.activation_timer_.Fire();
  CHECK(h.keyboard.local_opens == 1);
  h.keyboard.TryOpen();
  CHECK(h.keyboard.local_opens == 1);
}

void DockedRetargetWaitsForEvidence() {
  for (bool arrives:{false,true}) for (bool iframe:{false,true}) {
    WebHarness h;
    auto& k=h.keyboard;
    k.phone_=true;
    h.Down();h.Routed(true);h.Up();
    base::TimeTicks::now+=80;k.activation_timer_.Fire();
    CHECK(k.local_opens==1);
    k.local_open_=true; // OpenLocal is a Views/IME effect sink in this fixture.
    const auto previous=k.web_node_id_;
    h.Down();
    if (iframe) ++k.contents_.frame.id;
    h.State().frame=k.contents_.frame.id;
    ++h.State().node_id;h.State().pointer_hit=false;
    k.SchedulePhoneFocusCheck();
    h.Up();
    base::TimeTicks::now+=80;k.activation_timer_.Fire();
    CHECK(k.activation_timer_.running && !k.CurrentTarget());
    base::TimeTicks::now+=160;k.phone_focus_timer_.Fire();
    CHECK(k.IsDockedOpen() && k.web_node_id_==previous && k.activation_timer_.running);
    if (arrives) h.Routed(true);
    for (int i=0;i<4 && k.activation_timer_.running;++i) {
      base::TimeTicks::now+=k.activation_timer_.delay_ms;
      k.activation_timer_.Fire();
    }
    if (k.phone_focus_timer_.running) k.phone_focus_timer_.Fire();
    if (arrives) {
      CHECK(k.local_replacements==1 && k.local_opens==2 && k.CurrentTarget() &&
            k.web_node_id_==h.State().node_id);
    } else {
      CHECK(k.local_replacements==0 && !k.IsDockedOpen() && k.id_.empty());
    }
  }
}

void StaleWrongFrameMissingAndUnroutedEvidence() {
  for (int which = 0; which < 6; ++which) {
    WebHarness h;
    h.Down(); h.Routed(true); h.Up();
    if (which == 0) --h.State().pointer_time_us;
    if (which == 1) ++h.State().frame;
    if (which == 2) h.keyboard.contents_.constraint.reset();
    if (which == 3) {
      h.State().pointer_hit = false;
      h.State().focus_time_us = h.keyboard.activation_event_time_us_ - 1;
    }
    if (which == 4) {
      h.State().pointer_time_us = 0;  // Focus after a native-UI tap is insufficient.
      h.State().focus_time_us = base::TimeTicks::now * 1000;
    }
    if (which == 5) {
      h.State().pointer_hit = false;
      h.State().focus_time_us = (base::TimeTicks::now + 1000) * 1000;
    }
    h.Settle();
    CHECK(h.keyboard.local_opens == 0 && h.keyboard.id_.empty());
  }
}

void CancelledDraggedMultitouchAndRetiredCallbacks() {
  for (int which = 0; which < 7; ++which) {
    WebHarness h;
    h.Down(); h.Routed(true);
    if (which == 0) h.Touch(EventType::kTouchCancelled, 1);
    if (which == 1) h.Touch(EventType::kTouchMoved, 1, 0, {30, 20});
    if (which == 2) h.Down(2);
    h.Up();
    if (which == 2) h.Up(2);
    if (which == 3) h.keyboard.OnBlur();
    if (which == 4) {
      content::NavigationHandle navigation;
      h.keyboard.DidStartNavigation(&navigation);
    }
    if (which == 5) h.keyboard.RenderFrameDeleted(&h.keyboard.contents_.frame);
    if (which == 6)
      h.keyboard.PrimaryMainFrameRenderProcessGone(base::TerminationStatus::kGone);
    // A late valid-looking state update cannot revive a consumed activation.
    h.State().focus_time_us = base::TimeTicks::now * 1000;
    h.Settle();
    CHECK(h.keyboard.local_opens == 0 && h.keyboard.id_.empty());
  }
}

void ExpiredNoSessionAndSupersededPress() {
  for (int which = 0; which < 3; ++which) {
    WebHarness h;
    h.Down(); h.Routed(true); h.Up();
    if (which == 0) base::TimeTicks::now += 1501;
    if (which == 1) h.keyboard.session_.clear();
    if (which == 2) {
      base::TimeTicks::now += 100;
      h.Down(); h.Up();  // Old target's metadata belongs to the previous press.
    }
    h.Settle();
    CHECK(h.keyboard.local_opens == 0 && h.keyboard.id_.empty());
  }
}

void SubframeChurnOnlyInvalidatesItsOwnTargets() {
  for (bool deleted : {false, true}) {
    for (bool moved_target : {false, true}) {
      for (bool ancestor : {false, true}) {
        WebHarness h;
        content::RenderFrameHost parent{8};
        h.keyboard.contents_.frame.parent = &parent;
        h.Down();
        h.Routed(true);
        h.Up();
        const int changed = moved_target ? (ancestor ? parent.id : h.State().frame) : 9;
        if (deleted) {
          content::RenderFrameHost discarded{changed};
          h.keyboard.RenderFrameDeleted(&discarded);
        } else {
          content::NavigationHandle navigate{false, false, changed};
          h.keyboard.DidStartNavigation(&navigate);
        }
        h.Settle();
        CHECK(h.keyboard.local_opens == (moved_target ? 0 : 1));
        if (moved_target) {
          h.Down(); h.Routed(true); h.Up(); h.Settle();
          CHECK(h.keyboard.local_opens == 1);  // Fresh press in the new document.
        }
      }
    }
  }
}

void ExcessiveSubframeChurnFailsClosed() {
  WebHarness h;
  h.Down(); h.Routed(true); h.Up();
  for (int node = 20; node < 84; ++node) {
    content::NavigationHandle navigate{false, false, node};
    h.keyboard.DidStartNavigation(&navigate);
  }
  content::NavigationHandle duplicate{false, false, 20};
  h.keyboard.DidStartNavigation(&duplicate);
  CHECK(h.keyboard.activation_ != h.keyboard.consumed_activation_);
  content::NavigationHandle overflow{false, false, 84};
  h.keyboard.DidStartNavigation(&overflow);
  h.Settle();
  CHECK(h.keyboard.local_opens == 0);
  h.Down(); h.Routed(true); h.Up(); h.Settle();
  CHECK(h.keyboard.local_opens == 1);
}

void MouseAndNativeAddressKeepPhysicalGate() {
  for (const bool drag : {false, true}) {
    WebHarness h;
    ui::MouseEvent down(EventType::kMousePressed, 0, 0, {10, 20});
    h.keyboard.OnMouseEvent(&down);
    h.Routed(true);
    if (drag) {
      ui::MouseEvent moved(EventType::kMouseDragged, 0, 0, {30, 20});
      h.keyboard.OnMouseEvent(&moved);
    }
    base::TimeTicks::now += 10;
    ui::MouseEvent up(EventType::kMouseReleased, 0, 0, {10, 20});
    h.keyboard.OnMouseEvent(&up);
    h.Settle();
    CHECK(h.keyboard.local_opens == (drag ? 0 : 1));
  }
  WebHarness address;
  address.ime.client = &address.address;
  address.Down(); address.Up(); address.Settle();
  CHECK(address.keyboard.local_opens == 0);  // Retained address focus, outside tap.
  address.Touch(EventType::kTouchPressed, 2, 0, {500, 20});
  address.Up(2); address.Settle();
  CHECK(address.keyboard.local_opens == 1);  // Native address path needs no web IPC.
  WebHarness editor;
  views::Textfield field;
  editor.ime.client=&field;editor.keyboard.editor_=&field;
  editor.keyboard.web_input_blocked_=true;
  editor.Down();editor.Up();editor.Settle();
  CHECK(editor.keyboard.local_opens==0);  // Unrelated panel action, retained editor focus.
  editor.Touch(EventType::kTouchPressed,2,0,{500,20});editor.Up(2);editor.Settle();
  CHECK(editor.keyboard.local_opens==1 && editor.keyboard.editor_target_);
}

void MenuContactDoesNotReopenEditor() {
  for(bool docked : {false,true}) for(bool cancelled : {false,true}) {
    WebHarness h;
    h.keyboard.local_open_=true;h.keyboard.phone_=docked;
    ui::TouchSelectionMenuRunner::running=true;
    ui::TouchEvent down(EventType::kTouchPressed,5,0,{10,20});
    h.keyboard.OnTouchEvent(&down);
    CHECK(!down.stopped && !h.keyboard.activation_pending_ && h.keyboard.activation_contacts_.empty());
    CHECK(h.keyboard.menu_contacts_.contains(5));
    // Closing the menu during its command must not send this UP through the
    // full-keyboard modal path or turn it into a fresh text-field activation.
    ui::TouchSelectionMenuRunner::running=false;
    ui::TouchEvent up(cancelled?EventType::kTouchCancelled:EventType::kTouchReleased,5,0,{10,20});
    h.keyboard.OnTouchEvent(&up);
    CHECK(!up.stopped && h.keyboard.menu_contacts_.empty());
    h.Settle();CHECK(h.keyboard.local_opens==0);
    h.keyboard.local_open_=false;
    h.Down();h.Routed(true);h.Up();h.Settle();
    CHECK(h.keyboard.local_opens==1);
  }
  WebHarness h;
  ui::TouchSelectionMenuRunner::running=true;
  ui::MouseEvent down(EventType::kMousePressed,0,0,{10,20});
  h.keyboard.OnMouseEvent(&down);
  CHECK(h.keyboard.menu_mouse_contact_ && !h.keyboard.activation_pending_);
  ui::TouchSelectionMenuRunner::running=false;
  ui::MouseEvent up(EventType::kMouseReleased,0,0,{10,20});
  h.keyboard.OnMouseEvent(&up);h.Settle();
  CHECK(!h.keyboard.menu_mouse_contact_ && h.keyboard.local_opens==0);
  WebHarness outside;
  outside.ime.client=&outside.address;
  ui::TouchSelectionMenuRunner::running=true;
  outside.Touch(EventType::kTouchPressed,2,0,{500,20});
  outside.Up(2);outside.Settle();
  CHECK(outside.keyboard.local_opens==1 && outside.keyboard.menu_contacts_.empty());
  ui::TouchSelectionMenuRunner::running=false;
}
void ProtectedEdgeNeverReachesPage() {
  Harness h;
  h.keyboard.phone_=true;h.keyboard.id_="edge-target";
  h.view.edge_ready=true;h.view.handle=true;
  pen::test_edge_inset=21;
  ui::TouchEvent down(EventType::kTouchPressed,21,0,{930,400});
  h.keyboard.OnTouchEvent(&down);
  CHECK(down.stopped && h.view.touches==1);
  ui::TouchEvent move(EventType::kTouchMoved,21,0,{900,400});
  h.keyboard.OnTouchEvent(&move);
  CHECK(move.stopped && h.view.touches==1 && h.view.cancellations>0);
  ui::TouchEvent up(EventType::kTouchReleased,21,0,{900,400});
  h.keyboard.OnTouchEvent(&up);
  CHECK(up.stopped && h.keyboard.activation_contacts_.empty() && !h.view.blocked);
  // A stale compositor region must not reopen an editor or reach the page.
  h.keyboard.local_open_=false;
  const auto activation=h.keyboard.activation_;
  ui::TouchEvent stale(EventType::kTouchPressed,22,0,{930,400});
  h.keyboard.OnTouchEvent(&stale);
  CHECK(stale.stopped && h.keyboard.activation_==activation && h.keyboard.activation_contacts_.empty());
  ui::TouchEvent stale_up(EventType::kTouchReleased,22,0,{930,400});
  h.keyboard.OnTouchEvent(&stale_up);CHECK(stale_up.stopped);
  pen::test_edge_inset=0;
}
}  // namespace fixture

int main() {
  struct Case { const char* name; void (*run)(); };
  const Case cases[] = {
      {"protected-edge-swipe-and-stale-region-never-reach-page",fixture::ProtectedEdgeNeverReachesPage},
      {"stale-terminal-preserves-new-contact", fixture::StaleTerminalPreservesNewContact},
      {"synthetic-cancel-removes-contacts-and-unblocks", [] { fixture::CancelContacts(true); }},
      {"physical-cancel-removes-contacts-and-unblocks", [] { fixture::CancelContacts(false); }},
      {"single-physical-cancel-stops-held", fixture::SinglePhysicalCancelStopsHeld},
      {"multitouch-latches-until-all-up", fixture::MultitouchLatchesUntilAllUp},
      {"blur-clears-contacts-stops-held-and-recovers", fixture::BlurClearsContactsAndStopsHeld},
      {"missing-view-and-nonlocal-blur", fixture::MissingViewAndNonlocalBlur},
      {"nonlocal-synthetic-filtering-and-cancel", fixture::NonlocalSyntheticFilteringAndCancel},
      {"nonlocal-multitouch-movement-and-fresh-tap", fixture::NonlocalMultitouchAndMovement},
      {"retained-focus-outside-tap-does-not-open", fixture::RetainedFocusOutsideDoesNotOpen},
      {"direct-and-repeat-tap-open-local-and-system", fixture::DirectAndRepeatTapOpen},
      {"wrapper-focus-down-up-and-async-open", fixture::WrapperAndAsyncFocusOpen},
      {"adjusted-tap-delayed-state", fixture::AdjustedGestureTapAndDelayedState},
      {"docked-retarget-waits-for-evidence",fixture::DockedRetargetWaitsForEvidence},
      {"stale-wrong-frame-missing-unrouted-evidence", fixture::StaleWrongFrameMissingAndUnroutedEvidence},
      {"cancel-drag-multitouch-nav-frame-blur-retire", fixture::CancelledDraggedMultitouchAndRetiredCallbacks},
      {"expiry-session-and-superseded-press", fixture::ExpiredNoSessionAndSupersededPress},
      {"subframe-churn-only-invalidates-its-own-targets", fixture::SubframeChurnOnlyInvalidatesItsOwnTargets},
      {"excessive-subframe-churn-fails-closed", fixture::ExcessiveSubframeChurnFailsClosed},
      {"mouse-drag-and-native-address-gates", fixture::MouseAndNativeAddressKeepPhysicalGate},
      {"menu-contact-keeps-native-target-and-no-editor-reopen", fixture::MenuContactDoesNotReopenEditor},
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
