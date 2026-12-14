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
#ifndef PEN_BROWSER_DOWNLOAD_FILES_H_
#define PEN_BROWSER_DOWNLOAD_FILES_H_
#include <cstdint>
#include <memory>
#include <string>
#include <vector>

namespace pen::downloads {
inline constexpr char kDirectory[]="/userdisk/Favorite/Pb-Downloads";
struct FileIdentity {
  std::string name;
  uint64_t device=0,inode=0;
  int64_t size=0,modified=0;
  bool operator==(const FileIdentity&) const = default;
};
std::string SafeFilename(std::string value);
bool Leaf(const std::string& name);
bool JobId(const std::string& id);
// Blocking file-sequence API. No caller-supplied absolute download targets.
class Directory {
 public:
  explicit Directory(std::string root=kDirectory);
  ~Directory();
  Directory(const Directory&)=delete;
  Directory& operator=(const Directory&)=delete;
  bool Open();
  bool Valid() const;
  bool List(std::vector<FileIdentity>* files) const;
  bool Inspect(const std::string& leaf,FileIdentity* identity) const;
  bool Delete(const FileIdentity& identity) const;
  int CreatePartial(const std::string& job,FileIdentity* identity) const;
  int ReopenPartial(const FileIdentity& identity) const;
  int OpenRead(const FileIdentity& identity) const;
  bool Publish(const FileIdentity& identity,int file,const std::string& suggested,FileIdentity* result) const;
  bool HasSpace(uint64_t bytes) const;
  std::string Path(const std::string& leaf) const;
 private:
  int OpenPath(bool create) const;
  bool Matches(const FileIdentity& identity) const;
  std::string root_;
  int directory_=-1;
};
} // namespace pen::downloads
#endif
