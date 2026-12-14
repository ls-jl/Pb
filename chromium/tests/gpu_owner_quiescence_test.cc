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
// Exercise the production removal wait, not a second ownership model.
#include "../runtime/pen-gpu-owner-state.h"
#include <cassert>
#include <string>
#include <vector>

using namespace pen::gpu;
int main() {
  struct Case {
    bool allowed;
    std::vector<RemovalCheck> observations;
    bool result;
    unsigned checks, pauses;
    std::vector<std::string> events;
  };
  const RemovalCheck ready{RemovalStatus::Ready,"ready",0};
  const RemovalCheck busy{RemovalStatus::Referenced,"references",2};
  const RemovalCheck unknown{RemovalStatus::Rejected,"refcount-unreadable",0};
  const RemovalCheck replaced{RemovalStatus::Rejected,"module-identity",1};
  const Case cases[] = {
    {true,{ready},true,1,0,{"ready"}},
    {true,{busy,busy,ready},true,3,2,{"wait","ready"}},
    {true,{busy,unknown},false,2,1,{"wait","denied"}},
    {true,{busy,replaced},false,2,1,{"wait","denied"}},
    {true,{unknown},false,1,0,{"denied"}},
    {false,{busy},false,1,0,{"denied"}},
    {false,{ready},true,1,0,{"ready"}},
    {true,{busy},false,81,80,{"wait","timeout"}},
  };
  for(const auto& test:cases) {
    uint64_t now=1000;
    unsigned checks=0,pauses=0;
    std::vector<std::string> events;
    auto inspect=[&] {auto i=checks++;return test.observations[i<test.observations.size()?i:test.observations.size()-1];};
    const auto result=AwaitModuleRemoval(test.allowed,inspect,[&] {return now;},
        [&](uint64_t milliseconds) {assert(milliseconds==25);now+=milliseconds;++pauses;},
        [&](const char* event,const RemovalCheck&,uint64_t elapsed) {
          assert(elapsed==now-1000);events.push_back(event);
        });
    assert(result==test.result && checks==test.checks && pauses==test.pauses && events==test.events);
    assert(now<=3000);
  }
  uint64_t now=0;
  unsigned checks=0;
  assert(AwaitModuleRemoval(true,[&] {++checks;return now>=1990?ready:busy;},[&] {return now;},
      [&](uint64_t ms) {now+=ms;},[](const char*,const RemovalCheck&,uint64_t) {}));
  assert(now==2000 && checks==81); // Full identity/zero-ref sample after the final sleep.
}
