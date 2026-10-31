// Copyright (c) 2026 ls-jl. SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#ifndef PEN_BROWSER_MPP_WORK_H_
#define PEN_BROWSER_MPP_WORK_H_
#include <cstdint>

namespace pen {
struct MppWorkState {
  bool stopped = false, geometry_pending = false;
  unsigned leases = 0;
  bool input_queued = false, draining = false;
  unsigned expected = 0;
  bool low_delay = false;
  bool reorder_possible = false;
  int64_t quiet_ms = 0;
};
struct MppWorkPlan { bool poll = false, timeout = false; int delay_ms = 2; };
inline MppWorkPlan PlanMppWork(const MppWorkState& state) {
  MppWorkPlan plan;
  plan.poll = !state.stopped && !state.geometry_pending && state.leases < 4 &&
              (state.input_queued || state.draining || state.expected);
  // A latency preference does not exclude a legal reorder tail. HEVC can
  // need a future reference even when the caller requests low delay.
  plan.timeout = plan.poll && state.quiet_ms > 10000 &&
                 (state.input_queued || state.draining || (state.low_delay && !state.reorder_possible && state.expected));
  if ((!state.low_delay || state.reorder_possible) && !state.input_queued && !state.draining && state.quiet_ms > 250)
    plan.delay_ms = 33;
  return plan;
}
}
#endif
