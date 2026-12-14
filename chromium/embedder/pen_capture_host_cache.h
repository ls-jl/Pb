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
#ifndef PEN_CAPTURE_HOST_CACHE_H_
#define PEN_CAPTURE_HOST_CACHE_H_
#include "pen-capture-host.h"
#include <mutex>

namespace pen {
struct CaptureHostSample {
  CaptureHostState state;
  uint64_t sequence = 0, revocations = 0, started_us = 0, completed_us = 0;
};

// The worker publishes directly; authority must not wait behind UI replies or
// unrelated ALSA IO. The original observation timestamp is never refreshed.
class CaptureHostCache {
 public:
  template<class Read> bool Sample(Read read) {
    {
      std::lock_guard<std::mutex> lock(mutex_);
      if (!active_ || reading_) return false;
      reading_ = true;
    }
    const auto started = CaptureNowUs();
    const auto state = read();
    const auto completed = CaptureNowUs();
    std::lock_guard<std::mutex> lock(mutex_);
    reading_ = false;
    if (!active_) return false;
    // An old cached timestamp expiring is not evidence that the newly read
    // file was invalid. Fresh() still rejects stale data while IO is pending.
    const bool lost = sample_.state.allowed && !state.allowed;
    sample_ = {state, sample_.sequence + 1, sample_.revocations + lost, started, completed};
    return true;
  }
  CaptureHostSample Load() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return sample_;
  }
  bool Active() const {
    std::lock_guard<std::mutex> lock(mutex_);
    return active_;
  }
  void Cancel() {
    std::lock_guard<std::mutex> lock(mutex_);
    active_ = false;
    sample_.state = {};
  }
 private:
  mutable std::mutex mutex_;
  bool active_ = true, reading_ = false;
  CaptureHostSample sample_;
};
}  // namespace pen
#endif
