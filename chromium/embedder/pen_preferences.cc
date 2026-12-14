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
#include "pen_proxy_endpoint.h"
#include <algorithm>
#include <array>
#include <cmath>
// The bundled/target GLib is 2.74; GUri gives structured URL validation.
#ifdef PEN_CHROMIUM_SQLITE
#undef GLIB_VERSION_MAX_ALLOWED
#define GLIB_VERSION_MAX_ALLOWED GLIB_VERSION_2_66
#endif
#include <glib.h>
#include <string_view>
#ifdef PEN_CHROMIUM_SQLITE
#include "pen_browser/pen_session_restore.h"
#endif

namespace pen {
namespace {
struct Setting { const char* key; const char* fallback; const char* allowed; };
constexpr Setting kSettings[] = {
  {"language","zh-CN","zh-CN|en-US"},{"site_profile","mobile","mobile|desktop"},
  {"page_zoom","1","0.75|0.9|1|1.1|1.25"},{"default_font_size","16","14|16|20"},
  {"javascript_enabled","1","0|1"},{"autoplay_requires_gesture","0","0|1"},
  {"smooth_scrolling","0","0|1"},{"block_popups","1","0|1"},
  {"restore_tabs","1","0|1"},{"cookie_policy","0","0|1|2"},
  {"search_engine","baidu","baidu|bing|google|custom"},
  {"proxy_mode","system","system|direct|manual"},
  {"proxy_server","",nullptr},
  {"captive_portal_detection","1","0|1"},
  {"captive_portal_proxy","off","off|proxy|bypass"},
  {"pause_automatic_network","0","0|1"},{"automatic_announcements","1","0|1"},
  {"automatic_updates","1","0|1"},{"report_update_issues","1","0|1"},
  {"ui_theme","light","light|dark"},{"toolbar_auto_hide","1","0|1"},
  {"toolbar_gesture_in_immersive","1","0|1"},{"gpu_acceleration","1","0|1"},
  {"page_tools_in_fullscreen","1","0|1"},
  {"prefer_60hz","1","0|1"},
  {"direct_browser","0","0|1"},
  {"release_npu_memory","0","0|1"},
  {"background_mode","close","close|freeze|slow"},
  {"keyboard_landscape_in_portrait","0","0|1"},{"pinyin_chinese_layout","zh26","zh26|zh9"},
  {"home_url","https://m.baidu.com/",nullptr},{"custom_search_template","",nullptr}
};
bool InSet(std::string_view value, std::string_view choices) {
  while (!choices.empty()) {
    auto end = choices.find('|');
    if (value == choices.substr(0, end)) return true;
    if (end == std::string_view::npos) break;
    choices.remove_prefix(end + 1);
  }
  return false;
}
int ParseAudioGain(std::string_view value) {
  if (value.size()<2 || value.size()>3 || value.front()=='0') return 0;
  int percent=0;
  for (const char digit:value) {
    if (digit<'0' || digit>'9') return 0;
    percent=percent*10+(digit-'0');
  }
  return percent>=kAudioGainMin && percent<=kAudioGainMax ? percent : 0;
}
bool BrowserScheme(const char* scheme) {
  return scheme && (g_ascii_strcasecmp(scheme,"https") == 0 || g_ascii_strcasecmp(scheme,"http") == 0 ||
                    g_ascii_strcasecmp(scheme,"about") == 0 || g_ascii_strcasecmp(scheme,"file") == 0);
}
std::string Trim(const std::string& input) {
  if (input.size() > 65536 || !g_utf8_validate(input.c_str(), static_cast<gssize>(input.size()), nullptr)) return {};
  size_t begin = input.size(), end = 0;
  for (size_t offset = 0; offset < input.size();) {
    auto remaining = std::string_view(input).substr(offset);
    gunichar character = g_utf8_get_char(remaining.data());
    size_t width = static_cast<size_t>(g_unichar_to_utf8(character, nullptr));
    if (g_unichar_iscntrl(character) && !g_unichar_isspace(character)) return {};
    if (!g_unichar_isspace(character)) { begin = std::min(begin, offset); end = offset + width; }
    offset += width;
  }
  return end > begin ? input.substr(begin, end - begin) : "";
}
bool HasSpace(const std::string& value) {
  for (size_t offset = 0; offset < value.size();) {
    auto remaining = std::string_view(value).substr(offset);
    gunichar c = g_utf8_get_char(remaining.data());
    if (g_unichar_isspace(c)) return true;
    offset += static_cast<size_t>(g_unichar_to_utf8(c, nullptr));
  }
  return false;
}
bool ValidUrl(const std::string& value) {
#ifdef PEN_CHROMIUM_SQLITE
  return RestorableNavigation(GURL(value));
#else
  // Standalone GLib host fixtures are not Chromium URL-parser acceptance.
  GUri* uri = g_uri_parse(value.c_str(), G_URI_FLAGS_NONE, nullptr);
  if (!uri) return false;
  bool ok = BrowserScheme(g_uri_get_scheme(uri));
  const char* scheme = g_uri_get_scheme(uri);
  if (scheme && (g_ascii_strcasecmp(scheme, "http") == 0 || g_ascii_strcasecmp(scheme, "https") == 0))
    ok = ok && g_uri_get_host(uri) && g_uri_get_host(uri)[0];
  g_uri_unref(uri);
  return ok;
#endif
}
}  // namespace
TabSiteModes::TabSiteModes() = default;
TabSiteModes::~TabSiteModes() = default;

void PreferenceEffects::Add(const std::string& key, bool global) {
  if(!global && (key=="captive_portal_detection" || key=="captive_portal_proxy")){portal=true;return;}
  if(global && (key=="pause_automatic_network" || key=="automatic_announcements" ||
                key=="automatic_updates" || key=="report_update_issues")) {portal=true;return;}
  if (!global && (key=="proxy_mode" || key=="proxy_server")) { proxy=true; return; }
  if(global && (key=="direct_browser" || key=="release_npu_memory" || key=="background_mode"))return;
  if (global && key=="audio_gain") { audio_gain=true; return; }
  global_ui |= global;
  page |= !global;
  reload |= !global && key != "home_url" && key != "search_engine" &&
      key != "custom_search_template" && key != "restore_tabs";
  toolbar |= global && key == "toolbar_auto_hide";
}
PreferenceEffects PreferenceEffects::Take() {
  auto result = *this;
  *this = {};
  return result;
}
bool ValidSearchTemplate(const std::string& value) {
  if (value.size() > 4096 || !g_utf8_validate(value.c_str(), static_cast<gssize>(value.size()), nullptr)) return false;
  auto token = value.find("%s");
  if (token == std::string::npos || value.find("%s", token + 2) != std::string::npos) return false;
  std::string probe = value;
  probe.replace(token, 2, "probe");
#ifdef PEN_CHROMIUM_SQLITE
  const GURL url(probe);
  return url.is_valid() && url.SchemeIs("https") && url.has_host() &&
      !url.has_username() && !url.has_password();
#else
  GUri* uri = g_uri_parse(probe.c_str(), G_URI_FLAGS_NONE, nullptr);
  if (!uri) return false;
  bool ok = g_uri_get_scheme(uri) && g_ascii_strcasecmp(g_uri_get_scheme(uri), "https") == 0 && g_uri_get_host(uri) &&
      g_uri_get_host(uri)[0] && !g_uri_get_userinfo(uri);
  g_uri_unref(uri);
  return ok;
#endif
}
bool ValidPreference(const std::string& key, const std::string& value) {
  if (key=="proxy_server") return value.empty() || ParseProxyEndpoint(value).has_value();
  if (key=="audio_gain") return ParseAudioGain(value)!=0;
  for (const auto& setting : kSettings) {
    if (key != setting.key) continue;
    if (setting.allowed) return InSet(value, setting.allowed);
    return key == "custom_search_template" ? ValidSearchTemplate(value) :
        value.size() <= 4096 && Trim(value) == value && ValidUrl(value);
  }
  return false;
}
std::string Preference(const Preferences& preferences, const std::string& key) {
  if (key=="audio_gain") return std::to_string(AudioGainPercent(preferences));
  auto found = preferences.find(key);
  if (found != preferences.end() && key == "page_zoom" && found->second.size() <= 64 &&
      found->second.find('\0') == std::string::npos) {
    char* end = nullptr;
    const double zoom = g_ascii_strtod(found->second.c_str(), &end);
    if (end && end != found->second.c_str() && !*end && std::isfinite(zoom)) {
      // WPE g_ascii_dtostr preserves round-trip precision, not UI spelling.
      for (const char* value : {"0.75", "0.9", "1", "1.1", "1.25"})
        if (std::abs(zoom - g_ascii_strtod(value, nullptr)) < 1e-12) return value;
    }
  }
  if (found != preferences.end() && ValidPreference(key, found->second)) return found->second;
  for (const auto& setting : kSettings) if (key == setting.key) return setting.fallback;
  return {};
}
bool PreferenceEnabled(const Preferences& preferences, const std::string& key) {
  return Preference(preferences, key) == "1";
}
int AudioGainPercent(const Preferences& preferences) {
  const auto found=preferences.find("audio_gain");
  const int value=found==preferences.end()?0:ParseAudioGain(found->second);
  return value?value:kAudioGainDefault;
}
std::string AcceptLanguages(const Preferences& preferences) {
  return Preference(preferences, "language") == "en-US" ? "en-US,en" : "zh-CN,zh,en-US,en";
}
std::string UserUrl(const std::string& input, const Preferences& preferences) {
  std::string value = Trim(input);
  if (value.empty()) return {};
  const char* scheme = g_uri_peek_scheme(value.c_str());
  if (scheme) {
#ifdef PEN_CHROMIUM_SQLITE
    if (g_ascii_strcasecmp(scheme, "chrome-extension") == 0) {
      const GURL extension(value);
      return RestorableExtensionNavigation(extension) ? extension.spec() : "";
    }
#endif
    if (BrowserScheme(scheme)) return ValidUrl(value) ? value : "";
    for(const char* blocked:{"baiduboxapp","intent","market","weixin","alipays","mailto","tel","javascript","data"})
      if(g_ascii_strcasecmp(scheme,blocked)==0) return {};
    if(value.find("://")!=std::string::npos) return {};
  }
  if (!HasSpace(value) && value.find('.') != std::string::npos && ValidUrl("https://" + value)) return "https://" + value;
  auto engine = Preference(preferences, "search_engine");
  std::string pattern = engine == "bing" ? "https://www.bing.com/search?q=%s" :
      engine == "google" ? "https://www.google.com/search?q=%s" :
      engine == "custom" ? Preference(preferences, "custom_search_template") : "https://www.baidu.com/s?wd=%s";
  if (!ValidSearchTemplate(pattern)) return {};
  char* escaped = g_uri_escape_string(value.c_str(), nullptr, false);
  pattern.replace(pattern.find("%s"), 2, escaped ? escaped : "");
  g_free(escaped);
  return pattern;
}
}  // namespace pen
