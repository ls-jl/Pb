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
#include "pm_deep_transaction.h"
#include <cassert>
#include <vector>
using namespace pen::diagnostic;
struct DeepFixture final : DeepPmOperations,RtcOperations {
  std::string test="[none] devices",times="0",control="auto",mem="s2idle [deep]";
  RtcAlarm alarm{946684800,false,false};
  std::vector<std::string> writes;
  unsigned fail=0;bool suspended=false,irq=true,early=false,write_state=true;
  int64_t rtc_now=1793200000;
  bool Admit() override {return true;}
  std::string MemSleep() override {return mem;}
  bool Clock(SuspendClock& out) override {
    out={10000000000LL+(suspended?1000000000LL:0),20000000000LL+(suspended?(early?1000000000LL:16000000000LL):0)};
    return true;
  }
  std::string Read(PmFile file) override {
    switch(file) {
      case PmFile::Test:return test;
      case PmFile::Times:return times;
      case PmFile::Control:return control;
      case PmFile::State:return "freeze mem";
    }
    return {};
  }
  bool Write(PmFile file,const std::string& value) override {
    writes.push_back(value);
    if(writes.size()==fail)return false;
    switch(file) {
      case PmFile::Test:assert(false);break; // Deep tests never change pm_test.
      case PmFile::Times:times=value;break;
      case PmFile::Control:control=value;break;
      case PmFile::State:suspended=true;return write_state;
    }
    return true;
  }
  bool ReadAlarm(RtcAlarm& value) override {value=alarm;return true;}
  bool Now(int64_t& value) override {value=rtc_now;return true;}
  bool SetAlarm(const RtcAlarm& value) override {alarm=value;return true;}
  bool WaitAlarm(unsigned) override {rtc_now=alarm.at;alarm.enabled=false;return irq;}
};
int main() {
  DeepFixture normal;auto result=RunDeepPmTest(normal,normal);
  assert(result.success() && result.suspended_ns==15000000000LL && normal.times=="0" &&
      normal.control=="auto" && normal.alarm.at==946684800 && !normal.alarm.enabled);
  for(unsigned n=1;n<=5;++n) {
    DeepFixture f;f.fail=n;result=RunDeepPmTest(f,f);assert(!result.success());
    if(n<=3)assert(result.restored);
  }
  DeepFixture early;early.early=true;result=RunDeepPmTest(early,early);
  assert(result.restored && !result.success() && result.suspended_ns==0);
  DeepFixture irq;irq.irq=false;result=RunDeepPmTest(irq,irq);assert(result.restored && !result.success());
  DeepFixture busy;busy.alarm.enabled=true;assert(!RunDeepPmTest(busy,busy).attempted && busy.writes.empty());
  DeepFixture testing;testing.test="none [devices]";
  assert(!RunDeepPmTest(testing,testing).attempted && testing.writes.empty());
  DeepFixture idle;idle.mem="[s2idle] deep";assert(!RunDeepPmTest(idle,idle).attempted && idle.writes.empty());
}
