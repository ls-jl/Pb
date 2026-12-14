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
// Actual event-source cancel method; only event/connection APIs are boundaries.
#include <cassert>
#include <cstdint>
#include <deque>
#include <iostream>
#include <map>
#include <memory>
#include <string>

static bool pen_runtime;
namespace base {
struct TimeTicks { static TimeTicks Now() { return {}; } };
class CommandLine {
 public:
  static CommandLine* ForCurrentProcess() { static CommandLine value; return &value; }
  bool HasSwitch(const char* name) const { assert(std::string(name) == "pen-runtime"); return pen_runtime; }
};
}
struct Point {};
namespace gfx { using PointF = Point; }
enum class EventType { kTouchCancelled };
enum class EventPointerType { kTouch };
using PointerId = int;
struct PointerDetails { PointerDetails(EventPointerType, int value) : id(value) {} int id; };
struct TouchEvent { TouchEvent(EventType, Point, Point, base::TimeTicks, PointerDetails d) : id(d.id) {} int id; };
struct Connection { bool dragging = false; bool IsDragInProgress() const { return dragging; } };
struct TouchPoint { int window = 1; };
class WaylandEventSource {
 public:
  void OnTouchCancelEvent();
  void SetTouchTargetAndDispatchTouchEvent(TouchEvent* event) { assert(touch_points_.count(event->id)); ++cancelled; }
  void HandleTouchFocusChange(int window, bool focused) { assert(window == 1 && !focused); ++unfocused; }
  void FlushFrames() { for(int id : touch_frames_) if(touch_points_.count(id)) ++replayed; touch_frames_.clear(); }
  Connection* connection_ = nullptr;
  std::map<int, std::unique_ptr<TouchPoint>> touch_points_;
  std::deque<int> touch_frames_;
  unsigned cancelled = 0, unfocused = 0, replayed = 0;
};

/* ACTUAL_CANCEL_METHOD */

int main() {
  for(bool pen : {true, false}) for(bool dragging : {false, true}) {
    pen_runtime = pen; Connection connection{dragging}; WaylandEventSource source; source.connection_ = &connection;
    source.touch_points_[1] = std::make_unique<TouchPoint>(); source.touch_frames_.push_back(1);
    source.OnTouchCancelEvent();
    if(pen) {
      assert(source.touch_frames_.empty() && source.touch_points_.empty());
      assert(source.cancelled == 1 && source.unfocused == 1);
      source.touch_points_[1] = std::make_unique<TouchPoint>();
      source.FlushFrames(); assert(source.replayed == 0);
    } else if(dragging) {
      assert(source.touch_points_.size() == 1 && source.touch_frames_.size() == 1 && !source.cancelled);
    } else {
      assert(source.touch_points_.empty() && source.touch_frames_.size() == 1 && source.cancelled == 1);
    }
  }
  std::cout << "Actual cancel: Pen pending-frame purge/drag cancellation and unrelated Wayland behavior passed\n";
}
