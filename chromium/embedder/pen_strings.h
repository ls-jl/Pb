// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_STRINGS_H_
#define PEN_BROWSER_STRINGS_H_
#include <string>
#include <string_view>
namespace pen {
std::u16string Localized(std::string_view id, bool english);
}  // namespace pen
#endif
