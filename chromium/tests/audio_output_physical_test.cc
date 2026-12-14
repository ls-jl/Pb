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
// Execute the actual upstream resampler methods with instrumented device IO.
#include <cassert>
#include <cstdlib>
#include <iostream>
#include <map>
#include <memory>
#include <sstream>
#include <string>
#include "../platform/audio/pen_audio_backend_policy.h"

#define BUILDFLAG(flag) 0
#define DCHECK(value) assert(value)
#define NOTREACHED() std::abort()
#define LOG(level) std::ostringstream()
#define DLOG(level) std::ostringstream()
#define TRACE_EVENT0(category, name) ((void)0)

namespace base {
struct CommandLine {
  std::map<std::string, std::string> switches;
  static CommandLine* ForCurrentProcess() { static CommandLine value; return &value; }
  bool HasSwitch(const std::string& name) const { return switches.contains(name); }
  std::string GetSwitchValueASCII(const std::string& name) const {
    auto it = switches.find(name); return it == switches.end() ? "" : it->second;
  }
};
template<class T> void UmaHistogramEnumeration(const char*, T) {}
inline void UmaHistogramBoolean(const char*, bool) {}
}
namespace media {
struct AudioParameters {
  enum Format { AUDIO_PCM_LOW_LATENCY, AUDIO_PCM_LINEAR, AUDIO_FAKE };
  Format value = AUDIO_PCM_LOW_LATENCY;
  bool offload = false;
  Format format() const { return value; }
  void set_format(Format format) { value = format; }
  bool RequireOffload() const { return offload; }
  bool Equals(const AudioParameters& other) const {
    return value == other.value && offload == other.offload;
  }
};
struct Driver {
  bool available = false, fake_available = true;
  int physical_attempts = 0, fake_attempts = 0;
};
struct Dispatcher {
  Driver* driver;
  AudioParameters params;
  unsigned proxies = 0;
  bool OpenStream() {
    bool available;
    if (params.format() == AudioParameters::AUDIO_FAKE) {
      ++driver->fake_attempts; available = driver->fake_available;
    } else { ++driver->physical_attempts; available = driver->available; }
    if (available) ++proxies;
    return available;
  }
  bool HasOutputProxies() const { return proxies != 0; }
};
struct Runner { bool BelongsToCurrentThread() const { return true; } };
struct Manager {
  Runner runner;
  std::string name = "ALSA";
  Runner* GetTaskRunner() { return &runner; }
  const std::string& GetName() const { return name; }
};
class AudioOutputResampler {
 public:
  bool OpenStream();
  void Reinitialize();
  Manager* audio_manager() { return &manager; }
  std::unique_ptr<Dispatcher> MakeDispatcher(const std::string&, AudioParameters params) {
    assert(callbacks_.empty()); return std::make_unique<Dispatcher>(Dispatcher{&driver, params});
  }
  Driver driver;
  Manager manager;
  std::string device_id_ = "default";
  AudioParameters original_output_params_, output_params_, input_params_;
  std::unique_ptr<Dispatcher> dispatcher_;
  std::map<int, int> callbacks_;
};
#include "audio_output_physical.inc"
}

int main() {
  using namespace media;
  unsigned cases = 0;
  for (unsigned mask = 0; mask < 8; ++mask) {
    auto& switches = base::CommandLine::ForCurrentProcess()->switches;
    switches.clear();
    if (mask & 1) switches["pen-runtime"] = "";
    switches["utility-sub-type"] = mask & 2 ? "audio.mojom.AudioService" : "network.mojom.NetworkService";
    switches["alsa-output-device"] = mask & 4 ? "default" : "hw:0,0";
    const bool strict = EXPECT_NATIVE_GUARD && mask == 7;
    AudioOutputResampler failed;
    assert(failed.OpenStream() == !strict);
    if (strict) {
      assert(!failed.dispatcher_ && failed.driver.fake_attempts == 0);
      assert(failed.output_params_.format() == AudioParameters::AUDIO_PCM_LOW_LATENCY);
    } else {
      assert(failed.driver.fake_attempts == 1);
      assert(failed.output_params_.format() == AudioParameters::AUDIO_FAKE);
    }
    failed.driver.available = true;
    assert(failed.OpenStream());
    assert(failed.output_params_.format() == (strict ? AudioParameters::AUDIO_PCM_LOW_LATENCY : AudioParameters::AUDIO_FAKE));
    assert(failed.driver.physical_attempts == (strict ? 2 : 1));
    cases += 2;

    AudioOutputResampler active;
    active.driver.available = true;
    assert(active.OpenStream());
    auto* retained = active.dispatcher_.get();
    active.callbacks_[1] = 1;
    active.driver.available = false;
    assert(!active.OpenStream());
    assert(active.dispatcher_.get() == retained && active.callbacks_.size() == 1);
    assert(active.driver.fake_attempts == 0);
    active.driver.available = true;
    assert(active.OpenStream() && active.dispatcher_.get() == retained);
    cases += 3;

    AudioOutputResampler explicit_fake;
    explicit_fake.original_output_params_.set_format(AudioParameters::AUDIO_FAKE);
    explicit_fake.output_params_ = explicit_fake.original_output_params_;
    assert(explicit_fake.OpenStream() && explicit_fake.driver.physical_attempts == 0);
    ++cases;
  }
  for (const auto* backend : {"PulseAudio", "CRAS"}) {
    auto& switches = base::CommandLine::ForCurrentProcess()->switches;
    switches = {{"pen-runtime", ""}, {"utility-sub-type", "audio.mojom.AudioService"},
                {"alsa-output-device", "default"}};
    AudioOutputResampler non_alsa;
    non_alsa.manager.name = backend;
    assert(non_alsa.OpenStream());
    assert(non_alsa.output_params_.format() == AudioParameters::AUDIO_FAKE);
    ++cases;
  }
  std::cout << "Actual resampler " << (EXPECT_NATIVE_GUARD ? "patched" : "control")
            << ": " << cases << " physical/fake/reopen/live-proxy cases passed\n";
}
