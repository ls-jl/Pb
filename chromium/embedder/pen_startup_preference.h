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
#pragma once
#include <cerrno>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>
#include <sys/stat.h>
#ifdef PEN_CHROMIUM_SQLITE
#include "third_party/sqlite/sqlite3.h"
#else
#include <sqlite3.h>
#endif

namespace pen {
// Read-only: never creates/migrates a database, takes the session owner lock or
// replaces damaged state. 0 = disabled/missing, 2 = enabled, 1 = read failure.
inline int ReadDirectBrowserPreference(const std::string& work) {
  const auto failed=[](std::string_view stage,int code) {
    std::cerr << "Pen startup preference: stage=" << stage << " code=" << code << '\n';
    return 1;
  };
  const std::string directory=work+"/chromium", path=directory+"/browser.sqlite3";
  struct stat st{};
  if(lstat(directory.c_str(),&st)) return errno==ENOENT?0:failed("directory_stat",errno);
  if(!S_ISDIR(st.st_mode)) return failed("directory_identity",0);
  if(lstat(path.c_str(),&st)) {
    if(errno!=ENOENT)return failed("database_stat",errno);
    for(const char* child:{"profiles","browser.sqlite3-wal","browser.sqlite3-shm","browser.sqlite3.migration"}) {
      if(!lstat((directory+"/"+child).c_str(),&st) || errno!=ENOENT)return failed("orphan_state",0);
    }
    return 0;
  }
  if(!S_ISREG(st.st_mode) || st.st_nlink!=1) return failed("database_identity",0);
  for(const char* suffix:{"-wal","-shm"}) {
    if(!lstat((path+suffix).c_str(),&st)) {if(!S_ISREG(st.st_mode) || st.st_nlink!=1)return failed("sidecar_identity",0);}
    else if(errno!=ENOENT)return failed("sidecar_stat",errno);
  }
  // Chromium builds SQLite with SQLITE_OMIT_AUTOINIT. This helper is a fresh
  // process, unlike BrowserStore; opening an existing database first crashes.
  const int initialized=sqlite3_initialize();
  if(initialized!=SQLITE_OK)return failed("initialize",initialized);
  sqlite3* raw=nullptr;
  const int opened=sqlite3_open_v2(path.c_str(),&raw,SQLITE_OPEN_READONLY|SQLITE_OPEN_NOFOLLOW,nullptr);
  std::unique_ptr<sqlite3,decltype(&sqlite3_close)> database(raw,&sqlite3_close);
  if(opened!=SQLITE_OK)return failed("open",opened);
  sqlite3_busy_timeout(raw,500);
  // Chromium defaults to EXCLUSIVE locking, which requests a write lock even
  // for an existing read-only WAL database. Match BrowserStore's normal mode.
  if(sqlite3_exec(raw,"PRAGMA locking_mode=NORMAL",nullptr,nullptr,nullptr)!=SQLITE_OK)
    return failed("locking_mode",sqlite3_extended_errcode(raw));
  sqlite3_stmt* query=nullptr;
  if(sqlite3_prepare_v2(raw,"PRAGMA user_version",-1,&query,nullptr)!=SQLITE_OK)return failed("schema_prepare",sqlite3_errcode(raw));
  int row=sqlite3_step(query);
  const bool schema=row==SQLITE_ROW && sqlite3_column_int(query,0)==1;
  const int schema_error=row==SQLITE_ROW?SQLITE_MISMATCH:sqlite3_extended_errcode(raw);
  sqlite3_finalize(query);
  if(!schema)return failed("schema",schema_error);
  if(sqlite3_prepare_v2(raw,"SELECT value FROM meta WHERE key='direct_browser'",-1,&query,nullptr)!=SQLITE_OK)return failed("preference_prepare",sqlite3_errcode(raw));
  row=sqlite3_step(query);
  int result=1;
  if(row==SQLITE_DONE)result=0;
  else if(row==SQLITE_ROW && sqlite3_column_type(query,0)==SQLITE_TEXT && sqlite3_column_bytes(query,0)==1) {
    const auto* value=sqlite3_column_text(query,0);
    if(value && (*value=='0' || *value=='1'))result=*value=='1'?2:0;
    if(sqlite3_step(query)!=SQLITE_DONE)result=1;
  }
  sqlite3_finalize(query);
  return result==1?failed("preference_value",row):result;
}
} // namespace pen
