// Actual production method bodies are inserted by test_input_queue_trace.py.
#include <cassert>
#include <cstdint>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>

namespace base {
struct TimeDelta {
  int64_t us = 0;
  int64_t InMicroseconds() const { return us; }
};
struct TimeTicks {
  int64_t us = 0;
  TimeDelta since_origin() const { return {us}; }
};
}
namespace cc {
struct EventMetrics {
  struct TraceId {
    int64_t id;
    int64_t value() const { return id; }
  };
  enum class DispatchStage { kArrivedInRendererCompositor };
  std::optional<TraceId> id;
  base::TimeTicks arrived{120};
  std::optional<TraceId> trace_id() const { return id; }
  base::TimeTicks GetDispatchStageTimestamp(DispatchStage) const { return arrived; }
};
}
struct WebGestureEvent {
  enum class Type { kGestureScrollUpdate, kGestureScrollEnd };
};
static bool tracing = false;
static std::vector<std::map<std::string, std::string>> records;
static std::string text(const char* value) { return value; }
template <typename T> static std::string text(T value) { return std::to_string(value); }
static void fields(std::map<std::string, std::string>&) {}
template <typename T, typename... Rest>
static void fields(std::map<std::string, std::string>& row,
                   const char* key, T value, Rest... rest) {
  row[key] = text(value);
  fields(row, rest...);
}
template <typename... Args>
static void record(const char* category, const char* name, Args... args) {
  assert(std::string(category) == "input.scrolling");
  assert(std::string(name) == "Pen.InputQueueDecision");
  std::map<std::string, std::string> row;
  fields(row, args...);
  records.push_back(std::move(row));
}
#define TRACE_EVENT_CATEGORY_GROUP_ENABLED(category, enabled) (*(enabled) = tracing)
#define TRACE_EVENT_INSTANT(...) record(__VA_ARGS__)

struct Queue {
  bool is_empty = false;
  bool ready = true;
  mutable int reads = 0;
  cc::EventMetrics metric;
  bool has_metric = true;
  WebGestureEvent::Type type = WebGestureEvent::Type::kGestureScrollUpdate;
  bool empty() const { ++reads; return is_empty; }
  size_t size() const { return is_empty ? 0 : 3; }
  const cc::EventMetrics* FirstMetrics() const { ++reads; return has_metric ? &metric : nullptr; }
  base::TimeTicks PeekTimestamp() const { ++reads; return {100}; }
  WebGestureEvent::Type PeekType() const { return type; }
  bool IsNextEventReady(base::TimeTicks sample) const { return ready && sample.us >= 100; }
};
struct Handler {
  bool aligned = false;
  bool CurrentScrollNeedsFrameAlignment() const { return aligned; }
};
struct Clock {
  mutable int reads = 0;
  base::TimeTicks NowTicks() const { ++reads; return {300}; }
};
struct FrameArgs {
  struct Id { uint64_t source_id = 7, sequence_number = 42; } frame_id;
  int type = 2;
  base::TimeTicks frame_time{150};
  base::TimeDelta interval{16667};
};
class InputHandlerProxy {
 public:
  std::unique_ptr<Queue> compositor_event_queue_ = std::make_unique<Queue>();
  Handler handler;
  Handler* input_handler_ = &handler;
  Clock clock;
  const Clock* tick_clock_ = &clock;
  uint32_t scroll_begin_main_thread_hit_test_reasons_ = 0;
  int scroll_event_dispatch_mode_ = 3;
  FrameArgs current_begin_frame_args_;
  void TraceQueuedInputDecision(const char*, bool) const;
  bool HasQueuedEventsReadyForDispatch(bool, base::TimeTicks) const;
};

/* ACTUAL_TRACE_METHOD */
/* ACTUAL_READINESS_METHOD */

int main() {
  InputHandlerProxy proxy;
  uint64_t fingerprint = 0;
  for (int enabled = 0; enabled != 2; ++enabled) {
    tracing = enabled;
    for (unsigned mask = 0; mask != 128; ++mask) {
      auto& queue = *proxy.compositor_event_queue_;
      queue.is_empty = mask & 1;
      proxy.scroll_begin_main_thread_hit_test_reasons_ = (mask & 2) ? 4 : 0;
      proxy.handler.aligned = mask & 4;
      queue.ready = mask & 8;
      queue.type = (mask & 16) ? WebGestureEvent::Type::kGestureScrollEnd : WebGestureEvent::Type::kGestureScrollUpdate;
      const bool aligned = mask & 32;
      const base::TimeTicks sample{(mask & 64) ? 200 : 50};
      const bool result = proxy.HasQueuedEventsReadyForDispatch(aligned, sample);
      const bool expected = !queue.is_empty && !proxy.scroll_begin_main_thread_hit_test_reasons_ &&
          (!(queue.type == WebGestureEvent::Type::kGestureScrollUpdate && proxy.handler.aligned) || aligned) &&
          queue.ready && sample.us >= 100;
      assert(result == expected);
      fingerprint = fingerprint * 33 + result;
      assert(queue.ready == bool(mask & 8));
    }
  }
#ifdef PEN_CANDIDATE
  auto& queue = *proxy.compositor_event_queue_;
  queue.is_empty = false;
  tracing = false;
  records.clear();
  queue.reads = 0;
  proxy.clock.reads = 0;
  proxy.TraceQueuedInputDecision("dispatch", false);
  assert(records.empty() && !queue.reads && !proxy.clock.reads);
  tracing = true;
  queue.is_empty = true;
  proxy.TraceQueuedInputDecision("dispatch", true);
  assert(records.empty() && !proxy.clock.reads);
  queue.is_empty = false;
  queue.has_metric = false;
  proxy.TraceQueuedInputDecision("waiting_main_hit_test", false);
  assert(records.back().at("has_trace_id") == "0");
  assert(records.back().at("arrived_us") == "0");
  assert(records.back().at("trace_id") == "0");
  queue.has_metric = true;
  queue.metric.id = cc::EventMetrics::TraceId{0};
  proxy.TraceQueuedInputDecision("missed_after_deadline", true);
  const auto& row = records.back();
  assert(row.at("reason") == "missed_after_deadline");
  assert(row.at("has_trace_id") == "1" && row.at("trace_id") == "0");
  assert(row.at("generated_us") == "100" && row.at("arrived_us") == "120");
  assert(row.at("observed_us") == "300" && row.at("queue_size") == "3");
  assert(row.at("frame_source") == "7" && row.at("frame_sequence") == "42");
  assert(row.at("frame_type") == "2" && row.at("frame_us") == "150");
  assert(row.at("interval_us") == "16667" && row.at("frame_aligned") == "1");
  assert(proxy.clock.reads == 2);
#endif
  std::cout << fingerprint << '\n';
}
