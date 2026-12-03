// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
