// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_DOWNLOAD_DATABASE_H_
#define PEN_BROWSER_DOWNLOAD_DATABASE_H_
#include <map>
#include <memory>
#include <string>
#include <vector>
struct sqlite3;
namespace pen::downloads {
struct CloseDatabase {void operator()(sqlite3*) const;};
class Database {
 public:
  Database();
  ~Database();
  bool Open(const std::string& private_directory,bool guest);
  bool Read(std::map<std::string,std::string>* records);
  bool Put(const std::string& id,const std::string& json);
  bool Erase(const std::string& id);
  bool EraseMany(const std::vector<std::string>& ids);
 private:
  std::unique_ptr<sqlite3,CloseDatabase> database_;
  int directory_=-1,lock_=-1;
};
}
#endif
