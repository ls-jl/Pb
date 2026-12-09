// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_ANNOUNCEMENT_MODEL_H_
#define PEN_BROWSER_ANNOUNCEMENT_MODEL_H_
#include <cstddef>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace pen::announcements {
inline constexpr char kFeedPath[] =
    "/pb-browser-announcements-v1-6f2b81d9a47e4c73a0d5e962b1c8470f/index.json";
inline constexpr size_t kFeedLimit = 256 * 1024;
inline constexpr unsigned kMaxAttempts = 3;
struct Entry {
  std::string id, published_at, title, body;
};
// The JSON boundary validates UTF-8 and field types before this common policy.
bool ValidateAndSort(std::vector<Entry>&);
std::optional<std::vector<Entry>> ParseFeed(std::string_view);
}  // namespace pen::announcements
#endif
