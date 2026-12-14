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
#include <fcntl.h>
#include <sys/stat.h>
#include <unistd.h>
#include <cstring>
#include <cstdlib>
#include <cstdio>
#include <cerrno>
#include <cassert>
#include <string>

int PublishingOpenAt(int root, const char* name, int flags);
// Intercept only the actual reader's openat boundary, not its validation.
#define openat PublishingOpenAt
#include "pen-capture-host.h"
#undef openat

namespace {
pen_host_scene publication{};
int publications = 0;
int host_opens = 0;
bool publish_during_open = false;

void WriteAt(int root, const char* name, const void* bytes, size_t length) {
  int fd = openat(root, name, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
  if (fd < 0 || write(fd, bytes, length) != static_cast<ssize_t>(length) || close(fd)) std::abort();
}
}  // namespace

int PublishingOpenAt(int root, const char* name, int flags) {
  if (!std::strcmp(name, "host-scene")) ++host_opens;
  if (publish_during_open && !std::strcmp(name, "host-scene")) {
    // A real later monotonic observation appears after the caller sampled now.
    timespec pause{0, 2000000};
    while (nanosleep(&pause, &pause) && errno == EINTR) {}
    publication.observed_us = pen::CaptureNowUs();
    WriteAt(root, "scene-stage", &publication, sizeof(publication));
    if (renameat(root, "scene-stage", root, "host-scene")) std::abort();
    ++publications;
  }
  return openat(root, name, flags);
}

int main() {
  char directory[] = "/tmp/pen-capture-clock-XXXXXX";
  if (!mkdtemp(directory)) return 1;
  int root = open(directory, O_RDONLY | O_DIRECTORY | O_CLOEXEC);
  if (root < 0) return 2;
  const std::string session(32, 'c');
  publication.magic = PEN_HOST_SCENE_MAGIC; publication.version = 1;
  std::memcpy(publication.session, session.data(), session.size());
  publication.state = PEN_HOST_CLEAR; publication.width = 568; publication.height = 1210;
  publication.observed_us = pen::CaptureNowUs();
  WriteAt(root, "input-enabled", "1", 1);
  WriteAt(root, "host-scene", &publication, sizeof(publication));
  publish_during_open = true;
  auto state = pen::ReadCaptureHost(directory, session);
  publish_during_open = false;
  bool accepted = state.allowed && state.observed_us == publication.observed_us && publications == 1;
  // Exercise the same reader with a controlled completion clock. These cases
  // must not depend on a real sleep duration or alter the500ms deadline.
  publication.observed_us = 1000000;
  WriteAt(root, "host-scene", &publication, sizeof(publication));
  int clocks = 0;
  auto check = [&](uint64_t completion, bool expected) {
    const auto before = host_opens;
    auto result = pen::ReadCaptureHost(directory, session, [&] {
      assert(host_opens == before + 1);
      ++clocks;
      return completion;
    });
    assert(result.allowed == expected);
    if (expected) assert(result.observed_us == publication.observed_us);
  };
  check(1000000, true);
  check(1500000, true);
  check(1500001, false);  // Old data expires during IO, never rejuvenated.
  check(999999, false);   // A genuinely future observation stays forbidden.
  check(0, false);
  assert(clocks == 5);
  for (auto blocked : {PEN_HOST_BLOCKED, PEN_HOST_UNSUPPORTED}) {
    publication.state = blocked;
    WriteAt(root, "host-scene", &publication, sizeof(publication));
    check(1000000, false);
  }
  publication.state = PEN_HOST_CLEAR;
  WriteAt(root, "host-scene", &publication, sizeof(publication));
  WriteAt(root, "input-enabled", "0", 1);check(1000000, false);
  unlinkat(root, "input-enabled", 0); unlinkat(root, "host-scene", 0);
  close(root); rmdir(directory);
  if (!accepted) {
    std::puts("FAIL: fresh concurrent publication rejected by pre-read time");
    return 5;
  }
  std::puts("Capture host read-completion clock: PASS");
  return 0;
}
