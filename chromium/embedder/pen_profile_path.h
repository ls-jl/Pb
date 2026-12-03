// Copyright 2026 Pen Browser contributors
// Use of this source code is governed by the BSD-style license in LICENSE.
#ifndef PEN_BROWSER_PROFILE_PATH_H_
#define PEN_BROWSER_PROFILE_PATH_H_
#include <optional>
#include <string>
#include <string_view>

namespace pen {
// Falcon may join its private path with repeated separators. Normalize only
// that spelling; do not resolve links or accept traversal components.
inline std::optional<std::string> ProfileDirectory(std::string_view path) {
  if (path.empty() || path.front() != '/' || path.find('\0') != path.npos)
    return std::nullopt;
  std::string result;
  while (!path.empty()) {
    const auto end = path.find('/');
    const auto part = path.substr(0, end);
    if (part == "." || part == "..") return std::nullopt;
    if (!part.empty()) { result += '/'; result.append(part); }
    if (end == path.npos) break;
    path.remove_prefix(end + 1);
  }
  if (result.empty()) return std::nullopt;
  return result;
}
}  // namespace pen
#endif
