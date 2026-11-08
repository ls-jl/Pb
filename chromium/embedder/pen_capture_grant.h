// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
