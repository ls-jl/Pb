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
#ifndef PEN_CAPTURE_HOST_H_
#define PEN_CAPTURE_HOST_H_
#include "pen-host-scene-wire.h"
#include <algorithm>
#include <iterator>
#include <string_view>
#include <fcntl.h>
#include <sys/stat.h>
#include <time.h>
#include <unistd.h>

namespace pen {
struct CaptureHostState { uint64_t observed_us = 0; bool allowed = false; };
inline uint64_t CaptureNowUs() {
  timespec time{};
  if (clock_gettime(CLOCK_MONOTONIC, &time)) return 0;
  return static_cast<uint64_t>(time.tv_sec) * 1000000 + time.tv_nsec / 1000;
}
inline bool CaptureHostFresh(CaptureHostState state, uint64_t now) {
  return state.allowed && state.observed_us && now >= state.observed_us && now - state.observed_us <= 500000;
}
inline bool CapturePrivateFile(int fd, off_t size) {
  struct stat info{};
  return fd >= 0 && !fstat(fd, &info) && S_ISREG(info.st_mode) &&
      info.st_uid == geteuid() && (info.st_mode & 0777) == 0600 && info.st_size == size;
}
template<class Clock>
inline CaptureHostState ReadCaptureHost(const char* directory, std::string_view session, Clock readClock) {
  CaptureHostState result;
  int root = open(directory, O_DIRECTORY | O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
  struct stat info{};
  if (root < 0) return result;
  bool valid = !fstat(root, &info) && info.st_uid == geteuid() && (info.st_mode & 0777) == 0700;
  int gate = openat(root, "input-enabled", O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
  char value = 0;
  valid = valid && CapturePrivateFile(gate, 1) && read(gate, &value, 1) == 1 && value == '1';
  if (gate >= 0) close(gate);
  int file = openat(root, "host-scene", O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
  pen_host_scene scene{};
  valid = valid && CapturePrivateFile(file, sizeof(scene)) && read(file, &scene, sizeof(scene)) == static_cast<ssize_t>(sizeof(scene));
  if (file >= 0) close(file);
  close(root);
  // A valid publication may arrive during open/read. Compare against time
  // after the IO, not a caller timestamp that predates the new observation.
  // Keep the producer's timestamp: slow IO must also expire old evidence.
  const uint64_t now = readClock();
  if (!valid || session.size() != 32 || scene.magic != PEN_HOST_SCENE_MAGIC || scene.version != 1 ||
      !std::equal(std::begin(scene.session), std::end(scene.session), session.begin()) ||
      scene.width < 64 || scene.width > 4096 || scene.height < 64 || scene.height > 4096 ||
      !CaptureHostFresh({scene.observed_us, true}, now) || scene.state != PEN_HOST_CLEAR ||
      scene.count > PEN_HOST_SCENE_RECTS || scene.opacity_count > scene.count || scene.opacity_count > 1) return result;
  unsigned index = 0;
  for (const auto& rect : scene.reserved) {
    if (index++ >= scene.count) break;
    if (!pen_host_rect_valid(&rect, scene.width, scene.height)) return result;
  }
  return {scene.observed_us, true};
}
inline CaptureHostState ReadCaptureHost(const char* directory, std::string_view session) {
  return ReadCaptureHost(directory, session, CaptureNowUs);
}
}  // namespace pen
#endif
