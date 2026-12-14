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
#include "pen_preferences.h"
#include "pen_strings.h"
#include "pen_ui_model.h"
#include "pen_exit.h"
#include "pen_renderer_status.h"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <sys/stat.h>
#include <unistd.h>
#include <glib.h>
int main() {
  assert(pen::Preference({},"direct_browser")=="0");
  assert(pen::ValidPreference("direct_browser","0"));
  assert(pen::ValidPreference("direct_browser","1"));
  assert(!pen::ValidPreference("direct_browser","true"));
  assert(pen::Preference({},"release_npu_memory")=="0");
  assert(pen::Preference({},"background_mode")=="close");
  for(const char* value:{"0","1"})assert(pen::ValidPreference("release_npu_memory",value));
  assert(!pen::ValidPreference("release_npu_memory","true"));
  for(const char* value:{"close","freeze","slow"})assert(pen::ValidPreference("background_mode",value));
  assert(!pen::ValidPreference("background_mode","stop"));
  for(const char* key:{"release_npu_memory","background_mode"}) {
    pen::PreferenceEffects effects;effects.Add(key,true);
    assert(!effects.global_ui && !effects.page && !effects.reload);
    for(bool english:{false,true})assert(pen::Localized(
        std::string(key)=="background_mode"?"background_settings":key,english)!=u"?");
  }
  {
    pen::PreferenceEffects effects;
    effects.Add("direct_browser",true);
    assert(!effects.global_ui && !effects.page && !effects.reload);
  }
  assert(pen::AudioGainPercent({})==100);
  assert(pen::Preference({},"audio_gain")=="100");
  for (const auto* value : {"25","50","100","175","200"}) {
    assert(pen::ValidPreference("audio_gain",value));
    assert(pen::AudioGainPercent({{"audio_gain",value}})==std::stoi(value));
  }
  for (const auto* value : {"24","201","-25","0","050"," 50","50%","2e2"}) {
    assert(!pen::ValidPreference("audio_gain",value));
    assert(pen::AudioGainPercent({{"audio_gain",value}})==100);
  }
  {
    pen::PreferenceEffects effects;
    effects.Add("audio_gain",true);
    assert(effects.audio_gain && !effects.global_ui && !effects.page && !effects.reload);
    assert(effects.Take().audio_gain && !effects.audio_gain);
  }
  using pen::SiteMode;
  pen::TabSiteModes modes;
  assert(pen::ProfileSiteMode({})==SiteMode::kMobile);
  const auto desktop=pen::ProfileSiteMode({{"site_profile","desktop"}});
  assert(desktop==SiteMode::kDesktop);
  assert(modes.Resolve(1,SiteMode::kMobile)==SiteMode::kMobile);
  modes.Set(1,desktop);
  const auto child_mode=modes.Resolve(1,SiteMode::kMobile);
  modes.Set(1,SiteMode::kMobile);
  modes.Set(2,child_mode);
  assert(modes.Resolve(1,desktop)==SiteMode::kMobile);
  assert(modes.Resolve(2,SiteMode::kMobile)==desktop);
  assert(modes.Resolve(3,SiteMode::kMobile)==SiteMode::kMobile);
  assert(modes.Resolve(3,desktop)==desktop);
  modes.Remove(2);
  assert(modes.Resolve(2,SiteMode::kMobile)==SiteMode::kMobile);
  auto renderer=[](bool disabled,const char* reason,bool essential,bool hardware,const char* composition,const char* driver){
    return std::string(pen::RendererStatus(disabled,reason,essential,hardware,composition,driver));};
  assert(renderer(true,"",true,true,"enabled","Mali-G52")=="cpu-off");
  for(const char* reason:{"cpu-fallback","cpu-unavailable"})assert(renderer(true,reason,true,true,"enabled","Mali-G52")==reason);
  assert(renderer(false,"",false,true,"enabled","Mali-G52")=="busy");
  assert(renderer(false,"",true,true,"enabled","")=="busy");
  for(const char* state:{"disabled_software","unavailable_software","disabled_off","pending"})
    assert(renderer(false,"",true,true,state,"Mali-G52")=="cpu-fallback");
  assert(renderer(false,"",true,false,"enabled","Mali-G52")=="cpu-fallback");
  assert(renderer(false,"",true,false,"disabled_software","")=="cpu-fallback");
  assert(renderer(false,"",true,true,"enabled","ANGLE (ARM, Mali-G52, GLES)")=="gpu");
  assert(renderer(false,"",true,true,"enabled","Mali-G31")=="gpu-mali");
  assert(renderer(false,"",true,true,"enabled","Other GPU")=="renderer-unknown");
  for(const char* label:{"gpu","gpu-mali","renderer-unknown","cpu-fallback","cpu-off","cpu-unavailable"})
    for(bool english:{false,true})assert(pen::Localized(label,english)!=u"?");
  pen::Preferences preferences;
  assert(!pen::PreferenceEnabled(preferences,"keyboard_landscape_in_portrait"));
  for(const char* value:{"0","1"}) assert(pen::ValidPreference("keyboard_landscape_in_portrait",value));
  assert(!pen::ValidPreference("keyboard_landscape_in_portrait","true"));
  assert(pen::PreferenceEnabled({},"prefer_60hz"));
  assert(!pen::PreferenceEnabled({{"prefer_60hz","0"}},"prefer_60hz"));
  assert(pen::ValidPreference("prefer_60hz","0") && pen::ValidPreference("prefer_60hz","1"));
  assert(!pen::ValidPreference("prefer_60hz","90"));
  preferences["keyboard_landscape_in_portrait"]="1";
  assert(pen::PreferenceEnabled(preferences,"keyboard_landscape_in_portrait"));
  preferences["keyboard_landscape_in_portrait"]="invalid";
  assert(!pen::PreferenceEnabled(preferences,"keyboard_landscape_in_portrait"));
  assert(pen::Preference(preferences,"pinyin_chinese_layout")=="zh26");
  assert(pen::ValidPreference("pinyin_chinese_layout","zh9"));
  assert(!pen::ValidPreference("pinyin_chinese_layout","en"));
  for(bool english:{false,true}) assert(pen::Localized("keyboard_landscape_in_portrait",english)!=u"?");
  {
    pen::PreferenceEffects effects; effects.Add("keyboard_landscape_in_portrait",true);
    assert(effects.global_ui && !effects.page && !effects.reload && !effects.toolbar);
  }
  for(const char* key:{"home_url","search_engine","custom_search_template","restore_tabs"}) {
    pen::PreferenceEffects effects;effects.Add(key,false);
    assert(effects.page&&!effects.reload&&!effects.global_ui&&!effects.toolbar);
  }
  for(const char* key:{"language","site_profile","page_zoom","default_font_size","javascript_enabled",
                      "autoplay_requires_gesture","smooth_scrolling","block_popups","cookie_policy"}) {
    pen::PreferenceEffects effects;effects.Add(key,false);assert(effects.page&&effects.reload);
    effects.Add("ui_theme",true);effects.Add("toolbar_auto_hide",true);
    auto applied=effects.Take();assert(applied.page&&applied.reload&&applied.global_ui&&applied.toolbar);
    assert(!effects.page&&!effects.reload&&!effects.global_ui&&!effects.toolbar);
  }
  assert(pen::Preference(preferences,"site_profile")=="mobile");
  assert(pen::PreferenceEnabled(preferences,"javascript_enabled"));
  assert(!pen::PreferenceEnabled(preferences,"smooth_scrolling"));
  assert(pen::AcceptLanguages(preferences)=="zh-CN,zh,en-US,en");
  preferences["language"]="en-US";assert(pen::AcceptLanguages(preferences)=="en-US,en");
  assert(!pen::ValidPreference("page_zoom","0.1") && pen::ValidPreference("page_zoom","1.25"));
  for (const auto& value : {std::pair<double,const char*>{.75,"0.75"}, {.9,"0.9"},
                            {1,"1"}, {1.1,"1.1"}, {1.25,"1.25"}}) {
    char serialized[G_ASCII_DTOSTR_BUF_SIZE];
    preferences["page_zoom"] = g_ascii_dtostr(serialized,sizeof(serialized),value.first);
    assert(pen::Preference(preferences,"page_zoom")==value.second);
  }
  for (const char* value : {"nan","inf","1oops","0.1","1.5","","1e999"}) {
    preferences["page_zoom"]=value;assert(pen::Preference(preferences,"page_zoom")=="1");
  }
  preferences["page_zoom"]=std::string("0.9\0invalid",11);
  assert(pen::Preference(preferences,"page_zoom")=="1");
  assert(!pen::ValidPreference("unknown","1"));
  assert(!pen::ValidSearchTemplate("http://x.test/?q=%s"));
  assert(!pen::ValidSearchTemplate("https://x.test/?q=%s&t=%s"));
  assert(!pen::ValidSearchTemplate("https://x.test/"));
  assert(pen::ValidSearchTemplate("https://x.test/?q=%s"));
  assert(pen::UserUrl("　example.com　",preferences)=="https://example.com");
  for(const char* url:{"baiduboxapp://x","intent://x","market://x","mailto:me@example.com","tel:123","javascript:alert(1)"})
    assert(pen::UserUrl(url,preferences).empty());
  assert(pen::UserUrl("中文 & words",preferences).find("%26")!=std::string::npos);
  preferences["search_engine"]="custom";preferences["custom_search_template"]="https://x.test/search/%s";
  assert(pen::UserUrl("a b",preferences)=="https://x.test/search/a%20b");
  for(const auto& item:pen::kMenuItems) {
    assert(pen::Localized(item.label,false)!=u"?");assert(pen::Localized(item.label,true)!=u"?");
  }
  assert(pen::PanelHeader(pen::Panel::kSettings) && !pen::PanelHeader(pen::Panel::kMenu));
  assert(!pen::PanelHeader(pen::Panel::kPageTools));
  assert(pen::OverflowStack(pen::Panel::kPrivacy) && !pen::OverflowStack(pen::Panel::kTabs));
  char pattern[]="/tmp/pen-preferences-test-XXXXXX";
  auto* directory=mkdtemp(pattern);assert(directory);
  assert(pen::WriteSessionFile(directory,"gpu-mode","off"));
  assert(!pen::WriteSessionFile(directory,"../escape","bad"));
  assert(pen::WriteSessionFile(directory,"browser-exit.json","{\"reason\":\"user_shutdown\",\"code\":74}"));
  struct stat st;assert(stat((std::string(directory)+"/gpu-mode").c_str(),&st)==0 && (st.st_mode&0777)==0600);
  pen::RequestExitCode(74);assert(pen::RequestedExitCode()==74);pen::RequestExitCode(143);assert(pen::RequestedExitCode()==74);
  pen::RequestExitCode(76);assert(pen::RequestedExitCode()==76);
  std::filesystem::remove_all(directory);
}
