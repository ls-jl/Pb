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
#include "pen_tab_departure.h"
#include <cassert>
#include <functional>
namespace pen {
struct TabOpenRequest {
  explicit TabOpenRequest(std::shared_ptr<int> value,std::function<void()> callback={})
      :payload(std::move(value)),destroyed(std::move(callback)) {}
  ~TabOpenRequest(){if(destroyed)destroyed();}
  std::shared_ptr<int> payload;
  std::function<void()> destroyed;
};
}
int main(){
  using namespace pen;
  TabDeparture state;
  assert(!state.busy()&&!state.Closed(1)&&!state.Take(0,1));
  assert(state.Begin({TabAction::kNew,0},1));auto first=state.serial();
  assert(!state.Begin({TabAction::kClose,1},1));
  assert(!state.Closed(1)&&!state.ResolveBefore(2,true)&&state.busy());
  assert(!state.ResolveBefore(1,false)&&!state.busy());
  assert(state.Begin({TabAction::kSelect,2},1));
  assert(!state.Take(first,1));
  assert(state.ResolveBefore(1,true)&&state.busy());
  assert(!state.ResolveBefore(1,true));
  auto ready=state.Closed(1);assert(ready&&!state.Closed(1));
  assert(!state.Take(*ready,2)&&state.busy());
  auto action=state.Take(*ready,1);
  assert(action&&action->action==TabAction::kSelect&&action->target==2&&!state.busy());
  assert(!state.Take(*ready,1));
  assert(state.Begin({TabAction::kClose,2},3));
  assert(state.ResolveBefore(3,true));auto stale=state.Closed(3);assert(stale);
  state.Cancel(); // Navigation, replacement, restart or Home.
  assert(state.Begin({TabAction::kNew,0},4));
  assert(!state.Take(*stale,3)&&state.busy());
  assert(!state.Closed(3)&&!state.ResolveBefore(3,true));
  state.Cancel();assert(!state.busy()&&!state.Closed(4));
  auto payload=std::make_shared<int>(7);std::weak_ptr<int> lifetime=payload;
  assert(state.Queue({TabAction::kOpen,0,std::make_shared<TabOpenRequest>(payload)},8));
  payload.reset();auto queued_serial=state.serial();
  assert(!lifetime.expired() && state.busy() && !state.ResolveBefore(8,true) && !state.Closed(8));
  assert(!state.TakeQueued(queued_serial,7) && state.busy());
  auto queued=state.TakeQueued(queued_serial,8);
  assert(queued && queued->open && *queued->open->payload==7 && !state.busy());
  assert(state.Begin(std::move(*queued),8));queued.reset();
  assert(!state.TakeQueued(queued_serial,8) && state.busy());
  state.Cancel();assert(lifetime.expired() && !state.busy());
  assert(state.Queue({TabAction::kOpen,0,std::make_shared<TabOpenRequest>(nullptr,[&]{
    assert(!state.busy());assert(state.Queue({TabAction::kNew,9},10));
  })},9));
  state.Cancel();
  auto reentrant=state.TakeQueued(state.serial(),10);
  assert(reentrant && reentrant->action==TabAction::kNew && reentrant->target==9 && !state.busy());
}
