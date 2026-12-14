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
