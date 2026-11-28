/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_CODE_CACHE_POLICY_H_
#define PEN_CODE_CACHE_POLICY_H_
#include <string_view>
#include "pen-diagnostic-profile.h"

namespace pen {
inline constexpr char kGeneratedCodeCacheProfile[] = "profile-v1";
inline bool GeneratedCodeCacheLaunchAllowed(bool trial, bool diagnostics,
    bool capture, bool input, int timeout, std::string_view work, bool other_experiment) {
  return !trial || (diagnostics && capture && input && timeout >= 15 &&
                   timeout <= 900 && IsIsolatedDiagnosticProfile(work) && !other_experiment);
}
inline bool GeneratedCodeCacheCommandAllowed(bool present, std::string_view value,
    bool diagnostics, bool runtime, std::string_view process) {
  return !present || (value == kGeneratedCodeCacheProfile && diagnostics &&
                      runtime && process.empty());
}
}  // namespace pen
#endif
