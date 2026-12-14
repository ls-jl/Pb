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
