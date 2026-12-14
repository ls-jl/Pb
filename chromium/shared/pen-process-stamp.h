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
// Bounded Linux process identity shared by the producer and native reader.
#ifndef PEN_PROCESS_STAMP_H
#define PEN_PROCESS_STAMP_H
#include <cerrno>
#include <cstdint>
#include <cstdlib>
#include <fcntl.h>
#include <limits>
#include <sstream>
#include <string>
#include <time.h>
#include <unistd.h>
namespace pen {
struct ProcessStamp {
  uint32_t pid = 0, parent = 0, group = 0;
  uint64_t birth = 0;
  char state = 0;
};
inline bool StampNumber(const std::string& text, uint64_t& value) {
  if (text.empty()) return false;
  uint64_t result = 0;
  for (char digit : text) {
    if (digit < '0' || digit > '9' ||
        result > (std::numeric_limits<uint64_t>::max() - (digit - '0')) / 10) return false;
    result = result * 10 + (digit - '0');
  }
  value = result; return true;
}
inline bool ParseProcessStamp(const std::string& text, uint32_t expected, ProcessStamp& result) {
  auto open = text.find(" ("); auto close = text.rfind(')');
  uint64_t pid = 0;
  if (open == std::string::npos || close == std::string::npos || close <= open ||
      !StampNumber(text.substr(0, open), pid) || pid != expected || expected <= 1) return false;
  std::istringstream input(text.substr(close + 1));
  std::string word; ProcessStamp stamp; stamp.pid = expected;
  for (int field = 3; field <= 22; ++field) {
    if (!(input >> word)) return false;
    if (field == 3) {
      if (word.size() != 1) return false;
      stamp.state = word[0];
    } else if (field == 4 || field == 5 || field == 22) {
      uint64_t number = 0;
      if (!StampNumber(word, number) || !number) return false;
      if (field == 22) stamp.birth = number;
      else {
        if (number > 2147483647u) return false;
        if (field == 4) stamp.parent = static_cast<uint32_t>(number);
        else stamp.group = static_cast<uint32_t>(number);
      }
    }
  }
  if (stamp.state == 'Z' || stamp.state == 'X' || stamp.state == 'T' || stamp.state == 't') return false;
  result = stamp; return true;
}
// read(2) is bounded by the remaining stack buffer; reject a full/oversize file.
#if defined(__clang__)
#pragma clang unsafe_buffer_usage begin
#endif
inline bool ReadProcessStamp(uint32_t pid, ProcessStamp& stamp) {
  if (pid <= 1 || pid > 2147483647u) return false;
  std::string path = "/proc/" + std::to_string(pid) + "/stat";
  int fd = open(path.c_str(), O_RDONLY | O_CLOEXEC | O_NOFOLLOW);
  if (fd < 0) return false;
  char buffer[4097]; size_t size = 0; bool ok = true;
  while (size < sizeof(buffer)) {
    ssize_t count = read(fd, buffer + size, sizeof(buffer) - size);
    if (count < 0 && errno == EINTR) continue;
    if (count < 0) { ok = false; break; }
    if (!count) break;
    size += static_cast<size_t>(count);
  }
  close(fd);
  return ok && size && size < sizeof(buffer) && ParseProcessStamp(std::string(buffer, size), pid, stamp);
}
#if defined(__clang__)
#pragma clang unsafe_buffer_usage end
#endif
inline uint64_t RendererMonotonicUs() {
  struct timespec now;
  if (clock_gettime(CLOCK_MONOTONIC, &now) || now.tv_sec < 0) return 0;
  return static_cast<uint64_t>(now.tv_sec) * 1000000u + static_cast<uint64_t>(now.tv_nsec) / 1000u;
}
}  // namespace pen
#endif
