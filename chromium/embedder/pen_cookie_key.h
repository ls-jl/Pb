// Copyright 2026 Pen Browser contributors
// Use of this source code is governed by the BSD-style license in LICENSE.
#ifndef PEN_BROWSER_COOKIE_KEY_H_
#define PEN_BROWSER_COOKIE_KEY_H_
#include <array>
#include <cerrno>
#include <cstdint>
#include <fcntl.h>
#include <string>
#include <span>
#include <sys/stat.h>
#include <unistd.h>

namespace pen {
using CookieKey = std::array<uint8_t, 32>;
namespace cookie_key_detail {
inline bool SplitPath(const std::string& path, std::string* parent, std::string* name) {
  if (path.empty() || path.find('\0') != std::string::npos) return false;
  const auto slash = path.find_last_of('/');
  *parent = slash == std::string::npos ? "." : slash == 0 ? "/" : path.substr(0, slash);
  *name = slash == std::string::npos ? path : path.substr(slash + 1);
  return !name->empty() && *name != "." && *name != "..";
}
inline bool PrivateDirectory(int fd) {
  struct stat info;
  return fd >= 0 && fstat(fd, &info) == 0 && S_ISDIR(info.st_mode) &&
      info.st_uid == geteuid() && (info.st_mode & 0777) == 0700;
}
inline int OpenPrivateDirectory(const std::string& path) {
  int fd = open(path.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
  if (!PrivateDirectory(fd)) { if (fd >= 0) close(fd); return -1; }
  return fd;
}
}  // namespace cookie_key_detail

// The loaded Profile/shader-cache path has already prepared the private parent.
// Never follow a site-data link or chmod a pathname that can name another tree.
inline bool PrepareCookieStoreDirectory(const std::string& path) {
  std::string parent, name;
  if (path.empty() || path.front() != '/' ||
      !cookie_key_detail::SplitPath(path, &parent, &name) || name != "site-data") return false;
  int directory = cookie_key_detail::OpenPrivateDirectory(parent);
  if (directory < 0) return false;
  const bool created = mkdirat(directory, name.c_str(), 0700) == 0;
  if (!created && errno != EEXIST) { close(directory); return false; }
  int fd = openat(directory, name.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC);
  struct stat info;
  bool valid = fd >= 0 && fstat(fd, &info) == 0 && S_ISDIR(info.st_mode) &&
      info.st_uid == geteuid() && fchmod(fd, 0700) == 0 && cookie_key_detail::PrivateDirectory(fd);
  if (valid && created) valid = fsync(directory) == 0;
  if (fd >= 0) close(fd);
  close(directory);
  return valid;
}

// Existing malformed keys fail closed; never rotate a key and orphan cookies.
inline bool LoadOrCreateCookieKey(const std::string& path,
                                 const CookieKey& generated, CookieKey* result) {
  std::string parent, name;
  if (!cookie_key_detail::SplitPath(path, &parent, &name)) return false;
  int directory = cookie_key_detail::OpenPrivateDirectory(parent);
  if (directory < 0) return false;
  bool created = false;
  int fd = openat(directory, name.c_str(), O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
  if (fd < 0 && errno == ENOENT) {
    fd = openat(directory, name.c_str(), O_RDWR | O_CREAT | O_EXCL | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK, 0600);
    created = fd >= 0;
    if (fd < 0 && errno == EEXIST)
      fd = openat(directory, name.c_str(), O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
  }
  if (fd < 0) { close(directory); return false; }
  struct stat info;
  bool valid = fstat(fd, &info) == 0 && S_ISREG(info.st_mode) &&
      info.st_uid == geteuid() && (info.st_mode & 0777) == 0600 && info.st_nlink == 1;
  if (valid && created) {
    size_t written = 0;
    while (written < generated.size()) {
      const auto remaining = std::span(generated).subspan(written);
      ssize_t count = write(fd, remaining.data(), remaining.size());
      if (count < 0 && errno == EINTR) continue;
      if (count <= 0) { valid = false; break; }
      written += static_cast<size_t>(count);
    }
    valid = valid && fsync(fd) == 0 && lseek(fd, 0, SEEK_SET) == 0;
    if (valid) valid = fsync(directory) == 0;
  } else if (valid) {
    valid = info.st_size == static_cast<off_t>(result->size());
  }
  size_t bytes = 0;
  while (valid && bytes < result->size()) {
    const auto remaining = std::span(*result).subspan(bytes);
    ssize_t count = read(fd, remaining.data(), remaining.size());
    if (count < 0 && errno == EINTR) continue;
    if (count <= 0) { valid = false; break; }
    bytes += static_cast<size_t>(count);
  }
  close(fd);
  close(directory);
  return valid && bytes == result->size();
}
}  // namespace pen
#endif
