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
// Chromium/Wayland API boundaries only; the listener and clock bodies are real.
#include <algorithm>
#include <array>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <vector>

static int64_t now_us;
static bool pen_runtime, valid_clock = true, on_frame;
namespace base {
struct TimeDelta { int64_t us; int64_t InMicroseconds() const { return us; } };
inline TimeDelta Microseconds(int64_t us) { return {us}; }
class TimeTicks {
 public:
  enum class Clock { LINUX_CLOCK_MONOTONIC, OTHER };
  static TimeTicks Now() { TimeTicks t; t.us_ = now_us; return t; }
  static Clock GetClock() { return valid_clock ? Clock::LINUX_CLOCK_MONOTONIC : Clock::OTHER; }
  TimeDelta since_origin() const { return {us_}; }
  TimeTicks operator+(TimeDelta delta) const { TimeTicks t; t.us_ = us_ + delta.us; return t; }
 private:
  int64_t us_ = 0;
};
class CommandLine {
 public:
  static CommandLine* ForCurrentProcess() { static CommandLine value; return &value; }
  bool HasSwitch(const char* name) const { assert(std::string(name) == "pen-runtime"); return pen_runtime; }
};
}
template<class T> using raw_ptr = T*;
#define DCHECK(value) assert(value)
#define NOTIMPLEMENTED_LOG_ONCE() ((void)0)
struct NullLog { template<class T> NullLog& operator<<(const T&) { return *this; } };
#define LOG(severity) NullLog()
using wl_fixed_t = int32_t;
static double wl_fixed_to_double(wl_fixed_t n) { return n / 256.0; }
namespace gfx { struct PointF { PointF(double a, double b) : x(a), y(b) {} double x, y; }; }
namespace ui { using PointerId = int32_t; class WaylandWindow {}; }
struct wl_surface { ui::WaylandWindow* window; };
struct wl_touch_listener;
struct wl_touch { const wl_touch_listener* listener = nullptr; void* data = nullptr; };
struct wl_touch_listener {
  void (*down)(void*, wl_touch*, uint32_t, uint32_t, wl_surface*, int32_t, wl_fixed_t, wl_fixed_t);
  void (*up)(void*, wl_touch*, uint32_t, uint32_t, int32_t);
  void (*motion)(void*, wl_touch*, uint32_t, int32_t, wl_fixed_t, wl_fixed_t);
  void (*frame)(void*, wl_touch*);
  void (*cancel)(void*, wl_touch*);
  void (*shape)(void*, wl_touch*, int32_t, wl_fixed_t, wl_fixed_t);
  void (*orientation)(void*, wl_touch*, int32_t, wl_fixed_t);
};
static void wl_touch_add_listener(wl_touch* touch, const wl_touch_listener* listener, void* data) {
  assert(touch && !touch->listener); touch->listener = listener; touch->data = data;
}
namespace wl {
template<class T> class Object {
 public:
  explicit Object(T* value) : value_(value) {} T* get() const { return value_; }
  uint32_t id() const { return 1; }
 private: T* value_;
};
enum class EventDispatchPolicy { kOnFrame, kImmediate };
enum class SerialType { kTouchPress };
static ui::WaylandWindow* RootWindowFromWlSurface(wl_surface* surface) { return surface->window; }
static base::TimeTicks EventMillisecondsToTimeTicks(uint32_t) { return base::TimeTicks::Now(); }
}
namespace ui {
static bool IsDispatchTouchEventsOnFrameEventEnabled() { return on_frame; }
struct SerialTracker { void UpdateSerial(wl::SerialType, uint32_t) {} };
class WaylandConnection { public: SerialTracker& serial_tracker() { return tracker; } SerialTracker tracker; };
}

/* ACTUAL_CLOCK_HEADER */
/* ACTUAL_TOUCH_HEADER */
/* ACTUAL_TOUCH_SOURCE */

