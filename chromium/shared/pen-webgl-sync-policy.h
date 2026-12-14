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
#pragma once
#include <string>

namespace pen {
// Reserved until a reproducible dependency test justifies one source-bound
// candidate. A diagnostic name must never silently select baseline behavior.
constexpr bool kWebGLSyncCandidateAvailable = false;
inline bool WebGLSyncExperimentKnown(const std::string& experiment) {
  // Driver-default adds no ANGLE override: legacy drivers still select their
  // normal workaround. The package/supervisor restrict it to the pinned g29 lab.
  return experiment.empty() || experiment == "baseline" || experiment == "driver-default" ||
      (experiment == "candidate" && kWebGLSyncCandidateAvailable);
}

inline bool WebGLSyncTimingAllowed(bool enabled, bool diagnostics, bool capture,
                                  bool input, int timeout, bool cpu, bool startupOverride) {
  return !enabled || (diagnostics && capture && input && timeout >= 15 && timeout <= 900 &&
                      !cpu && !startupOverride);
}

inline bool WebGLSyncExperimentAllowed(const std::string& experiment, bool diagnostics,
                                      bool capture, bool input, int timeout, bool cpu,
                                      bool startupOverride) {
  return WebGLSyncExperimentKnown(experiment) &&
      WebGLSyncTimingAllowed(!experiment.empty(), diagnostics, capture, input,
                            timeout, cpu, startupOverride);
}

inline std::string WebGLSyncFeatures(bool timing, const std::string& experiment) {
  std::string features = experiment == "baseline" ? "webglDrawMemoryBarrier" : "";
  if (timing) features += (features.empty() ? "" : ",") + std::string("penWebglSyncTiming");
  return features;
}

inline bool WebGLSyncEnvironmentAllowed(const std::string& experiment,
                                       const char* enabled, const char* disabled) {
  return experiment != "driver-default" ||
      ((!enabled || !*enabled) && (!disabled || !*disabled));
}

// ANGLE accepts case-insensitive snake/camel names and a trailing wildcard.
// Do not let a broad feature override accidentally enable normal-package timing.
inline bool WebGLSyncTimingRequested(const std::string& features) {
  const std::string target = "penwebglsynctiming";
  size_t start = 0;
  while (start <= features.size()) {
    size_t end = features.find(',', start);
    if (end == std::string::npos) end = features.size();
    std::string token;
    for (size_t i = start; i < end; ++i) {
      unsigned char c = features[i];
      if (c == '_' || c == ' ' || c == '\t') continue;
      token += c >= 'A' && c <= 'Z' ? char(c + ('a' - 'A')) : char(c);
    }
    if (token == target || (!token.empty() && token.back() == '*' &&
        target.compare(0, token.size() - 1, token, 0, token.size() - 1) == 0)) return true;
    if (end == features.size()) break;
    start = end + 1;
  }
  return false;
}

inline bool WebGLSyncTimingCommandAllowed(const std::string& features, bool marker,
                                         bool diagnostics, bool runtime,
                                         const std::string& process,
                                         const std::string& experiment = "") {
  if (!marker && !WebGLSyncTimingRequested(features) && experiment.empty()) return true;
  return diagnostics && runtime && (process.empty() || process == "gpu-process") &&
         WebGLSyncExperimentKnown(experiment) && features == WebGLSyncFeatures(marker, experiment);
}
}  // namespace pen
