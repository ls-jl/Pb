// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
  std::cout<<"Audio route order, protected failover and explicit restoration passed\n";
}
