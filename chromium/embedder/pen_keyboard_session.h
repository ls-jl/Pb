// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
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
