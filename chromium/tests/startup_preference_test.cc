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
#include "pen_startup_preference.h"
#include <cassert>
#include <filesystem>
#include <fstream>
#include <unistd.h>

int main() {
  char pattern[]="/tmp/pen-startup-XXXXXX";
  const std::string work=mkdtemp(pattern);
  assert(!work.empty());
  assert(pen::ReadDirectBrowserPreference(work)==0);
  std::filesystem::create_directory(work+"/chromium");
  const auto path=work+"/chromium/browser.sqlite3";
  sqlite3* db=nullptr;
  assert(sqlite3_initialize()==SQLITE_OK); // Fixture creation, not the reader.
  assert(sqlite3_open(path.c_str(),&db)==SQLITE_OK);
  auto sql=[&](const char* value) {assert(sqlite3_exec(db,value,nullptr,nullptr,nullptr)==SQLITE_OK);};
  sql("PRAGMA locking_mode=NORMAL; PRAGMA user_version=1; CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL);"
      "CREATE TABLE profile_settings(profile_id INTEGER,key TEXT,value TEXT);"
      "INSERT INTO profile_settings VALUES(1,'direct_browser','1');");
  sqlite3_close(db);db=nullptr;
  assert(sqlite3_shutdown()==SQLITE_OK);
  // Match a new pen-update-verify process with Chromium's no-autoinit build.
  assert(pen::ReadDirectBrowserPreference(work)==0);
  assert(sqlite3_open(path.c_str(),&db)==SQLITE_OK);
  sql("PRAGMA locking_mode=NORMAL;");
  sql("INSERT INTO meta VALUES('direct_browser','0');");
  assert(pen::ReadDirectBrowserPreference(work)==0);
  sql("PRAGMA journal_mode=WAL; UPDATE meta SET value='1';");
  assert(pen::ReadDirectBrowserPreference(work)==2); // Reads the real WAL, not an immutable/stale snapshot.
  sql("UPDATE meta SET value='0';");
  assert(pen::ReadDirectBrowserPreference(work)==0);
  sql("UPDATE meta SET value='yes';");
  assert(pen::ReadDirectBrowserPreference(work)==1);
  sql("UPDATE meta SET value='1'; PRAGMA user_version=2;");
  assert(pen::ReadDirectBrowserPreference(work)==1);
  sqlite3_close(db);
  std::filesystem::rename(path,path+".original");
  std::filesystem::create_symlink(path+".original",path);
  assert(pen::ReadDirectBrowserPreference(work)==1);
  std::filesystem::remove(path);
  {std::ofstream broken(path);broken<<"not a SQLite database";}
  assert(pen::ReadDirectBrowserPreference(work)==1);
  std::filesystem::remove(path);
  {std::ofstream orphan(path+"-wal");orphan<<"orphan";}
  assert(pen::ReadDirectBrowserPreference(work)==1);
  std::filesystem::remove_all(work);
}
