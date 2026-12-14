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
#include "pen_announcement_model.h"
#include <algorithm>
#include <array>
#include <set>

namespace pen::announcements {
namespace {
bool Timestamp(std::string_view value) {
  if (value.size() != 20 || value[4] != '-' || value[7] != '-' ||
      value[10] != 'T' || value[13] != ':' || value[16] != ':' || value[19] != 'Z')
    return false;
  auto number = [&](size_t offset, size_t length) {
    int result = 0;
    for (char c : value.substr(offset, length)) {
      if (c < '0' || c > '9') return -1;
      result = result * 10 + c - '0';
    }
    return result;
  };
  const int year = number(0, 4), month = number(5, 2), day = number(8, 2);
  constexpr std::array<int, 12> days = {31,28,31,30,31,30,31,31,30,31,30,31};
  if (year < 1 || month < 1 || month > 12 || day < 1) return false;
  const bool leap = year % 4 == 0 && (year % 100 != 0 || year % 400 == 0);
  return day <= days[static_cast<size_t>(month - 1)] + (month == 2 && leap ? 1 : 0) &&
      number(11, 2) >= 0 && number(11, 2) < 24 &&
      number(14, 2) >= 0 && number(14, 2) < 60 &&
      number(17, 2) >= 0 && number(17, 2) < 60;
}
bool Text(std::string_view value, size_t limit, bool multiline) {
  if (value.empty() || value.size() > limit ||
      value.find_first_not_of(" \t\r\n") == std::string_view::npos) return false;
  return std::ranges::none_of(value, [multiline](unsigned char c) {
    return c == 127 || (c < 32 && !(multiline && (c == '\n' || c == '\r' || c == '\t')));
  });
}
}  // namespace
bool ValidateAndSort(std::vector<Entry>& entries) {
  if (entries.size() > 100) return false;
  std::set<std::string> ids;
  for (const auto& entry : entries) {
    if (entry.id.empty() || entry.id.size() > 64 ||
        entry.id.find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-") !=
            std::string::npos || !ids.insert(entry.id).second ||
        !Timestamp(entry.published_at) || !Text(entry.title, 256, false) ||
        !Text(entry.body, 16 * 1024, true)) return false;
  }
  std::ranges::sort(entries, [](const Entry& a, const Entry& b) {
    return a.published_at != b.published_at ? a.published_at > b.published_at : a.id > b.id;
  });
  return true;
}
}  // namespace pen::announcements
