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
#include "pen_upload_files.h"
#include <algorithm>
#include <cerrno>
#include <dirent.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>

namespace pen::uploads {
namespace {
bool Leaf(const std::string& name) {
  return !name.empty() && name != "." && name != ".." &&
      name.find_first_of("/\\") == std::string::npos &&
      std::none_of(name.begin(), name.end(), [](unsigned char c) { return c < 32 || c == 127; });
}
int OpenDirectory(const std::string& relative, const std::string& root) {
  if (root.empty() || root.front() != '/' || (!relative.empty() && relative.front() == '/')) return -1;
  int fd = open("/", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
  const auto path = root.substr(1) + (relative.empty() ? "" : "/" + relative);
  size_t at = 0;
  while (fd >= 0 && at < path.size()) {
    const auto end = path.find('/', at);
    const auto part = path.substr(at, end == std::string::npos ? end : end - at);
    if (!Leaf(part)) { close(fd); return -1; }
    const int next = openat(fd, part.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
    close(fd); fd = next;
    if (end == std::string::npos) return fd;
    at = end + 1;
  }
  if (fd >= 0) close(fd);
  return -1;
}
Entry Describe(const std::string& path, const struct stat& st) {
  return {path, S_ISDIR(st.st_mode), static_cast<uint64_t>(st.st_dev), static_cast<uint64_t>(st.st_ino),
          st.st_size, st.st_mtim.tv_sec, st.st_mtim.tv_nsec};
}
}  // namespace
Listing List(const std::string& relative, const std::string& root) {
  const int fd = OpenDirectory(relative, root);
  if (fd < 0) return {};
  DIR* dir = fdopendir(fd);
  if (!dir) { close(fd); return {}; }
  Listing result;
  bool ok = true;
  size_t count = 0;
  errno = 0;
  while (auto* row = readdir(dir)) {
    const std::string name(row->d_name);
    if (name.front() == '.') continue;
    if (++count > 10000) { ok = false; break; }
    struct stat st{};
    if (Leaf(name) && !fstatat(fd, name.c_str(), &st, AT_SYMLINK_NOFOLLOW) &&
        (S_ISDIR(st.st_mode) || (S_ISREG(st.st_mode) && st.st_size >= 0 && st.st_nlink == 1))) {
      const auto path = relative.empty() ? name : relative + '/' + name;
      result.entries.push_back(Describe(path, st));
    }
    errno = 0;
  }
  if (errno) ok = false;
  closedir(dir);
  if (!ok) return {};
  std::sort(result.entries.begin(), result.entries.end(), [](const Entry& a, const Entry& b) {
    return a.directory != b.directory ? a.directory > b.directory : a.path < b.path;
  });
  result.ok = true;
  return result;
}
bool Revalidate(const Entry& entry, const std::string& root) {
  if (entry.directory) return false;
  const auto slash = entry.path.find_last_of('/');
  const auto name = entry.path.substr(slash == std::string::npos ? 0 : slash + 1);
  if (!Leaf(name)) return false;
  const int directory = OpenDirectory(slash == std::string::npos ? "" : entry.path.substr(0, slash), root);
  if (directory < 0) return false;
  const int fd = openat(directory, name.c_str(), O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
  close(directory);
  if (fd < 0) return false;
  struct stat st{};
  const bool ok = !fstat(fd, &st) && S_ISREG(st.st_mode) && st.st_nlink == 1 &&
      static_cast<uint64_t>(st.st_dev) == entry.device && static_cast<uint64_t>(st.st_ino) == entry.inode &&
      st.st_size == entry.size && st.st_mtim.tv_sec == entry.modified && st.st_mtim.tv_nsec == entry.modified_ns;
  close(fd);
  return ok;
}
namespace {
bool Cancelled(const std::atomic_bool* cancelled) { return cancelled && cancelled->load(); }
bool DirectoryMatches(const Entry& entry, const std::string& root) {
  if (!entry.directory) return false;
  const int fd = OpenDirectory(entry.path, root);
  if (fd < 0) return false;
  struct stat st{};
  const bool ok = !fstat(fd, &st) && S_ISDIR(st.st_mode) &&
      static_cast<uint64_t>(st.st_dev) == entry.device && static_cast<uint64_t>(st.st_ino) == entry.inode;
  close(fd);
  return ok;
}
struct ScanBudget { size_t entries = 0, path_bytes = 0; };
bool Scan(int fd, const std::string& path, size_t depth, Folder& result,
          ScanBudget& budget, const std::atomic_bool* cancelled) {
  const int copy = openat(fd, ".", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
  if (copy < 0) return false;
  DIR* dir = fdopendir(copy);
  if (!dir) { close(copy); return false; }
  bool ok = true;
  for (;;) {
    if (Cancelled(cancelled)) { result.error = FolderError::kCancelled; ok = false; break; }
    errno = 0;
    const auto* row = readdir(dir);
    if (!row) { if (errno) ok = false; break; }
    const std::string name(row->d_name);
    if (name == "." || name == "..") continue;
    const auto relative = path.empty() ? name : path + '/' + name;
    if (++budget.entries > kMaxFolderEntries || relative.size() > 4096 ||
        (budget.path_bytes += relative.size()) > kMaxFolderPathBytes) {
      result.error = FolderError::kLimit; ok = false; break;
    }
    if (!Leaf(name)) { ++result.skipped; continue; }
    struct stat st{};
    if (fstatat(fd, name.c_str(), &st, AT_SYMLINK_NOFOLLOW)) { ok = false; break; }
    if (S_ISDIR(st.st_mode)) {
      if (depth >= kMaxFolderDepth) { result.error = FolderError::kLimit; ok = false; break; }
      const int child = openat(fd, name.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
      struct stat actual{};
      if (child < 0) { ok = false; break; }
      ok = !fstat(child, &actual) && actual.st_dev == st.st_dev && actual.st_ino == st.st_ino &&
          Scan(child, relative, depth + 1, result, budget, cancelled);
      close(child);
      if (!ok) break;
    } else if (S_ISREG(st.st_mode) && st.st_nlink == 1 && st.st_size >= 0) {
      const int file = openat(fd, name.c_str(), O_RDONLY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
      struct stat actual{};
      if (file < 0) { ok = false; break; }
      ok = !fstat(file, &actual) && S_ISREG(actual.st_mode) && actual.st_nlink == 1 &&
          actual.st_dev == st.st_dev && actual.st_ino == st.st_ino && actual.st_size == st.st_size &&
          actual.st_mtim.tv_sec == st.st_mtim.tv_sec && actual.st_mtim.tv_nsec == st.st_mtim.tv_nsec;
      close(file);
      if (!ok) break;
      result.files.push_back(Describe(relative, st));
    } else ++result.skipped;
  }
  closedir(dir);
  return ok;
}
}
Folder ScanFolder(const std::string& relative, const std::atomic_bool* cancelled, const std::string& root) {
  Folder result;
  if (Cancelled(cancelled)) { result.error = FolderError::kCancelled; return result; }
  const int fd = OpenDirectory(relative, root);
  if (fd < 0) return result;
  struct stat st{};
  if (fstat(fd, &st)) { close(fd); return result; }
  result.directory = Describe(relative, st);
  ScanBudget budget;
  const bool scanned = Scan(fd, relative, 0, result, budget, cancelled);
  close(fd);
  if (!scanned || Cancelled(cancelled) || !DirectoryMatches(result.directory, root)) {
    if (Cancelled(cancelled)) result.error = FolderError::kCancelled;
    else if (scanned) result.error = FolderError::kChanged;
    result.files.clear(); return result;
  }
  std::sort(result.files.begin(), result.files.end(), [](const Entry& a, const Entry& b) { return a.path < b.path; });
  result.ok = true; result.error = FolderError::kNone;
  return result;
}
bool RevalidateFolder(const Folder& folder, const std::atomic_bool* cancelled, const std::string& root) {
  if (!folder.ok || folder.files.empty() || folder.files.size() > kMaxFolderEntries ||
      Cancelled(cancelled) || !DirectoryMatches(folder.directory, root)) return false;
  size_t bytes = 0;
  for (const auto& file : folder.files) {
    if (Cancelled(cancelled) || (!folder.directory.path.empty() &&
        !file.path.starts_with(folder.directory.path + '/')) || file.path.size() > 4096 ||
        (bytes += file.path.size()) > kMaxFolderPathBytes || !Revalidate(file, root)) return false;
  }
  return !Cancelled(cancelled) && DirectoryMatches(folder.directory, root);
}
}  // namespace pen::uploads
