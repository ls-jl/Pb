// Copyright 2026 Pen Browser contributors
// Use of this source code is governed by the BSD-style license in LICENSE.
#ifndef PEN_BROWSER_COOKIE_KEY_H_
#define PEN_BROWSER_COOKIE_KEY_H_
#include <array>
#include <cerrno>
#include <cstdint>
#include <cstdlib>
#include <fcntl.h>
#include <linux/fs.h>
#include <string>
#include <span>
#include <sys/stat.h>
#include <sys/syscall.h>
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
inline bool NoCookieDatabase(int directory) {
  const auto absent = [](int fd) {
    for (const char* name : {"Cookies", "Cookies-wal", "Cookies-shm", "Cookies-journal"}) {
      struct stat info;
      if (fstatat(fd, name, &info, AT_SYMLINK_NOFOLLOW) == 0 || errno != ENOENT) return false;
    }
    return true;
  };
  if (!absent(directory)) return false;
  int network = openat(directory, "Network", O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
  if (network < 0) return errno == ENOENT;
  const bool empty = absent(network);
  close(network);
  return empty;
}

inline bool PublishKey(int directory, const std::string& name, const CookieKey& key) {
  // Resolve the staging name relative to the already verified directory FD.
  std::string stage = "/proc/self/fd/" + std::to_string(directory) + "/.cookie-key-XXXXXX";
  int fd = mkostemp(stage.data(), O_CLOEXEC);
  if (fd < 0) return false;
  const std::string leaf = stage.substr(stage.find_last_of('/') + 1);
  size_t written = 0;
  while (written < key.size()) {
    const auto remaining = std::span(key).subspan(written);
    ssize_t count = write(fd, remaining.data(), remaining.size());
    if (count < 0 && errno == EINTR) continue;
    if (count <= 0) break;
    written += static_cast<size_t>(count);
  }
  const bool synced = written == key.size() && fsync(fd) == 0;
  const bool closed = close(fd) == 0;
  bool published = false;
  if (synced && closed && NoCookieDatabase(directory)) {
    published = syscall(SYS_renameat2, directory, leaf.c_str(), directory, name.c_str(),
                        RENAME_NOREPLACE) == 0;
    if (published) return fsync(directory) == 0;
    // Another creator may have published the key. The caller validates it.
    published = errno == EEXIST;
  }
  unlinkat(directory, leaf.c_str(), 0);
  return published && fsync(directory) == 0;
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
  int fd = openat(directory, name.c_str(), O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
  if (fd < 0 && errno == ENOENT) {
    if (cookie_key_detail::NoCookieDatabase(directory) &&
        cookie_key_detail::PublishKey(directory, name, generated))
      fd = openat(directory, name.c_str(), O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
  }
  if (fd < 0) { close(directory); return false; }
  struct stat info;
  bool valid = fstat(fd, &info) == 0 && S_ISREG(info.st_mode) &&
      info.st_uid == geteuid() && (info.st_mode & 0777) == 0600 && info.st_nlink == 1 &&
      info.st_size == static_cast<off_t>(result->size());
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
