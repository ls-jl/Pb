// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
