// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// main: removal completion assertions
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include <cassert>
#include <cstdint>
#include <functional>
#include <iostream>
#include <memory>
#include <string>
#include <tuple>
#include <utility>

#define FROM_HERE 0
namespace base {
struct Time { static Time Max() { return {}; } };
template<class T> using WeakPtr = T*;
template<class F, class... Args> auto BindOnce(F fn, Args... args) {
  return [fn=std::move(fn), args=std::make_tuple(std::move(args)...)](auto... reply) {
    return std::apply([&](auto... bound) { return fn(bound..., reply...); },args);
  };
}
}
namespace content {
enum class ReloadType { NORMAL };
struct BrowsingDataRemover {
  static constexpr unsigned ORIGIN_TYPE_UNPROTECTED_WEB=1;
  static constexpr unsigned ORIGIN_TYPE_PROTECTED_WEB=2;
  static constexpr uint64_t DATA_TYPE_CACHE=2;
  unsigned added=0,removed=0,requests=0;
  void* observer=nullptr;
  uint64_t mask=0;
  void AddObserver(void* value) { assert(!observer);observer=value;++added; }
  void RemoveObserver(void* value) { assert(observer==value);observer=nullptr;++removed; }
  void RemoveAndReply(base::Time,base::Time,uint64_t value,unsigned origins,void* reply) {
    assert(reply==observer && origins==3);mask=value;++requests;
  }
};
}
struct FakeContext {
  content::BrowsingDataRemover remover;
  auto* GetBrowsingDataRemover() { return &remover; }
};
struct FakeController {
  unsigned reloads=0;
  void Reload(content::ReloadType,bool bypass) { assert(!bypass);++reloads; }
};
struct FakeContents {
  FakeController controller;
  auto& GetController() { return controller; }
};
struct BrowserStore {
  unsigned writes=0;
  bool ok=true;
  bool SetSetting(int64_t profile,const char* key,const char* value) {
    assert(profile==7 && std::string(key)=="pen_clear_shader_cache" && std::string(value)=="1");
    ++writes;return ok;
  }
};
struct FakeIO {
  std::function<void()> pending;
  template<class Task,class Reply> void PostTaskAndReplyWithResult(int,Task task,Reply reply) {
    assert(!pending);
    pending=[task=std::move(task),reply=std::move(reply)] { reply(task()); };
  }
};
class Window {
 public:
  bool removing_data_=false,closing_=false,exiting_=false;
  bool marking_shader_clear_=false,remove_shader_cache_=false;
  uint64_t panel_epoch_=7,navigation_epoch_=11,removal_panel_epoch_=0,removal_navigation_epoch_=0;
  int pending_restart_=0;
  std::string status_="unchanged";
  FakeContext context;
  FakeContents contents;
  FakeContext* context_=&context;
  FakeContents* contents_=&contents;
  struct { struct { int64_t id=7; } profile; } state_;
  struct WeakFactory { Window* window; auto GetWeakPtr() { return window; } } weak_factory_{this};
  std::shared_ptr<BrowserStore> store_=std::make_shared<BrowserStore>();
  std::unique_ptr<FakeIO> io_=std::make_unique<FakeIO>();
  unsigned rebuilds=0;
  std::string Text(const char* value) { return value; }
  void RebuildPanel() { ++rebuilds; }
  void RemoveBrowsingData(uint64_t);
  void OnBrowsingDataRemoverDone(uint64_t);
  void FinishBrowsingDataRemoval(bool,bool);
  bool AcceptPanelReply(uint64_t) const;
};
#include "methods.inc"

int main() {
  unsigned cases=0;
  for(int code:{0,72,73,75}) for(bool exiting:{true,false}) for(uint64_t failure:{0,1}) {
    Window window;
    window.RemoveBrowsingData(17);
    assert(window.removing_data_ && window.context.remover.requests==1 && window.context.remover.mask==17);
    assert(window.rebuilds==1 && window.status_=="busy");
    window.RemoveBrowsingData(99);assert(window.context.remover.requests==1);
    window.exiting_=exiting;window.pending_restart_=code;
    window.OnBrowsingDataRemoverDone(failure);
    assert(!window.removing_data_ && window.context.remover.removed==1);
    const bool live=!exiting && !code;
    assert(window.contents.controller.reloads==unsigned(live && !failure));
    assert(window.rebuilds==unsigned(live?2:1));
    assert(window.status_==(live?(failure?"failed":"cleared"):"busy"));
    const auto status=window.status_;
    const auto paints=window.rebuilds;
    const auto reloads=window.contents.controller.reloads;
    window.OnBrowsingDataRemoverDone(failure);
    assert(window.context.remover.removed==1 && window.rebuilds==paints &&
        window.contents.controller.reloads==reloads && window.status_==status);
    ++cases;
  }
  for(int code:{0,72,73,75}) for(bool exiting:{false,true}) {
    if(!code && !exiting) continue;
    Window window;window.exiting_=exiting;window.pending_restart_=code;
    window.RemoveBrowsingData(17);
    assert(!window.removing_data_ && !window.context.remover.added && !window.context.remover.requests);
    assert(window.status_=="unchanged" && !window.rebuilds);
    window.OnBrowsingDataRemoverDone(0);
    assert(!window.context.remover.removed && !window.contents.controller.reloads);
    ++cases;
  }
  for(bool panel_changed:{false,true}) for(bool navigated:{false,true}) for(uint64_t failure:{0,1}) {
    Window window;window.RemoveBrowsingData(17);
    if(panel_changed)++window.panel_epoch_;
    if(navigated)++window.navigation_epoch_;
    window.OnBrowsingDataRemoverDone(failure);
    if(window.contents.controller.reloads!=unsigned(!panel_changed&&!navigated&&!failure)||
        window.rebuilds!=unsigned(panel_changed?1:2)||window.status_!=(panel_changed?"busy":failure?"failed":"cleared")) {
      std::cout<<"STALE_CLEAR_DATA_REPLY panel_changed="<<panel_changed<<" navigated="<<navigated<<"\n";
      return 5;
    }
    assert(window.context.remover.removed==1&&!window.removing_data_);++cases;
  }
  {
    Window window;window.closing_=true;window.RemoveBrowsingData(17);
    assert(!window.removing_data_&&!window.context.remover.requests);++cases;
  }
#ifdef CURRENT_REMOVAL
  for(bool ok:{false,true}) for(bool stale:{false,true}) {
    Window window;
    window.store_->ok=ok;
    window.RemoveBrowsingData(content::BrowsingDataRemover::DATA_TYPE_CACHE);
    window.OnBrowsingDataRemoverDone(0);
    assert(window.marking_shader_clear_ && !window.removing_data_ && window.io_->pending);
    window.RemoveBrowsingData(17);
    assert(window.context.remover.requests==1 && window.contents.controller.reloads==0);
    if(stale) ++window.panel_epoch_;
    std::exchange(window.io_->pending,{})();
    assert(!window.marking_shader_clear_ && window.store_->writes==1);
    assert(window.status_==(stale?"busy":ok?"shader_cache_pending":"failed"));
    assert(window.contents.controller.reloads==unsigned(ok&&!stale));++cases;
  }
#endif
  std::cout<<"Production clear-data methods: "<<cases
      <<" normal/failure/duplicate/exit/72/73/75 cases passed; Content/Views boundaries mocked\n";
}
