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
#include "../embedder/pen_mpp_work.h"
#include <cassert>

int main() {
  pen::MppWorkState state;
  assert(!pen::PlanMppWork(state).poll);
  state.expected = 2; state.quiet_ms = 11000;
  // Non-low-delay reordering may legitimately need a future reference frame.
  auto tail = pen::PlanMppWork(state);
  assert(tail.poll && !tail.timeout && tail.delay_ms == 33);
  state.quiet_ms = 30;
  assert(pen::PlanMppWork(state).delay_ms == 2);
  state.quiet_ms = 11000; state.low_delay = true;
  assert(pen::PlanMppWork(state).timeout);
  state.reorder_possible = true;
  assert(pen::PlanMppWork(state).poll && !pen::PlanMppWork(state).timeout);
  assert(pen::PlanMppWork(state).delay_ms == 33);
  state.input_queued = true;
  assert(pen::PlanMppWork(state).timeout);
  state.input_queued = false; state.draining = true;
  assert(pen::PlanMppWork(state).timeout);
  state.draining = false; state.expected = 0;
  assert(!pen::PlanMppWork(state).poll);
  state.expected = 2; state.reorder_possible = false;
  state.low_delay = false; state.input_queued = true;
  assert(pen::PlanMppWork(state).timeout);
  state.input_queued = false; state.draining = true;
  assert(pen::PlanMppWork(state).timeout);
  state.leases = 4;
  assert(!pen::PlanMppWork(state).poll && !pen::PlanMppWork(state).timeout);
  state.leases = 1; state.geometry_pending = true;
  assert(!pen::PlanMppWork(state).poll && !pen::PlanMppWork(state).timeout);
  state.geometry_pending = false; state.stopped = true;
  assert(!pen::PlanMppWork(state).poll);
  state = {}; state.expected = 1; state.quiet_ms = 250;
  assert(pen::PlanMppWork(state).delay_ms == 2);
  state.quiet_ms = 251;
  assert(pen::PlanMppWork(state).delay_ms == 33);
  state = {}; state.quiet_ms = 100000;
  assert(!pen::PlanMppWork(state).poll && !pen::PlanMppWork(state).timeout);
}
