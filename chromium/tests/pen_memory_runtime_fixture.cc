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
// Executes production policy and pressure-attachment code. Chromium platform
// boundaries are fakes; evaluator sampling/hysteresis have separate real tests.
#include "base/memory/pen_memory_policy.h"
#include <cassert>
#include <cstddef>
#include <fstream>
#include <map>
#include <memory>
#include <optional>
#include <sstream>
#include <string>
#include <utility>

#define LOG(level) std::ostringstream()
namespace base {
struct CommandLine {
  std::map<std::string, std::string> switches;
  static CommandLine* ForCurrentProcess() {
    static CommandLine command;
    return &command;
  }
  bool HasSwitch(const char* name) const { return switches.contains(name); }
  std::string GetSwitchValueASCII(const char* name) const {
    auto found = switches.find(name);
    return found == switches.end() ? "" : found->second;
  }
  void AppendSwitchASCII(const char* name, const std::string& value) {
    switches[name] = value;
  }
};
struct FilePath {
  std::string name;
  FilePath AppendASCII(const char* suffix) const { return {name + suffix}; }
};
constexpr int DIR_EXE = 0;
struct PathService {
  static bool Get(int, FilePath* path) { *path = {""}; return true; }
};
bool ReadFileToStringWithMaxSize(FilePath path, std::string* text, std::size_t max) {
  std::ifstream stream(path.name);
  if (!stream) return false;
  text->resize(max + 1);
  stream.read(text->data(), max + 1);
  text->resize(stream.gcount());
  return text->size() <= max;
}
struct Dict {
  const Dict* FindDict(const char*) const { return this; }
  std::optional<bool> FindBool(const char*) const { return true; }
  const std::string* FindString(const char*) const { return &profile; }
  std::string profile = "2-1";
};
constexpr int JSON_PARSE_RFC = 0;
struct JSONReader {
  static std::optional<Dict> ReadDict(const std::string& data, int) {
    if (data == "{\"memory_policy\":{\"accepted\":true,\"compiler_profile\":\"2-1\"}}") return Dict{};
    if (data == "unknown-compiler-profile") return Dict{"unknown"};
    return std::nullopt;
  }
};
struct SystemMemoryInfo {
  struct Bytes {
    uint64_t InBytes() const { return 1024ULL * 1024 * 1024; }
  } total;
};
bool GetSystemMemoryInfo(SystemMemoryInfo*) { return true; }
std::string NumberToString(int number) { return std::to_string(number); }
}  // namespace base
namespace content {
namespace switches {
constexpr char kProcessType[] = "type";
}
PRODUCTION_RUNTIME_POLICY
}  // namespace content

namespace memory_pressure {
struct MemoryPressureVoter {};
struct PenMemoryPressureEvaluator {
  explicit PenMemoryPressureEvaluator(std::unique_ptr<MemoryPressureVoter> voter)
      : voter_(std::move(voter)) { ++live; }
  ~PenMemoryPressureEvaluator() { --live; }
  static inline int live = 0;
  std::unique_ptr<MemoryPressureVoter> voter_;
};
struct MultiSourceMemoryPressureMonitor {
  static inline MultiSourceMemoryPressureMonitor* current = nullptr;
  static MultiSourceMemoryPressureMonitor* Get() { return current; }
  std::unique_ptr<MemoryPressureVoter> CreateVoter() {
    ++voters_created;
    return std::make_unique<MemoryPressureVoter>();
  }
  void SetSystemEvaluator(std::unique_ptr<PenMemoryPressureEvaluator> evaluator) {
    ++attachments;
    evaluator_ = std::move(evaluator);
  }
  int voters_created = 0;
  int attachments = 0;
  std::unique_ptr<PenMemoryPressureEvaluator> evaluator_;
};
}  // namespace memory_pressure
struct BrowserPressureLifecycle {
  bool pressure_active_ = false;
  int Start() {
PRODUCTION_PRESSURE_SETUP
    return 0;
  }
  void Stop() {
PRODUCTION_PRESSURE_TEARDOWN
  }
};

