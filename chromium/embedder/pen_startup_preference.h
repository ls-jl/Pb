// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#pragma once
#include <cerrno>
#include <memory>
#include <string>
#include <sys/stat.h>
#ifdef PEN_CHROMIUM_SQLITE
#include "third_party/sqlite/sqlite3.h"
#else
#include <sqlite3.h>
#endif

namespace pen {
// Read-only: never initializes, migrates, locks an owner session or replaces
// damaged state. 0 = disabled/missing, 2 = enabled, 1 = read failure.
inline int ReadDirectBrowserPreference(const std::string& work) {
  const std::string directory=work+"/chromium", path=directory+"/browser.sqlite3";
  struct stat st{};
  if(lstat(directory.c_str(),&st)) return errno==ENOENT?0:1;
  if(!S_ISDIR(st.st_mode)) return 1;
  if(lstat(path.c_str(),&st)) {
    if(errno!=ENOENT)return 1;
    for(const char* child:{"profiles","browser.sqlite3-wal","browser.sqlite3-shm","browser.sqlite3.migration"}) {
      if(!lstat((directory+"/"+child).c_str(),&st) || errno!=ENOENT)return 1;
    }
    return 0;
  }
  if(!S_ISREG(st.st_mode) || st.st_nlink!=1) return 1;
  for(const char* suffix:{"-wal","-shm"}) {
    if(!lstat((path+suffix).c_str(),&st)) {if(!S_ISREG(st.st_mode) || st.st_nlink!=1)return 1;}
    else if(errno!=ENOENT)return 1;
  }
  // Chromium builds SQLite with SQLITE_OMIT_AUTOINIT. This helper is a fresh
  // process, unlike BrowserStore; opening an existing database first crashes.
  if(sqlite3_initialize()!=SQLITE_OK)return 1;
  sqlite3* raw=nullptr;
  const int opened=sqlite3_open_v2(path.c_str(),&raw,SQLITE_OPEN_READONLY|SQLITE_OPEN_NOFOLLOW,nullptr);
  std::unique_ptr<sqlite3,decltype(&sqlite3_close)> database(raw,&sqlite3_close);
  if(opened!=SQLITE_OK)return 1;
  sqlite3_busy_timeout(raw,500);
  sqlite3_stmt* query=nullptr;
  if(sqlite3_prepare_v2(raw,"PRAGMA user_version",-1,&query,nullptr)!=SQLITE_OK)return 1;
  int row=sqlite3_step(query);
  const bool schema=row==SQLITE_ROW && sqlite3_column_int(query,0)==1;
  sqlite3_finalize(query);
  if(!schema)return 1;
  if(sqlite3_prepare_v2(raw,"SELECT value FROM meta WHERE key='direct_browser'",-1,&query,nullptr)!=SQLITE_OK)return 1;
  row=sqlite3_step(query);
  int result=1;
  if(row==SQLITE_DONE)result=0;
  else if(row==SQLITE_ROW && sqlite3_column_type(query,0)==SQLITE_TEXT && sqlite3_column_bytes(query,0)==1) {
    const auto* value=sqlite3_column_text(query,0);
    if(value && (*value=='0' || *value=='1'))result=*value=='1'?2:0;
    if(sqlite3_step(query)!=SQLITE_DONE)result=1;
  }
  sqlite3_finalize(query);
  return result;
}
} // namespace pen
