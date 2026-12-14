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
#ifndef PEN_BROWSER_KEYBOARD_QUEUE_H_
#define PEN_BROWSER_KEYBOARD_QUEUE_H_

#include <algorithm>
#include <cstdint>
#include <optional>
#include <string>
#include <utility>

namespace pen {
// Complete text states, not edit deltas. A terminal's explicit text wins over
// the last incremental state, including when it is empty or has an older seq.
class KeyboardQueue {
 public:
  KeyboardQueue();
  ~KeyboardQueue();
  struct Edit {
    uint64_t sequence;
    std::string text;
    bool terminal;
  };
  bool Offer(uint64_t sequence, std::string text, bool terminal) {
    if (terminal_ || (!terminal && sequence <= sequence_)) return false;
    sequence_ = terminal ? std::max(sequence, sequence_ + 1) : sequence;
    terminal_ = terminal;
    latest_ = Edit{sequence_, std::move(text), terminal};
    return true;
  }
  std::optional<Edit> Take() { return std::exchange(latest_, std::nullopt); }
  bool terminal() const { return terminal_; }
 private:
  uint64_t sequence_ = 0;
  bool terminal_ = false;
  std::optional<Edit> latest_;
};
}  // namespace pen
#endif
