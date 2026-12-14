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
#ifndef PEN_BROWSER_PREFERENCES_H_
#define PEN_BROWSER_PREFERENCES_H_
#include <cstdint>
#include <map>
#include <string>

namespace pen {
using Preferences = std::map<std::string, std::string>;
inline constexpr int kAudioGainMin=25,kAudioGainMax=200,kAudioGainDefault=100;
inline constexpr int kAudioGainStep=5;
enum class SiteMode { kMobile, kDesktop };
class TabSiteModes {
 public:
  TabSiteModes();
  ~TabSiteModes();
  SiteMode Resolve(int64_t id, SiteMode profile_default) const {
    const auto found = modes_.find(id);
    return found == modes_.end() ? profile_default : found->second;
  }
  void Set(int64_t id, SiteMode mode) { modes_.insert_or_assign(id, mode); }
  void Remove(int64_t id) { modes_.erase(id); }

 private:
  std::map<int64_t, SiteMode> modes_;
};
struct PreferenceEffects {
  bool global_ui = false;
  bool page = false;
  bool reload = false;
  bool toolbar = false;
  bool audio_gain = false;
  bool proxy = false;
  bool portal = false;
  void Add(const std::string& key, bool global);
  PreferenceEffects Take();
};
std::string Preference(const Preferences&, const std::string& key);
bool PreferenceEnabled(const Preferences&, const std::string& key);
int AudioGainPercent(const Preferences&);
inline SiteMode ProfileSiteMode(const Preferences& preferences) {
  return Preference(preferences, "site_profile") == "desktop" ?
      SiteMode::kDesktop : SiteMode::kMobile;
}
bool ValidPreference(const std::string& key, const std::string& value);
std::string AcceptLanguages(const Preferences&);
bool ValidSearchTemplate(const std::string&);
std::string UserUrl(const std::string& input, const Preferences&);
}  // namespace pen
#endif
