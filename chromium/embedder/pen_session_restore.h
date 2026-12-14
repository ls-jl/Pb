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
#ifndef PEN_BROWSER_SESSION_RESTORE_H_
#define PEN_BROWSER_SESSION_RESTORE_H_
#include "pen_browser/pen_browser_store.h"
#include "pen_browser/pen_preferences.h"
#include "url/gurl.h"
#include <algorithm>

namespace pen {
inline bool RestoreTabsRequested(const Preferences& settings, bool resume) {
  return resume || PreferenceEnabled(settings, "restore_tabs");
}
inline bool RestorableExtensionNavigation(const GURL& url) {
  const auto id = url.host();
  return url.is_valid() && url.SchemeIs("chrome-extension") && !url.has_username() &&
      !url.has_password() && !url.has_port() && id.size() == 32 &&
      std::all_of(id.begin(), id.end(), [](char c) { return c >= 'a' && c <= 'p'; });
}
inline bool RestorableNavigation(const GURL& url) {
  // Persistence validates structure, not authority. Actual navigation still
  // resolves the enabled extension in this BrowserContext.
  return url.is_valid() && (url.SchemeIsHTTPOrHTTPS() || url.SchemeIsFile() || url.SchemeIs("about") ||
                            RestorableExtensionNavigation(url));
}
inline bool CanRestoreSession(const BrowserSnapshot& snapshot, bool resume) {
  // Opening Home intentionally discards the old session; a controlled restart
  // must instead restore it, even when the ordinary startup preference is Home.
  if (!RestoreTabsRequested(snapshot.profile.settings, resume)) return true;
  for (const auto& tab : snapshot.tabs) {
    if (!RestorableNavigation(GURL(tab.url))) return false;
    for (const auto& url : tab.back) if (!RestorableNavigation(GURL(url))) return false;
    for (const auto& url : tab.forward) if (!RestorableNavigation(GURL(url))) return false;
  }
  return true;
}
}  // namespace pen
#endif
