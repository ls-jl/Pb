// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_UPLOAD_FILES_H_
#define PEN_BROWSER_UPLOAD_FILES_H_
#include <cstdint>
#include <string>
#include <vector>

namespace pen::uploads {
inline constexpr char kRoot[] = "/userdisk/Favorite";
inline constexpr size_t kMaxSelection = 32;
struct Entry {
  std::string path;
  bool directory = false;
  uint64_t device = 0, inode = 0;
  int64_t size = 0, modified = 0, modified_ns = 0;
};
struct Listing {
  bool ok = false;
  std::vector<Entry> entries;
};
// Relative paths only. Every component is opened without following links.
Listing List(const std::string& relative, const std::string& root = kRoot);
bool Revalidate(const Entry&, const std::string& root = kRoot);
}  // namespace pen::uploads
#endif
