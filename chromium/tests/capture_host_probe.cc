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
// Diagnostic observer only: no permission, mixer, DRM or camera writes.
#include "pen-capture-host.h"
#include <csignal>
#include <cstdio>
#include <cstring>

namespace {
volatile sig_atomic_t stopping = 0;
void Stop(int) { stopping = 1; }
uint64_t WallUs() {
  timespec time{};
  if (clock_gettime(CLOCK_REALTIME, &time)) return 0;
  return static_cast<uint64_t>(time.tv_sec) * 1000000 + time.tv_nsec / 1000;
}
bool Snapshot(const char* directory, pen_host_scene& scene, char& gate) {
  int root = open(directory, O_DIRECTORY | O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
  struct stat st{};
  if (root < 0) return false;
  bool valid = !fstat(root, &st) && st.st_uid == geteuid() && (st.st_mode & 0777) == 0700;
  int fd = openat(root, "host-scene", O_RDONLY | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW);
  valid = valid && pen::CapturePrivateFile(fd, sizeof(scene)) &&
      read(fd, &scene, sizeof(scene)) == static_cast<ssize_t>(sizeof(scene));
  if (fd >= 0) close(fd);
  fd = openat(root, "input-enabled", O_RDONLY | O_NONBLOCK | O_CLOEXEC | O_NOFOLLOW);
  valid = valid && pen::CapturePrivateFile(fd, 1) && read(fd, &gate, 1) == 1;
  if (fd >= 0) close(fd);
  close(root);
  return valid;
}
}  // namespace

int main(int argc, char** argv) {
  if (argc != 3 || argv[1][0] != '/' || std::strlen(argv[2]) != 32) return 2;
  for (char byte : std::string_view(argv[2]))
    if (!((byte >= '0' && byte <= '9') || (byte >= 'a' && byte <= 'f'))) return 2;
  std::signal(SIGTERM, Stop); std::signal(SIGINT, Stop);
  setvbuf(stdout, nullptr, _IOLBF, 0);
  std::printf("READY %ld\n", static_cast<long>(getpid()));
  const auto start = pen::CaptureNowUs();
  uint64_t previous_observed = 0, reported = 0;
  bool previous_allowed = false;
  while (!stopping && pen::CaptureNowUs() - start < 120000000) {
    const auto now = pen::CaptureNowUs();
    auto authority = pen::ReadCaptureHost(argv[1], argv[2]);
    pen_host_scene scene{}; char gate = 0;
    bool valid = Snapshot(argv[1], scene, gate);
    // Independent reads are not an atomic snapshot. Both values and the read
    // interval remain visible; do not infer coherence across a publication.
    if (authority.allowed != previous_allowed || scene.observed_us != previous_observed || now - reported >= 1000000) {
      std::printf("SAMPLE mono=%llu wall=%llu allowed=%u valid=%u observed=%llu state=%u gate=%u read_us=%llu authority_observed=%llu\n",
          static_cast<unsigned long long>(now), static_cast<unsigned long long>(WallUs()),
          authority.allowed, valid, static_cast<unsigned long long>(scene.observed_us),
          scene.state, static_cast<unsigned>(gate),
          static_cast<unsigned long long>(pen::CaptureNowUs() - now),
          static_cast<unsigned long long>(authority.observed_us));
      previous_observed = scene.observed_us; previous_allowed = authority.allowed; reported = now;
    }
    timespec pause{0, 20000000}; nanosleep(&pause, nullptr);
  }
  std::puts("STOPPED");
}
