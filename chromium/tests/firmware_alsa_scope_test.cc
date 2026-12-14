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
#include <cassert>
#include <iostream>
#include <map>
#include <optional>
#include <string>

#define BUILDFLAG(flag) flag
#define IS_LINUX 1
namespace base {
using EnvironmentMap = std::map<std::string, std::string>;
struct CommandLine {
  static CommandLine* ForCurrentProcess() { static CommandLine browser; return &browser; }
  std::map<std::string, std::string> switches;
  bool HasSwitch(const std::string& name) const { return switches.contains(name); }
  std::string GetSwitchValueASCII(const std::string& name) const {
    auto found = switches.find(name);
    return found == switches.end() ? std::string() : found->second;
  }
};
}
namespace sandbox {
namespace mojom {
enum class Sandbox { kNoSandbox, kNetwork, kAudio, kOnDeviceModelExecution,
  kSpeechRecognition, kShapeDetection, kOnDeviceTranslation, kPrintBackend, kScreenAI, kUtility };
}
namespace policy {
bool IsUnsandboxedSandboxType(mojom::Sandbox value) { return value == mojom::Sandbox::kNoSandbox; }
}
}
namespace content {
struct ZygoteCommunication {};
ZygoteCommunication generic, unsandboxed, explicit_zygote;
ZygoteCommunication* GetUnsandboxedZygote() { return &unsandboxed; }
ZygoteCommunication* GetGenericZygote() { return &generic; }
struct UtilitySandboxedProcessLauncherDelegate {
  base::EnvironmentMap env_;
  base::CommandLine cmd_line_;
  std::optional<ZygoteCommunication*> zygote_;
  sandbox::mojom::Sandbox sandbox_type_ = sandbox::mojom::Sandbox::kAudio;
  base::EnvironmentMap GetEnvironment();
  ZygoteCommunication* GetZygote();
};
#include "firmware_alsa_scope.inc"
}
int main() {
  using content::UtilitySandboxedProcessLauncherDelegate;
  int cases = 0;
  for (unsigned mask = 0; mask < 32; ++mask) {
    UtilitySandboxedProcessLauncherDelegate delegate;
    auto& flags = base::CommandLine::ForCurrentProcess()->switches;
    flags.clear();
    if (mask & 1) flags["pen-runtime"] = "";
    flags["type"] = mask & 2 ? "utility" : "renderer";
    flags["utility-sub-type"] = mask & 4 ? "audio.mojom.AudioService" : "network.mojom.NetworkService";
    flags["alsa-output-device"] = mask & 8 ? "default" : "hw:0,0";
    flags["pen-audio-library"] = mask & 16 ? "firmware" : "bundled";
    // The real delegate is constructed before AppendExtraCommandLineSwitches.
    delegate.cmd_line_.switches = {{"type",flags["type"]},{"utility-sub-type",flags["utility-sub-type"]}};
    delegate.env_ = {{"LD_LIBRARY_PATH", "/runtime/lib"}, {"LD_PRELOAD", "/foreign.so"}, {"LANG", "zh_CN.UTF-8"}};
    const auto original = delegate.env_;
    const auto actual = delegate.GetEnvironment();
    assert(delegate.env_ == original);
    assert(actual.at("LD_LIBRARY_PATH") == "/runtime/lib");
    assert(actual.at("LANG") == "zh_CN.UTF-8");
    assert(actual.at("LD_PRELOAD") == (mask == 31 ? "/usr/lib/libasound.so.2" : "/foreign.so"));
    for (bool explicit_override : {false, true}) {
      delegate.zygote_ = explicit_override ? std::make_optional(&content::explicit_zygote) : std::nullopt;
      auto* expected = mask == 31 ? nullptr : explicit_override ? &content::explicit_zygote : &content::unsandboxed;
      assert(delegate.GetZygote() == expected);
      assert(delegate.sandbox_type_ == sandbox::mojom::Sandbox::kAudio);
      ++cases;
    }
  }
  std::cout << "Actual utility environment/zygote methods: " << cases << " scoped cases passed\n";
}
