// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_KEYBOARD_CLIPBOARD_H_
#define PEN_BROWSER_KEYBOARD_CLIPBOARD_H_

#include <cstdint>
#include <deque>
#include <string>

namespace pen {
// Bounded, most-recent-first editor history, following PenChat's editor model.
// The BrowserContext owns this object; it never enters preferences or logs.
class KeyboardClipboard {
 public:
  KeyboardClipboard();
  ~KeyboardClipboard();
  bool Copy(const std::u16string& value);
  uint64_t revision() const { return revision_; }
  bool empty() const { return entries_.empty(); }
  const auto& entries() const { return entries_; }
 private:
  static constexpr size_t kMaxUnits = 512 * 1024 / sizeof(char16_t);
  std::deque<std::u16string> entries_;
  uint64_t revision_ = 0;
};
}  // namespace pen
#endif