int main() {
  using memory_pressure::MultiSourceMemoryPressureMonitor;
  using memory_pressure::PenMemoryPressureEvaluator;
  auto& command = *base::CommandLine::ForCurrentProcess();
  std::ofstream("runtime-manifest.json") << std::string(2 * 1024 * 1024, ' ');
  const std::string accepted = "{\"memory_policy\":{\"accepted\":true,\"compiler_profile\":\"2-1\"}}";
  for (const auto& file : {accepted, std::string(513, ' '), std::string("broken"), std::string("unknown-compiler-profile")}) {
    std::ofstream("memory-policy.json") << file;
    command.switches = {{"pen-runtime", ""}};
    assert(!content::ConfigurePenRuntimePolicy(command));
    assert(command.GetSwitchValueASCII("pen-memory-policy") == (file == accepted ? "balanced" : "baseline"));
    assert(command.GetSwitchValueASCII("pen-compiler-profile") == (file == accepted ? "2-1" : "4-2"));
  }
  assert(std::remove("memory-policy.json") == 0);
  for (const char* policy : {"", "auto", "baseline", "balanced"}) {
    for (const char* pressure : {"", "on", "off"}) {
      command.switches = {{"pen-runtime", ""}, {"pen-compiler-profile", "2-1"}};
      if (*policy) command.AppendSwitchASCII("pen-memory-policy", policy);
      if (*pressure) command.AppendSwitchASCII("pen-pressure-policy", pressure);
      assert(!content::ConfigurePenRuntimePolicy(command));
      const bool balanced = std::string(policy) == "balanced";
      const bool enabled = std::string(pressure) != "off";
      assert(command.GetSwitchValueASCII("pen-memory-policy") ==
             (balanced ? "balanced" : "baseline"));
      assert(command.GetSwitchValueASCII("pen-pressure-policy") ==
             (enabled ? "on" : "off"));
      assert(command.GetSwitchValueASCII("pen-compiler-profile") ==
             (balanced ? "2-1" : "4-2"));
      assert(command.GetSwitchValueASCII("js-flags") ==
             (balanced ? " --concurrent-turbofan-max-threads=2 --concurrent-maglev-max-threads=1"
                       : " --concurrent-turbofan-max-threads=4 --concurrent-maglev-max-threads=2"));

      MultiSourceMemoryPressureMonitor monitor;
      MultiSourceMemoryPressureMonitor::current = &monitor;
      BrowserPressureLifecycle lifecycle;
      assert(lifecycle.Start() == 0);
      assert(lifecycle.pressure_active_ == enabled);
      assert(monitor.voters_created == (enabled ? 1 : 0));
      assert(monitor.attachments == (enabled ? 1 : 0));
      assert(PenMemoryPressureEvaluator::live == (enabled ? 1 : 0));
      lifecycle.Stop();
      assert(!lifecycle.pressure_active_);
      assert(!monitor.evaluator_);
      assert(PenMemoryPressureEvaluator::live == 0);
      lifecycle.Stop();
      assert(monitor.attachments == (enabled ? 2 : 0));

      MultiSourceMemoryPressureMonitor::current = nullptr;
      BrowserPressureLifecycle no_monitor;
      assert(no_monitor.Start() == (enabled ? 2 : 0));
      assert(!no_monitor.pressure_active_);
      no_monitor.Stop();
    }
  }
  command.switches = {{"pen-runtime", ""}};
  assert(!content::ConfigurePenRuntimePolicy(command));
  assert(command.GetSwitchValueASCII("pen-memory-policy") == "baseline");
  assert(command.GetSwitchValueASCII("pen-pressure-policy") == "on");
  assert(command.GetSwitchValueASCII("pen-compiler-profile") == "4-2");
  for (const char* policy : {"auto", "baseline", "balanced"}) {
    for (const char* pressure : {"", "invalid"}) {
      command.switches = {{"pen-runtime", ""}, {"pen-memory-policy", policy},
                          {"pen-pressure-policy", pressure}};
      assert(content::ConfigurePenRuntimePolicy(command) == 2);
    }
  }
  command.switches.clear();
  assert(!content::ConfigurePenRuntimePolicy(command));
  assert(!command.HasSwitch("pen-pressure-policy"));
  command.switches = {{"pen-runtime", ""}, {"type", "renderer"}};
  assert(!content::ConfigurePenRuntimePolicy(command));
  assert(!command.HasSwitch("pen-pressure-policy"));

  // Off must not remove a system evaluator owned by a different source.
  command.switches = {{"pen-runtime", ""}, {"pen-pressure-policy", "off"}};
  assert(!content::ConfigurePenRuntimePolicy(command));
  MultiSourceMemoryPressureMonitor monitor;
  MultiSourceMemoryPressureMonitor::current = &monitor;
  monitor.SetSystemEvaluator(std::make_unique<PenMemoryPressureEvaluator>(monitor.CreateVoter()));
  auto* other = monitor.evaluator_.get();
  BrowserPressureLifecycle disabled;
  assert(disabled.Start() == 0);
  disabled.Stop();
  assert(monitor.evaluator_.get() == other);
  assert(monitor.voters_created == 1);
  assert(monitor.attachments == 1);
  MultiSourceMemoryPressureMonitor::current = nullptr;
}
