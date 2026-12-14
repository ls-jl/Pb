// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include <cassert>
#include <cstdint>
#include <iostream>
#include <map>
#include <string>
#include <string_view>

namespace base {
std::string NumberToString(uint64_t value) { return std::to_string(value); }
namespace trace_event {
struct TracedValue {
  std::map<std::string, int> integers;
  std::map<std::string, std::string> strings;
  void SetInteger(const char* key, int value) { integers[key] = value; }
  void SetString(const char* key, std::string_view value) { strings[key] = value; }
  void SetDouble(const char*, double) {}
  void SetBoolean(const char*, bool) {}
};
}
}

namespace viz {
struct Interval {
  double InMicrosecondsF() const { return 16666; }
};
struct Tick {
  Interval since_origin() const { return {}; }
};
struct Origin {
  std::string ToString() const { return "mock boundary"; }
};
struct BeginFrameArgs {
  struct { uint64_t source_id = 0, sequence_number = 0; } frame_id;
  int type = 0, frames_throttled_since_last = 0;
  Tick frame_time, deadline;
  Interval interval, unthrottled_interval;
  bool on_critical_path = false, animate_only = false;
  void* possible_deadlines = nullptr;
  Origin created_from;
  static const char* TypeToString(int) { return "NORMAL"; }
  void AsValueInto(base::trace_event::TracedValue*) const;
};
#include "identity_method.inc"
}

int main(int argc, char** argv) {
  assert(argc == 2);
  const bool original = std::string(argv[1]) == "original";
  viz::BeginFrameArgs args;
  args.frame_id.source_id = uint64_t{1} << 32;
  args.frame_id.sequence_number = 17;
  base::trace_event::TracedValue value;
  args.AsValueInto(&value);
  // This reproduces the actual Y07 control trace's 4294967296 -> 0 loss.
  assert(value.integers.at("source_id") == 0);
  if (original) {
    assert(!value.strings.count("source_id64"));
    std::cout << "{\"legacy_truncation_reproduced\":true}\n";
    return 0;
  }
  for (uint64_t id : {uint64_t{0}, uint64_t{1}, uint64_t{1} << 32,
                     (uint64_t{1} << 63) + 3, UINT64_MAX}) {
    args.frame_id.source_id = id;
    args.frame_id.sequence_number = id ? id : 1;
    base::trace_event::TracedValue traced;
    args.AsValueInto(&traced);
    assert(traced.strings.count("source_id64"));
    assert(traced.strings.at("source_id64") == std::to_string(id));
    assert(traced.strings.at("sequence_number64") ==
           std::to_string(args.frame_id.sequence_number));
    assert(traced.integers.at("source_id") == static_cast<int>(id));
  }
  std::cout << "{\"exact_u64_cases\":5,\"legacy_fields_preserved\":true,"
               "\"actual_method_body\":true,\"traced_value_boundary_mocked\":true}\n";
}
