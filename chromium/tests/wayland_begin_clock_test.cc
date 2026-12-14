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
// Actual Chromium class/methods are emitted by the runner. Only platform
// clocks, timers, weak callbacks and the compositor boundary are substitutes.
#include <algorithm>
#include <cassert>
#include <compare>
#include <cstdint>
#include <functional>
#include <iostream>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>

struct Log { template<class T> Log& operator<<(const T&) { return *this; } };
static Log Check(bool value) { assert(value);return {}; }
#define DCHECK(value) Check(bool(value))
#define DVLOG(...) Log()
#define TRACE_EVENT0(...) ((void)0)
#define TRACE_EVENT1(category,name,key,value) ((void)(value))
#define FROM_HERE 0
template<class T> using raw_ptr=T*;

namespace base {
struct TimeDelta {
  int64_t us=0;
  constexpr bool is_zero() const { return !us; }
  constexpr double InMillisecondsF() const { return us/1000.; }
  constexpr auto operator<=>(const TimeDelta&) const=default;
  constexpr TimeDelta operator*(int n) const { return {us*n}; }
  constexpr TimeDelta operator+(TimeDelta n) const { return {us+n.us}; }
  constexpr TimeDelta operator%(TimeDelta n) const { assert(n.us>0);return {us%n.us}; }
  constexpr TimeDelta& operator+=(TimeDelta n) { us+=n.us;return *this; }
};
constexpr TimeDelta Microseconds(int64_t us) { return {us}; }
static int64_t now_us;
struct TimeTicks {
  int64_t us=0;
  static TimeTicks Now() { return {now_us}; }
  constexpr bool is_null() const { return !us; }
  constexpr auto operator<=>(const TimeTicks&) const=default;
  constexpr TimeTicks operator+(TimeDelta n) const { return {us+n.us}; }
  constexpr TimeTicks operator-(TimeDelta n) const { return {us-n.us}; }
  constexpr TimeDelta operator-(TimeTicks n) const { return {us-n.us}; }
#include "snap_method.inc"
};
template<class Signature> class OnceCallback;
template<class... Args> class OnceCallback<void(Args...)> {
  std::function<void(Args...)> callback;
 public:
  template<class F> OnceCallback(F f):callback(std::move(f)) {}
  OnceCallback(OnceCallback&&)=default;
  OnceCallback& operator=(OnceCallback&&)=default;
  OnceCallback(const OnceCallback&)=delete;
  void Run(Args... args)&& { auto f=std::move(callback);assert(f);f(std::forward<Args>(args)...); }
};
template<class T> struct WeakPtr { T* pointer;std::weak_ptr<int> alive; };
template<class T> struct WeakPtrFactory {
  T* pointer;std::shared_ptr<int> alive=std::make_shared<int>(0);
  explicit WeakPtrFactory(T* p):pointer(p) {}
  WeakPtr<T> GetWeakPtr() { return {pointer,alive}; }
};
template<class C,class... Args>
OnceCallback<void(Args...)> BindOnce(void(C::*method)(Args...),WeakPtr<C> pointer) {
  return OnceCallback<void(Args...)>([method,pointer](Args... args) {
    if(!pointer.alive.expired()) (pointer.pointer->*method)(std::forward<Args>(args)...);
  });
}
class CheckedObserver { public:virtual ~CheckedObserver()=default; };
struct TimerState {
  bool active=false;unsigned generation=0;
  std::optional<OnceCallback<void()>> callback;
};
struct Event { int64_t due;unsigned serial,generation;std::weak_ptr<TimerState> state; };
static std::vector<Event> events;
static unsigned next_event;
class OneShotTimer {
  std::shared_ptr<TimerState> state=std::make_shared<TimerState>();
 public:
  ~OneShotTimer() { Stop(); }
  void Stop() { state->active=false;++state->generation;state->callback.reset(); }
  bool IsRunning() const { return state->active; }
  void Start(int,TimeDelta delay,OnceCallback<void()> callback) {
    assert(delay.us>0);Stop();state->active=true;state->callback.emplace(std::move(callback));
    events.push_back({now_us+delay.us,++next_event,state->generation,state});
  }
};
static void AdvanceTo(int64_t target) {
  assert(target>=now_us);unsigned fired=0;
  while(!events.empty()) {
    auto item=std::min_element(events.begin(),events.end(),[](const Event& a,const Event& b) {
      return std::pair(a.due,a.serial)<std::pair(b.due,b.serial);
    });
    if(item->due>target)break;
    Event event=*item;events.erase(item);
    auto state=event.state.lock();
    if(!state || !state->active || state->generation!=event.generation)continue;
    assert(event.due>=now_us && ++fired<10000);now_us=event.due;
    auto callback=std::move(*state->callback);state->callback.reset();state->active=false;
    std::move(callback).Run();
  }
  now_us=target;
}
static void Reset(int64_t value) {
  for(const auto& event:events) { auto state=event.state.lock();assert(!state || !state->active); }
  events.clear();now_us=value;
}
}

