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
#include "pen_browser_store.h"
#include <cassert>
#include <chrono>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <sqlite3.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>

namespace fs = std::filesystem;
static pen::StoredTab Tab(int64_t id, const char* url, bool active) {
  pen::StoredTab tab;
  tab.id = id;
  tab.url = url;
  tab.title = "title";
  tab.active = active;
  tab.back = {"https://example.com/older"};
  tab.forward = {"https://example.com/newer"};
  return tab;
}
static int ExclusiveDefault(sqlite3* database, char**, const sqlite3_api_routines*) {
  return sqlite3_exec(database, "PRAGMA locking_mode=EXCLUSIVE", nullptr, nullptr, nullptr);
}
static void ExpectSession(const pen::BrowserSnapshot& state,
                          const std::vector<pen::StoredTab>& tabs, int64_t next_id) {
  assert(state.tabs.size() == tabs.size() && state.next_tab_id == next_id);
  for (size_t index = 0; index < tabs.size(); ++index) {
    const auto& actual = state.tabs[index];
    const auto& expected = tabs[index];
    assert(actual.id == expected.id && actual.url == expected.url && actual.title == expected.title);
    assert(actual.active == expected.active && actual.back == expected.back && actual.forward == expected.forward);
  }
}
static void TestManyTabs(const fs::path& directory, int count) {
  std::vector<pen::StoredTab> tabs;
  for (int index = 0; index < count; ++index) {
    // Descending, sparse IDs distinguish saved position from logical ID order.
    auto tab = Tab((count - index) * 3, "", index == count - 1);
    tab.url = "https://example.test/tab/" + std::to_string(index);
    tab.title = "tab " + std::to_string(index);
    tab.back = {tab.url + "/back/2", tab.url + "/back/1"};
    tab.forward = {tab.url + "/forward/1", tab.url + "/forward/2"};
    if (index % 3 == 0) tab.back.clear();
    if (index % 5 == 0) tab.forward.clear();
    tabs.push_back(std::move(tab));
  }
  const int64_t next_id = count * 3 + 7;
  // Seed in a separate process; the reader cannot reuse writer-owned state.
  const pid_t writer = fork();
  assert(writer >= 0);
  if (writer == 0) {
    {
      pen::BrowserStore store;
      pen::BrowserSnapshot state;
      assert(store.Open(directory.string()) && store.Load(false, &state));
      auto eight = std::vector<pen::StoredTab>(tabs.begin(), tabs.begin() + 8);
      for (auto& tab : eight) tab.active = false;
      eight[0].active = true;
      assert(store.SaveSession(1, eight, next_id, 0));
      assert(store.SaveSession(1, tabs, next_id, 0));
    }
    std::exit(0);
  }
  int status = 0;
  assert(waitpid(writer, &status, 0) == writer && WIFEXITED(status) && WEXITSTATUS(status) == 0);
  {
    pen::BrowserStore store;
    pen::BrowserSnapshot state;
    assert(store.Open(directory.string()) && store.Load(false, &state));
    ExpectSession(state, tabs, next_id);
    auto truncated = std::vector<pen::StoredTab>(tabs.begin(), tabs.begin() + std::min(8, count - 1));
    truncated[0].active = true;
    assert(!store.SaveSession(1, truncated, next_id, 0));
    assert(store.error().find("unintentional_tab_loss") != std::string::npos);
    auto invalid = tabs;
    invalid.back().id = invalid.front().id;
    assert(!store.SaveSession(1, invalid, next_id, 0));
    assert(store.error().find("duplicate_tab") != std::string::npos);
    for (int64_t id : {int64_t{-1}, int64_t{0}, next_id, int64_t{INT32_MAX}, int64_t{INT64_MAX}}) {
      invalid = tabs;
      invalid.back().id = id;
      assert(!store.SaveSession(1, invalid, next_id, 0));
      assert(store.error().find("invalid_tab") != std::string::npos);
    }
    for (int64_t next : {int64_t{-1}, int64_t{0}, int64_t{INT32_MAX}, int64_t{INT64_MAX}})
      assert(!store.SaveSession(1, tabs, next, 0));
    assert(store.Load(false, &state));
    ExpectSession(state, tabs, next_id);

    sqlite3* database = nullptr;
    assert(sqlite3_open((directory / "browser.sqlite3").c_str(), &database) == SQLITE_OK);
    auto execute = [&](const std::string& sql) {
      assert(sqlite3_exec(database, sql.c_str(), nullptr, nullptr, nullptr) == SQLITE_OK);
    };
    execute("PRAGMA locking_mode=NORMAL");
    // The two directions have independent limits even though one cursor reads both.
    if (count == 8) {
      auto full = tabs;
      full.front().back.assign(256, "https://example.test/back");
      full.front().forward.assign(256, "https://example.test/forward");
      assert(store.SaveSession(1, full, next_id, 0) && store.Load(false, &state));
      ExpectSession(state, full, next_id);
      for (const auto kind : {0, 1}) {
        const auto row = "(SELECT id FROM tabs WHERE profile_id=1 AND position=0)";
        execute("INSERT INTO tab_navigation VALUES(" + std::string(row) + "," +
                std::to_string(kind) + ",256,'excess')");
        assert(!store.Load(false, &state) && store.error().find("navigation_limit") != std::string::npos);
        assert(!store.SaveSession(1, tabs, next_id, 0));
        execute("DELETE FROM tab_navigation WHERE tab_id=" + std::string(row) +
                " AND kind=" + std::to_string(kind) + " AND position=256");
        assert(store.Load(false, &state));
        ExpectSession(state, full, next_id);
      }
      assert(store.SaveSession(1, tabs, next_id, 0));
    }
    // A title-only save must not touch any navigation rows or other tabs.
    execute("CREATE TRIGGER reject_tab_delete BEFORE DELETE ON tabs "
            "BEGIN SELECT RAISE(ABORT,'full tab rewrite'); END");
    execute("CREATE TRIGGER reject_nav_delete BEFORE DELETE ON tab_navigation "
            "BEGIN SELECT RAISE(ABORT,'navigation rewrite'); END");
    execute("CREATE TRIGGER reject_last_tab BEFORE UPDATE ON tabs WHEN NEW.position=" +
        std::to_string(count - 1) + " BEGIN SELECT RAISE(ABORT,'late session fault'); END");
    auto changed = tabs;
    changed.front().title = "title only";
    assert(store.SaveSession(1, changed, next_id, 0));
    assert(store.SaveSession(1, tabs, next_id, 0));
    execute("DROP TRIGGER reject_tab_delete");
    execute("DROP TRIGGER reject_nav_delete");
    changed.front().title = "must roll back";
    changed.front().back = {"https://example.test/must-roll-back"};
    changed.back().title = "late failure";
    assert(!store.SaveSession(1, changed, next_id + 1, 1));
    assert((store.error_code() & 0xff) == SQLITE_CONSTRAINT);
    execute("DROP TRIGGER reject_last_tab");
    assert(store.Load(false, &state));
    ExpectSession(state, tabs, next_id);

    // Bad on-disk IDs beyond the eighth row must fail closed without rewriting.
    const std::string last = " WHERE profile_id=1 AND position=" + std::to_string(count - 1);
    for (int64_t id : {tabs.front().id, int64_t{0}, int64_t{-1}, int64_t{INT32_MAX}, int64_t{INT64_MAX}}) {
      execute("UPDATE tabs SET logical_id=" + std::to_string(id) + last);
      assert(!store.Load(false, &state));
      assert(store.error().find("tab_id") != std::string::npos);
      assert(!store.SaveSession(1, tabs, next_id, 1));
      assert(store.error().find("session_not_loaded") != std::string::npos);
      execute("UPDATE tabs SET logical_id=" + std::to_string(tabs.back().id) + last);
      assert(store.Load(false, &state));
      ExpectSession(state, tabs, next_id);
    }
    assert(sqlite3_close(database) == SQLITE_OK);

    // An explicit close is required for every subsequent reduction in this load.
    auto closed = tabs;
    closed.erase(closed.begin());
    assert(!store.SaveSession(1, closed, next_id, 0));
    assert(store.SaveSession(1, closed, next_id, 1));
    closed.erase(closed.begin());
    for (uint64_t epoch : {uint64_t{0}, uint64_t{1}}) {
      assert(!store.SaveSession(1, closed, next_id, epoch));
      assert(store.error().find("unintentional_tab_loss") != std::string::npos);
    }
    assert(store.SaveSession(1, closed, next_id, 2));
    tabs = std::move(closed);
  }
  {
    pen::BrowserStore store;
    pen::BrowserSnapshot state;
    assert(store.Open(directory.string()) && store.Load(false, &state));
    ExpectSession(state, tabs, next_id);
    auto lost = tabs;
    lost.erase(lost.begin());
    assert(!store.SaveSession(1, lost, next_id, 0));
    assert(store.Load(false, &state));
    ExpectSession(state, tabs, next_id);
  }
}
int main(int argc, char** argv) {
  assert(argc == 2);
  // Model the production Chromium SQLite default on the host system library.
  assert(sqlite3_auto_extension(reinterpret_cast<void (*)(void)>(ExclusiveDefault)) == SQLITE_OK);
  fs::path root(argv[1]);
  fs::create_directory(root);
  chmod(root.c_str(), 0700);
  {
    pen::BrowserStore store;
    pen::BrowserSnapshot state;
    assert(store.Open((root / "navigation-visits").string()) && store.Load(false, &state));
    auto visit = std::make_shared<pen::NavigationVisit>(state.profile.id);
    assert(visit->Queue("https://spa.test/start", "Initial"));
    // Queued replaces merge into the pending insertion, not 1000 new visits.
    for (int i = 0; i < 1000; ++i)
      assert(!visit->Queue("https://spa.test/replaced/" + std::to_string(i), "Initial"));
    assert(visit->Write(&store));
    std::vector<pen::StoredPage> pages;
    assert(store.ListPages(state.profile.id, false, 0, 1000, &pages) && pages.size() == 1);
    const auto original = pages[0];
    assert(original.url == "https://spa.test/replaced/999");
    assert(!visit->Queue(original.url, original.title));
    assert(visit->Queue("https://spa.test/final", "Final title"));
    assert(!visit->Queue("https://spa.test/final", "Latest title"));
    assert(visit->Write(&store));
    assert(store.ListPages(state.profile.id, false, 0, 1000, &pages) && pages.size() == 1);
    assert(pages[0].id == original.id && pages[0].timestamp == original.timestamp);
    assert(pages[0].url == "https://spa.test/final" && pages[0].title == "Latest title");
    assert(store.UpdateVisit(state.profile.id + 100, original.id, "https://foreign.test/", "Wrong profile"));
    assert(store.ListPages(state.profile.id, false, 0, 1000, &pages) && pages[0].title == "Latest title");

    // A true push and a subsequent traversal are distinct browser visits even
    // if they revisit the same URL. Session stacks are tested at Window's boundary.
    for (int i = 0; i < 2; ++i) {
      pen::NavigationVisit distinct(state.profile.id);
      assert(distinct.Queue("https://spa.test/final", "Distinct visit"));
      assert(distinct.Write(&store));
    }
    assert(store.ListPages(state.profile.id, false, 0, 1000, &pages) && pages.size() == 3);
    assert(visit->Queue("https://spa.test/queued-before-clear", "Replacement"));
    assert(store.ClearHistory(state.profile.id));
    assert(visit->Write(&store));
    assert(store.ListPages(state.profile.id, false, 0, 1000, &pages) && pages.empty());
    assert(visit->Queue("https://spa.test/after-clear", "Still deleted"));
    assert(visit->Write(&store));
    assert(store.ListPages(state.profile.id, false, 0, 1000, &pages) && pages.empty());
  }
  for (int count : {8, 9, 50, 64, 100, 128})
    TestManyTabs(root / ("many-tabs-" + std::to_string(count)), count);
  {
    pen::BrowserStore store;
    pen::BrowserSnapshot state;
    assert(store.Open((root/"keyboard-settings").string()) && store.Load(false,&state));
    assert(!state.global.count("keyboard_landscape_in_portrait"));
    assert(store.SetGlobal("keyboard_landscape_in_portrait","1"));
    assert(store.SetGlobal("pinyin_chinese_layout","zh9"));
    assert(store.SetGlobal("unrelated_metadata","preserved"));
  }
  {
    pen::BrowserStore store;
    pen::BrowserSnapshot state;
    assert(store.Open((root/"keyboard-settings").string()) && store.Load(true,&state));
    assert(state.global.at("keyboard_landscape_in_portrait")=="1");
    assert(state.global.at("pinyin_chinese_layout")=="zh9");
    assert(store.SetGlobal("keyboard_landscape_in_portrait","0"));
  }
  {
    pen::BrowserStore store;
    pen::BrowserSnapshot state;
    assert(store.Open((root/"keyboard-settings").string()) && store.Load(false,&state));
    assert(state.global.at("keyboard_landscape_in_portrait")=="0");
    assert(state.global.at("pinyin_chinese_layout")=="zh9");
    assert(state.global.at("unrelated_metadata")=="preserved");
  }
  using Intent=pen::ProfileDeletionIntent;
  assert(pen::ParseProfileDeletionIntent("").kind==Intent::Kind::kNone);
  assert(pen::ParseProfileDeletionIntent("2").kind==Intent::Kind::kLegacy);
  auto intent=pen::ParseProfileDeletionIntent("v1:2:1");
  assert(intent.kind==Intent::Kind::kCommitted && intent.target==2 && intent.fallback==1);
  for(const char* value:{"0","-1","02","v1:2:2","v1:0:1","v1:2:","v2:2:1","v1:2:1:3","v1:9223372036854775808:1"})
    assert(pen::ParseProfileDeletionIntent(value).kind==Intent::Kind::kInvalid);
  {
    pen::BrowserStore seed;
    assert(seed.Open((root / "existing").string()));
    pen::BrowserSnapshot state;
    assert(seed.Load(false, &state));
    int64_t profile = 0;
    assert(seed.CreateProfile("迁移用户", &profile));
    assert(seed.SetActiveProfile(profile));
    assert(seed.Load(false, &state));
    assert(seed.SetSetting(profile, "home_url", "https://example.com/"));
    assert(seed.SetGlobal("retained_metadata", "previously imported Chromium data"));
    assert(seed.SaveSession(profile, {Tab(2, "https://example.com/one", false),
        Tab(4, "https://example.com/two", false), Tab(6, "https://example.com/three", true),
        Tab(8, "https://example.com/four", false)}, 9, 0));
    assert(seed.RecordVisit(profile, "https://example.com/", "retained visit") > 0);
    assert(seed.ToggleBookmark(profile, "https://example.com/", "retained bookmark"));
  }
  {
    // Already stored metadata remains usable without its original source.
    pen::BrowserStore existing;
    assert(existing.Open((root / "existing").string()));
    pen::BrowserSnapshot state;
    assert(existing.Load(false, &state));
    assert(state.profiles.size() == 2 && state.profile.name == "迁移用户");
    assert(state.profile.settings.at("home_url") == "https://example.com/");
    assert(state.tabs.size() == 4 && state.tabs[2].active && state.next_tab_id == 9);
    assert(state.global.at("retained_metadata") == "previously imported Chromium data");
    assert(state.tabs[0].back[0] == "https://example.com/older");
    assert(state.tabs[0].forward[0] == "https://example.com/newer");
    std::vector<pen::StoredPage> pages;
    assert(existing.ListPages(state.profile.id, true, 0, 8, &pages) && pages.size() == 1);
    assert(existing.ListPages(state.profile.id, false, 0, 8, &pages) && pages.size() == 1);
    state.tabs.erase(state.tabs.begin());
    assert(!existing.SaveSession(state.profile.id, state.tabs, 9, 0));
    assert(existing.error().find("unintentional_tab_loss") != std::string::npos);
    assert(existing.Load(false, &state) && state.tabs.size() == 4);
    state.tabs.erase(state.tabs.begin());
    assert(existing.SaveSession(state.profile.id, state.tabs, 9, 1));
    pen::BrowserStore collision;
    assert(!collision.Open((root / "existing").string()));
    assert(collision.error_code() == SQLITE_BUSY);
  }
  {
    pen::BrowserStore reopen;
    assert(reopen.Open((root / "existing").string()));
    pen::BrowserSnapshot state;
    assert(reopen.Load(false, &state) && state.tabs.size() == 3 && state.next_tab_id == 9);
  }
  {
    pen::BrowserStore store;
    assert(store.Open((root / "fresh").string()));
    pen::BrowserSnapshot state;
    std::vector<pen::StoredTab> tabs{Tab(1, "https://example.com/", true)};
    assert(!store.SaveSession(1, tabs, 2, 0));  // Must load first.
    assert(store.Load(false, &state) && state.tabs.empty() && state.profile.is_default);
    assert(store.SetSettings(1,{{"search_engine","bing"},{"custom_search_template","https://old.example/?q=%s"}}));
    sqlite3* settings_fault=nullptr;
    assert(sqlite3_open((root/"fresh/browser.sqlite3").c_str(),&settings_fault)==SQLITE_OK);
    assert(sqlite3_exec(settings_fault,"PRAGMA locking_mode=NORMAL; CREATE TRIGGER reject_custom BEFORE INSERT ON profile_settings "
        "WHEN NEW.key='search_engine' AND NEW.value='custom' BEGIN SELECT RAISE(ABORT,'settings fault'); END;",nullptr,nullptr,nullptr)==SQLITE_OK);
    assert(!store.SetSettings(1,{{"custom_search_template","https://new.example/?q=%s"},{"search_engine","custom"}}));
    assert(store.Load(false,&state));
    assert(state.profile.settings.at("search_engine")=="bing" && state.profile.settings.at("custom_search_template")=="https://old.example/?q=%s");
    assert(sqlite3_exec(settings_fault,"DROP TRIGGER reject_custom",nullptr,nullptr,nullptr)==SQLITE_OK);
    sqlite3_close(settings_fault);
    assert(store.SetSettings(1,{{"custom_search_template","https://new.example/?q=%s"},{"search_engine","custom"}}));
    assert(store.SetSettings(0,{{"search_engine","baidu"},{"custom_search_template","https://guest.example/?q=%s"}}));
    assert(store.Load(false,&state));
    assert(state.profile.settings.at("search_engine")=="custom" && state.profile.settings.at("custom_search_template")=="https://new.example/?q=%s");
    assert(store.SaveSession(1, tabs, 2, 0));
    int64_t profile = 0;
    assert(store.CreateProfile("　中文用户　", &profile));
    assert(!store.CreateProfile("中文用户", &profile));
    assert(!store.CreateProfile(std::string("bad\0name", 8), &profile));
    assert(!store.CreateProfile("\xff", &profile));
    assert(!store.CreateProfile("bad\nname", &profile));
    assert(!store.CreateProfile(std::string(21, 'a'), &profile));
    assert(store.SetActiveProfile(profile));
    assert(store.Load(false, &state) && state.profile.name == "中文用户" && state.tabs.empty());
    assert(store.SetSetting(profile, "language", "en-US"));
    assert(store.SaveSession(profile, {Tab(7, "https://example.org/", true)}, 8, 0));
    assert(store.ToggleBookmark(profile, "https://example.org/", "中文收藏"));
    assert(store.ToggleBookmark(1, "https://example.com/", "other profile"));
    std::vector<pen::StoredPage> pages;
    assert(store.ListPages(profile, true, 0, 8, &pages) && pages.size() == 1);
    auto bookmark = pages[0].id;
    assert(store.DeletePage(1, true, bookmark));
    assert(store.ListPages(profile, true, 0, 8, &pages) && pages.size() == 1);
    assert(store.DeletePage(profile, true, bookmark));
    assert(store.ListPages(profile, true, 0, 8, &pages) && pages.empty());
    for(int i=0;i<7;++i) assert(store.ToggleBookmark(profile,"https://library.example/"+std::to_string(i),"owned page"));
    pen::StoredPageWindow window;
    assert(store.ReadPageWindow(profile,true,0,7,&window) && window.pages.size()==7 && !window.has_next && window.offset==0);
    assert(store.ReadPageWindow(profile,true,7,7,&window) && window.pages.size()==7 && !window.has_next && window.offset==0);
    assert(store.ToggleBookmark(profile,"https://library.example/eighth","eighth"));
    assert(store.ReadPageWindow(profile,true,0,7,&window) && window.pages.size()==7 && window.has_next);
    assert(store.ReadPageWindow(profile,true,7,7,&window) && window.pages.size()==1 && !window.has_next && window.offset==7);
    assert(store.DeletePage(profile,true,window.pages[0].id));
    assert(store.ReadPageWindow(profile,true,7,7,&window) && window.offset==0 && window.pages.size()==7);
    assert(!store.ReadPageWindow(profile,true,-1,7,&window));
    assert(!store.ReadPageWindow(profile,true,0,1000,&window));
    assert(store.ReadPageWindow(profile,true,0,7,&window));
    for(const auto& row:window.pages) assert(store.DeletePage(profile,true,row.id));
    assert(store.ReadPageWindow(profile,true,1000000000,7,&window) && window.offset==0 && window.pages.empty());
    assert(store.ReadPageWindow(0,true,7,7,&window) && window.offset==0 && window.pages.empty());
    for (int i = 0; i < 1004; ++i) assert(store.RecordVisit(profile, "https://example.org/", "visit") > 0);
    assert(store.ListPages(profile, false, 0, 1000, &pages) && pages.size() == 1000);
    assert(store.ClearHistory(1));
    assert(store.ListPages(profile, false, 0, 1000, &pages) && pages.size() == 1000);
    assert(store.Load(true, &state) && state.profile.id == 0 && state.tabs.empty());
    assert(store.SaveSession(0, tabs, 2, 0));
    assert(store.SetSetting(0, "language", "zh-CN"));
    assert(store.RecordVisit(0, "https://guest.example/", "guest") == 0);
    assert(store.ToggleBookmark(0, "https://guest.example/", "guest"));
    assert(store.Load(false, &state) && state.profile.id == profile && state.tabs.size() == 1);
    assert(state.profile.settings.at("language") == "en-US" && state.tabs[0].id == 7);
    assert(!store.DeleteProfile(1));
    assert(!store.DeleteProfile(profile));
    assert(store.SetActiveProfile(1) && store.DeleteProfile(profile));
    assert(store.Load(false, &state) && state.tabs.size() == 1);
    // BUSY is not corruption. A failed save rolls back and never reduces tabs.
    sqlite3* blocker = nullptr;
    assert(sqlite3_open((root / "fresh/browser.sqlite3").c_str(), &blocker) == SQLITE_OK);
    assert(sqlite3_exec(blocker, "PRAGMA locking_mode=NORMAL", nullptr, nullptr, nullptr) == SQLITE_OK);
    assert(sqlite3_exec(blocker, "BEGIN IMMEDIATE", nullptr, nullptr, nullptr) == SQLITE_OK);
    assert(!store.SaveSession(1, tabs, 2, 0));
    assert((store.error_code() & 0xff) == SQLITE_BUSY);
    sqlite3_exec(blocker, "ROLLBACK", nullptr, nullptr, nullptr);
    sqlite3_close(blocker);
    assert(store.Load(false, &state) && state.tabs.size() == 1);
    struct stat st;
    assert(stat((root / "fresh/browser.sqlite3").c_str(), &st) == 0 && (st.st_mode & 0777) == 0600);
  }
  {
    pen::BrowserStore store;
    assert(store.Open((root / "profile-names-and-capacity").string()));
    pen::BrowserSnapshot state;
    assert(store.Load(false, &state) && state.profiles.size() == 1);
    int64_t named = 0;
    assert(store.CreateProfile("named", &named));
    const std::string twenty = "一二三四五六七八九十一二三四五六七八九十";
    assert(store.RenameProfile(named, "　" + twenty + "　"));
    assert(store.Load(false, &state));
    assert(state.profiles[1].id == named && state.profiles[1].name == twenty);
    for (const auto& invalid : {std::string(), std::string("　 \t"), twenty + "一",
         std::string("bad\0name", 8), std::string("bad\nname"), std::string("\xff"), std::string("DEFAULT")}) {
      assert(!store.RenameProfile(named, invalid));
      assert(store.Load(false, &state) && state.profiles[1].name == twenty);
    }
    assert(!store.RenameProfile(0, "guest") && !store.RenameProfile(999999, "missing"));
    assert(store.RenameProfile(named, twenty));  // Idempotent rename is valid.
    assert(store.RenameProfile(1, "renamed default"));
    assert(!store.DeleteProfile(1));
    for (int index = 0; index < 6; ++index) {
      int64_t id = 0;
      assert(store.CreateProfile("slot" + std::to_string(index), &id) && id > named);
    }
    assert(store.Load(false, &state) && state.profiles.size() == 8);
    int64_t untouched = 987654;
    assert(!store.CreateProfile("ninth", &untouched) && untouched == 987654);
    assert(!store.CreateProfile(twenty, &untouched) && untouched == 987654);
    assert(store.Load(true, &state) && state.profile.id == 0 && state.profiles.size() == 8);
    assert(!store.CreateProfile("guest ninth", &untouched));
    assert(store.Load(false, &state) && state.profiles.size() == 8);
    assert(store.RenameProfile(named, "capacity rename"));
    assert(store.RenameProfile(named, "capacity rename"));
    assert(!store.RenameProfile(named, "slot0"));
    assert(store.Load(false, &state) && state.profiles[1].name == "capacity rename");
  }
  {
    pen::BrowserStore reopened;
    assert(reopened.Open((root / "profile-names-and-capacity").string()));
    pen::BrowserSnapshot state;
    assert(reopened.Load(false, &state) && state.profiles.size() == 8);
    assert(state.profiles[0].name == "renamed default" && state.profiles[0].is_default);
    assert(state.profiles[1].name == "capacity rename");
    assert(reopened.DeleteProfile(state.profiles[1].id));
    int64_t replacement = 0;
    assert(reopened.CreateProfile("replacement", &replacement) && replacement > 8);
    assert(reopened.Load(false, &state) && state.profiles.size() == 8);
  }
  {
    pen::BrowserStore store;
    assert(store.Open((root/"contended").string()));
    pen::BrowserSnapshot state;assert(store.Load(false,&state));
    int64_t profile=0;assert(store.CreateProfile("CONTENDED",&profile));
    sqlite3* blocker=nullptr;
    assert(sqlite3_open((root/"contended/browser.sqlite3").c_str(),&blocker)==SQLITE_OK);
    assert(sqlite3_exec(blocker,"PRAGMA locking_mode=NORMAL;BEGIN IMMEDIATE",nullptr,nullptr,nullptr)==SQLITE_OK);
    std::thread release([&]{
      std::this_thread::sleep_for(std::chrono::milliseconds(250));
      assert(sqlite3_exec(blocker,"ROLLBACK",nullptr,nullptr,nullptr)==SQLITE_OK);
    });
    auto began=std::chrono::steady_clock::now();
    bool switched=store.SetActiveProfile(profile);
    auto waited=std::chrono::steady_clock::now()-began;
    release.join();sqlite3_close(blocker);
    assert(switched && "Short writer contention must not fail during read-to-write upgrade");
    assert(waited>=std::chrono::milliseconds(150));
    assert(store.Load(false,&state) && state.profile.id==profile);
    assert(!store.SetActiveProfile(9999) && store.error_code()==SQLITE_NOTFOUND);
  }
  {
    pen::BrowserStore store;
    auto path=root/"profile-choice/browser.sqlite3";
    assert(store.Open((root/"profile-choice").string()));
    pen::BrowserSnapshot state;assert(store.Load(false,&state));
    int64_t profile=0;assert(store.CreateProfile("CHOICE",&profile));
    assert(store.SelectProfile(profile,false));
    assert(store.Load(false,&state) && state.profile.id==profile && state.global.at("session_profile_mode")=="persistent");
    assert(store.SelectProfile(0,true));
    assert(store.Load(true,&state) && state.profile.id==0 && state.global.at("active_profile_id")==std::to_string(profile));
    assert(state.global.at("session_profile_mode")=="guest");
    assert(store.SelectProfile(profile,false));assert(store.Load(false,&state));
    auto execute=[&](const char* sql){
      sqlite3* db=nullptr;assert(sqlite3_open(path.c_str(),&db)==SQLITE_OK);
      assert(sqlite3_exec(db,"PRAGMA locking_mode=NORMAL",nullptr,nullptr,nullptr)==SQLITE_OK);
      assert(sqlite3_exec(db,sql,nullptr,nullptr,nullptr)==SQLITE_OK);sqlite3_close(db);
    };
    execute("CREATE TRIGGER deny_profile_mode BEFORE INSERT ON meta WHEN NEW.key='session_profile_mode' "
        "BEGIN SELECT RAISE(ABORT,'test denied mode'); END");
    assert(!store.SelectProfile(1,false) && (store.error_code()&0xff)==SQLITE_CONSTRAINT);
    assert(store.Load(false,&state) && state.profile.id==profile && state.global.at("session_profile_mode")=="persistent");
    assert(!store.SelectProfile(0,true));
    assert(store.Load(false,&state) && state.profile.id==profile && state.global.at("session_profile_mode")=="persistent");
    assert(!store.ScheduleProfileDeletion(profile,1));
    assert(store.Load(false,&state) && state.profile.id==profile && !state.global.contains("pen_delete_profile"));
    execute("DROP TRIGGER deny_profile_mode");
    assert(store.ScheduleProfileDeletion(profile,1));
    assert(store.Load(false,&state) && state.profile.id==1 && state.global.at("session_profile_mode")=="persistent");
    assert(state.global.at("pen_delete_profile")=="v1:"+std::to_string(profile)+":1");
    assert(!store.ScheduleProfileDeletion(1,profile));
    assert(!store.SelectProfile(9999,false));
    assert(store.Load(false,&state) && state.profile.id==1);
  }
  {
    fs::create_directory(root / "corrupt");
    chmod((root / "corrupt").c_str(), 0700);
    auto path = root / "corrupt/browser.sqlite3";
    { std::ofstream file(path); file << "preserve corrupt evidence"; }
    chmod(path.c_str(), 0600);
    pen::BrowserStore corrupt;
    assert(!corrupt.Open((root / "corrupt").string()));
    std::ifstream file(path);
    std::string content((std::istreambuf_iterator<char>(file)), {});
    assert(content == "preserve corrupt evidence");
    pen::BrowserSnapshot state;
    assert(!corrupt.Load(false, &state));
    assert(!corrupt.SaveSession(1, {Tab(1, "about:blank", true)}, 2, 0));
  }
  int orphan_index = 0;
  for (const char* entry : {"profiles/p1/site-data/CookieKey", "browser.sqlite3-wal", "browser.sqlite3-shm", "browser.sqlite3.migration"}) {
    auto directory = root / ("orphaned-" + std::to_string(orphan_index++));
    fs::create_directory(directory);
    chmod(directory.c_str(), 0700);
    auto path = directory / entry;
    fs::create_directories(path.parent_path());
    { std::ofstream file(path); file << "preserve orphaned bytes"; }
    chmod(path.c_str(), 0600);
    {
      pen::BrowserStore orphaned;
      assert(!orphaned.Open(directory.string()));
      assert(orphaned.error_code() == SQLITE_CANTOPEN);
      assert(orphaned.error().find("orphaned_state") != std::string::npos);
      pen::BrowserSnapshot state;
      assert(!orphaned.Load(false, &state));
      assert(!orphaned.SaveSession(1, {Tab(1, "about:blank", true)}, 2, 0));
    }
    assert(!fs::exists(directory / "browser.sqlite3"));
    std::ifstream file(path);
    assert(std::string(std::istreambuf_iterator<char>(file), {}) == "preserve orphaned bytes");
  }
  for (const char* entry : {"profiles", "browser.sqlite3-wal", "browser.sqlite3-shm", "browser.sqlite3.migration"}) {
    auto directory = root / ("orphaned-link-" + std::to_string(orphan_index++));
    fs::create_directory(directory);
    chmod(directory.c_str(), 0700);
    const auto target = directory / "absent-target";
    const auto link = directory / entry;
    fs::create_symlink(target, link);
    {
      pen::BrowserStore orphaned;
      assert(!orphaned.Open(directory.string()));
      assert(orphaned.error().find("orphaned_state") != std::string::npos);
    }
    assert(!fs::exists(directory / "browser.sqlite3"));
    assert(fs::is_symlink(link) && fs::read_symlink(link) == target);
    assert(!fs::exists(target));
  }
  {
    const auto directory = root / "orphaned-empty-profiles";
    fs::create_directories(directory / "profiles");
    chmod(directory.c_str(), 0700);
    pen::BrowserStore orphaned;
    assert(!orphaned.Open(directory.string()));
    assert(orphaned.error().find("orphaned_state") != std::string::npos);
    assert(!fs::exists(directory / "browser.sqlite3"));
    assert(fs::is_empty(directory / "profiles"));
  }
  {
    const auto directory = root / "fresh";
    const auto site_data = directory / "profiles/p1/site-data";
    fs::create_directories(site_data);
    const auto sentinel = site_data / "CookieKey";
    { std::ofstream file(sentinel); file << "existing profile bytes"; }
    pen::BrowserStore existing;
    assert(existing.Open(directory.string()));
    pen::BrowserSnapshot state;
    assert(existing.Load(false, &state) && state.profile.is_default && state.tabs.size() == 1);
    std::ifstream file(sentinel);
    assert(std::string(std::istreambuf_iterator<char>(file), {}) == "existing profile bytes");
  }
  {
    fs::create_directory_symlink(root / "fresh", root / "link");
    pen::BrowserStore linked;
    assert(!linked.Open((root / "link").string()));
  }
}
