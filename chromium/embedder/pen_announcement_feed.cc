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
#include "pen_browser/pen_announcement_model.h"
#include "base/json/json_reader.h"
#include "base/strings/string_util.h"
#include "base/values.h"

namespace pen::announcements {
std::optional<std::vector<Entry>> ParseFeed(std::string_view source) {
  if (source.empty() || source.size() > kFeedLimit || source.starts_with("\xef\xbb\xbf") ||
      !base::IsStringUTF8(source)) return {};
  auto value = base::JSONReader::Read(source, base::JSON_PARSE_RFC, 8);
  if (!value || !value->is_dict()) return {};
  const auto& root = value->GetDict();
  if (root.FindInt("schema_version") != 1) return {};
  const auto* items = root.FindList("announcements");
  if (!items || items->size() > 100) return {};
  std::vector<Entry> entries;
  entries.reserve(items->size());
  for (const auto& item : *items) {
    if (!item.is_dict()) return {};
    const auto& fields = item.GetDict();
    const auto* id = fields.FindString("id");
    const auto* published = fields.FindString("published_at");
    const auto* title = fields.FindString("title");
    const auto* body = fields.FindString("body");
    if (!id || !published || !title || !body) return {};
    entries.push_back({*id, *published, *title, *body});
  }
  if (!ValidateAndSort(entries)) return {};
  return entries;
}
}  // namespace pen::announcements
