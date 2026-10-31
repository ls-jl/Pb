// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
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
