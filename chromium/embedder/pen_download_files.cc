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
#include "pen_download_files.h"
#include <algorithm>
#include <atomic>
#include <cerrno>
#include <dirent.h>
#include <fcntl.h>
#include <linux/fs.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
#include <unistd.h>

namespace pen::downloads {
namespace {
constexpr uint64_t kReserve=16*1024*1024;
bool Regular(const struct stat& st) {return S_ISREG(st.st_mode) && st.st_nlink==1 && st.st_size>=0;}
FileIdentity Identity(const std::string& name,const struct stat& st) {
  return {name,static_cast<uint64_t>(st.st_dev),static_cast<uint64_t>(st.st_ino),
          static_cast<int64_t>(st.st_size),static_cast<int64_t>(st.st_mtim.tv_sec)};
}
bool Partial(const std::string& name) {
  return name.size()==50 && name.compare(0,13,".pb-download-")==0 &&
      name.compare(45,5,".part")==0 && JobId(name.substr(13,32));
}
}
bool Leaf(const std::string& name) {
  if(name.empty() || name.size()>240 || name=="." || name=="..")return false;
  for(unsigned char c:name)if(c<32 || c==127 || c=='/' || c=='\\')return false;
  return true;
}
bool JobId(const std::string& id) {
  return id.size()==32 && id.find_first_not_of("0123456789abcdef")==std::string::npos;
}
std::string SafeFilename(std::string value) {
  const auto slash=value.find_last_of("/\\");
  if(slash!=std::string::npos)value.erase(0,slash+1);
  for(char& c:value)if(static_cast<unsigned char>(c)<32 || c==127)c='_';
  while(!value.empty() && (value.front()=='.' || value.front()==' '))value.erase(0,1);
  while(!value.empty() && (value.back()=='.' || value.back()==' '))value.pop_back();
  if(value.size()>200) {
    size_t end=200;
    while(end && (static_cast<unsigned char>(value[end])&0xc0)==0x80)--end;
    value.resize(end);
  }
  return Leaf(value)?value:"download";
}
Directory::Directory(std::string root):root_(std::move(root)){}
Directory::~Directory(){if(directory_>=0)close(directory_);}
int Directory::OpenPath(bool create) const {
  if(root_.size()<2 || root_.front()!='/')return -1;
  int fd=open("/",O_RDONLY|O_DIRECTORY|O_CLOEXEC);
  if(fd<0)return -1;
  size_t at=1;
  while(at<root_.size()) {
    const auto slash=root_.find('/',at);
    const auto leaf=root_.substr(at,slash==std::string::npos?slash:slash-at);
    if(!Leaf(leaf)){close(fd);return -1;}
    int next=openat(fd,leaf.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(next<0 && create && slash==std::string::npos && errno==ENOENT) {
      if(mkdirat(fd,leaf.c_str(),0755) && errno!=EEXIST){close(fd);return -1;}
      next=openat(fd,leaf.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    }
    close(fd);if(next<0)return -1;fd=next;
    if(slash==std::string::npos)return fd;
    at=slash+1;
  }
  close(fd);return -1;
}
bool Directory::Open() {
  if(directory_>=0)return Valid();
  directory_=OpenPath(true);return directory_>=0;
}
bool Directory::Valid() const {
  if(directory_<0)return false;
  const int fresh=OpenPath(false);if(fresh<0)return false;
  struct stat a{},b{};
  const bool valid=!fstat(directory_,&a) && !fstat(fresh,&b) && a.st_dev==b.st_dev && a.st_ino==b.st_ino;
  close(fresh);return valid;
}
bool Directory::Inspect(const std::string& leaf,FileIdentity* identity) const {
  if(!identity || !Leaf(leaf) || !Valid())return false;
  struct stat st{};
  if(fstatat(directory_,leaf.c_str(),&st,AT_SYMLINK_NOFOLLOW) || !Regular(st))return false;
  *identity=Identity(leaf,st);return true;
}
bool Directory::Matches(const FileIdentity& identity) const {
  FileIdentity actual;
  return Inspect(identity.name,&actual) && actual.device==identity.device && actual.inode==identity.inode;
}
bool Directory::Delete(const FileIdentity& identity) const {
  if(!Matches(identity))return false;
  // Move the name out of reach before verifying it again. A replacement
  // between the first check and rename must never be unlinked as our file.
  static std::atomic<uint64_t> sequence{0};
  for(unsigned attempt=0;attempt<32;++attempt) {
    const auto retired=".pb-delete-"+std::to_string(getpid())+"-"+std::to_string(++sequence);
    if(syscall(SYS_renameat2,directory_,identity.name.c_str(),directory_,retired.c_str(),RENAME_NOREPLACE)) {
      if(errno==EEXIST)continue;
      return false;
    }
    struct stat st{};
    const bool same=!fstatat(directory_,retired.c_str(),&st,AT_SYMLINK_NOFOLLOW) && Regular(st) &&
        static_cast<uint64_t>(st.st_dev)==identity.device && static_cast<uint64_t>(st.st_ino)==identity.inode;
    if(!same || !Valid()) {
      // If someone has filled the original name, keep the displaced entry
      // rather than overwrite or remove either unrelated object.
      syscall(SYS_renameat2,directory_,retired.c_str(),directory_,identity.name.c_str(),RENAME_NOREPLACE);
      fsync(directory_);
      return false;
    }
    return !unlinkat(directory_,retired.c_str(),0) && !fsync(directory_);
  }
  return false;
}
bool Directory::List(std::vector<FileIdentity>* files) const {
  if(!files || !Valid())return false;
  const int fd=openat(directory_,".",O_RDONLY|O_DIRECTORY|O_CLOEXEC);
  if(fd<0)return false;
  DIR* scan=fdopendir(fd);if(!scan){close(fd);return false;}
  std::vector<FileIdentity> found;bool ok=true;errno=0;
  while(auto* row=readdir(scan)) {
    const std::string name(row->d_name);
    if(name.front()=='.')continue;
    FileIdentity identity;
    if(Inspect(name,&identity))found.push_back(std::move(identity));
    if(found.size()>10000){ok=false;break;}
    errno=0;
  }
  if(errno)ok=false;
  closedir(scan);
  if(!ok || !Valid())return false;
  std::sort(found.begin(),found.end(),[](const auto& a,const auto& b) {
    return a.modified!=b.modified?a.modified>b.modified:a.name<b.name;
  });
  *files=std::move(found);return true;
}
int Directory::CreatePartial(const std::string& job,FileIdentity* identity) const {
  if(!JobId(job) || !identity || !HasSpace(0))return -1;
  const auto name=".pb-download-"+job+".part";
  const int fd=openat(directory_,name.c_str(),O_CREAT|O_EXCL|O_RDWR|O_CLOEXEC|O_NOFOLLOW,0600);
  if(fd<0)return -1;
  struct stat st{};
  if(fstat(fd,&st) || !Regular(st) || flock(fd,LOCK_EX|LOCK_NB) || !Valid()) {
    close(fd);return -1;
  }
  *identity=Identity(name,st);return fd;
}
int Directory::ReopenPartial(const FileIdentity& identity) const {
  if(!Partial(identity.name) || !Matches(identity))return -1;
  int fd=openat(directory_,identity.name.c_str(),O_RDWR|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK);
  struct stat st{};
  if(fd<0)return -1;
  if(fstat(fd,&st) || !Regular(st) || static_cast<uint64_t>(st.st_dev)!=identity.device ||
      static_cast<uint64_t>(st.st_ino)!=identity.inode || flock(fd,LOCK_EX|LOCK_NB) || !Valid()) {
    close(fd);return -1;
  }
  return fd;
}
bool Directory::HasSpace(uint64_t bytes) const {
  struct statvfs space{};
  if(!Valid() || fstatvfs(directory_,&space) || !space.f_frsize)return false;
  const uint64_t free=space.f_bavail*static_cast<uint64_t>(space.f_frsize);
  return free>=kReserve && bytes<=free-kReserve;
}
int Directory::OpenRead(const FileIdentity& identity) const {
  if(!Matches(identity))return -1;
  int fd=openat(directory_,identity.name.c_str(),O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
  if(fd<0)return -1;
  struct stat st{};
  if(fstat(fd,&st) || !Regular(st) || static_cast<uint64_t>(st.st_dev)!=identity.device ||
      static_cast<uint64_t>(st.st_ino)!=identity.inode || !Valid()){close(fd);return -1;}
  return fd;
}
std::string Directory::Path(const std::string& leaf) const {return Leaf(leaf)?root_+"/"+leaf:std::string();}
bool Directory::Publish(const FileIdentity& identity,int file,const std::string& suggested,FileIdentity* result) const {
  struct stat st{};
  if(!result || !Partial(identity.name) || !Matches(identity) || file<0 || fstat(file,&st) ||
      !Regular(st) || static_cast<uint64_t>(st.st_dev)!=identity.device ||
      static_cast<uint64_t>(st.st_ino)!=identity.inode || fsync(file))return false;
  const auto name=SafeFilename(suggested);
  const auto dot=name.find_last_of('.');
  const auto stem=dot==std::string::npos?name:name.substr(0,dot);
  const auto suffix=dot==std::string::npos?std::string():name.substr(dot);
  for(unsigned i=0;i<10000;++i) {
    const auto target=i?stem+" ("+std::to_string(i)+")"+suffix:name;
    if(!Valid() || !Matches(identity))return false;
    if(!syscall(SYS_renameat2,directory_,identity.name.c_str(),directory_,target.c_str(),RENAME_NOREPLACE)) {
      FileIdentity actual;
      if(!Inspect(target,&actual) || actual.device!=identity.device || actual.inode!=identity.inode) {
        syscall(SYS_renameat2,directory_,target.c_str(),directory_,identity.name.c_str(),RENAME_NOREPLACE);
        fsync(directory_);return false;
      }
      // Publication succeeded even if the subsequent durability check fails;
      // return the actual identity so callers never retry or delete another file.
      *result=actual;
      return !fsync(directory_);
    }
    if(errno!=EEXIST)return false;
  }
  return false;
}
} // namespace pen::downloads
