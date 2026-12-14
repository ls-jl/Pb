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
#include "pen_keyboard_performance.h"
#include <cassert>
int main() {
  using Perf=pen::KeyboardPerformance;
  Perf perf;
  assert(perf.Take()[Perf::kRead].P95()==0);
  for(int i=0;i<100;++i)perf.Record(Perf::kRead,i<95?750:150000);
  const auto report=perf.Take();
  assert(report[Perf::kRead].count==100 && report[Perf::kRead].P95()==1000);
  assert(report[Perf::kRead].max_us==150000);
  assert(perf.Take()[Perf::kRead].count==0);
  {Perf::Scope disabled(nullptr,Perf::kRead);}
  {Perf::Scope timer(&perf,Perf::kLayout);}
  assert(perf.Take()[Perf::kLayout].count==1);
}
