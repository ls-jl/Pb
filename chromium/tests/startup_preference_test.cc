// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
