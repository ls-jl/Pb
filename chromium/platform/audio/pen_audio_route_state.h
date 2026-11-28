// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_BROWSER_PLATFORM_PEN_AUDIO_ROUTE_STATE_H_
#define PEN_BROWSER_PLATFORM_PEN_AUDIO_ROUTE_STATE_H_

#include <algorithm>
#include <cstdint>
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

  void SetEndpoints(std::vector<std::string> addresses) {
    if (addresses == endpoints_)
      return;
    endpoints_ = std::move(addresses);
    if (!Contains(failed_))
      failed_.clear();
    if (!target_.empty() && !Contains(target_))
      LostBluetooth(target_);
    Follow();
  }

  void Select(std::string address) {
    if (!address.empty() && !Contains(address))
      return;
    speaker_only_ = address.empty();
    failed_.clear();
    Change(std::move(address));
  }

  void FollowAutomatically() {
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

  void ServiceLost() {
    // The PCM might already be playing even if its open reply was still in IPC.
    if (!target_.empty())
      Protect(target_);
    ReconnectService();
  }

  void PlaybackFailed(uint64_t generation) {
    if (generation != generation_)
      return;
    ready_ = false;
    unavailable_ = true;
    if (!target_.empty()) {
      failed_ = target_;
      LostBluetooth(target_);
    }
  }

  void Result(uint64_t generation, bool ready) {
    if (generation != generation_)
      return;
    if (!ready) {
      ready_ = false;
      unavailable_ = true;
      if (!target_.empty()) {
        failed_ = target_;
        if (!last_bluetooth_.empty() || guard_)
          LostBluetooth(last_bluetooth_.empty() ? target_ : last_bluetooth_);
        else
          Change({});
      }
      return;
    }
    ready_ = true;
    unavailable_ = false;
    last_bluetooth_ = target_;
    if (!target_.empty() && guard_ && target_ == lost_) {
      guard_ = false;
      notice_ = false;
      ReconnectService();
    }
  }

  void DismissNotice() {
    notice_ = false;
    Follow();
  }

  void KeepMuted() {
    notice_ = false;
    user_muted_ = true;
    Follow();
  }

  void Restore() {
    if (!ready_)
      return;
    notice_ = false;
    guard_ = false;
    user_muted_ = false;
    lost_.clear();
    ReconnectService();
  }

  void ToggleMute() {
    if (muted()) {
      Restore();
    } else {
      user_muted_ = true;
      ReconnectService();
    }
  }

  const std::string& target() const { return target_; }
  uint64_t generation() const { return generation_; }
  uint64_t loss() const { return loss_; }
  bool ready() const { return ready_; }
  bool unavailable() const { return unavailable_; }
  bool muted() const { return guard_ || user_muted_; }
  bool notice() const { return notice_; }

 private:
  bool Contains(const std::string& address) const {
    return std::ranges::find(endpoints_, address) != endpoints_.end();
  }

  void Change(std::string address) {
    target_ = std::move(address);
    ReconnectService();
  }

  void Protect(const std::string& address) {
    if (!guard_) {
      guard_ = true;
      notice_ = true;
      lost_ = address;
      ++loss_;
    }
  }

  void LostBluetooth(const std::string& address) {
    Protect(address);
    last_bluetooth_.clear();
    Change({});
  }

  void Follow() {
    if (!speaker_only_ && target_.empty() && endpoints_.size() == 1 &&
        endpoints_.front() != failed_ &&
        (!guard_ || !notice_ || endpoints_.front() == lost_))
      Change(endpoints_.front());
  }

  std::vector<std::string> endpoints_;
  std::string target_, last_bluetooth_, lost_, failed_;
  uint64_t generation_ = 1;
  uint64_t loss_ = 0;
  bool ready_ = false, unavailable_ = false, guard_ = false, user_muted_ = false;
  bool notice_ = false, speaker_only_ = false;
};

}  // namespace pen
#endif
