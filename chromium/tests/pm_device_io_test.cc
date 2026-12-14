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
#define main pen_pm_device_entry
#include "pm_device_test.cc"
#undef main
#include <cassert>
int main(int argc,char** argv) {
  assert(argc==2);
  assert(read(argv[1])=="fixture");
  assert(!birth(std::to_string(getpid())).empty());
  rtc_time date{};
  assert(pen::diagnostic::EpochToRtc(0,date));
  int64_t epoch=-1;
  assert(pen::diagnostic::RtcToEpoch(date,epoch) && epoch==0);
  date.tm_year=124;date.tm_mon=1;date.tm_mday=29;
  assert(pen::diagnostic::RtcToEpoch(date,epoch));
  date.tm_mday=30;assert(!pen::diagnostic::RtcToEpoch(date,epoch));
}
