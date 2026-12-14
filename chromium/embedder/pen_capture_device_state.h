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
#ifndef PEN_CAPTURE_DEVICE_STATE_H_
#define PEN_CAPTURE_DEVICE_STATE_H_
#include <map>
#include <utility>

namespace pen {
struct CaptureRequestKey {
  int process = -1, frame = -1, request = -1;
  bool operator==(const CaptureRequestKey& other) const {
    return process == other.process && frame == other.frame && request == other.request;
  }
};

// Blink's pinned UserMediaClient uses a renderer-global monotonic request ID.
// Keep the high-water mark per live RFH: different frames may finish consent
// out of order, but an old ID cannot be rebound to a new document/lease.
class CaptureRequestSequence {
 public:
  CaptureRequestSequence();
  ~CaptureRequestSequence();
  CaptureRequestSequence(const CaptureRequestSequence&) = delete;
  CaptureRequestSequence& operator=(const CaptureRequestSequence&) = delete;
  bool Accept(CaptureRequestKey key) {
    if (key.process <= 0 || key.frame < 0 || key.request < 0) return false;
    const auto frame = std::make_pair(key.process, key.frame);
    auto found = highest_.find(frame);
    if (found != highest_.end() && key.request <= found->second) return false;
    highest_[frame] = key.request;
    return true;
  }
  // Native RFH routing IDs are not reused within a renderer lifetime. Never
  // clear on navigation; only a real RenderFrameDeleted retires this key.
  void ForgetFrame(int process, int frame) { highest_.erase({process, frame}); }
  void Clear() { highest_.clear(); }
 private:
  std::map<std::pair<int, int>, int> highest_;
};

inline bool CaptureDropDevice(unsigned& remaining, unsigned closed) {
  if ((closed != 1 && closed != 2) || !(remaining & closed)) return false;
  remaining &= ~closed;
  return true;
}
}  // namespace pen
#endif
