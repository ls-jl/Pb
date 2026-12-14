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
#ifndef PEN_PM_DEEP_TRANSACTION_H_
#define PEN_PM_DEEP_TRANSACTION_H_
#include "pm_device_transaction.h"
#include "rtc_alarm_transaction.h"

namespace pen::diagnostic {
struct SuspendClock {int64_t monotonic=0,boottime=0;};
struct DeepPmOperations : PmOperations {
  virtual std::string MemSleep()=0;
  virtual bool Clock(SuspendClock&)=0;
};
struct DeepPmResult : PmResult {
  bool rtc_fired=false;int64_t suspended_ns=-1;
  bool success() const {return PmResult::success() && rtc_fired && suspended_ns>=1000000000LL;}
};
inline DeepPmResult RunDeepPmTest(DeepPmOperations& io,RtcOperations& rtc) {
  DeepPmResult result;
  if(!io.Admit() || SelectedPmTest(io.Read(PmFile::Test))!="none" ||
      SelectedPmTest(io.MemSleep())!="deep")return result;
  const auto times=io.Read(PmFile::Times),control=io.Read(PmFile::Control);
  std::istringstream states(io.Read(PmFile::State));std::string state;bool mem=false;
  while(states>>state)if(state=="mem")mem=true;
  if((times!="0" && times!="1") || (control!="auto" && control!="on") || !mem)return result;
  RtcLease alarm(rtc);if(!alarm.Begin())return result;
  SuspendClock before,after;
  if(io.Write(PmFile::Times,"1") && io.Read(PmFile::Times)=="1" &&
      io.Write(PmFile::Control,"on") && io.Read(PmFile::Control)=="on" && alarm.Arm(15) &&
      io.Clock(before) && io.Admit() && SelectedPmTest(io.Read(PmFile::Test))=="none" &&
      SelectedPmTest(io.MemSleep())=="deep") {
    result.attempted=true;
    result.kernel_returned=io.Write(PmFile::State,"mem");
    if(io.Clock(after) && before.monotonic>=0 && before.boottime>=0 &&
        after.monotonic>=before.monotonic && after.boottime>=before.boottime) {
      result.suspended_ns=(after.boottime-before.boottime)-(after.monotonic-before.monotonic);
    }
    if(result.kernel_returned)result.rtc_fired=alarm.Wait(2000);
  }
  const bool alarm_back=alarm.Restore();
  const auto now_control=io.Read(PmFile::Control);
  const bool control_back=(now_control=="on" || now_control==control) && io.Write(PmFile::Control,control);
  const auto now_times=io.Read(PmFile::Times);
  const bool times_back=(now_times=="1" || now_times==times) && io.Write(PmFile::Times,times);
  result.restored=alarm_back && control_back && times_back && io.Read(PmFile::Control)==control &&
      io.Read(PmFile::Times)==times && SelectedPmTest(io.Read(PmFile::Test))=="none" &&
      SelectedPmTest(io.MemSleep())=="deep";
  return result;
}
}  // namespace pen::diagnostic
#endif
