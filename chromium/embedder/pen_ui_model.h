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
#ifndef PEN_BROWSER_UI_MODEL_H_
#define PEN_BROWSER_UI_MODEL_H_
#include <array>
#include <cstddef>
#include <cstdint>
#include <limits>
#include <string>
#include <string_view>
namespace pen {
// Logical tabs have no product count limit; reserve only representable IDs.
inline bool CanCreateLogicalTab(int64_t next_id, size_t reserved = 0) {
  constexpr int64_t end = std::numeric_limits<int32_t>::max() - 1;
  return next_id > 0 && next_id < end &&
      reserved < static_cast<uint64_t>(end - next_id);
}
enum class Panel { kNone, kTabs, kMenu, kSettings, kAppearance, kWeb, kStartup,
  kPrivacy, kAbout, kLanguage, kProxy, kProfiles, kManageProfile, kHistory, kBookmarks,
  kRotation, kConfirm, kEdit, kChoice, kExtensions, kManageExtension, kUpdate, kPermissions, kDiagnostics, kAudioOutput, kPageTools, kInternalError, kExtensionInstall, kDownloads, kExtensionStore, kStoreSources, kStoreDetail, kDino, kAnnouncements, kPerformance, kBackground,
  kLicenses, kLicenseProject, kLicenseAlternative, kLicenseThirdParty,
  kLicenseVendor, kLicenseSource, kLicenseNotice };
inline constexpr struct LicenseSection {
  Panel panel;
  std::string_view slug;
  const char* label;
} kLicenseSections[] = {
    {Panel::kLicenseProject, "project", "license_project"},
    {Panel::kLicenseAlternative, "alternative", "license_alternative"},
    {Panel::kLicenseThirdParty, "third-party", "license_third_party"},
    {Panel::kLicenseVendor, "vendor", "license_vendor"},
    {Panel::kLicenseSource, "source", "license_source"}};
inline const LicenseSection* LicenseSectionFor(Panel panel) {
  for (const auto& section : kLicenseSections)
    if (section.panel == panel) return &section;
  return nullptr;
}
enum class MenuAction { kBookmark, kHistory, kBookmarks, kProfiles, kPrivacy, kSettings, kRotation, kExtensions, kDownloads, kPermissions, kShutdown };
struct MenuItem { const char* label; MenuAction action; };
inline constexpr std::array<MenuItem,11> kMenuItems = {{{"bookmark_toggle",MenuAction::kBookmark},
  {"history",MenuAction::kHistory},{"bookmarks",MenuAction::kBookmarks},{"profiles",MenuAction::kProfiles},
  {"privacy",MenuAction::kPrivacy},{"settings",MenuAction::kSettings},{"rotation",MenuAction::kRotation},
  {"extensions",MenuAction::kExtensions},{"downloads",MenuAction::kDownloads},{"site_permissions",MenuAction::kPermissions},
  {"shutdown",MenuAction::kShutdown}}};
inline constexpr int kUpdateMoreControlId = 7301;
inline constexpr int kUpdateSettingsControlId = 7302;
inline constexpr int kUpdateAboutControlId = 7303;
inline constexpr int kUpdateCheckControlId = 7304;
inline bool OverflowStack(Panel panel) { return panel != Panel::kNone && panel != Panel::kTabs; }
inline bool PanelHeader(Panel panel) {
  return panel != Panel::kNone && panel != Panel::kTabs &&
      panel != Panel::kMenu && panel != Panel::kPageTools;
}
// One-character mark for a saved page's tile: the first Han character or
// ASCII letter/digit of the title (letters upper-cased), else of the host
// (without "www."), else a dot.
inline std::u16string SiteMark(std::u16string_view title, std::string_view host) {
  auto pick = [](char16_t c) -> char16_t {
    if (c >= u'a' && c <= u'z') return c - u'a' + u'A';
    if ((c >= u'A' && c <= u'Z') || (c >= u'0' && c <= u'9') ||
        (c >= 0x4E00 && c <= 0x9FFF)) return c;
    return 0;
  };
  for (char16_t c : title) if (char16_t mark = pick(c)) return std::u16string(1, mark);
  if (host.substr(0, 4) == "www.") host.remove_prefix(4);
  for (char c : host) if (char16_t mark = pick(static_cast<unsigned char>(c))) return std::u16string(1, mark);
  return u"\u00b7";
}
}  // namespace pen
#endif
