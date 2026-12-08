// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
