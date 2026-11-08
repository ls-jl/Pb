// Executes production policy and pressure-attachment code. Chromium platform
// boundaries are fakes; evaluator sampling/hysteresis have separate real tests.
#include "base/memory/pen_memory_policy.h"
#include <cassert>
#include <cstddef>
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
  FilePath AppendASCII(const char*) const { return {}; }
};
constexpr int DIR_EXE = 0;
struct PathService {
  // An absent acceptance manifest must keep ordinary auto at baseline.
  static bool Get(int, FilePath*) { return false; }
};
bool ReadFileToStringWithMaxSize(FilePath, std::string*, std::size_t) { return false; }
struct Dict {
  const Dict* FindDict(const char*) const { return nullptr; }
  std::optional<bool> FindBool(const char*) const { return std::nullopt; }
  const std::string* FindString(const char*) const { return nullptr; }
};
constexpr int JSON_PARSE_RFC = 0;
struct JSONReader {
  static std::optional<Dict> ReadDict(const std::string&, int) { return std::nullopt; }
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
