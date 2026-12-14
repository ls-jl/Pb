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
#include <array>
#include <fcntl.h>
#include <string>
#include <sys/file.h>
#include <sys/stat.h>
#include <unistd.h>

namespace pen { namespace private_state {
inline bool Regular(int fd) {
  struct stat s{};
  return fd>=0 && !fstat(fd,&s) && S_ISREG(s.st_mode) && s.st_uid==geteuid() &&
      s.st_nlink==1 && (s.st_mode&07777)==0600;
}
inline int Directory(const std::string& path) {
  if(path.empty() || path[0]!='/' || path.size()>4095 ||
      path.find_first_of("\r\n")!=std::string::npos || path.find('\0')!=std::string::npos)return -1;
  int fd=open("/",O_RDONLY|O_DIRECTORY|O_CLOEXEC);
  size_t at=1;
  while(fd>=0 && at<path.size()) {
    auto end=path.find('/',at);auto part=path.substr(at,end-at);
    if(part=="." || part=="..") {close(fd);return -1;}
    if(!part.empty()) {int next=openat(fd,part.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);close(fd);fd=next;}
    if(end==std::string::npos)break;
    at=end+1;
  }
  struct stat s{};
  if(fd>=0 && (fstat(fd,&s) || s.st_uid!=geteuid() || (s.st_mode&07777)!=0700)) {close(fd);return -1;}
  return fd;
}
inline int Child(int parent,const char* name) {
  if(parent<0 || (mkdirat(parent,name,0700) && errno!=EEXIST))return -1;
  int fd=openat(parent,name,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
  struct stat s{};
  if(fd>=0 && (fstat(fd,&s) || s.st_uid!=geteuid() || (s.st_mode&07777)!=0700)) {close(fd);return -1;}
  return fd;
}
inline bool WriteAll(int fd,const std::string& data) {
  size_t at=0;
  while(at<data.size()) {
    auto n=write(fd,&data[at],data.size()-at);
    if(n<0 && errno==EINTR)continue;
    if(n<=0)return false;
    at+=static_cast<size_t>(n);
  }
  return true;
}
inline std::string Read(int dir,const char* name,size_t limit) {
  int fd=openat(dir,name,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
  struct stat s{};std::string out;
  if(Regular(fd) && !fstat(fd,&s) && s.st_size>=0 && static_cast<size_t>(s.st_size)<=limit) {
    out.resize(static_cast<size_t>(s.st_size));size_t at=0;
    while(at<out.size()) {auto n=read(fd,&out[at],out.size()-at);if(n<0 && errno==EINTR)continue;
      if(n<=0){out.clear();break;}at+=static_cast<size_t>(n);}
  }
  if(fd>=0)close(fd);
  return out;
}
inline bool Atomic(int dir,const char* name,const std::string& value) {
  struct stat current{};
  if(!fstatat(dir,name,&current,AT_SYMLINK_NOFOLLOW)) {
    if(!S_ISREG(current.st_mode) || current.st_uid!=geteuid() || current.st_nlink!=1 ||
        (current.st_mode&07777)!=0600)return false;
  }else if(errno!=ENOENT)return false;
  const std::string temp=std::string(".")+name+"."+std::to_string(getpid());
  int fd=openat(dir,temp.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
  if(fd<0)return false;
  bool ok=WriteAll(fd,value) && !fsync(fd);close(fd);
  if(ok)ok=!renameat(dir,temp.c_str(),dir,name) && !fsync(dir);
  if(!ok)unlinkat(dir,temp.c_str(),0);
  return ok;
}
class Lock {
 public:
  explicit Lock(int dir,const char* name="lock",bool wait=false) {
    fd_=openat(dir,name,O_RDWR|O_CREAT|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC,0600);
    if(!Regular(fd_) || flock(fd_,LOCK_EX|(wait?0:LOCK_NB))) {if(fd_>=0)close(fd_);fd_=-1;}
  }
  ~Lock(){if(fd_>=0)close(fd_);}
  explicit operator bool()const{return fd_>=0;}
 private:int fd_=-1;
};
inline std::string Id() {
  int fd=open("/dev/urandom",O_RDONLY|O_CLOEXEC);if(fd<0)return {};
  std::array<unsigned char,16> bytes{};size_t at=0;
  while(at<bytes.size()){auto n=read(fd,&bytes[at],bytes.size()-at);if(n<0 && errno==EINTR)continue;
    if(n<=0){close(fd);return {};}at+=static_cast<size_t>(n);}
  close(fd);std::string out;
  const std::string digits="0123456789abcdef";
  for(auto b:bytes){out+=digits[static_cast<size_t>(b>>4)];out+=digits[static_cast<size_t>(b&15)];}
  return out;
}
inline bool IsId(const std::string& id){return id.size()==32 && id.find_first_not_of("0123456789abcdef")==std::string::npos;}
}} // namespace pen::private_state
