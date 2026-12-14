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
#ifndef PEN_BROWSER_KEYBOARD_SESSION_H_
#define PEN_BROWSER_KEYBOARD_SESSION_H_
#include <string>
#include <string_view>

namespace pen {
inline bool ValidKeyboardHostSession(std::string_view session) {
  return session.size() == 32 && session.find_first_not_of("0123456789abcdef") == std::string_view::npos;
}
inline std::string ResolveKeyboardSession(std::string_view supplied, bool required,
                                         const std::string& standalone) {
  if (required || !supplied.empty())
    return ValidKeyboardHostSession(supplied) ? std::string(supplied) : std::string();
  return standalone;
}
inline bool KeyboardReplySessionMatches(std::string_view expected, std::string_view supplied) {
  return !expected.empty() && expected == supplied;
}
}  // namespace pen
#endif