struct Delegate : ui::WaylandTouch::Delegate {
  ui::WaylandWindow* window;
  std::map<int, bool> held;
  std::vector<int64_t> times;
  unsigned down = 0, move = 0, up = 0, cancels = 0;
  explicit Delegate(ui::WaylandWindow* w) : window(w) {}
  void Record(base::TimeTicks time) { times.push_back(time.since_origin().InMicroseconds()); }
  void OnTouchPressEvent(ui::WaylandWindow* w, const gfx::PointF&, base::TimeTicks time,
                        ui::PointerId id, wl::EventDispatchPolicy policy) override {
    assert(w == window && !held.count(id)); assert((policy == wl::EventDispatchPolicy::kOnFrame) == on_frame);
    held[id] = true; ++down; Record(time);
  }
  void OnTouchReleaseEvent(base::TimeTicks time, ui::PointerId id,
                          wl::EventDispatchPolicy, bool synthetic) override {
    assert(!synthetic && held.erase(id) == 1); ++up; Record(time);
  }
  void OnTouchMotionEvent(const gfx::PointF&, base::TimeTicks time, ui::PointerId id,
                         wl::EventDispatchPolicy, bool synthetic) override {
    assert(!synthetic && held.count(id)); ++move; Record(time);
  }
  void OnTouchCancelEvent() override { ++cancels; held.clear(); }
  void OnTouchFrame() override {}
  void OnTouchFocusChanged(ui::WaylandWindow*) override {}
  std::vector<ui::PointerId> GetActiveTouchPointIds() override {
    std::vector<ui::PointerId> ids; for(auto item : held) ids.push_back(item.first); return ids;
  }
  const ui::WaylandWindow* GetTouchTarget(ui::PointerId id) const override {
    return held.count(id) ? window : nullptr;
  }
};
struct Fixture {
  wl_touch raw;
  ui::WaylandConnection connection;
  ui::WaylandWindow window;
  wl_surface surface{&window};
  Delegate d{&window};
  std::unique_ptr<ui::WaylandTouch> touch;
  explicit Fixture(bool pen = true) {
    pen_runtime = pen; valid_clock = true; on_frame = false;
    touch = std::make_unique<ui::WaylandTouch>(&raw, &connection, &d);
  }
  void Down(uint32_t ms, int id = 1, wl_surface* target = nullptr) {
    raw.listener->down(raw.data, &raw, 1, ms, target ? target : &surface, id, 256, 512);
  }
  void Move(uint32_t ms, int id = 1) { raw.listener->motion(raw.data, &raw, ms, id, 512, 768); }
  void Up(uint32_t ms, int id = 1) { raw.listener->up(raw.data, &raw, 2, ms, id); }
  void Cancel() { raw.listener->cancel(raw.data, &raw); }
};

