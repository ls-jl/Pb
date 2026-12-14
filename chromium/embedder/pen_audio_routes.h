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
#ifndef PEN_BROWSER_PEN_AUDIO_ROUTES_H_
#define PEN_BROWSER_PEN_AUDIO_ROUTES_H_

#include "base/functional/callback.h"
#include "base/memory/weak_ptr.h"
#include "base/threading/sequence_bound.h"
#include "base/timer/timer.h"
#include "mojo/public/cpp/bindings/receiver.h"
#include "mojo/public/cpp/bindings/remote.h"
#include "pen_browser/platform/audio/pen_audio_route_state.h"
#include "pen_browser/platform/audio/pen_bluetooth_devices.h"
#include "services/audio/public/mojom/audio_service.mojom.h"

namespace pen {

class AudioRoutes final : public audio::mojom::PenOutputClient {
 public:
  AudioRoutes(std::string workdir, int gain_percent, base::RepeatingCallback<void(bool)> changed);
  ~AudioRoutes() override;

  void Select(std::string address);
  void Follow();
  void MuteOrRestore();
  void Retry();
  void SetGainPercent(int percent);

  const AudioRouteState& state() const { return state_; }
  const std::vector<BluetoothOutput>& outputs() const { return outputs_; }
  bool host_accepts_input() const { return host_accepts_input_; }

 private:
  void Failed(uint64_t generation) override;
  void Poll();
  void Observed(BluetoothSnapshot snapshot);
  void Apply();
  void Applied(uint64_t generation, bool success);
  void ServiceDisconnected();
  void ScheduleSpeakerRetry();
  void RetrySpeaker(uint64_t generation);

  AudioRouteState state_;
  std::vector<BluetoothOutput> outputs_;
  base::RepeatingCallback<void(bool)> changed_;
  base::SequenceBound<BluetoothDevices> monitor_;
  mojo::Remote<audio::mojom::PenOutputControl> control_;
  mojo::Receiver<audio::mojom::PenOutputClient> client_{this};
  base::RepeatingTimer poll_timer_;
  base::OneShotTimer reconnect_timer_;
  base::OneShotTimer speaker_retry_timer_;
  uint64_t sent_generation_ = 0;
  int gain_percent_;
  bool poll_pending_ = false, host_accepts_input_ = false;
  base::WeakPtrFactory<AudioRoutes> weak_{this};
};

}  // namespace pen
#endif
