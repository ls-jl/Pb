// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_UI_MODEL_H_
#define PEN_BROWSER_UI_MODEL_H_
#include <array>
namespace pen {
enum class Panel { kNone, kTabs, kMenu, kSettings, kAppearance, kWeb, kStartup,
  kPrivacy, kAbout, kLanguage, kProfiles, kManageProfile, kHistory, kBookmarks,
  kRotation, kConfirm, kEdit, kChoice };
enum class MenuAction { kBookmark, kHistory, kBookmarks, kProfiles, kPrivacy, kSettings, kRotation };
struct MenuItem { const char* label; MenuAction action; };
inline constexpr std::array<MenuItem,7> kMenuItems = {{{"bookmark_toggle",MenuAction::kBookmark},
  {"history",MenuAction::kHistory},{"bookmarks",MenuAction::kBookmarks},{"profiles",MenuAction::kProfiles},
  {"privacy",MenuAction::kPrivacy},{"settings",MenuAction::kSettings},{"rotation",MenuAction::kRotation}}};
inline bool OverflowStack(Panel panel) { return panel != Panel::kNone && panel != Panel::kTabs; }
inline bool PanelHeader(Panel panel) { return panel != Panel::kNone && panel != Panel::kTabs && panel != Panel::kMenu; }
}  // namespace pen
#endif
