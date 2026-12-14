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
#pragma once

#include <cerrno>
#include <chrono>
#include <cstdlib>
#include <cstdint>
#include <fcntl.h>
#include <optional>
#include <string>
#include <string_view>
#include <sys/types.h>
#include <unistd.h>

namespace pen {

struct SystemMemorySnapshot {
  uint64_t total_kib = 0;
  uint64_t available_kib = 0;
  uint64_t swap_total_kib = 0;
  uint64_t swap_free_kib = 0;
};

inline std::optional<SystemMemorySnapshot> ParseSystemMemory(std::string_view text) {
  SystemMemorySnapshot value;
  unsigned seen = 0;
  while (!text.empty()) {
    const auto end = text.find('\n');
    auto line = text.substr(0, end);
    text = end == text.npos ? std::string_view{} : text.substr(end + 1);
    const auto colon = line.find(':');
    if (colon == line.npos) continue;
    const auto name = line.substr(0, colon);
    uint64_t* output = nullptr;
    unsigned bit = 0;
    if (name == "MemTotal") { output = &value.total_kib; bit = 1; }
    else if (name == "MemAvailable") { output = &value.available_kib; bit = 2; }
    else if (name == "SwapTotal") { output = &value.swap_total_kib; bit = 4; }
    else if (name == "SwapFree") { output = &value.swap_free_kib; bit = 8; }
    else continue;
    if (seen & bit) return std::nullopt;
    seen |= bit;
    line.remove_prefix(colon + 1);
    while (!line.empty() && (line.front() == ' ' || line.front() == '\t')) line.remove_prefix(1);
    if (line.empty() || line.front() < '0' || line.front() > '9') return std::nullopt;
    const std::string number(line);
    char* end_number = nullptr;
    errno = 0;
    *output = std::strtoull(number.c_str(), &end_number, 10);
    if (errno || end_number == number.c_str()) return std::nullopt;
    line.remove_prefix(end_number - number.c_str());
    while (!line.empty() && (line.front() == ' ' || line.front() == '\t')) line.remove_prefix(1);
    if (line != "kB") return std::nullopt;
  }
  if (seen != 15 || !value.total_kib || value.available_kib > value.total_kib ||
      value.swap_free_kib > value.swap_total_kib) return std::nullopt;
  return value;
}

inline std::optional<SystemMemorySnapshot> ReadSystemMemory(const char* path = "/proc/meminfo") {
  const int fd = open(path, O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
  if (fd < 0) return std::nullopt;
  char data[8192];
  size_t used = 0;
  bool complete = false;
  for (unsigned attempt = 0; attempt < 8 && used < sizeof(data); ++attempt) {
    const auto count = read(fd, data + used, sizeof(data) - used);
    if (!count) { complete = true; break; }
    if (count < 0) break;
    used += static_cast<size_t>(count);
  }
  close(fd);
  return complete ? ParseSystemMemory(std::string_view(data, used)) : std::nullopt;
}

// Last-resort containment, not another cache/GC pressure voter or a per-page
// memory limit. A new object belongs to one supervisor session; once tripped,
// it cannot rearm itself and create a restart loop.
class MemoryEmergency {
 public:
  using Clock = std::chrono::steady_clock;
  bool Observe(const std::optional<SystemMemorySnapshot>& sample, Clock::time_point now) {
    if (tripped_) return true;
    if (!sample || (last_ && (now < *last_ || now - *last_ > std::chrono::milliseconds(1500)))) {
      low_since_.reset();
    }
    last_ = now;
    if (!sample) return false;
    // Leave warning/critical pressure to the cache owners. MemAvailable
    // already includes reclaimable pages; SwapCached is not free swap space.
    if (sample->available_kib <= 4 * 1024 && sample->swap_free_kib == 0) {
      if (!low_since_) low_since_ = now;
      if (now - *low_since_ >= std::chrono::seconds(10)) return tripped_ = true;
    } else low_since_.reset();
    return false;
  }
 private:
  bool tripped_ = false;
  std::optional<Clock::time_point> last_, low_since_;
};

// Caller must own this unreaped posix_spawn child (and hence pin its PID).
// Raise only the browser's OOM preference; never protect ourselves by writing
// negative scores to MiniApp/system services, or lower an existing higher score.
inline bool PreferBrowserOomVictim(pid_t child) {
  if (child <= 1 || child == getpid()) return false;
  const std::string path = "/proc/" + std::to_string(child) + "/oom_score_adj";
  const int fd = open(path.c_str(), O_RDWR | O_NOFOLLOW | O_CLOEXEC);
  if (fd < 0) return false;
  char text[32];
  auto read_score = [&]() -> std::optional<int> {
    if (lseek(fd, 0, SEEK_SET) < 0) return std::nullopt;
    const auto count = read(fd, text, sizeof(text));
    if (count <= 0 || count >= static_cast<ssize_t>(sizeof(text))) return std::nullopt;
    text[count - (text[count - 1] == '\n')] = '\0';
    char* end = nullptr;
    errno = 0;
    const long score = std::strtol(text, &end, 10);
    if (errno || end == text || *end || score < -1000 || score > 1000)
      return std::nullopt;
    return static_cast<int>(score);
  };
  auto score = read_score();
  bool valid = score.has_value();
  if (valid && *score < 800) {
    valid = lseek(fd, 0, SEEK_SET) == 0 && write(fd, "800", 3) == 3;
    score = valid ? read_score() : std::nullopt;
  }
  valid = valid && score && *score >= 800;
  close(fd);
  return valid;
}

}  // namespace pen
