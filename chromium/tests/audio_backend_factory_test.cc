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
// Compile the complete pinned factory source, mocking only external boundaries.
#include <cassert>
#include <iostream>
#include <map>
#include <memory>
#include <string>
#include <utility>
#include <cstdlib>

#ifdef PEN_FIRMWARE_ALSA_TEST
struct Dl_info { const char* dli_fname; };
std::string provider_name;
int binding_checks = 0;
int snd_pcm_open() { return 0; }
int dladdr(void*, Dl_info* provider) {
  ++binding_checks;
  if (provider_name == "missing") return 0;
  provider->dli_fname = provider_name == "null" ? nullptr :
      provider_name == "firmware" ? "/usr/lib/libasound.so.2" : "/runtime/lib/libasound.so.2";
  return 1;
}
#endif

#define BUILDFLAG(flag) flag

struct TestLog {
  explicit TestLog(const char* severity) : fatal(std::string(severity) == "FATAL") {}
  ~TestLog() {
    if (fatal) { std::cerr << "firmware-binding-fatal\n"; std::abort(); }
  }
  bool fatal;
  template <typename T>
  TestLog& operator<<(const T&) { return *this; }
};
#define LOG(severity) TestLog(#severity)

struct pa_threaded_mainloop {};
struct pa_context {};

namespace base {
class CommandLine {
 public:
  static CommandLine* ForCurrentProcess() {
    static CommandLine command;
    return &command;
  }
  bool HasSwitch(const std::string& name) const {
    return switches.contains(name);
  }
  std::string GetSwitchValueASCII(const std::string& name) const {
    auto found = switches.find(name);
    return found == switches.end() ? std::string() : found->second;
  }
  std::map<std::string, std::string> switches;
};
}  // namespace base

namespace media {
namespace switches {
constexpr char kDisableAudioOutput[] = "disable-audio-output";
constexpr char kUseCras[] = "use-cras";
}  // namespace switches

struct AudioThread {
  inline static int live = 0;
  AudioThread() { ++live; }
  ~AudioThread() { --live; }
};
struct AudioLogFactory {};

class AudioManager {
 public:
  explicit AudioManager(std::unique_ptr<AudioThread> thread)
      : thread_(std::move(thread)) { assert(thread_); }
  virtual ~AudioManager() = default;
  virtual std::string GetName() const = 0;

 private:
  std::unique_ptr<AudioThread> thread_;
};

class FakeAudioManager final : public AudioManager {
 public:
  FakeAudioManager(std::unique_ptr<AudioThread> thread, AudioLogFactory*)
      : AudioManager(std::move(thread)) {}
  std::string GetName() const final { return "Fake"; }
};

#if defined(USE_ALSA)
class AudioManagerAlsa final : public AudioManager {
 public:
  AudioManagerAlsa(std::unique_ptr<AudioThread> thread, AudioLogFactory*)
      : AudioManager(std::move(thread)) {}
  std::string GetName() const final { return "ALSA"; }
};
#endif

#if BUILDFLAG(USE_CRAS)
class AudioManagerCras final : public AudioManager {
 public:
  AudioManagerCras(std::unique_ptr<AudioThread> thread, AudioLogFactory*)
      : AudioManager(std::move(thread)) {}
  std::string GetName() const final { return "CRAS"; }
};
#endif

#if defined(USE_PULSEAUDIO)
namespace pulse {
int calls = 0;
bool succeeds = false;
pa_threaded_mainloop mainloop;
pa_context context;
bool InitPulse(pa_threaded_mainloop** loop, pa_context** ctx) {
  ++calls;
  if (succeeds) {
    *loop = &mainloop;
    *ctx = &context;
  }
  return succeeds;
}
}  // namespace pulse

class AudioManagerPulse final : public AudioManager {
 public:
  AudioManagerPulse(std::unique_ptr<AudioThread> thread, AudioLogFactory*,
                    pa_threaded_mainloop* loop, pa_context* context)
      : AudioManager(std::move(thread)) {
    assert(loop == &pulse::mainloop && context == &pulse::context);
  }
  std::string GetName() const final { return "Pulse"; }
};
#endif
}  // namespace media

