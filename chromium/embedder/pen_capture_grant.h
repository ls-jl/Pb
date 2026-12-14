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
#ifndef PEN_BROWSER_CAPTURE_GRANT_H_
#define PEN_BROWSER_CAPTURE_GRANT_H_
#include <cstdint>
namespace pen {
// Stored in DocumentUserData; a context epoch revokes every document without
// keeping a second collection of frames or retaining a destroyed document.
class CaptureGrant {
 public:
  void Grant(unsigned mask, uint64_t epoch) {
    if (!Valid(mask) || !epoch) return;
    if (epoch_ != epoch) mask_ = blocked_ = 0;
    epoch_ = epoch;
    mask_ |= mask;
    blocked_ &= ~mask;
  }
  bool Allows(unsigned mask, uint64_t epoch) const {
    return Valid(mask) && epoch && epoch == epoch_ && (mask_ & mask) == mask;
  }
  void Block(unsigned mask, uint64_t epoch) {
    if (!Valid(mask) || !epoch) return;
    if (epoch_ != epoch) mask_ = blocked_ = 0;
    epoch_ = epoch;
    mask_ &= ~mask;
    blocked_ |= mask;
  }
  bool Blocked(unsigned mask, uint64_t epoch) const {
    return Valid(mask) && epoch && epoch == epoch_ && (blocked_ & mask);
  }
  void Reset(unsigned mask, uint64_t epoch) {
    if (!Valid(mask) || epoch != epoch_) return;
    mask_ &= ~mask;
    blocked_ &= ~mask;
  }
 private:
  static bool Valid(unsigned mask) { return mask && !(mask & ~3u); }
  uint64_t epoch_ = 0;
  unsigned mask_ = 0;
  unsigned blocked_ = 0;
};
}  // namespace pen
#endif
