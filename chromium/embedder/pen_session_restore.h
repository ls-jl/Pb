// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_SESSION_RESTORE_H_
#define PEN_BROWSER_SESSION_RESTORE_H_
#include "pen_browser/pen_browser_store.h"
#include "pen_browser/pen_preferences.h"
#include "url/gurl.h"

namespace pen {
inline bool RestoreTabsRequested(const Preferences& settings, bool resume) {
  return resume || PreferenceEnabled(settings, "restore_tabs");
}
inline bool RestorableNavigation(const GURL& url) {
  return url.is_valid() && (url.SchemeIsHTTPOrHTTPS() || url.SchemeIsFile() || url.SchemeIs("about"));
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
