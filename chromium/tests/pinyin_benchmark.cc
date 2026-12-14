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
// One Linux host trial. Only the public engine header is shared with the decoder.
#include "pen_browser/input_method/pen_pinyin_engine.h"

#include <chrono>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

namespace {

// VmHWM belongs to the address space created by exec. Unlike wait4/ru_maxrss
// it cannot include the Python parent's pre-exec RSS or an earlier compiler.
long PeakKiB() {
  std::ifstream status("/proc/self/status");
  std::string key;
  while (status >> key) {
    if (key == "VmHWM:") {
      long kib;
      if (status >> kib)
        return kib;
    }
    std::getline(status, key);
  }
  return 0;
}

struct Sample {
  long long ns;
  size_t rank;
};

}  // namespace

int main(int argc, char** argv) {
  if (argc != 2) {
    std::cerr << "Use benchmark_pinyin_decoder.py to supply the typing trace\n";
    return 2;
  }
  size_t count;
  if (!(std::cin >> count) || !count)
    return 2;
  std::vector<Sample> samples;
  samples.reserve(count);
  {
    pen::PinyinEngine engine(argv[1], "");
    for (size_t i = 0; i < count; ++i) {
      std::string raw, fixed, target;
      bool nine, correction;
      if (!(std::cin >> nine >> correction >> raw >> fixed >> target))
        return 2;
      if (fixed == "-")
        fixed.clear();

      using Clock = std::chrono::steady_clock;
      const auto start = Clock::now();
      const auto result = engine.Query(raw, nine, correction, fixed);
      const auto elapsed = Clock::now() - start;
      if (!result.ok || !result.error.empty() || result.candidates.size() > 48) {
        std::cerr << "Query failed at stroke " << i << ": " << result.error << '\n';
        return 1;
      }
      size_t rank = 0;
      if (target != "-") {
        for (size_t j = 0; j < result.candidates.size(); ++j) {
          const auto& c = result.candidates[j];
          if (c.text == target && c.consumed == raw.size()) {
            rank = j + 1;
            break;
          }
        }
      }
      samples.push_back(
          {std::chrono::duration_cast<std::chrono::nanoseconds>(elapsed).count(), rank});
    }
  }
  const long peak = PeakKiB();
  if (peak <= 0) {
    std::cerr << "No VmHWM in /proc/self/status\n";
    return 1;
  }
  std::cout << peak << '\n';
  for (const auto& s : samples)
    std::cout << s.ns << ' ' << s.rank << '\n';
  return std::cout ? 0 : 1;
}
