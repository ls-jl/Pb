// Test the header used by the actual Browser/Renderer, not a copied model.
#include "base/memory/pen_memory_policy.h"
#include <cassert>

int main() {
  using namespace base::pen;
  constexpr uint64_t mib = 1024 * 1024;
  assert(ResolveMemoryPolicy("auto", 1024*mib, false) == MemoryPolicy::kBaseline);
  assert(ResolveMemoryPolicy("auto", 1024*mib, true) == MemoryPolicy::kBalanced);
  assert(ResolveMemoryPolicy("auto", 1536*mib, true) == MemoryPolicy::kBalanced);
  assert(ResolveMemoryPolicy("auto", 1536*mib+1, true) == MemoryPolicy::kBaseline);
  assert(ResolveMemoryPolicy("auto", 0, true) == MemoryPolicy::kBaseline);
  assert(ResolveMemoryPolicy("balanced", 2048*mib, false) == MemoryPolicy::kBalanced);
  assert(ResolveMemoryPolicy("baseline", 1024*mib, true) == MemoryPolicy::kBaseline);
  assert(!ResolveMemoryPolicy("unknown", 1024*mib, true));
  assert(ParseCompilerBudget("2-1")->turbofan == 2);
  assert(ParseCompilerBudget("1-1")->maglev == 1);
  assert(!ParseCompilerBudget("0-0"));
  assert(ResolveCompilerBudget("2-1", MemoryPolicy::kBaseline, "1-1")->turbofan == 4);
  assert(ResolveCompilerBudget("auto", MemoryPolicy::kBalanced, "2-1")->turbofan == 2);
  assert(ResolveCompilerBudget("1-1", MemoryPolicy::kBalanced, "4-2")->maglev == 1);
  assert(!ResolveCompilerBudget("unknown", MemoryPolicy::kBaseline, "4-2"));
  CompressionBudget budget;
  assert(budget.TryAcquire());
  assert(!budget.TryAcquire());
  budget.Release();
  assert(budget.TryAcquire());
  budget.Release();
  assert(!budget.occupied());
  PressureTracker pressure;
  assert(!pressure.Update(192*1024,0));
  assert(!pressure.Update(191*1024,2000));
  assert(pressure.Update(191*1024,4000));
  assert(pressure.level()==PressureLevel::kWarning);
  assert(!pressure.Update(95*1024,6000));
  assert(pressure.Update(95*1024,8000));
  for(int64_t now=10000;now<30000;now+=2000)
    assert(!pressure.Update(63*1024,now));
  assert(!pressure.Update(std::nullopt,30000));
  assert(pressure.level()==PressureLevel::kCritical);
  for(int64_t now=32000;now<42000;now+=2000)
    assert(!pressure.Update(300*1024,now));
  assert(pressure.Update(300*1024,42000));
  assert(pressure.level()==PressureLevel::kNone);
  assert(pressure.Update(0,44000));
  assert(!pressure.Update(300*1024,46000));
  assert(!pressure.Update(300*1024,60000)); // A stalled sampler is not 10s of recovery.
  assert(pressure.level()==PressureLevel::kCritical);
}
