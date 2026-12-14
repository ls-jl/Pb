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
#include "pen_browser/pen_audio_routes.h"
#include "pen_browser/pen_preferences.h"

#include <algorithm>
#include <utility>

#include "base/functional/bind.h"
#include "base/logging.h"
#include "base/task/thread_pool.h"
#include "content/public/browser/audio_service.h"

namespace pen {

AudioRoutes::AudioRoutes(std::string workdir,int gain_percent,base::RepeatingCallback<void(bool)> changed)
    : changed_(std::move(changed)),
      monitor_(base::ThreadPool::CreateSequencedTaskRunner(
                   {base::MayBlock(), base::TaskPriority::USER_VISIBLE}),
               std::move(workdir)),
      gain_percent_(std::clamp(gain_percent,kAudioGainMin,kAudioGainMax)) {
  poll_timer_.Start(FROM_HERE, base::Milliseconds(250), this, &AudioRoutes::Poll);
  Poll();
}

AudioRoutes::~AudioRoutes() = default;

void AudioRoutes::Poll() {
  if (poll_pending_)
    return;
  poll_pending_ = true;
  monitor_.AsyncCall(&BluetoothDevices::Poll)
      .Then(base::BindOnce(&AudioRoutes::Observed, weak_.GetWeakPtr()));
}

void AudioRoutes::Observed(BluetoothSnapshot snapshot) {
  poll_pending_ = false;
  const bool host_changed = host_accepts_input_ != snapshot.host_accepts_input;
  host_accepts_input_ = snapshot.host_accepts_input;
  if (!snapshot.endpoints_changed) {
    if (!host_changed)
      return;
    if (!host_accepts_input_) {
      speaker_retry_timer_.Stop();
      state_.CancelSpeakerRetry();
    } else {
      ScheduleSpeakerRetry();
    }
    changed_.Run(false);
    return;
  }
  const auto old_generation = state_.generation();
  std::vector<BluetoothOutput> ordered;
  const auto address = &BluetoothOutput::address;
  for (const auto& old : outputs_) {
    auto live = std::ranges::find(snapshot.outputs, old.address, address);
    if (live != snapshot.outputs.end() &&
        std::ranges::find(snapshot.removed, old.address) == snapshot.removed.end())
      ordered.push_back(*live);
  }
  for (auto& live : snapshot.outputs) {
    if (std::ranges::find(ordered, live.address, address) == ordered.end())
      ordered.push_back(std::move(live));
  }
  const bool endpoints_changed = outputs_ != ordered;
  outputs_ = std::move(ordered);
  std::vector<std::string> addresses;
  for (const auto& item : outputs_)
    addresses.push_back(item.address);
  state_.SetEndpoints(std::move(addresses), snapshot.removed);
  if (!host_accepts_input_ || old_generation != state_.generation()) {
    speaker_retry_timer_.Stop();
    state_.CancelSpeakerRetry();
  }
  Apply();
  ScheduleSpeakerRetry();
  const bool changed = endpoints_changed || old_generation != state_.generation();
  if (changed || host_changed)
    changed_.Run(changed);
}

void AudioRoutes::Select(std::string address) {
  const auto previous = state_.generation();
  state_.Select(std::move(address));
  if (previous != state_.generation()) speaker_retry_timer_.Stop();
  Apply();
  changed_.Run(true);
}

void AudioRoutes::Follow() {
  speaker_retry_timer_.Stop();
  state_.FollowAutomatically();
  Apply();
  changed_.Run(true);
}

void AudioRoutes::MuteOrRestore() {
  speaker_retry_timer_.Stop();
  state_.ToggleMute();
  Apply();
  changed_.Run(true);
}

void AudioRoutes::Retry() {
  speaker_retry_timer_.Stop();
  state_.Retry();
  Apply();
  changed_.Run(true);
}
void AudioRoutes::SetGainPercent(int percent) {
  percent=std::clamp(percent,kAudioGainMin,kAudioGainMax);
  if (gain_percent_==percent) return;
  gain_percent_=percent;
  LOG(WARNING) << "Pen audio gain: percent=" << gain_percent_;
  if (control_.is_bound()) control_->SetGainPercent(gain_percent_);
}

void AudioRoutes::Apply() {
  // Polling must not bypass a delayed retry or its exhausted attempt budget.
  if (state_.unavailable() && state_.target().empty() && !state_.muted())
    return;
  if (reconnect_timer_.IsRunning() || sent_generation_ == state_.generation())
    return;
  if (!control_.is_bound()) {
    content::GetAudioService().BindPenOutput(control_.BindNewPipeAndPassReceiver(),
                                           client_.BindNewPipeAndPassRemote());
    control_.set_disconnect_handler(base::BindOnce(
        &AudioRoutes::ServiceDisconnected, weak_.GetWeakPtr()));
    control_->SetGainPercent(gain_percent_);
  }
  sent_generation_ = state_.generation();
  control_->Select(sent_generation_, state_.target(), state_.muted(),
                   base::BindOnce(&AudioRoutes::Applied, weak_.GetWeakPtr(),
                                  sent_generation_));
}

void AudioRoutes::Applied(uint64_t generation, bool success) {
  if (generation != state_.generation())
    return;
  state_.Result(generation, success);
  LOG(WARNING) << "Pen audio route result: generation=" << generation
               << " ready=" << success << " muted=" << state_.muted()
               << " route=" << (state_.target().empty() ? "speaker" : "bluetooth");
  if (success) speaker_retry_timer_.Stop();
  Apply();
  changed_.Run(true);
}

void AudioRoutes::Failed(uint64_t generation) {
  if (generation != state_.generation())
    return;
  state_.PlaybackFailed(generation);
  LOG(WARNING) << "Pen audio playback failure: generation=" << generation
               << " route=" << (state_.target().empty() ? "speaker" : "bluetooth")
               << " muted=" << state_.muted();
  Apply();
  ScheduleSpeakerRetry();
  changed_.Run(true);
}

void AudioRoutes::ServiceDisconnected() {
  LOG(WARNING) << "Pen audio service: disconnected";
  speaker_retry_timer_.Stop();
  control_.reset();
  client_.reset();
  state_.ServiceLost();
  reconnect_timer_.Start(FROM_HERE, base::Seconds(1), this, &AudioRoutes::Apply);
  changed_.Run(true);
}

void AudioRoutes::ScheduleSpeakerRetry() {
  if (!host_accepts_input_ || !control_.is_bound() || speaker_retry_timer_.IsRunning())
    return;
  const int delay = state_.TakeSpeakerRetryDelay();
  if (!delay) return;
  LOG(WARNING) << "Pen audio speaker recovery: event=scheduled delay_ms=" << delay;
  speaker_retry_timer_.Start(FROM_HERE, base::Milliseconds(delay),
      base::BindOnce(&AudioRoutes::RetrySpeaker, weak_.GetWeakPtr(), state_.generation()));
}

void AudioRoutes::RetrySpeaker(uint64_t generation) {
  if (!host_accepts_input_ || !control_.is_bound() || !state_.RetrySpeaker(generation))
    return;
  LOG(WARNING) << "Pen audio speaker recovery: retry";
  Apply();
  changed_.Run(true);
}

}  // namespace pen
