// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_keyboard_clipboard.h"

#include <algorithm>
#include <utility>

namespace pen {
KeyboardClipboard::KeyboardClipboard()=default;
KeyboardClipboard::~KeyboardClipboard()=default;

bool KeyboardClipboard::Copy(std::u16string value) {
  if (value.empty() || value.size()>kMaxUnits) return false;
  std::erase(entries_,value);
  entries_.push_front(std::move(value));
  size_t total=0;
  for (const auto& entry:entries_) total+=entry.size();
  while (entries_.size()>20 || total>kMaxUnits) {
    total-=entries_.back().size();
    entries_.pop_back();
  }
  return true;
}
}  // namespace pen
