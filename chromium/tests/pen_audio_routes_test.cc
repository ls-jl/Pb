// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "pen_audio_route_state.h"

#include <cassert>

constexpr const char* kHeadset = "AA:00:11:22:33:44";
constexpr const char* kOther = "BB:00:11:22:33:44";

int main() {
  pen::AudioRouteState state;
  state.Result(state.generation(), true);
  assert(state.target().empty() && !state.muted() && !state.notice());
  state.SetEndpoints({kHeadset, kOther});
  assert(state.target().empty());
  state.SetEndpoints({kHeadset});
  assert(state.target() == kHeadset && !state.ready());
  state.Result(state.generation(), true);
  state.SetEndpoints({kHeadset, kOther});
  assert(state.target() == kHeadset && state.ready());

  // Physical write failure must not authorize fallback audio.
  const auto headset_generation = state.generation();
  state.PlaybackFailed(headset_generation);
  assert(state.target().empty() && state.notice() && state.muted());
  state.Result(headset_generation, true);
  assert(!state.ready());
  state.Result(state.generation(), true);
  state.DismissNotice();
  assert(!state.notice() && state.muted());

  state.SetEndpoints({kOther});
  assert(state.target() == kOther && state.muted());
  state.Result(state.generation(), true);
  assert(state.ready() && state.muted());
  state.SetEndpoints({kHeadset});
  assert(state.target() == kHeadset && state.muted());
  state.Result(state.generation(), true);
  assert(!state.muted() && !state.ready());
  state.Result(state.generation(), true);
  assert(state.ready());

  // An explicit mute is independent of the temporary guard.
  state.SetEndpoints({});
  assert(state.notice() && state.muted());
  state.KeepMuted();
  state.SetEndpoints({kHeadset});
  state.Result(state.generation(), true);
  state.Result(state.generation(), true);
  assert(state.muted() && !state.notice());
  state.ReconnectService();
  assert(!state.ready() && state.muted());
  state.Result(state.generation(), true);
  state.Restore();
  assert(!state.muted());
  state.Result(state.generation(), true);

  state.SetEndpoints({});
  state.Result(state.generation(), false);
  state.Restore();
  assert(state.muted() && state.notice());
  state.ReconnectService();
  state.Result(state.generation(), true);
  state.Restore();
  assert(state.target().empty() && !state.muted() && !state.notice());
  state.SetEndpoints({kOther});
  assert(state.target() == kOther);  // Restoring speaker did not pin it.

  pen::AudioRouteState failed_first_open;
  failed_first_open.SetEndpoints({kHeadset});
  failed_first_open.Result(failed_first_open.generation(), false);
  assert(failed_first_open.target().empty() && !failed_first_open.notice());
  failed_first_open.SetEndpoints({kHeadset});
  assert(failed_first_open.target().empty());  // Don't retry a failing PCM in a loop.

  pen::AudioRouteState lost_before_reply;
  lost_before_reply.SetEndpoints({kHeadset});
  const auto pending = lost_before_reply.generation();
  lost_before_reply.SetEndpoints({});
  lost_before_reply.Result(pending, true);
  assert(lost_before_reply.target().empty() && lost_before_reply.muted());

  pen::AudioRouteState crashed_before_reply;
  crashed_before_reply.SetEndpoints({kHeadset});
  crashed_before_reply.ServiceLost();
  crashed_before_reply.Result(crashed_before_reply.generation(), false);
  assert(crashed_before_reply.target().empty() && crashed_before_reply.muted());

  pen::AudioRouteState restarted_muted;
  restarted_muted.SetEndpoints({kHeadset});
  restarted_muted.Result(restarted_muted.generation(), true);
  restarted_muted.ToggleMute();
  const auto obsolete = restarted_muted.generation();
  restarted_muted.ServiceLost();
  restarted_muted.Result(obsolete, true);
  restarted_muted.PlaybackFailed(obsolete);
  assert(restarted_muted.target() == kHeadset && restarted_muted.muted() &&
         !restarted_muted.ready());
  restarted_muted.Result(restarted_muted.generation(), true);
  restarted_muted.Result(restarted_muted.generation(), true);
  assert(restarted_muted.muted() && restarted_muted.ready() && !restarted_muted.notice());

  pen::AudioRouteState drained_before_reply;
  drained_before_reply.SetEndpoints({kHeadset});
  const auto early = drained_before_reply.generation();
  drained_before_reply.PlaybackFailed(early);
  drained_before_reply.Result(early, true);
  assert(drained_before_reply.target().empty() && drained_before_reply.muted());
}
