/* SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative */
#ifndef PEN_DIAGNOSTIC_PROFILE_H_
#define PEN_DIAGNOSTIC_PROFILE_H_
#include <string_view>

namespace pen {
inline bool IsIsolatedDiagnosticProfile(std::string_view work) {
  const auto slash = work.find_last_of('/');
  const auto name = work.substr(slash == work.npos ? 0 : slash + 1);
  constexpr std::string_view prefix = "chromium-lab-";
  return !work.empty() && work.front() == '/' &&
      name.size() > prefix.size() && name.size() <= prefix.size() + 48 &&
      name.substr(0, prefix.size()) == prefix &&
      name.find_first_of("abcdefghijklmnopqrstuvwxyz0123456789", prefix.size()) == prefix.size() &&
      name.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789-", prefix.size()) == name.npos;
}
}  // namespace pen
#endif
