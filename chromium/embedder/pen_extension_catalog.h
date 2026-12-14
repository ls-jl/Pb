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
#ifndef PEN_BROWSER_EXTENSION_CATALOG_H_
#define PEN_BROWSER_EXTENSION_CATALOG_H_
#include <optional>
#include <string>
#include <vector>
#include "url/gurl.h"

namespace pen::catalog {
inline constexpr char kDefaultRoot[]="https://cdn.ls-jl.cn/pb-extensions/";
inline constexpr size_t kJsonLimit=2*1024*1024;
inline constexpr size_t kImageLimit=2*1024*1024;
inline constexpr size_t kPackageLimit=64*1024*1024;
struct Entry {
  std::string id,name,summary,version;
  GURL icon,detail;
};
struct Index {std::string name;std::vector<Entry> entries;};
struct Image {GURL url;std::string description;};
struct Detail {
  std::string id,version,description,format,sha256;
  std::vector<Image> screenshots;
  GURL package;
  int64_t size=0;
};
GURL SourceRoot(const std::string& value);
GURL Resource(const GURL& root,const std::string& relative);
bool Version(const std::string& value);
std::optional<Index> ParseIndex(const GURL& root,const std::string& json);
std::optional<Detail> ParseDetail(const GURL& root,const Entry& entry,const std::string& json);
} // namespace pen::catalog
#endif
