// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
}  // namespace pen::uploads
