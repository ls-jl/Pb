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
#include <cassert>
#include <filesystem>
#include <fstream>
#include <sys/stat.h>
#include <unistd.h>

int main() {
  namespace fs=std::filesystem;
  using pen::downloads::Database;
  char path[]="/tmp/pb-download-db-XXXXXX";assert(mkdtemp(path));
  fs::path root(path);const std::string id(32,'a');
  {
    Database a,b;assert(a.Open(root.string(),false));assert(!b.Open(root.string(),false));
    assert(a.Put(id,"{\"version\":1}"));assert(!a.Put("../bad","{}"));
    assert(!a.Put(id,std::string(65537,'x')));
    std::map<std::string,std::string> records;assert(a.Read(&records));
    assert(records.at(id)=="{\"version\":1}");
    assert(!a.EraseMany({id,"bad"}));assert(a.Read(&records) && records.size()==1);
  }
  {
    Database a;assert(a.Open(root.string(),false));
    std::map<std::string,std::string> records;assert(a.Read(&records) && records.size()==1);
    assert(a.Erase(id));assert(a.Read(&records) && records.empty());
  }
  {
    Database a;assert(a.Open(root.string(),true));assert(a.Put(id,"{}"));
  }
  {
    Database a;assert(a.Open(root.string(),true));std::map<std::string,std::string> records;
    assert(a.Read(&records) && records.empty());
  }
  const auto db=root/"downloads.sqlite3";
  fs::rename(db,root/"outside.sqlite3");fs::create_symlink(root/"outside.sqlite3",db);
  {Database a;assert(!a.Open(root.string(),false));}
  fs::remove(db);fs::create_hard_link(root/"outside.sqlite3",db);
  {Database a;assert(!a.Open(root.string(),false));}
  fs::remove(db);std::ofstream(db)<<"not a database";chmod(db.c_str(),0600);
  {Database a;assert(!a.Open(root.string(),false));}
  assert(fs::file_size(db)==14);
  fs::remove_all(root);
}
