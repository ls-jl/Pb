/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_CODE_CACHE_POLICY_H_
#define PEN_CODE_CACHE_POLICY_H_
#include <string_view>

namespace pen {
inline constexpr char kGeneratedCodeCacheProfile[] = "profile-v1";
inline bool GeneratedCodeCacheLaunchAllowed(bool trial, bool diagnostics,
    bool capture, bool input, int timeout, std::string_view work, bool other_experiment) {
  const auto slash = work.find_last_of('/');
  const auto name = work.substr(slash == work.npos ? 0 : slash + 1);
  constexpr std::string_view prefix = "chromium-lab-";
  const bool isolated = !work.empty() && work.front() == '/' &&
      name.size() > prefix.size() && name.size() <= prefix.size() + 48 &&
      name.substr(0, prefix.size()) == prefix &&
      name.find_first_of("abcdefghijklmnopqrstuvwxyz0123456789", prefix.size()) == prefix.size() &&
      name.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789-", prefix.size()) == name.npos;
  return !trial || (diagnostics && capture && input && timeout >= 15 &&
                   timeout <= 900 && isolated && !other_experiment);
}
inline bool GeneratedCodeCacheCommandAllowed(bool present, std::string_view value,
    bool diagnostics, bool runtime, std::string_view process) {
  return !present || (value == kGeneratedCodeCacheProfile && diagnostics &&
                      runtime && process.empty());
}
}  // namespace pen
#endif
