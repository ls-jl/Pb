// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_GUEST_DIRECTORY_H_
#define PEN_BROWSER_GUEST_DIRECTORY_H_

#include <cstdlib>
#include <filesystem>
#include <memory>
#include <string>
#include <utility>
#include <vector>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/vfs.h>
#include <unistd.h>

namespace pen {

// Some upstream extension backends write beneath BrowserContext::GetPath()
// directly, bypassing ValueStoreFactory. Guest must never give those backends
// a persistent Profile path. A new random RAM directory is never restored.
class GuestDirectory final {
 public:
  static std::unique_ptr<GuestDirectory> CreateIn(const std::string& root) {
    int fd = open(root.c_str(), O_RDONLY | O_DIRECTORY | O_CLOEXEC | O_NOFOLLOW);
    if (fd < 0) return nullptr;
    struct statfs filesystem;
    const bool memory = !fstatfs(fd, &filesystem) && filesystem.f_type == 0x01021994;
    close(fd);
    if (!memory) return nullptr;
    auto name = root + "/pen-browser-guest-XXXXXX";
    std::vector<char> buffer(name.begin(), name.end());
    buffer.push_back('\0');
    if (!mkdtemp(buffer.data())) return nullptr;
    return std::unique_ptr<GuestDirectory>(new GuestDirectory(buffer.data()));
  }
  static std::unique_ptr<GuestDirectory> Create() {
    for (const char* root : {"/dev/shm", "/tmp"})
      if (auto directory = CreateIn(root)) return directory;
    return nullptr;  // Never fall back to persistent storage.
  }
  ~GuestDirectory() {
    std::error_code error;
    std::filesystem::remove_all(path_, error);
  }
  GuestDirectory(const GuestDirectory&) = delete;
  GuestDirectory& operator=(const GuestDirectory&) = delete;
  const std::string& path() const { return path_; }

 private:
  explicit GuestDirectory(std::string path) : path_(std::move(path)) {}
  const std::string path_;
};
}  // namespace pen
#endif
