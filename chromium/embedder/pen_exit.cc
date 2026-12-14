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
#include "pen_exit.h"
#include <atomic>
#include <cerrno>
#include <fcntl.h>
#include <string_view>
#include <sys/stat.h>
#include <unistd.h>
namespace pen {
namespace {
std::atomic<int> exit_code{0};
std::atomic<unsigned> serial{0};
}
void RequestExitCode(int code) { if (code >= 71 && code <= 76) exit_code.store(code); }
int RequestedExitCode() { return exit_code.load(); }
bool WriteSessionFile(const std::string& workdir, const std::string& name, const std::string& value) {
  if (name != "gpu-mode" && name != "profile-mode" && name != "display-mode" && name != "browser-exit.json"
      && name != "browser-ready" && name != "browser-renderer" && name != "gpu-profile" && name != "capture-endpoint"
      && name != "toolbar-gesture.enabled" && name != "prefer-60hz" && name != "keyboard-input-region"
      && name != "orientation-request.v1" && name != "orientation-ui-ready.v1"
      && name != "performance-preferences.v1"
      && name != "orientation-keyboard.v1") return false;
  if (value.size() > 4096) return false;
  int directory = open(workdir.c_str(), O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC);
  struct stat st;
  if (directory < 0) return false;
  if (fstat(directory, &st) != 0 || st.st_uid != geteuid() || (st.st_mode & 0777) != 0700) {
    close(directory); return false;
  }
  std::string stage = name + "." + std::to_string(getpid()) + "." + std::to_string(++serial);
  int file = openat(directory, stage.c_str(), O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW | O_CLOEXEC, 0600);
  bool ok = file >= 0;
  size_t offset = 0;
  while (ok && offset < value.size()) {
    auto rest = std::string_view(value).substr(offset);
    ssize_t count = write(file, rest.data(), rest.size());
    if (count < 0 && errno == EINTR) continue;
    if (count <= 0) ok = false;
    else offset += count;
  }
  if (ok) ok = fsync(file) == 0;
  if (file >= 0) close(file);
  if (ok) ok = renameat(directory, stage.c_str(), directory, name.c_str()) == 0;
  if (ok) ok = fsync(directory) == 0;
  unlinkat(directory, stage.c_str(), 0);
  close(directory);
  return ok;
}
}  // namespace pen
