// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_browser/pen_session_restore.h"
#include <cstdio>
#include <span>
#include <string>
#include <sys/stat.h>

int main(int argc, char** argv) {
  if (argc != 2) return 2;
#if defined(__clang__)
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wunsafe-buffer-usage"
#endif
  const auto arguments = std::span<char*>(argv, static_cast<size_t>(argc));
#if defined(__clang__)
#pragma clang diagnostic pop
#endif
  umask(0077);
  const std::string directory(arguments[1]);
  int checks = 0;
  auto expect = [&](bool ok) { ++checks; return ok; };
  pen::BrowserStore store;
  pen::BrowserSnapshot snapshot;
  if (!store.Open(directory, "") || !store.Load(false, &snapshot)) return 3;
  if (!expect(pen::CanRestoreSession(snapshot, false))) return 4;
  pen::StoredTab first, second;
  first.id = 1; first.active = true; first.url = "https://example.test/active";
  first.back = {"http://example.test/back", "about:blank"};
  first.forward = {"file:///tmp/owned-forward.html"};
  second.id = 2; second.url = "https://example.test/inactive";
  second.back = {"https://example.test/other-back"};
  second.forward = {"https://example.test/other-forward"};
  snapshot.tabs = {first, second}; snapshot.next_tab_id = 3;
  for (bool resume : {false, true}) if (!expect(pen::CanRestoreSession(snapshot, resume))) return 5;
  const auto good = snapshot;
  for (const char* invalid : {"", "https:///", "javascript:void(0)", "baiduboxapp://external", "data:text/html,bad"}) {
    for (size_t tab = 0; tab < 2; ++tab) for (int field = 0; field < 3; ++field) {
      snapshot = good;
      if (field == 0) snapshot.tabs[tab].url = invalid;
      else if (field == 1) snapshot.tabs[tab].back = {invalid};
      else snapshot.tabs[tab].forward = {invalid};
      if (!expect(!pen::CanRestoreSession(snapshot, false)) || !expect(!pen::CanRestoreSession(snapshot, true))) return 6;
      snapshot.profile.settings["restore_tabs"] = "0";
      if (!expect(pen::CanRestoreSession(snapshot, false)) || !expect(!pen::CanRestoreSession(snapshot, true))) return 7;
    }
  }
  snapshot = good;
  snapshot.tabs[1].forward = {"https:///"};
  // The store preserves opaque saved navigation for recovery; the engine must
  // reject it before constructing a WebView or normalizing startup metadata.
  if (!store.SaveSession(1, snapshot.tabs, 3, 0) || !store.Load(false, &snapshot)) return 8;
  if (!expect(!pen::CanRestoreSession(snapshot, false))) return 9;
  const auto retained = snapshot.tabs;
  if (!store.Load(false, &snapshot)) return 10;
  if (!expect(snapshot.tabs.size() == retained.size() && snapshot.tabs[1].forward == retained[1].forward &&
              snapshot.tabs[0].url == retained[0].url && snapshot.next_tab_id == 3)) return 11;
  snapshot.profile.settings["restore_tabs"] = "0";
  if (!expect(pen::CanRestoreSession(snapshot, false)) || !expect(!pen::CanRestoreSession(snapshot, true))) return 12;
  std::printf("Production session validation: %d checks; original database navigation retained\n", checks);
  return 0;
}
