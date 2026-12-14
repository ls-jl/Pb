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
#include "../shared/pen-performance-policy.h"
#include "../../jsapi/src/jsapi_browser/BrowserOcrQueue.h"
#include "../../jsapi/src/jsapi_browser/BrowserOcrLease.h"
#include <cassert>

namespace {
struct FakeBinding {
  std::mutex dispatch;
  bool disabled=false,models=true,gate_ok=true,reload_ok=true,release_ok=true,ours=true;
  int reloads=0,restores=0;
  browser::ocr::QueueSample sample{0,0,0,5,5};
  bool Disable(const std::string&,const std::string&){return disabled=true;}
  bool OwnsGate()const{return ours;}
  std::unique_lock<std::mutex> TryQueue(){return std::unique_lock<std::mutex>(dispatch,std::try_to_lock);}
  browser::ocr::QueueSample Sample()const{return sample;}
  bool Release(){models=false;return release_ok;}
  bool Reload(){++reloads;if(reload_ok)models=true;return reload_ok;}
  bool RestoreGate(const std::string&,const std::string&){
    ++restores;if(!ours)return true;
    if(gate_ok)disabled=false;
    return gate_ok;
  }
};
void TestLease() {
  using browser::ocr::Lease;
  FakeBinding binding;
  Lease<FakeBinding> lease(binding,"app","session");
  assert(!lease.Release());
  assert(lease.Disable());
  binding.sample.processed=4;assert(!lease.TryDrain());
  binding.sample.processed=5;assert(lease.TryDrain());
  assert(lease.Release() && !binding.models);
  binding.reload_ok=false;
  assert(!lease.Restore() && lease.held() && lease.released());
  assert(binding.restores==0);  // Do not re-enable scanning without models.
  binding.reload_ok=true;binding.gate_ok=false;
  assert(!lease.Restore() && lease.held() && !lease.released() && binding.models);
  const int reloads=binding.reloads;
  binding.gate_ok=true;
  assert(lease.Restore() && !lease.held() && !binding.disabled);
  assert(binding.reloads==reloads);  // Gate retry must not reload twice.
  const int restores=binding.restores;
  assert(lease.Restore() && binding.restores==restores);
  assert(lease.Disable() && lease.TryDrain());
  binding.release_ok=false;
  assert(!lease.Release() && lease.released() && !binding.models);
  binding.ours=false;
  assert(lease.Restore() && binding.models && binding.disabled && !lease.held());
  // A different firmware client's disabled gate is never enabled by us.
}
}

int main() {
  using namespace pen;
  for(bool release:{false,true})for(auto mode:{BackgroundMode::kClose,BackgroundMode::kFreeze,BackgroundMode::kSlow}) {
    PerformancePolicy before;before.release_npu=release;before.background=mode;
    PerformancePolicy after;
    assert(ParsePerformancePolicy(PerformanceText(before),after));
    assert(after.release_npu==release && after.background==mode);
  }
  PerformancePolicy policy;
  for(const char* bad:{"","performance-v1\n2\nclose\n","performance-v1\n1\nsuspend\n",
      "performance-v1\n1\nfreeze\nextra\n"})assert(!ParsePerformancePolicy(bad,policy));
  PerformanceState state;
  const std::string id(32,'a');
  const std::string value="performance-state-v1\n"+id+"\nfreeze\nhidden\n1\nreleased\n";
  assert(ParsePerformanceState(value,state));
  assert(state.session==id && state.supported && !state.active && state.phase=="released");
  assert(!ParsePerformanceState(value+"x\n",state));
  assert(!ParsePerformanceState(std::string(300,'x'),state));
  for(auto mode:{BackgroundMode::kClose,BackgroundMode::kFreeze,BackgroundMode::kSlow}) {
    auto initial=DecideBackground(mode,false,false,5000);assert(!initial.hidden && !initial.close);
    auto active=DecideBackground(mode,true,true,5000);assert(!active.hidden && !active.frozen && !active.close);
  }
  assert(!DecideBackground(BackgroundMode::kClose,true,false,999).close);
  assert(DecideBackground(BackgroundMode::kClose,true,false,1000).close);
  assert(DecideBackground(BackgroundMode::kFreeze,true,false,5000).frozen);
  assert(!DecideBackground(BackgroundMode::kFreeze,true,false,5000).close);
  auto slow=DecideBackground(BackgroundMode::kSlow,true,false,5000);
  assert(slow.hidden && !slow.frozen && !slow.close);
  browser::ocr::QueueSample queue;assert(!queue.drained());
  queue.capture=queue.active=queue.recognizing=0;queue.produced=queue.processed=5;assert(queue.drained());
  queue.processed=4;assert(!queue.drained());queue.processed=5;
  queue.capture=1;assert(!queue.drained());queue.capture=0;
  queue.active=-1;assert(!queue.drained());queue.active=0;
  queue.recognizing=1;assert(!queue.drained());
  TestLease();
}
