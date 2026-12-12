// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_keyboard_edit.h"

namespace pen {
KeyboardTextSnapshot::KeyboardTextSnapshot()
    : value_(std::make_shared<const std::u16string>()) {}
KeyboardTextSnapshot::KeyboardTextSnapshot(const KeyboardTextSnapshot&) = default;
KeyboardTextSnapshot& KeyboardTextSnapshot::operator=(const KeyboardTextSnapshot&) = default;
KeyboardTextSnapshot::~KeyboardTextSnapshot() = default;

bool KeyboardTextSnapshot::Update(std::u16string text) {
  if (text == *value_) return false;
  value_ = std::make_shared<const std::u16string>(std::move(text));
  ++revision_;
  return true;
}
}  // namespace pen
