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
