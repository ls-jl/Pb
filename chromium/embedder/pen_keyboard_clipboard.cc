// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_keyboard_clipboard.h"

#include <algorithm>
#include <utility>

namespace pen {
KeyboardClipboard::KeyboardClipboard()=default;
KeyboardClipboard::~KeyboardClipboard()=default;

bool KeyboardClipboard::Copy(const std::u16string& value) {
  if (value.empty() || value.size()>kMaxUnits) return false;
  if (!empty() && entries_.front()==value) return true;
  auto copy=value;
  std::erase(entries_,copy);
  entries_.push_front(std::move(copy));
  ++revision_;
  size_t total=0;
  for (const auto& entry:entries_) total+=entry.size();
  while (entries_.size()>20 || total>kMaxUnits) {
    total-=entries_.back().size();
    entries_.pop_back();
  }
  return true;
}
}  // namespace pen
