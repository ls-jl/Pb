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
#include "pen_cookie_key.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <csignal>
#include <sys/resource.h>

int main() {
  char temporary[] = "/tmp/pen-key-XXXXXX";
  char* directory = mkdtemp(temporary);
  assert(directory);
  const std::string path = std::string(directory) + "/key";
  pen::CookieKey generated{}, loaded{}, other{};
  generated.fill(37);
  other.fill(91);
  assert(pen::LoadOrCreateCookieKey(path, generated, &loaded));
  assert(loaded == generated);
  assert(pen::LoadOrCreateCookieKey(path, other, &loaded));
  assert(loaded == generated);
  assert(chmod(path.c_str(), 0644) == 0);
  assert(!pen::LoadOrCreateCookieKey(path, other, &loaded));
  assert(chmod(path.c_str(), 0600) == 0);
  const std::string linked = path + ".linked";
  assert(link(path.c_str(), linked.c_str()) == 0);
  assert(!pen::LoadOrCreateCookieKey(path, other, &loaded));
  assert(unlink(linked.c_str()) == 0);
  const std::string symbolic = path + ".symlink";
  assert(symlink(path.c_str(), symbolic.c_str()) == 0);
  assert(!pen::LoadOrCreateCookieKey(symbolic, other, &loaded));
  assert(unlink(symbolic.c_str()) == 0);
  assert(truncate(path.c_str(), 3) == 0);
  assert(!pen::LoadOrCreateCookieKey(path, other, &loaded));
  struct stat info;
  assert(stat(path.c_str(), &info) == 0 && info.st_size == 3);
  assert(unlink(path.c_str()) == 0);
  const std::string network = std::string(directory) + "/Network";
  const std::string journal = network + "/Cookies-wal";
  assert(mkdir(network.c_str(), 0700) == 0);
  const int wal = open(journal.c_str(), O_CREAT | O_EXCL | O_WRONLY, 0600);
  assert(wal >= 0 && close(wal) == 0);
  assert(!pen::LoadOrCreateCookieKey(path, other, &loaded));
  assert(lstat(path.c_str(), &info) == -1 && errno == ENOENT);
  assert(unlink(journal.c_str()) == 0 && rmdir(network.c_str()) == 0);

  struct rlimit previous;
  assert(getrlimit(RLIMIT_FSIZE, &previous) == 0);
  auto handler = std::signal(SIGXFSZ, SIG_IGN);
  struct rlimit limited = previous;
  limited.rlim_cur = 3;
  assert(setrlimit(RLIMIT_FSIZE, &limited) == 0);
  assert(!pen::LoadOrCreateCookieKey(path, other, &loaded));
  assert(setrlimit(RLIMIT_FSIZE, &previous) == 0);
  std::signal(SIGXFSZ, handler);
  assert(lstat(path.c_str(), &info) == -1 && errno == ENOENT);
  assert(pen::LoadOrCreateCookieKey(path, other, &loaded) && loaded == other);
  assert(unlink(path.c_str()) == 0);
  assert(rmdir(directory) == 0);
  std::puts("Profile cookie key tests passed: persistence, permissions, malformed keys and links");
}
