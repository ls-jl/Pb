// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "pen_browser/pen_audio_routes.h"

#include <algorithm>
#include <utility>

#include "base/functional/bind.h"
#include "base/task/thread_pool.h"
#include "content/public/browser/audio_service.h"

namespace pen {

AudioRoutes::AudioRoutes(std::string workdir, base::RepeatingCallback<void(bool)> changed)
    : changed_(std::move(changed)),
      monitor_(base::ThreadPool::CreateSequencedTaskRunner(
                   {base::MayBlock(), base::TaskPriority::USER_VISIBLE}),
               std::move(workdir)) {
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
  const bool endpoints_changed = outputs_ != snapshot.outputs;
  const auto old_generation = state_.generation();
  if (!snapshot.removed.empty()) {
    std::vector<std::string> retained;
    for (const auto& item : outputs_) {
      if (std::ranges::find(snapshot.removed, item.address) == snapshot.removed.end())
        retained.push_back(item.address);
    }
    state_.SetEndpoints(std::move(retained));
    // Post the protected transition even if the same A2DP PCM has already
    // returned by the time the refreshed snapshot is read.
    if (state_.generation() != old_generation)
      Apply();
  }
  outputs_ = std::move(snapshot.outputs);
  std::vector<std::string> addresses;
  for (const auto& item : outputs_)
    addresses.push_back(item.address);
  state_.SetEndpoints(std::move(addresses));
  Apply();
  const bool changed = endpoints_changed || old_generation != state_.generation();
  if (changed || host_changed || state_.notice())
    changed_.Run(changed);
}

void AudioRoutes::Select(std::string address) {
  state_.Select(std::move(address));
  Apply();
  changed_.Run(true);
}

void AudioRoutes::Follow() {
  state_.FollowAutomatically();
  Apply();
  changed_.Run(true);
}

void AudioRoutes::MuteOrRestore() {
  state_.ToggleMute();
  Apply();
  changed_.Run(true);
}

void AudioRoutes::Retry() {
  state_.ReconnectService();
  Apply();
  changed_.Run(true);
}

void AudioRoutes::Answer(uint64_t loss, NoticeAction action) {
  if (!state_.notice() || state_.loss() != loss)
    return;
  switch (action) {
    case NoticeAction::kDismiss:
      state_.DismissNotice();
      break;
    case NoticeAction::kKeepMuted:
      state_.KeepMuted();
      break;
    case NoticeAction::kRestoreSpeaker:
      if (!state_.target().empty())
        return;
      state_.Restore();
      break;
  }
  Apply();
  changed_.Run(true);
}

void AudioRoutes::Apply() {
  if (reconnect_timer_.IsRunning() || sent_generation_ == state_.generation())
    return;
  if (!control_.is_bound()) {
    content::GetAudioService().BindPenOutput(control_.BindNewPipeAndPassReceiver(),
                                           client_.BindNewPipeAndPassRemote());
    control_.set_disconnect_handler(base::BindOnce(
        &AudioRoutes::ServiceDisconnected, weak_.GetWeakPtr()));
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
  Apply();
  changed_.Run(true);
}

void AudioRoutes::Failed(uint64_t generation) {
  if (generation != state_.generation())
    return;
  state_.PlaybackFailed(generation);
  Apply();
  changed_.Run(true);
}

void AudioRoutes::ServiceDisconnected() {
  control_.reset();
  client_.reset();
  state_.ServiceLost();
  reconnect_timer_.Start(FROM_HERE, base::Seconds(1), this, &AudioRoutes::Apply);
  changed_.Run(true);
}

}  // namespace pen
