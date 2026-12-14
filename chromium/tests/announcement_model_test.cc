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
#include <cassert>
#include <vector>

int main() {
  using namespace pen::announcements;
  const Entry valid{"notice-1", "2026-12-09T12:00:00Z", "Notice", "First line\nSecond line"};
  std::vector<Entry> entries;
  assert(ValidateAndSort(entries));
  entries = {valid, {"z", "2026-12-10T00:00:00Z", "New", "New"},
      {"a", "2026-12-10T00:00:00Z", "Same time", "Same time"}};
  assert(ValidateAndSort(entries));
  assert(entries[0].id == "z" && entries[1].id == "a" && entries[2].id == "notice-1");
  for (const char* date : {"2026-02-29T12:00:00Z", "1900-02-29T00:00:00Z",
      "2026-13-01T12:00:00Z", "2026-12-09T24:00:00Z", "2026-12-09T12:60:00Z",
      "2026-12-09T12:00:60Z", "2026-12-09T12:00:00+08:00", "2026-12-9T12:00:00Z",
      "0000-01-01T00:00:00Z", "2026-12-aaT00:00:00Z", "2026-04-31T00:00:00Z"}) {
    entries = {valid}; entries[0].published_at = date;
    assert(!ValidateAndSort(entries));
  }
  for (const char* date : {"2000-02-29T00:00:00Z", "2024-02-29T23:59:59Z"}) {
    entries = {valid}; entries[0].published_at = date; assert(ValidateAndSort(entries));
  }
  entries = {valid, valid}; assert(!ValidateAndSort(entries));
  entries = {valid}; entries[0].id = "../other"; assert(!ValidateAndSort(entries));
  entries = {valid}; entries[0].title = std::string(257, 'x'); assert(!ValidateAndSort(entries));
  entries = {valid}; entries[0].body = std::string(16 * 1024 + 1, 'x'); assert(!ValidateAndSort(entries));
  entries = {valid}; entries[0].body = " \n\t"; assert(!ValidateAndSort(entries));
  entries = {valid}; entries[0].title = "Bad\nTitle"; assert(!ValidateAndSort(entries));
  entries = {valid}; entries[0].body = std::string("nul\0body", 8); assert(!ValidateAndSort(entries));
  entries = {valid}; entries[0].title = std::string(256, 'x');
  entries[0].body = std::string(16 * 1024, 'x'); assert(ValidateAndSort(entries));
  entries.assign(101, valid); assert(!ValidateAndSort(entries));
}
