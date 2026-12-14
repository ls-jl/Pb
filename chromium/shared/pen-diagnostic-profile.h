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
