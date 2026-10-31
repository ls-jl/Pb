// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include <cassert>
#include <cstdint>
#include <iostream>
#include <string>
#include <type_traits>
namespace base { template<class T> using WeakPtr = T*; }
struct Window {
  bool closing_=false,exiting_=false,editor_active=true;
  int pending_restart_=0;
  uint64_t panel_epoch_=7;
  unsigned rebuilds=0;
  std::string status_="current editor";
  std::string Text(const char* value) { return value; }
  bool AcceptPanelReply(uint64_t) const;
  void RebuildPanel() { ++rebuilds;editor_active=false; }
};
#include "panel_guard.inc"
template<class Callback> void Invoke(Callback callback,Window* window,uint64_t epoch,bool ok) {
  if constexpr(std::is_invocable_v<Callback,Window*,uint64_t,bool>)callback(window,epoch,ok);
  else callback(window,ok);
}
int main() {
  auto reply=
#include "bookmark_reply.inc"
  ;
  unsigned cases=0;
  for(bool ok:{false,true}) for(int pending:{0,72,73,75})
      for(bool closing:{false,true}) for(bool exiting:{false,true}) for(bool changed:{false,true}) {
    Window window;window.closing_=closing;window.exiting_=exiting;window.pending_restart_=pending;
    uint64_t epoch=window.panel_epoch_;if(changed)++window.panel_epoch_;
    Invoke(reply,&window,epoch,ok);
    const bool accepted=!closing&&!exiting&&!pending&&!changed;
    if(window.rebuilds!=unsigned(accepted)||window.editor_active==accepted||
        window.status_!=(accepted?(ok?"saved":"failed"):"current editor")) {
      std::cout<<"STALE_PANEL_REPLY closing="<<closing<<" exiting="<<exiting<<" pending="<<pending
          <<" changed="<<changed<<" rebuilds="<<window.rebuilds<<"\n";return 5;
    }
    Invoke(reply,nullptr,epoch,ok);++cases;
  }
  std::cout<<"Actual bookmark callback: "<<cases<<" normal/error/stale/close/exit/restart cases passed; WeakPtr/Views boundaries mocked\n";
}