// Includes the original or patched translation unit without rewriting its body.
#include "audio_manager_linux_under_test.cc"

int main(int argc, char** argv) {
#ifdef PEN_FIRMWARE_ALSA_TEST
  if (argc == 3 && std::string(argv[1]) == "firmware") {
    provider_name = argv[2];
    base::CommandLine::ForCurrentProcess()->switches = {
        {"pen-runtime", ""}, {"utility-sub-type", "audio.mojom.AudioService"},
        {"alsa-output-device", "default"}, {"pen-audio-library", "firmware"}};
    auto manager = media::CreateAudioManager(std::make_unique<media::AudioThread>(), nullptr);
    assert(binding_checks == 1 && manager && manager->GetName() == "ALSA");
    return 0;
  }
#endif
  assert(argc == 2);
  const bool fixed = std::string(argv[1]) == "fixed";
  assert(fixed || std::string(argv[1]) == "control");
  int cases = 0;
  int pulse_calls = 0;
  int profile_cases = 0;
  int disabled_cases = 0;
  for (bool runtime : {false, true}) {
    for (const std::string utility : {"<absent>", "audio.mojom.AudioService",
                                      "network.mojom.NetworkService"}) {
      for (const std::string device : {"<absent>", "", "default", "hw:0,0",
                                       "pulse"}) {
        for (const std::string mixer : {"<absent>", "single", "upstream"}) {
          for (bool pulse_ok : {false, true}) {
            for (bool disabled : {false, true}) {
              for (bool cras : {false, true}) {
                auto& flags = base::CommandLine::ForCurrentProcess()->switches;
                flags.clear();
                if (runtime) flags["pen-runtime"] = "";
                if (utility != "<absent>") flags["utility-sub-type"] = utility;
                if (device != "<absent>") flags["alsa-output-device"] = device;
                if (mixer != "<absent>") flags["pen-audio-mixer"] = mixer;
                if (disabled) flags["disable-audio-output"] = "";
                if (cras) flags["use-cras"] = "";

                // Independent oracle; backend selection executes upstream code.
                bool explicit_alsa = false;
#if PEN_AUDIO_BACKEND_POLICY && defined(USE_ALSA)
                explicit_alsa = fixed && runtime &&
                    utility == "audio.mojom.AudioService" && device == "default";
#endif
                bool use_cras = false;
#if BUILDFLAG(USE_CRAS)
                use_cras = cras;
#endif
                bool try_pulse = false;
#if defined(USE_PULSEAUDIO)
                try_pulse = !disabled && !use_cras && !explicit_alsa;
                media::pulse::calls = 0;
                media::pulse::succeeds = pulse_ok;
#else
                (void)pulse_ok;
#endif
                std::string expected = "Fake";
#if defined(USE_ALSA)
                expected = "ALSA";
#endif
                if (try_pulse && pulse_ok) expected = "Pulse";
                if (explicit_alsa) expected = "ALSA";
                if (use_cras) expected = "CRAS";
                if (disabled) expected = "Fake";

                assert(media::AudioThread::live == 0);
                auto manager = media::CreateAudioManager(
                    std::make_unique<media::AudioThread>(), nullptr);
                assert(manager && manager->GetName() == expected);
                assert(media::AudioThread::live == 1);
#if defined(USE_PULSEAUDIO)
                assert(media::pulse::calls == (try_pulse ? 1 : 0));
                pulse_calls += media::pulse::calls;
#endif
                manager.reset();
                assert(media::AudioThread::live == 0);
                profile_cases += explicit_alsa && !disabled && !use_cras;
                disabled_cases += disabled;
                ++cases;
              }
            }
          }
        }
      }
    }
  }
  assert(cases == 720 && disabled_cases == 360);
  std::cout << "Actual Linux factory: cases=" << cases
            << " disabled_precedence=" << disabled_cases
            << " native_alsa=" << profile_cases << " pulse_calls=" << pulse_calls
            << " mode=" << argv[1] << "; external_boundaries_mocked=true\n";
}
