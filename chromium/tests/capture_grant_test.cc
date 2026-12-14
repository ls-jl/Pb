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
#include "pen_capture_grant.h"
#include "pen_web_dialog_state.h"
#include <cassert>
#include <functional>

int main() {
  for (unsigned first = 0; first < 8; ++first) {
    pen::CaptureGrant grant;
    for (unsigned query = 0; query < 8; ++query) assert(!grant.Allows(query, 1));
    grant.Grant(first, 1);
    for (unsigned query = 0; query < 8; ++query) {
      bool valid = first > 0 && first < 4 && query > 0 && query < 4;
      assert(grant.Allows(query, 1) == (valid && (query & first) == query));
      assert(!grant.Allows(query, 0));
      assert(!grant.Allows(query, 2));
    }
    grant.Grant(1, 2);
    assert(grant.Allows(1, 2));
    assert(!grant.Allows(2, 2));  // A new epoch does not inherit old video consent.
    grant.Grant(2, 2);
    assert(grant.Allows(3, 2));
    grant.Grant(4, 2);
    grant.Grant(3, 0);
    assert(grant.Allows(3, 2));
    assert(!grant.Allows(3, 1));
    pen::CaptureGrant other_document;
    assert(!other_document.Allows(3, 2));
  }
  // The same detach-before-close implementation is used by CapturePrompt.
  // A late click must not close a replacement prompt, even on reentry.
  std::function<void(bool)> pending;
  uint64_t serial = 1;
  int denied = 0, allowed = 0;
  pending = [&](bool accept) { accept ? ++allowed : ++denied; };
  auto run = [](auto callback) { callback(false); };
  assert(pen::CompleteWebDialog(1, serial, pending, [&] {
    assert(!pending);
    ++serial;
    pending = [&](bool accept) { accept ? ++allowed : ++denied; };
  }, run));
  assert(denied == 1 && allowed == 0 && pending);
  assert(!pen::CompleteWebDialog(1, serial, pending, [] { assert(false); }, run));
  assert(pen::CompleteWebDialog(2, serial, pending, [] {}, [](auto callback) { callback(true); }));
  assert(allowed == 1 && denied == 1 && !pending);
}
