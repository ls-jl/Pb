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
#ifndef PEN_BROWSER_UPLOAD_FILES_H_
#define PEN_BROWSER_UPLOAD_FILES_H_
#include <atomic>
#include <cstdint>
#include <string>
#include <vector>

namespace pen::uploads {
inline constexpr char kRoot[] = "/userdisk/Favorite";
inline constexpr size_t kMaxSelection = 32;
inline constexpr size_t kMaxFolderEntries = 10000;
inline constexpr size_t kMaxFolderDepth = 32;
inline constexpr size_t kMaxFolderPathBytes = 4 * 1024 * 1024;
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
enum class FolderError { kNone, kUnavailable, kLimit, kCancelled, kChanged };
struct Folder {
  bool ok = false;
  Entry directory;
  std::vector<Entry> files;
  size_t skipped = 0;
  FolderError error = FolderError::kUnavailable;
};
// Relative paths only. Every component is opened without following links.
Listing List(const std::string& relative, const std::string& root = kRoot);
bool Revalidate(const Entry&, const std::string& root = kRoot);
Folder ScanFolder(const std::string& relative, const std::atomic_bool* cancelled = nullptr,
                  const std::string& root = kRoot);
bool RevalidateFolder(const Folder&, const std::atomic_bool* cancelled = nullptr,
                      const std::string& root = kRoot);
}  // namespace pen::uploads
#endif
