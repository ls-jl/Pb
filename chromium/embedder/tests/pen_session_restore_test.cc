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
#include "pen_browser/pen_session_restore.h"
#include <cstdio>
#include <span>
#include <string>
#include <sys/stat.h>
#ifdef PEN_CHROMIUM_SQLITE
#include "url/url_util.h"
#endif

int main(int argc, char** argv) {
  if (argc != 2) return 2;
#ifdef PEN_CHROMIUM_SQLITE
  url::ScopedSchemeRegistryForTests schemes;
  url::AddStandardScheme("chrome-extension", url::SCHEME_WITH_HOST);
  // These assertions require the real //url library, never a host GURL stand-in.
  for (const char* invalid : {"https://192.168.0.257/", "https://256.1.1.1/", "https://1.2.3.999/"}) {
    if (GURL(invalid).is_valid() || pen::ValidPreference("home_url", invalid) ||
        !pen::UserUrl(invalid, {}).empty()) return 13;
    const pen::Preferences settings{{"home_url", invalid}};
    if (!pen::RestorableNavigation(GURL(pen::Preference(settings, "home_url")))) return 14;
  }
  if (pen::ValidSearchTemplate("https://192.168.0.257/?q=%s") ||
      !pen::ValidPreference("home_url", "HTTPS://192.168.0.254/?q=a%26admin%3D1")) return 15;
#endif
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
  if (!store.Open(directory) || !store.Load(false, &snapshot)) return 3;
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
  snapshot.tabs[0].url = "chrome-extension://aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/app.html?route=home";
  snapshot.tabs[0].back.push_back("chrome-extension://aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/app.html?route=search&keyword=hello");
  if (!expect(pen::CanRestoreSession(snapshot, false)) || !expect(pen::CanRestoreSession(snapshot, true))) return 16;
  if (!store.SaveSession(1, snapshot.tabs, 3, 0) || !store.Load(false, &snapshot) ||
      snapshot.tabs[0].url != "chrome-extension://aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/app.html?route=home") return 17;
  for (const char* invalid : {"", "https:///", "javascript:void(0)", "baiduboxapp://external", "data:text/html,bad"
#ifdef PEN_CHROMIUM_SQLITE
      , "https://192.168.0.257/"
#endif
  }) {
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
