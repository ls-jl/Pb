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
#include <algorithm>
#include <cassert>
#include <iostream>
#include <optional>
#include <string>
#include <vector>
#include "base/memory/pen_memory_policy.h"

namespace base {
enum MemoryPressureLevel { MEMORY_PRESSURE_LEVEL_NONE, MEMORY_PRESSURE_LEVEL_MODERATE,
                           MEMORY_PRESSURE_LEVEL_CRITICAL };
struct Duration {
  int64_t ms;
  int64_t InMilliseconds() const { return ms; }
  auto operator<=>(const Duration&) const = default;
};
Duration Seconds(int value) { return {value * 1000}; }
struct TimeTicks {
  int64_t ms = 0;
  static int64_t now;
  static TimeTicks Now() { return {now}; }
  bool is_null() const { return !ms; }
  Duration since_origin() const { return {ms}; }
  Duration operator-(TimeTicks other) const { return {ms - other.ms}; }
};
int64_t TimeTicks::now = 1000;
std::string NumberToString(uint64_t value) { return std::to_string(value); }
uint32_t PersistentHash(const std::string& value) {
  uint32_t hash = 2166136261u;
  for (unsigned char c : value) hash = (hash ^ c) * 16777619;
  return hash;
}
struct MemoryConsumerTraits {};
struct FeatureList { static bool IsEnabled(bool value) { return value; } };
}
namespace features { constexpr bool kPenUnusedUploadMemory = false; }
enum ProcessType { PROCESS_TYPE_RENDERER, PROCESS_TYPE_GPU };
struct ChildProcessId {
  int value;
  bool is_null() const { return !value; }
};
#define LOG(level) if (false) std::cerr
namespace memory_pressure {
class PenMemoryPressureEvaluator {
 public:
  using Sample = std::pair<std::optional<uint64_t>, base::TimeTicks>;
  void OnSample(Sample sample);
  void SetCurrentVote(base::MemoryPressureLevel level) { vote = level; }
  void SendCurrentVote(bool notify) {
    if (notify) events.push_back(std::max(vote, other_vote));
  }
  void Deliver(uint64_t value) { OnSample({value,base::TimeTicks::Now()}); base::TimeTicks::now += 2000; }
  base::pen::PressureTracker state_;
  bool sample_in_flight_ = false;
  unsigned read_failures_ = 0, notifications_ = 0;
  base::TimeTicks last_summary_;
  base::MemoryPressureLevel vote = base::MEMORY_PRESSURE_LEVEL_NONE;
  base::MemoryPressureLevel other_vote = base::MEMORY_PRESSURE_LEVEL_NONE;
  std::vector<base::MemoryPressureLevel> events;
};
PRODUCTION_PRESSURE_SAMPLE
}
int main() {
  using namespace base;
  memory_pressure::PenMemoryPressureEvaluator evaluator;
  evaluator.Deliver(63*1024);
  for (int i=0;i<20;++i) evaluator.Deliver(63*1024);
  assert(evaluator.events.size()==1 && evaluator.events.back()==MEMORY_PRESSURE_LEVEL_CRITICAL);
  for (int i=0;i<6;++i) evaluator.Deliver(300*1024);
  assert(evaluator.events.size()==2 && evaluator.events.back()==MEMORY_PRESSURE_LEVEL_NONE);
  evaluator.Deliver(300*1024);
  assert(evaluator.events.size()==2);
  evaluator.Deliver(63*1024);
  assert(evaluator.events.size()==3 && evaluator.events.back()==MEMORY_PRESSURE_LEVEL_CRITICAL);
  evaluator.other_vote=MEMORY_PRESSURE_LEVEL_MODERATE;
  for (int i=0;i<6;++i) evaluator.Deliver(300*1024);
  assert(evaluator.vote==MEMORY_PRESSURE_LEVEL_NONE);
  assert(evaluator.events.back()==MEMORY_PRESSURE_LEVEL_MODERATE);
  const auto count=evaluator.events.size();
  evaluator.OnSample({std::nullopt,TimeTicks::Now()});
  assert(evaluator.events.size()==count);
  auto eligible = PRODUCTION_CACHE_FILTER;
  for (const char* name : {"MemoryCache","Resource","FontGlobalContext",
                           "SkiaGraphics","MemoryReclaimerPressureListener"}) {
    const auto id=PersistentHash(name);
    assert(eligible(true,id,{},PROCESS_TYPE_RENDERER,ChildProcessId{1}));
    assert(!eligible(false,id,{},PROCESS_TYPE_RENDERER,ChildProcessId{1}));
    assert(!eligible(true,id,{},PROCESS_TYPE_GPU,ChildProcessId{1}));
  }
  assert(!eligible(true,PersistentHash("V8"),{},PROCESS_TYPE_RENDERER,ChildProcessId{1}));
  assert(!eligible(true,PersistentHash("Unknown"),{},PROCESS_TYPE_RENDERER,ChildProcessId{1}));
  std::cout << "Production pressure recovery, rearm, other voter and cache ownership passed\n";
}
