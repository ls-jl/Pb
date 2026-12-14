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
#include "pen_download_database.h"
#include "pen_download_files.h"
#include <cerrno>
#include <fcntl.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef PEN_CHROMIUM_SQLITE
#include "third_party/sqlite/sqlite3.h"
#else
#include <sqlite3.h>
#endif

namespace pen::downloads {
Database::Database()=default;
void CloseDatabase::operator()(sqlite3* database)const {sqlite3_close(database);}
Database::~Database(){database_.reset();if(lock_>=0)close(lock_);if(directory_>=0)close(directory_);}
bool Database::Open(const std::string& private_directory,bool guest) {
  if(database_ || sqlite3_initialize()!=SQLITE_OK)return false;
  std::string name=":memory:";
  if(!guest) {
    directory_=open(private_directory.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    struct stat st{};
    if(directory_<0 || fstat(directory_,&st) || st.st_uid!=geteuid() || (st.st_mode&0022))return false;
    lock_=openat(directory_,"downloads.lock",O_CREAT|O_RDWR|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK,0600);
    if(lock_<0 || fstat(lock_,&st) || !S_ISREG(st.st_mode) || st.st_nlink!=1 || st.st_uid!=geteuid() ||
        fchmod(lock_,0600) || flock(lock_,LOCK_EX|LOCK_NB))return false;
    for(const char* leaf:{"downloads.sqlite3","downloads.sqlite3-journal","downloads.sqlite3-wal","downloads.sqlite3-shm"}) {
      if(!fstatat(directory_,leaf,&st,AT_SYMLINK_NOFOLLOW)) {
        if(!S_ISREG(st.st_mode) || st.st_uid!=geteuid() || st.st_nlink!=1 || (st.st_mode&0077))return false;
      } else if(errno!=ENOENT)return false;
    }
    int file=openat(directory_,"downloads.sqlite3",O_CREAT|O_RDWR|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK,0600);
    if(file<0)return false;
    close(file);name="/proc/self/fd/"+std::to_string(directory_)+"/downloads.sqlite3";
  }
  sqlite3* opened=nullptr;
  const int status=sqlite3_open_v2(name.c_str(),&opened,SQLITE_OPEN_READWRITE|SQLITE_OPEN_CREATE|SQLITE_OPEN_NOMUTEX,nullptr);
  database_.reset(opened);if(status!=SQLITE_OK)return false;
  sqlite3_busy_timeout(database_.get(),200);
  sqlite3_stmt* version=nullptr;
  if(sqlite3_prepare_v2(database_.get(),"PRAGMA user_version",-1,&version,nullptr)!=SQLITE_OK)return false;
  const int format=sqlite3_step(version)==SQLITE_ROW?sqlite3_column_int(version,0):-1;sqlite3_finalize(version);
  if(format!=0 && format!=1)return false;
  return sqlite3_exec(database_.get(),"PRAGMA synchronous=FULL; PRAGMA journal_mode=DELETE;"
      "CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,payload TEXT NOT NULL);PRAGMA user_version=1;",
      nullptr,nullptr,nullptr)==SQLITE_OK;
}
bool Database::Read(std::map<std::string,std::string>* records) {
  if(!database_ || !records)return false;
  sqlite3_stmt* statement=nullptr;
  if(sqlite3_prepare_v2(database_.get(),"SELECT id,payload FROM jobs ORDER BY id LIMIT 1001",-1,&statement,nullptr)!=SQLITE_OK)return false;
  std::map<std::string,std::string> result;int rc;
  while((rc=sqlite3_step(statement))==SQLITE_ROW) {
    const int n=sqlite3_column_bytes(statement,0),bytes=sqlite3_column_bytes(statement,1);
    if(n!=32 || bytes<2 || bytes>65536 || result.size()>=1000){rc=SQLITE_TOOBIG;break;}
    std::string id(reinterpret_cast<const char*>(sqlite3_column_text(statement,0)),n);
    if(!JobId(id)){rc=SQLITE_CORRUPT;break;}
    result.emplace(std::move(id),std::string(reinterpret_cast<const char*>(sqlite3_column_text(statement,1)),bytes));
  }
  sqlite3_finalize(statement);if(rc!=SQLITE_DONE)return false;
  *records=std::move(result);return true;
}
bool Database::Put(const std::string& id,const std::string& json) {
  if(!database_ || !JobId(id) || json.size()>65536)return false;
  sqlite3_stmt* statement=nullptr;
  if(sqlite3_prepare_v2(database_.get(),"INSERT OR REPLACE INTO jobs(id,payload) VALUES(?,?)",-1,&statement,nullptr)!=SQLITE_OK)return false;
  sqlite3_bind_text(statement,1,id.c_str(),-1,SQLITE_TRANSIENT);
  sqlite3_bind_text(statement,2,json.c_str(),static_cast<int>(json.size()),SQLITE_TRANSIENT);
  bool ok=sqlite3_step(statement)==SQLITE_DONE;sqlite3_finalize(statement);return ok;
}
bool Database::Erase(const std::string& id) {
  if(!database_ || !JobId(id))return false;
  sqlite3_stmt* statement=nullptr;
  if(sqlite3_prepare_v2(database_.get(),"DELETE FROM jobs WHERE id=?",-1,&statement,nullptr)!=SQLITE_OK)return false;
  sqlite3_bind_text(statement,1,id.c_str(),-1,SQLITE_TRANSIENT);
  bool ok=sqlite3_step(statement)==SQLITE_DONE;sqlite3_finalize(statement);return ok;
}
bool Database::EraseMany(const std::vector<std::string>& ids) {
  if(!database_ || ids.size()>1000 || sqlite3_exec(database_.get(),"BEGIN IMMEDIATE",nullptr,nullptr,nullptr)!=SQLITE_OK)return false;
  for(const auto& id:ids)if(!Erase(id)) {
    sqlite3_exec(database_.get(),"ROLLBACK",nullptr,nullptr,nullptr);return false;
  }
  if(sqlite3_exec(database_.get(),"COMMIT",nullptr,nullptr,nullptr)==SQLITE_OK)return true;
  sqlite3_exec(database_.get(),"ROLLBACK",nullptr,nullptr,nullptr);return false;
}
} // namespace pen::downloads
