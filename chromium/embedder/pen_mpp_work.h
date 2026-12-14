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