namespace gfx {
struct PresentationFeedback {
  base::TimeTicks timestamp; base::TimeDelta interval;bool failure=false;
  bool failed() const { return failure; }
};
}
namespace ui {
class BeginFrameSourceExtension {
 public:
  struct Delegate {
    virtual ~Delegate()=default;
    virtual void OnBeginFrame(base::TimeTicks,base::TimeTicks,base::TimeDelta,base::OnceCallback<void(bool)>)=0;
  };
  virtual ~BeginFrameSourceExtension()=default;
  virtual void SetDelegate(Delegate*)=0;
  virtual void SetNeedsBeginFrame(bool)=0;
  virtual void SetPreferredInterval(base::TimeDelta)=0;
};
class PlatformWindow { public:BeginFrameSourceExtension* extension=nullptr; };
class WaylandFrameTimingObserver;
class WaylandFrameManager;
}
#include "clock_class.inc"
namespace ui {
class WaylandFrameManager {
 public:
  WaylandFrameTimingObserver* observer=nullptr;
  unsigned requested=0;
  void AddFrameTimingObserver(WaylandFrameTimingObserver* p) { assert(!observer);observer=p; }
  void RemoveFrameTimingObserver(WaylandFrameTimingObserver* p) { assert(observer==p);observer=nullptr; }
  void RequestFrameCallback() { ++requested; }
};
static void SetBeginFrameSourceExtension(PlatformWindow* w,BeginFrameSourceExtension* p) { assert(w);w->extension=p; }
}
#include "clock_methods.inc"

