// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_UI_MODEL_H_
#define PEN_BROWSER_UI_MODEL_H_
#include <array>
#include <cstddef>
#include <cstdint>
#include <limits>
namespace pen {
// Logical tabs have no product count limit; reserve only representable IDs.
inline bool CanCreateLogicalTab(int64_t next_id, size_t reserved = 0) {
  constexpr int64_t end = std::numeric_limits<int32_t>::max() - 1;
  return next_id > 0 && next_id < end &&
      reserved < static_cast<uint64_t>(end - next_id);
}
enum class Panel { kNone, kTabs, kMenu, kSettings, kAppearance, kWeb, kStartup,
  kPrivacy, kAbout, kLanguage, kProxy, kProfiles, kManageProfile, kHistory, kBookmarks,
  kRotation, kConfirm, kEdit, kChoice, kExtensions, kManageExtension, kUpdate, kPermissions, kDiagnostics, kAudioOutput, kPageTools, kInternalError, kExtensionInstall, kDownloads, kExtensionStore, kStoreSources, kStoreDetail, kDino };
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
}  // namespace pen
#endif
