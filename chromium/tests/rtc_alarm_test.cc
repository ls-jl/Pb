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
#include "rtc_alarm_transaction.h"
#include <cassert>
#include <initializer_list>
using namespace pen::diagnostic;
struct RtcFixture final : RtcOperations {
  RtcAlarm alarm{946684800,false,false};
  int writes=0,fail=0;
  bool fired=true,partial=false,foreign=false,early=false;
  int64_t now=1793200000;
  bool ReadAlarm(RtcAlarm& out) override {out=alarm;return true;}
  bool Now(int64_t& out) override {out=now;return true;}
  bool SetAlarm(const RtcAlarm& next) override {
    ++writes;
    if(writes==fail && !partial)return false;
    alarm=next;return writes!=fail;
  }
  bool WaitAlarm(unsigned) override {
    if(foreign)alarm={1793200200,true,false};
    else if(!early) {now=alarm.at;alarm.enabled=false;}
    return fired;
  }
};
int main() {
  RtcFixture normal;
  auto result=RunRtcProbe(normal);
  assert(result.fired && result.restored && normal.writes==2 && normal.alarm.at==946684800 && !normal.alarm.enabled);
  for(int error=1;error<=2;++error) {
    RtcFixture f;f.fail=error;result=RunRtcProbe(f);
    assert(!result.success());
    if(error==1)assert(result.restored);
  }
  RtcFixture partial;partial.fail=1;partial.partial=true;
  result=RunRtcProbe(partial);assert(!result.fired && result.restored && partial.alarm.at==946684800);
  RtcFixture noirq;noirq.fired=false;result=RunRtcProbe(noirq);
  assert(!result.success() && result.restored);
  RtcFixture early;early.early=true;result=RunRtcProbe(early);
  assert(!result.success() && result.restored); // Another RTC event is not our alarm.
  RtcFixture foreign;foreign.foreign=true;result=RunRtcProbe(foreign);
  assert(!result.restored && foreign.writes==1 && foreign.alarm.at==1793200200);
  for(bool enabled:{false,true}) {
    RtcFixture busy;busy.alarm.enabled=enabled;busy.alarm.pending=!enabled;
    assert(!RunRtcProbe(busy).success() && busy.writes==0);
  }
}
