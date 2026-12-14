// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// main/proxy_enable_manual_
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// The real settings entry point runs with only Views/dialog/storage mocked.
#include "pen_proxy_endpoint.h"
#include "pen_preferences.h"
#include "pen_ui_model.h"
#include <cassert>
#include <functional>
#include <memory>
#include <tuple>
#include <utility>
#include <vector>
namespace base {
template<class T>using WeakPtr=T*;
inline std::u16string UTF8ToUTF16(const std::string& text){return {text.begin(),text.end()};}
template<class F,class...Args>auto BindOnce(F f,Args...args) {
  return [f,args=std::make_tuple(std::move(args)...)](auto...tail)mutable {
    return std::apply([&](auto...head){return std::invoke(f,std::move(head)...,std::move(tail)...);},std::move(args));
  };
}
}  // namespace base
namespace pen {
struct Dialogs {
  std::function<void(bool)> reply;
  std::u16string warning;
  void ShowNative(std::u16string,std::u16string text,std::function<void(bool)> callback) {
    assert(!reply);warning=std::move(text);reply=std::move(callback);
  }
  void Answer(bool yes){auto callback=std::exchange(reply,{});assert(callback);callback(yes);}
};
struct Window {
  struct {struct {Preferences settings;}profile;}state_;
  bool closing_=false,exiting_=false,pending_restart_=false,proxy_saving_=false,proxy_enable_manual_=false;
  Panel panel_=Panel::kProxy;
  uint64_t panel_epoch_=1;
  std::string edit_kind_;
  std::u16string status_;
  unsigned rebuilds=0,backs=0;
  struct {Window* owner;Window* GetWeakPtr(){return owner;}}weak_factory_{this};
  std::unique_ptr<Dialogs> dialogs_=std::make_unique<Dialogs>();
  std::unique_ptr<int> proxy_test_;
  std::vector<std::pair<std::string,std::string>> saves;
  std::u16string Text(const char* id){return base::UTF8ToUTF16(id);}
  void RebuildPanel(){++rebuilds;}
  void BackPanel(){++backs;++panel_epoch_;panel_=Panel::kProxy;}
  bool AcceptPanelReply(uint64_t epoch)const {
    return !closing_ && !exiting_ && !pending_restart_ && epoch==panel_epoch_;
  }
  unsigned edits=0;
  void BeginEdit(std::string kind,std::string,bool){++edits;edit_kind_=std::move(kind);panel_=Panel::kEdit;proxy_enable_manual_=false;}
  void SavePreference(std::string key,std::string value,bool global) {
    assert(!global);
    // Production commits the mode with the server when enabling manual.
    if(key=="proxy_server" && std::exchange(proxy_enable_manual_,false)) saves.emplace_back("proxy_mode","manual");
    saves.emplace_back(std::move(key),std::move(value));
  }
  void Complete(){
    for(const auto& [key,value]:saves)state_.profile.settings[key]=value;
    proxy_saving_=false;
  }
  void ChangePreference(std::string,std::string,bool);
};
#include "proxy_settings_method.inc"
}
int main() {
  using pen::Window;using pen::Panel;
  Window w;
  // Manual without a valid server edits the server first.
  w.ChangePreference("proxy_mode","manual",false);
  assert(w.saves.empty() && !w.proxy_saving_ && !w.dialogs_->reply);
  assert(w.edits==1 && w.panel_==Panel::kEdit && w.edit_kind_=="proxy_server" && w.proxy_enable_manual_);
  {
    Window enable;enable.ChangePreference("proxy_mode","manual",false);
    enable.ChangePreference("proxy_server","http://127.0.0.1:7890",false);
    assert(enable.saves.size()==2 && enable.saves[0]==std::make_pair(std::string("proxy_mode"),std::string("manual")));
    assert(!enable.dialogs_->reply && !enable.proxy_enable_manual_);
    Window remote;remote.ChangePreference("proxy_mode","manual",false);
    remote.ChangePreference("proxy_server","http://192.168.0.9:8080",false);
    assert(remote.dialogs_->reply && remote.saves.empty());
    remote.dialogs_->Answer(false);assert(!remote.proxy_enable_manual_ && remote.saves.empty());
  }
  // Any other mode cancels a pending manual activation.
  w.ChangePreference("proxy_mode","direct",false);assert(!w.proxy_enable_manual_);w.Complete();
  w.panel_=Panel::kProxy;w.saves.clear();
  w.ChangePreference("proxy_server","http://192.168.0.2:7890",false);
  assert(w.saves.size()==1 && w.proxy_saving_ && !w.dialogs_->reply);
  // Slow disk cannot race a remote endpoint change against enabling manual.
  w.ChangePreference("proxy_mode","manual",false);assert(w.saves.size()==1 && !w.dialogs_->reply);
  w.Complete();w.ChangePreference("proxy_mode","manual",false);
  assert(w.dialogs_->reply && w.proxy_saving_ && w.saves.size()==1);
  assert(w.dialogs_->warning.find(u"proxy_plain_warning")!=std::u16string::npos);
  w.dialogs_->Answer(false);assert(!w.proxy_saving_ && w.saves.size()==1);
  w.ChangePreference("proxy_mode","manual",false);
  ++w.panel_epoch_;w.dialogs_->Answer(true);assert(!w.proxy_saving_ && w.saves.size()==1);
  w.ChangePreference("proxy_mode","manual",false);w.dialogs_->Answer(true);
  assert(w.proxy_saving_ && w.saves.size()==2);w.Complete();
  w.panel_=Panel::kEdit;w.edit_kind_="proxy_server";
  w.ChangePreference("proxy_server","https://proxy.example:443",false);
  assert(w.panel_==Panel::kProxy && w.backs==1 && w.dialogs_->reply);
  assert(w.dialogs_->warning.find(u"proxy_tls_warning")!=std::u16string::npos);
  w.ChangePreference("proxy_mode","direct",false);assert(w.saves.size()==2);
  w.dialogs_->Answer(true);w.Complete();
  w.ChangePreference("proxy_mode","direct",false);assert(!w.dialogs_->reply);w.Complete();
  const auto before=w.saves.size();
  w.ChangePreference("proxy_server","http://user:pass@host:80",false);
  w.ChangePreference("proxy_mode","manual",true);
  assert(w.saves.size()==before && !w.proxy_saving_);
  Window local;local.state_.profile.settings["proxy_server"]="socks5://[::1]:1080";
  local.ChangePreference("proxy_mode","manual",false);
  assert(local.saves.size()==1 && !local.dialogs_->reply);local.Complete();
  local.ChangePreference("proxy_server","http://LOCALHOST:7890",false);
  assert(local.saves.back().second=="http://localhost:7890" && !local.dialogs_->reply);
  local.Complete();local.ChangePreference("home_url","https://example.org",false);
  assert(local.saves.back().first=="home_url");
}
