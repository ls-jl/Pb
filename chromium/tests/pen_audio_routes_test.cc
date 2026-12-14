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
#include "pen_audio_route_state.h"

#include <cassert>
#include <iostream>

int main() {
  pen::AudioRouteState state;
  state.Result(state.generation(),true);
  assert(state.target().empty() && state.ready() && !state.muted());
  state.SetEndpoints({"earlier","newer","last"});
  state.Select("newer");
  const auto old=state.generation();
  state.Result(old,true);
  state.SetEndpoints({"earlier","last"});
  const auto fallback=state.generation();
  assert(state.target()=="last" && state.protected_mute() && !state.ready());
  state.Result(old,true);
  assert(!state.ready());
  state.ToggleMute();
  assert(state.generation()==fallback && state.muted());
  state.Result(fallback,true);
  state.SetEndpoints({"earlier","last","newer"});
  assert(state.target()=="last" && state.protected_mute());
  state.ToggleMute();
  assert(!state.muted());
  state.Result(state.generation(),true);

  // A remove/re-add which reached the same snapshot still counts as a loss.
  state.SetEndpoints({"earlier","newer","last"},{"last"});
  assert(state.target()=="newer" && state.protected_mute());
  const auto failed=state.generation();
  state.Result(failed,false);
  assert(state.target()=="last" && state.muted());
  state.PlaybackFailed(state.generation());
  assert(state.target()=="earlier");
  state.Result(state.generation(),false);
  assert(state.target().empty() && state.muted());
  const auto speaker=state.generation();
  state.Result(speaker,false);
  assert(state.generation()==speaker && state.unavailable() && state.muted());

  state.SetEndpoints({"earlier","last","newer"});
  state.Select("missing");
  assert(state.generation()==speaker);
  state.Select("earlier");
  state.Result(state.generation(),true);
  assert(state.muted());
  state.ServiceLost();
  const auto restarted=state.generation();
  state.Result(restarted,true);
  assert(state.target()=="earlier" && state.muted());
  state.ToggleMute();assert(!state.muted());

  pen::AudioRouteState manual;
  manual.Result(manual.generation(),true);
  manual.ToggleMute();
  manual.Result(manual.generation(),true);
  manual.SetEndpoints({"bluetooth"});
  assert(manual.target()=="bluetooth" && manual.muted());
  manual.Result(manual.generation(),true);
  manual.Select({});
  manual.Result(manual.generation(),true);
  assert(manual.target().empty() && manual.muted());

  pen::AudioRouteState reconnect;
  reconnect.SetEndpoints({"current","failed"});
  reconnect.Select("failed");
  reconnect.Result(reconnect.generation(),false);
  assert(reconnect.target()=="current" && reconnect.muted());
  const auto active=reconnect.generation();
  reconnect.Result(active,true);
  reconnect.SetEndpoints({"current","failed"},{"failed"});
  assert(reconnect.target()=="current" && reconnect.generation()==active && reconnect.muted());
  reconnect.SetEndpoints({"failed"});
  assert(reconnect.target()=="failed" && reconnect.protected_mute());

  pen::AudioRouteState transient;
  transient.Result(transient.generation(),true);
  for (int delay : {250,1000,3000}) {
    const auto previous=transient.generation();
    transient.PlaybackFailed(previous);
    const auto generation=transient.generation();
    transient.Result(previous,true);
    assert(!transient.ready() && transient.unavailable());
    assert(transient.TakeSpeakerRetryDelay()==delay);
    assert(transient.TakeSpeakerRetryDelay()==0);
    assert(!transient.RetrySpeaker(generation-1));
    assert(transient.RetrySpeaker(generation));
    assert(!transient.RetrySpeaker(generation));
  }
  transient.PlaybackFailed(transient.generation());
  assert(transient.TakeSpeakerRetryDelay()==0);
  transient.Retry();
  transient.Result(transient.generation(),true);
  transient.PlaybackFailed(transient.generation());
  assert(transient.TakeSpeakerRetryDelay()==250);
  const auto pending=transient.generation();
  transient.ToggleMute();
  assert(!transient.RetrySpeaker(pending) && transient.TakeSpeakerRetryDelay()==0);
  transient.Result(transient.generation(),true);
  transient.ToggleMute();
  transient.Result(transient.generation(),true);
  transient.PlaybackFailed(transient.generation());
  assert(transient.TakeSpeakerRetryDelay()==250);
  const auto stale_service=transient.generation();
  transient.ServiceLost();
  assert(!transient.RetrySpeaker(stale_service));

  pen::AudioRouteState bluetooth_loss;
  bluetooth_loss.SetEndpoints({"headphones"});
  bluetooth_loss.Result(bluetooth_loss.generation(),true);
  bluetooth_loss.PlaybackFailed(bluetooth_loss.generation());
  assert(bluetooth_loss.target().empty() && bluetooth_loss.protected_mute());
  assert(bluetooth_loss.TakeSpeakerRetryDelay()==0);

  pen::AudioRouteState covered;
  covered.Result(covered.generation(),true);
  covered.PlaybackFailed(covered.generation());
  const auto covered_generation=covered.generation();
  assert(covered.TakeSpeakerRetryDelay()==250);
  covered.CancelSpeakerRetry();
  assert(!covered.RetrySpeaker(covered_generation));
  assert(covered.TakeSpeakerRetryDelay()==1000);
  assert(covered.RetrySpeaker(covered_generation));
  std::cout<<"Audio route order, protected failover and explicit restoration passed\n";
}