namespace viz {
struct FrameId {
  uint64_t source_id=0,sequence_number=0;
  bool IsNextInSequenceTo(FrameId other) const { return source_id==other.source_id && sequence_number==other.sequence_number+1; }
};
struct BeginFrameArgs {
  static constexpr uint64_t kManualSourceId=0;
  FrameId frame_id; base::TimeTicks frame_time;
  bool IsValid() const { return frame_id.source_id!=0; }
  std::string ToString() const { return "boundary args"; }
};
struct BeginFrameObserver {
  BeginFrameArgs last;
  const BeginFrameArgs& LastUsedBeginFrameArgs() { return last; }
};
#include "continuity_method.inc"
}
struct Delegate:ui::BeginFrameSourceExtension::Delegate {
  unsigned emitted=0,accepted=0,dropped=0;
  base::TimeTicks last_time;
  viz::BeginFrameObserver observer;
  std::optional<base::OnceCallback<void(bool)>> pending;
  void OnBeginFrame(base::TimeTicks time,base::TimeTicks deadline,base::TimeDelta interval,
                    base::OnceCallback<void(bool)> ack) override {
    assert(time<=base::TimeTicks::Now() && deadline-time==interval);
    viz::BeginFrameArgs args{{1,++emitted},time};
    if(!viz::CheckBeginFrameContinuity(&observer,args)) { ++dropped;return; }
    assert(!pending);observer.last=args;last_time=time;++accepted;pending.emplace(std::move(ack));
  }
  void Ack(bool damage=true) { assert(pending);auto callback=std::move(*pending);pending.reset();std::move(callback).Run(damage); }
};
struct Fixture {
  ui::PlatformWindow window;
  ui::WaylandFrameManager manager;
  Delegate delegate;
  std::unique_ptr<ui::BeginFrameSourceWayland> source;
  explicit Fixture(int64_t start) {
    base::Reset(start);source=std::make_unique<ui::BeginFrameSourceWayland>(&window,&manager);
    source->SetDelegate(&delegate);
  }
  ~Fixture() { source.reset();assert(!window.extension && !manager.observer); }
  void Feedback(int64_t phase,int64_t interval=16666) { source->OnPresentationFeedback({{phase},{interval},false}); }
};
static void Reproduce(bool fixed,bool callback_first=true) {
  Fixture f(52583628493);f.Feedback(52583622707);f.source->SetNeedsBeginFrame(true);
  assert(f.delegate.emitted==1 && f.delegate.last_time.us==52583622707);
  base::AdvanceTo(52583637909);
  if(callback_first) { f.source->OnFrameCallback(base::TimeTicks::Now());f.delegate.Ack(); }
  else { f.delegate.Ack();f.source->OnFrameCallback(base::TimeTicks::Now()); }
  if(!fixed) {
    assert(f.delegate.dropped==1 && f.delegate.accepted==1 && !f.delegate.pending);
    base::AdvanceTo(52583690000);f.source->OnFrameCallback(base::TimeTicks::Now());
    assert(f.delegate.emitted==2);return;
  }
  assert(f.delegate.dropped==0); // Original class fails this real continuity gate.
  assert(f.delegate.emitted==1 && !f.delegate.pending);
  base::AdvanceTo(52583639373);assert(f.delegate.emitted==1);
  base::AdvanceTo(52583639374);
  assert(f.delegate.emitted==2 && f.delegate.accepted==2 && f.delegate.last_time.us==52583639373);
}
static void Lifecycle() {
  Fixture f(1000000);f.Feedback(1000000);f.source->SetNeedsBeginFrame(true);
  f.source->OnFrameCallback(base::TimeTicks::Now());f.delegate.Ack();
  assert(f.delegate.emitted==1);
  f.source->SetNeedsBeginFrame(false);base::AdvanceTo(1030000);assert(f.delegate.emitted==1);
  f.source->SetNeedsBeginFrame(true);assert(f.delegate.emitted==2);
  f.source->OnFrameCallback(base::TimeTicks::Now());f.delegate.Ack();
  f.source->SetDelegate(nullptr);base::AdvanceTo(1050000);assert(f.delegate.emitted==2);
  f.source->SetNeedsBeginFrame(false);f.source->SetDelegate(&f.delegate);f.source->SetNeedsBeginFrame(true);
  assert(f.delegate.emitted==3);
  f.source.reset();f.delegate.Ack();base::AdvanceTo(1100000);
  assert(f.delegate.emitted==3);
}
static void IntervalsAndBackpressure() {
  Fixture f(2000000);f.Feedback(2000000);f.source->SetNeedsBeginFrame(true);
  for(int i=0;i<8;++i) {
    base::AdvanceTo(base::now_us+3000);f.source->OnFrameCallback(base::TimeTicks::Now());
    f.source->SetPreferredInterval(base::Microseconds(i%2?16666:5000));
    f.delegate.Ack();
    base::AdvanceTo(base::now_us+20000);
    assert(f.delegate.pending && !f.delegate.dropped);
    unsigned emitted=f.delegate.emitted;
    f.source->OnFrameCallback(base::TimeTicks::Now());f.source->OnFrameCallback(base::TimeTicks::Now());
    assert(f.delegate.emitted==emitted); // Never clear a live in-flight frame.
  }
}
static void NoPresentationAndFallback() {
  Fixture f(3000000);f.source->SetNeedsBeginFrame(true);
  f.source->OnFrameCallback(base::TimeTicks::Now());f.delegate.Ack();
  assert(f.delegate.emitted==1);base::AdvanceTo(3016667);assert(f.delegate.emitted==2);
  f.delegate.Ack(false);assert(f.manager.requested==1);
  base::AdvanceTo(3050000);assert(f.delegate.emitted==3 && !f.delegate.dropped);
}
static void PresentationPhaseChange() {
  Fixture f(52583628493);f.Feedback(52583622707);f.source->SetNeedsBeginFrame(true);
  base::AdvanceTo(52583637909);f.Feedback(52583622706);
  f.source->OnFrameCallback(base::TimeTicks::Now());f.delegate.Ack();
  assert(f.delegate.emitted==1 && !f.delegate.dropped);
  base::AdvanceTo(52583639373);
  assert(f.delegate.emitted==2 && f.delegate.last_time.us==52583639372);
  // Failed feedback must not move the presentation phase or interval.
  f.source->OnPresentationFeedback({{52583639373},{5000},true});
  f.source->OnFrameCallback(base::TimeTicks::Now());f.delegate.Ack();
  base::AdvanceTo(52583656039);
  assert(f.delegate.emitted==3 && f.delegate.last_time.us==52583656038 && !f.delegate.dropped);
}
int main(int argc,char** argv) {
  assert(argc==2);std::string mode=argv[1];
  if(mode=="control") { Reproduce(false);std::cout<<"{\"duplicate_dropped_ack_stall_reproduced\":true}\n";return 0; }
  assert(mode=="fixed");Reproduce(true);Reproduce(true,false);Lifecycle();IntervalsAndBackpressure();NoPresentationAndFallback();PresentationPhaseChange();
  std::cout<<"{\"actual_source_cases\":6,\"duplicate_slot_delayed\":true,\"no_future_timestamps\":true,\"inflight_preserved\":true,\"native_boundaries_mocked\":true}\n";
}
