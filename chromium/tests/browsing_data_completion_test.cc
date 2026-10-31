// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include <cassert>
#include <cstdint>
#include <iostream>
#include <string>

namespace base { struct Time { static Time Max() { return {}; } }; }
namespace content {
enum class ReloadType { NORMAL };
struct BrowsingDataRemover {
  static constexpr unsigned ORIGIN_TYPE_UNPROTECTED_WEB=1;
  static constexpr unsigned ORIGIN_TYPE_PROTECTED_WEB=2;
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
class Window {
 public:
  bool removing_data_=false,closing_=false,exiting_=false;
  uint64_t panel_epoch_=7,navigation_epoch_=11,removal_panel_epoch_=0,removal_navigation_epoch_=0;
  int pending_restart_=0;
  std::string status_="unchanged";
  FakeContext context;
  FakeContents contents;
  FakeContext* context_=&context;
  FakeContents* contents_=&contents;
  unsigned rebuilds=0;
  std::string Text(const char* value) { return value; }
  void RebuildPanel() { ++rebuilds; }
  void RemoveBrowsingData(uint64_t);
  void OnBrowsingDataRemoverDone(uint64_t);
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
  std::cout<<"Production clear-data methods: "<<cases
      <<" normal/failure/duplicate/exit/72/73/75 cases passed; Content/Views boundaries mocked\n";
}
