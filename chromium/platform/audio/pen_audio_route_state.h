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
#ifndef PEN_BROWSER_PLATFORM_PEN_AUDIO_ROUTE_STATE_H_
#define PEN_BROWSER_PLATFORM_PEN_AUDIO_ROUTE_STATE_H_

#include <algorithm>
#include <array>
#include <cstdint>
#include <set>
#include <string>
#include <utility>
#include <vector>

namespace pen {

// Empty address is the qualified firmware speaker. This state lives above
// AudioService so a utility process restart cannot forget the output guard.
class AudioRouteState {
 public:
  AudioRouteState();
  ~AudioRouteState();

  void SetEndpoints(std::vector<std::string> addresses,
                    const std::vector<std::string>& removed = {}) {
    const bool disconnected = !target_.empty() &&
        std::ranges::find(removed, target_) != removed.end();
    if (addresses == endpoints_ && removed.empty())
      return;
    endpoints_ = std::move(addresses);
    std::erase_if(failed_, [this, &removed](const std::string& address) {
      return !Contains(address) || std::ranges::find(removed, address) != removed.end();
    });
    if (!target_.empty() && (disconnected || !Contains(target_)))
      LostBluetooth(target_);
    Follow();
  }

  void Select(std::string address) {
    if (!address.empty() && !Contains(address))
      return;
    speaker_only_ = address.empty();
    ResetSpeakerRetry();
    failed_.clear();
    Change(std::move(address));
  }

  void FollowAutomatically() {
    ResetSpeakerRetry();
    speaker_only_ = false;
    failed_.clear();
    if (target_.empty())
      Follow();
  }

  void ReconnectService() {
    ++generation_;
    ready_ = false;
    unavailable_ = false;
  }

  void Retry() {
    ResetSpeakerRetry();
    failed_.clear();
    ReconnectService();
  }

  void ServiceLost() {
    ResetSpeakerRetry();
    // The PCM might already be playing even if its open reply was still in IPC.
    if (!target_.empty())
      guard_ = true;
    ReconnectService();
  }

  void PlaybackFailed(uint64_t generation) {
    if (generation != generation_)
      return;
    ready_ = false;
    unavailable_ = true;
    if (!target_.empty()) {
      failed_.insert(target_);
      LostBluetooth(target_);
    } else {
      // An earlier successful open reply cannot revive a failed physical PCM.
      ++generation_;
    }
  }

  void Result(uint64_t generation, bool ready) {
    if (generation != generation_)
      return;
    if (!ready) {
      ready_ = false;
      unavailable_ = true;
      if (!target_.empty()) {
        failed_.insert(target_);
        LostBluetooth(target_);
      } else {
        guard_ = true;
      }
      return;
    }
    ready_ = true;
    unavailable_ = false;
    ResetSpeakerRetry();
  }

  int TakeSpeakerRetryDelay() {
    if (!CanRetrySpeaker() || speaker_retry_generation_ == generation_ ||
        speaker_retry_attempts_ >= 3)
      return 0;
    constexpr std::array delays = {250, 1000, 3000};
    speaker_retry_generation_ = generation_;
    return delays.at(speaker_retry_attempts_++);
  }

  bool RetrySpeaker(uint64_t generation) {
    if (generation != generation_ || speaker_retry_generation_ != generation ||
        !CanRetrySpeaker())
      return false;
    speaker_retry_generation_ = 0;
    ReconnectService();
    return true;
  }

  void CancelSpeakerRetry() { speaker_retry_generation_ = 0; }

  void Restore() {
    if (!ready_)
      return;
    guard_ = false;
    user_muted_ = false;
    ReconnectService();
  }

  void ToggleMute() {
    ResetSpeakerRetry();
    if (muted()) {
      Restore();
    } else {
      user_muted_ = true;
      ReconnectService();
    }
  }

  const std::string& target() const { return target_; }
  uint64_t generation() const { return generation_; }
  bool ready() const { return ready_; }
  bool unavailable() const { return unavailable_; }
  bool muted() const { return guard_ || user_muted_; }
  bool protected_mute() const { return guard_; }
  // False while the output follows connected headsets automatically.
  bool speaker_only() const { return speaker_only_; }

 private:
  bool CanRetrySpeaker() const {
    return target_.empty() && unavailable_ && !ready_ && !muted();
  }

  void ResetSpeakerRetry() {
    speaker_retry_attempts_ = 0;
    speaker_retry_generation_ = 0;
  }

  bool Contains(const std::string& address) const {
    return std::ranges::find(endpoints_, address) != endpoints_.end();
  }

  void Change(std::string address) {
    target_ = std::move(address);
    ReconnectService();
  }

  void LostBluetooth(const std::string& address) {
    guard_=true;
    for (auto candidate = endpoints_.rbegin(); candidate != endpoints_.rend(); ++candidate) {
      if (*candidate != address && !failed_.contains(*candidate)) {
        Change(*candidate);
        return;
      }
    }
    speaker_only_ = true;
    Change({});
  }

  void Follow() {
    if (!speaker_only_ && !guard_ && target_.empty() && endpoints_.size() == 1 &&
        !failed_.contains(endpoints_.front()))
      Change(endpoints_.front());
  }

  std::vector<std::string> endpoints_;
  std::string target_;
  std::set<std::string> failed_;
  uint64_t generation_ = 1;
  uint64_t speaker_retry_generation_ = 0;
  unsigned speaker_retry_attempts_ = 0;
  bool ready_ = false, unavailable_ = false, guard_ = false, user_muted_ = false;
  bool speaker_only_ = false;
};

}  // namespace pen
#endif
