// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// main: preference reply during restart
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_preferences.h"
#include "pen_ui_model.h"
#include <type_traits>
#include <cassert>
#include <cstdint>
#include <iostream>
#include <string>
namespace base { template<class T> using WeakPtr = T*; }
struct NullLog { template<class T> NullLog& operator<<(const T&) { return *this; } };
#define LOG(unused) NullLog()
namespace pen {
struct ExtensionBoundary {
  unsigned resumes=0;
  void SetSuspended(bool suspended) { assert(!suspended); ++resumes; }
};
struct BrowserContext {
  ExtensionBoundary extension;
  ExtensionBoundary* extensions() { return &extension; }
  unsigned proxy_updates=0;
  void SetPreferences(const Preferences&) { ++proxy_updates; }
};
struct AudioRoutes {
  void SetGainPercent(int value) { gain=value; }
  int gain=100;
};
struct Window {
  struct Profile { int64_t id=1;Preferences settings; };
  struct State { Preferences global;Profile profile; } state_;
  bool closing_=false,exiting_=false,editor_active=true;
  bool proxy_saving_=false,performance_saving_=false;
  int pending_restart_=0,exit_code=0;
  uint64_t panel_epoch_=7;
  Panel panel_=Panel::kChoice;
  std::string edit_kind_,status_="current editor";
  unsigned themes=0,policies=0,pages=0,reloads=0,reveals=0,rebuilds=0,backs=0,toolbars=0;
  PreferenceEffects deferred_preference_effects_;
  AudioRoutes audio;
  AudioRoutes* audio_routes_=&audio;
  struct Portal {void SetEnabled(bool){}}portal;
  Portal* portal_=&portal;
  TabSiteModes tab_modes;
  struct { BrowserContext value; BrowserContext* get() { return &value; } } context_;
  struct Factory { Window* owner; Window* GetWeakPtr() { return owner; } } weak_factory_{this};
  std::string Text(const char* value) { return value; }
  void ApplyTheme() { ++themes; }
  void PublishGesturePolicy() { ++policies; }
  void ApplyPreferences(bool reload) { ++pages;reloads+=reload; }
  SiteMode EffectiveSiteMode() const {
    return tab_modes.Resolve(1,ProfileSiteMode(state_.profile.settings));
  }
  void CancelToolbarVisibility() { ++reveals; }
  void SetToolbarVisible(bool show) { assert(show);++reveals; }  // Historical baseline.
  void RebuildPanel() { ++rebuilds;editor_active=false; }
  void BackPanel() { ++backs;++panel_epoch_;editor_active=false; }
  void UpdateToolbar() { ++toolbars; }
  void Exit(int code) { exit_code=code;closing_=exiting_=true; }
  bool AcceptPanelReply(uint64_t) const;
  void ApplyPreferenceEffects(const PreferenceEffects&);
  void ApplyNetworkPolicy(){portal_->SetEnabled(PreferenceEnabled(state_.profile.settings,"captive_portal_detection"));}
  void CancelRestart();
};
#include "preference_methods.inc"
}
int main() {
  using pen::Window;
  using pen::PreferenceEffects;
  using pen::Panel;
  auto reply=
#include "preference_reply.inc"
  ;
  // Historical callbacks predate the manual-proxy flag; current ones take it.
  constexpr bool kManualProxy=std::is_invocable_v<decltype(reply),pen::Window*,std::string,std::string,
      bool,bool,bool,bool,uint64_t,bool>;
  auto call=[&](auto window,std::string key,std::string value,bool global,bool editing,
                bool custom,bool manual,uint64_t epoch,bool ok) {
    if constexpr (kManualProxy) reply(window,std::move(key),std::move(value),global,editing,custom,manual,epoch,ok);
    else reply(window,std::move(key),std::move(value),global,editing,custom,epoch,ok);
  };
  {
    Window window;window.pending_restart_=72;
    call(&window,"javascript_enabled","0",false,false,false,false,7,true);
    if(window.pages||window.reloads||window.rebuilds||window.status_!="current editor") {
      std::cout<<"PREFERENCE_APPLIED_DURING_RESTART reloads="<<window.reloads<<" rebuilds="<<window.rebuilds<<"\n";return 5;
    }
    assert(window.state_.profile.settings["javascript_enabled"]=="0");
    window.CancelRestart();assert(window.pages==1&&window.reloads==1&&window.pending_restart_==0);
    assert(window.context_.value.extension.resumes==1);
    const auto count=window.rebuilds;window.CancelRestart();assert(window.pages==1&&window.rebuilds==count);
  }
  unsigned cases=0;
  for(const std::string key:{"release_npu_memory","background_mode"}) {
    Window window;window.performance_saving_=true;
    call(&window,key,key=="background_mode"?"freeze":"1",true,false,false,false,7,true);
    assert(!window.performance_saving_ && !window.pages && !window.reloads);
    window.performance_saving_=true;
    call(&window,key,"0",true,false,false,false,7,false);
    assert(!window.performance_saving_);
    ++cases;
  }
  {
    Window window;
    window.pending_restart_=72;
    call(&window,"audio_gain","25",true,false,false,false,7,true);
    assert(window.audio.gain==100 && window.state_.global["audio_gain"]=="25");
    window.CancelRestart();
    assert(window.audio.gain==25 && !window.themes && !window.pages && !window.reloads);
    call(&window,"audio_gain","200",true,false,false,false,7,true);
    assert(window.audio.gain==200);
    ++cases;
  }
  for(const char* key:{"home_url","page_zoom","ui_theme","toolbar_auto_hide","custom_search_template","gpu_acceleration"})
      for(int pending:{0,72,73,75}) for(bool closing:{false,true}) for(bool exiting:{false,true})
      for(bool changed:{false,true}) for(bool ok:{false,true}) {
    Window window;window.closing_=closing;window.exiting_=exiting;window.pending_restart_=pending;
    if(changed)++window.panel_epoch_;
    const std::string setting(key),value=setting=="home_url"?"https://example.test/":setting=="page_zoom"?"0.9":
        setting=="ui_theme"?"dark":setting=="custom_search_template"?"https://example.test/?q=%s":"0";
    const bool global=setting=="ui_theme"||setting=="toolbar_auto_hide"||setting=="gpu_acceleration";
    call(&window,setting,value,global,false,setting=="custom_search_template",false,7,ok);
    const bool live=!closing&&!exiting,owner=setting!="gpu_acceleration"||pending==73;
    if(!live||!owner) {
      assert(window.state_.global.empty()&&window.state_.profile.settings.empty());
      assert(!window.pages&&!window.themes&&!window.rebuilds&&!window.exit_code&&window.editor_active);
    } else if(setting=="gpu_acceleration") {
      if(ok)assert(window.exit_code==73&&window.state_.global[setting]==value&&!window.rebuilds);
      else assert(window.pending_restart_==0&&window.rebuilds==1&&window.state_.global.empty()&&!window.pages&&!window.reloads);
    } else {
      const auto& values=global?window.state_.global:window.state_.profile.settings;
      assert(bool(values.count(setting))==ok);
      if(ok)assert(values.at(setting)==value);
      if(ok&&setting=="custom_search_template")assert(window.state_.profile.settings.at("search_engine")=="custom");
      if(pending) {
        assert(!window.pages&&!window.themes&&!window.rebuilds&&window.editor_active);
        window.CancelRestart();
        assert(window.rebuilds==1&&window.pending_restart_==0);
      } else {
        assert(window.rebuilds==unsigned(!changed));
        assert(window.status_==(changed?"current editor":ok?"saved":"failed"));
        assert(window.editor_active==changed);
      }
      assert(window.pages==unsigned(ok&&!global));
      assert(window.reloads==unsigned(ok&&setting=="page_zoom"));
      assert(window.themes==unsigned(ok&&global)&&window.policies==window.themes);
      assert(window.reveals==unsigned(ok&&setting=="toolbar_auto_hide"));
    }
    call(nullptr,setting,value,global,false,false,false,7,ok);++cases;
  }
  for(bool changed:{false,true}) {
    Window window;window.panel_=pen::Panel::kEdit;window.edit_kind_="home_url";
    if(changed){++window.panel_epoch_;window.edit_kind_="new_profile";}
    call(&window,"home_url","https://example.test/",false,true,false,false,7,true);
    assert(window.backs==unsigned(!changed)&&!window.rebuilds&&window.editor_active==changed);++cases;
  }
  for(bool overridden:{false,true}) {
    Window window;
    if (overridden) window.tab_modes.Set(1,pen::SiteMode::kMobile);
    call(&window,"site_profile","desktop",false,false,false,false,7,true);
    // A server saved while enabling manual mode commits both values.
    if constexpr (kManualProxy) {
    window.state_.profile.settings["proxy_mode"]="direct";
    call(&window,"proxy_server","http://127.0.0.1:7890",false,false,false,true,7,true);
    assert(window.state_.profile.settings["proxy_mode"]=="manual" &&
           window.state_.profile.settings["proxy_server"]=="http://127.0.0.1:7890");
    }
    assert(pen::ProfileSiteMode(window.state_.profile.settings)==pen::SiteMode::kDesktop);
    assert(window.EffectiveSiteMode()==(overridden?pen::SiteMode::kMobile:pen::SiteMode::kDesktop));
    assert(window.pages==1 && window.reloads==unsigned(!overridden));
    ++cases;
  }
  for(int pending:{72,73,75}) {
    Window window;window.pending_restart_=pending;
    call(&window,"home_url","https://example.test/",false,false,false,false,7,true);
    call(&window,"javascript_enabled","0",false,false,false,false,7,true);
    call(&window,"ui_theme","dark",true,false,false,false,7,true);
    call(&window,"toolbar_auto_hide","0",true,false,false,false,7,true);
    assert(!window.pages&&!window.rebuilds&&!window.themes);
    window.CancelRestart();assert(window.pages==1&&window.reloads==1&&window.themes==1&&window.reveals==1);
    window.CancelRestart();assert(window.pages==1&&window.rebuilds==1);++cases;
  }
  {
    Window window;window.pending_restart_=72;
    call(&window,"page_zoom","0.9",false,false,false,false,7,true);
    window.Exit(72);window.CancelRestart();
    assert(!window.pages&&!window.reloads&&!window.rebuilds&&window.exit_code==72);++cases;
  }
  for(const char* key:{"proxy_mode","proxy_server"})
      for(bool ok:{false,true}) for(bool changed:{false,true}) for(int pending:{0,72}) {
    Window window;window.proxy_saving_=true;window.pending_restart_=pending;
    if(changed)++window.panel_epoch_;
    const std::string value=std::string(key)=="proxy_mode"?"manual":"http://localhost:7890";
    call(&window,key,value,false,false,false,false,7,ok);
    assert(!window.proxy_saving_ && !window.pages && !window.reloads);
    assert(window.context_.value.proxy_updates==unsigned(ok && !pending));
    if(pending) {
      window.CancelRestart();
      assert(window.context_.value.proxy_updates==unsigned(ok));
    }
    assert(!window.pages && !window.reloads);++cases;
  }
  std::cout<<"Actual preference callback/methods: "<<cases<<" lifecycle/panel/defer/cancel/owner cases passed; Content/Views/WeakPtr boundaries mocked\n";
}
