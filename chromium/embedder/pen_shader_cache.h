// Copyright 2026 Pen Browser contributors
// Use of this source code is governed by the BSD-style license in LICENSE.
#ifndef PEN_BROWSER_SHADER_CACHE_H_
#define PEN_BROWSER_SHADER_CACHE_H_
#include <array>
#include <cerrno>
#include <cstdint>
#include <fcntl.h>
#include <string>
#include <sys/stat.h>
#include <unistd.h>

namespace pen {
enum class ShaderCacheKind { kShader, kGanesh, kGraphiteDawn, kPersistent };
inline constexpr std::array<const char*, 4> kShaderCacheNames = {
    "ShaderCache", "GrShaderCache", "GraphiteDawnCache", "GPUPersistentCache"};
inline const char* ShaderCacheName(ShaderCacheKind kind) {
  auto index = static_cast<unsigned>(kind);
  return index < kShaderCacheNames.size() ? kShaderCacheNames[index] : nullptr;
}
namespace shader_cache_detail {
inline bool PrivateDirectory(int fd) {
  struct stat info;
  return fd >= 0 && fstat(fd, &info) == 0 && S_ISDIR(info.st_mode) &&
      info.st_uid == geteuid() && (info.st_mode & 0777) == 0700;
}
inline int ChildDirectory(int parent, const char* name) {
  if (mkdirat(parent, name, 0700) != 0 && errno != EEXIST) return -1;
  int fd = openat(parent, name, O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
  if (fd < 0) return -1;
  struct stat info;
  if (fstat(fd, &info) != 0 || !S_ISDIR(info.st_mode) || info.st_uid != geteuid() ||
      fchmod(fd, 0700) != 0 || !PrivateDirectory(fd)) {
    close(fd);
    return -1;
  }
  return fd;
}
}  // namespace shader_cache_detail

// Called on the store's IO sequence with the successfully loaded Profile ID.
// Guest performs no filesystem operations; failures never publish a fallback.
inline bool PrepareShaderCacheRoot(const std::string& directory, int64_t profile,
                                  bool guest, std::string* result) {
  result->clear();
  if (guest) return true;
  if (profile <= 0 || directory.empty() || directory.front() != '/' ||
      directory.find('\0') != std::string::npos) return false;
  std::string base = directory;
  while (base.size() > 1 && base.back() == '/') base.pop_back();
  if (base == "/") return false;
  for (size_t first = 1; first <= base.size();) {
    size_t last = base.find('/', first);
    if (last == std::string::npos) last = base.size();
    const auto component = base.substr(first, last - first);
    if (component == "." || component == "..") return false;
    first = last + 1;
  }
  int fd = open(base.c_str(), O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
  if (!shader_cache_detail::PrivateDirectory(fd)) {
    if (fd >= 0) close(fd);
    return false;
  }
  const std::string profile_name = "p" + std::to_string(profile);
  for (const char* name : {"profiles", profile_name.c_str(), "gpu-cache"}) {
    int next = shader_cache_detail::ChildDirectory(fd, name);
    close(fd);
    if (next < 0) return false;
    fd = next;
  }
  for (const char* name : kShaderCacheNames) {
    int child = shader_cache_detail::ChildDirectory(fd, name);
    if (child < 0) { close(fd); return false; }
    close(child);
  }
  close(fd);
  *result = base + "/profiles/" + profile_name + "/gpu-cache";
  return true;
}
}  // namespace pen
#endif
