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
#include "../runtime/pen-memory-safety.h"
#include <cassert>
#include <cstdio>
#include <sys/wait.h>

int main() {
  const std::string safe = "MemTotal: 1048576 kB\nMemAvailable: 300000 kB\nSwapTotal: 524284 kB\nSwapFree: 524284 kB\n";
  auto memory = pen::ParseSystemMemory(safe);
  assert(memory && memory->swap_free_kib == 524284);
  for (const auto& bad : {"", "MemTotal: 1 kB\n", "MemTotal: -1 kB\n"})
    assert(!pen::ParseSystemMemory(bad));
  assert(!pen::ParseSystemMemory(safe + "SwapFree: 10 kB\n"));
  auto bad = safe; bad.replace(bad.find("300000"), 6, "99999999");
  assert(!pen::ParseSystemMemory(bad));
  bad = safe; bad.replace(bad.find("kB"), 2, "MB");
  assert(!pen::ParseSystemMemory(bad));
  bad = safe; bad.replace(bad.find("300000"), 6, "18446744073709551616");
  assert(!pen::ParseSystemMemory(bad));
  assert(!pen::ReadSystemMemory("/definitely/missing/meminfo"));
  assert(pen::ReadSystemMemory());
  using Clock = pen::MemoryEmergency::Clock;
  const auto began = Clock::now();
  auto at = [&](int ms) { return began + std::chrono::milliseconds(ms); };
  pen::SystemMemorySnapshot low{1048576, 40 * 1024, 524284, 32 * 1024};
  pen::MemoryEmergency guard;
  assert(!guard.Observe(low, at(0)));
  assert(!guard.Observe(low, at(500)));
  assert(!guard.Observe(low, at(1500)));
  assert(!guard.Observe(low, at(2000)));
  low.available_kib = 3 * 1024;
  low.swap_free_kib = 4;
  for (int i = 0; i < 15; ++i) assert(!guard.Observe(low, at(2500+i*500)));
  low.swap_free_kib = 0;
  for (int i = 0; i < 20; ++i) assert(!guard.Observe(low, at(10000+i*500)));
  assert(guard.Observe(low, at(20000)));
  assert(guard.Observe(memory, at(20500)));  // Cannot restart/rearm this session.
  for (int reset : {0, 1, 2}) {
    pen::MemoryEmergency interrupted;
    for (int i = 0; i <= 9; ++i) assert(!interrupted.Observe(low, at(i*1000)));
    if (reset == 0) assert(!interrupted.Observe(std::nullopt, at(9500)));
    if (reset == 1) assert(!interrupted.Observe(memory, at(9500)));
    assert(!interrupted.Observe(low, at(11000)));
  }
  pen::MemoryEmergency clock_jump;
  assert(!clock_jump.Observe(low, at(1000)));
  assert(!clock_jump.Observe(low, at(0)));
  assert(!clock_jump.Observe(low, at(1000)));
  pen::MemoryEmergency immediate;
  low.available_kib = 23 * 1024;
  for (int i = 0; i < 16; ++i) assert(!immediate.Observe(low, at(i*1000)));
  pen::MemoryEmergency reclaimable;
  low.swap_free_kib = 128 * 1024;
  for (int i = 0; i < 10; ++i) assert(!reclaimable.Observe(low, at(i * 1000)));

  // A real child, not the test runner or unrelated processes, receives the
  // positive score. No privileged negative score or artificial OOM is used.
  assert(!pen::PreferBrowserOomVictim(0));
  assert(!pen::PreferBrowserOomVictim(getpid()));
  int ready[2]; assert(pipe(ready) == 0);
  const auto child = fork(); assert(child >= 0);
  if (!child) { close(ready[1]); char byte; (void)read(ready[0], &byte, 1); _exit(0); }
  close(ready[0]);
  assert(pen::PreferBrowserOomVictim(child));
  assert(pen::PreferBrowserOomVictim(child));
  char path[100]; std::snprintf(path, sizeof(path), "/proc/%d/oom_score_adj", child);
  FILE* file = std::fopen(path, "r"); assert(file);
  int score = 0; assert(std::fscanf(file, "%d", &score) == 1 && score >= 800); std::fclose(file);
  close(ready[1]); int status; assert(waitpid(child, &status, 0) == child && WIFEXITED(status));
  return 0;
}
