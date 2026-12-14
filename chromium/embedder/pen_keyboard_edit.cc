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