int main() {
  { Fixture f; now_us = 1200000; f.Down(1000);
    assert(f.d.times.size() == 1 && f.d.times[0] == 1000000);
    now_us = 1300000; f.Move(1010); now_us = 1400000; f.Up(1020);
    assert((f.d.times == std::vector<int64_t>{1000000, 1010000, 1020000}));
  }
  { Fixture f(false); now_us = 2000000; f.Down(10); now_us = 2100000; f.Move(11);
    now_us = 2200000; f.Up(12);
    assert((f.d.times == std::vector<int64_t>{2000000, 2100000, 2200000}));
  }
  { Fixture f; on_frame = true; now_us = (static_cast<int64_t>(UINT32_MAX) + 5) * 1000;
    f.Down(UINT32_MAX - 2); f.Move(1); f.Up(2);
    assert(f.d.times[0] == (static_cast<int64_t>(UINT32_MAX) - 2) * 1000);
    assert(f.d.times[1] == (static_cast<int64_t>(UINT32_MAX) + 2) * 1000);
    assert(f.d.times[2] == (static_cast<int64_t>(UINT32_MAX) + 3) * 1000);
  }
  { Fixture f; now_us = (static_cast<int64_t>(UINT32_MAX) + 3) * 1000;
    f.Down(0); f.Up(1); assert(f.d.down == 1 && f.d.up == 1);
  }
  for(unsigned fault = 0; fault < 5; ++fault) {
    Fixture f; now_us = 20000000;
    if(fault == 0) f.Down(20001); // Future timestamp, not an old wrap.
    if(fault == 1) f.Down(1); // More than ten seconds old.
    if(fault == 2) { valid_clock = false; f.Down(19900); valid_clock = true; }
    if(fault == 3) { f.surface.window = nullptr; f.Down(19900); f.surface.window = &f.window; }
    if(fault == 4) { // Real null-surface listener call.
      f.raw.listener->down(f.raw.data, &f.raw, 1, 19900, nullptr, 1, 0, 0);
    }
    assert(!f.d.down && f.d.cancels == 1); f.Move(19910); f.Up(19920);
    assert(!f.d.move && !f.d.up); now_us += 100000; f.Down(20050, 2); f.Up(20060, 2);
    assert(f.d.down == 1 && f.d.up == 1);
  }
  { Fixture f; now_us = 30000000; f.Down(29900); f.Down(29900, 2);
    f.Move(29800); assert(f.d.cancels == 1 && f.d.held.empty());
    f.Down(29910, 3); f.Up(29920); f.Up(29920, 2); f.Up(29920, 3);
    assert(f.d.down == 2 && !f.d.up); f.Down(29930, 4); f.Up(29940, 4);
    assert(f.d.down == 3 && f.d.up == 1);
  }
  { Fixture f; now_us = 32000000; f.Down(31900); f.d.held.clear();
    f.Up(31910); assert(f.d.cancels == 1 && !f.d.up);
    f.Down(31920, 2); f.Up(31930, 2); assert(f.d.up == 1);
  }
  { Fixture f; now_us = 40000000; f.Down(39900); now_us = 39000000; f.Move(38900);
    assert(f.d.cancels == 1); f.Up(39910); now_us = 41000000;
    f.Down(40900, 2); f.Up(40910, 2); assert(f.d.up == 1);
  }
  { Fixture f; now_us = 50000000;
    for(int id = 1; id <= 10; ++id) f.Down(49900, id);
    f.Down(49900, 11); assert(f.d.down == 10 && f.d.cancels == 1);
    for(int id = 1; id <= 11; ++id) f.Up(49910, id);
    f.Down(49920, 12); assert(f.d.down == 10);
    f.Cancel(); f.Down(49930, 13); f.Up(49940, 13); assert(f.d.down == 11 && f.d.up == 1);
  }
  for(unsigned fault = 0; fault < 2; ++fault) {
    Fixture f; now_us = 60000000; f.Down(59900);
    if(fault) f.Move(59910, 9); else f.Down(59910);
    assert(f.d.cancels == 1); f.Up(59920); f.Down(59930, 2); assert(f.d.down == 1);
    f.Cancel(); f.Down(59940, 3); f.Up(59950, 3); assert(f.d.up == 1);
  }
  for(int64_t epoch : {INT64_C(100000), INT64_C(4294967300), INT64_C(8589934600)}) {
    for(int age = 0; age <= 10000; age += 13) {
      ui::PenTouchClock clock; int64_t now = epoch * 1000 + 999;
      auto value = clock.Event(ui::PenTouchClock::Phase::kDown, 1,
                              static_cast<uint32_t>(epoch - age), now, true);
      assert(value.accepted && !value.cancel && value.time_us == (epoch - age) * 1000);
    }
  }
  { ui::PenTouchClock clock;
    auto value = clock.Event(ui::PenTouchClock::Phase::kDown, 1, 1, 10001999, true);
    assert(value.accepted && value.time_us == 1000);
  }
  { ui::PenTouchClock clock;
    auto value = clock.Event(ui::PenTouchClock::Phase::kDown, 1, 1, 10002000, true);
    assert(!value.accepted && value.cancel);
  }
  { ui::PenTouchClock clock;
    auto value = clock.Event(ui::PenTouchClock::Phase::kDown, 1, 0, 0, true);
    assert(!value.accepted && value.cancel);
  }
  std::cout << "Actual touch listener and clock: source timing, wraps, isolation, quarantine and recovery passed\n";
}
