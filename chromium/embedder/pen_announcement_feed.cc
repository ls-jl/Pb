// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
