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
#include "pen-kernel-features.h"
#include <fcntl.h>
#include <linux/fs.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/utsname.h>
#include <unistd.h>

namespace pen::gpu::kernel {
class Admission {
 public:
  Admission()=default;
  Admission(const Admission&)=delete;
  Admission& operator=(const Admission&)=delete;
  ~Admission(){Release();}
  const std::string& reason() const {return why_;}
  bool Check(int module,Role role) {
    if(!Prepare())return false;
    if(abi_==Abi::V419 && role!=Role::Allocator)return Fail("kernel-owned-gpu-abi-unsupported");
    struct stat st{};
    if(fstat(module,&st) || !S_ISREG(st.st_mode) || st.st_size<=0 || st.st_size>16*1024*1024)
      return Fail("module-feature-file");
    std::vector<unsigned char> bytes(static_cast<size_t>(st.st_size));
    size_t at=0;
    while(at<bytes.size()) {
      ssize_t count=pread(module,bytes.data()+at,bytes.size()-at,at);
      if(count<0 && errno==EINTR)continue;
      if(count<=0)return Fail("module-feature-read");
      at+=static_cast<size_t>(count);
    }
    ModuleRequirements requirements;
    if(!ReadModule({bytes.data(),bytes.size()},requirements,why_,abi_) ||
        !evidence_.Imports(requirements,why_,role==Role::OwnedGpu?providers_:std::set<std::string>{}) ||
        !evidence_.Check(role,why_))return false;
    // Only preceding, sealed and fully qualified members of this load-order
    // bundle may satisfy another member's imports. Never borrow random modules.
    if(role==Role::OwnedGpu)providers_.insert(requirements.exports.begin(),requirements.exports.end());
    return true;
  }
  void Release() {
    evidence_=Evidence{};
    providers_.clear();
    if(mapping_!=MAP_FAILED)munmap(mapping_,mappingSize_);
    mapping_=MAP_FAILED;mappingSize_=0;
    if(fd_>=0)close(fd_);
    fd_=-1;
    attempted_=prepared_=false;
  }
 private:
  bool Fail(const char* reason){why_=reason;return false;}
  static std::string Read(const char* path,size_t limit) {
    int fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    if(fd<0)return {};
    std::string out;char buffer[16384];
    for(;;) {
      ssize_t n=read(fd,buffer,sizeof(buffer));
      if(n<0 && errno==EINTR)continue;
      if(n<0 || (n>0 && static_cast<size_t>(n)>limit-out.size())){out.clear();break;}
      if(!n)break;
      out.append(buffer,static_cast<size_t>(n));
    }
    close(fd);return out;
  }
  bool Prepare() {
    if(attempted_)return prepared_;
    attempted_=true;
    struct utsname info{};
    if(uname(&info) || std::strcmp(info.machine,"aarch64") ||
        (std::strcmp(info.release,"5.10.160") && std::strcmp(info.release,"4.19.161")) ||
        sysconf(_SC_PAGESIZE)!=4096)return Fail("kernel-version-or-page");
    abi_=!std::strcmp(info.release,"4.19.161")?Abi::V419:Abi::V510;
    const auto cmdline=Read("/proc/cmdline",65536);
    std::istringstream words(cmdline);std::string word,slot;
    while(words>>word)if(word.rfind("androidboot.slot_suffix=",0)==0) {
      if(!slot.empty())return Fail("kernel-slot-ambiguous");
      slot=word.substr(std::strlen("androidboot.slot_suffix="));
    }
    if(slot!="_a" && slot!="_b")return Fail("kernel-slot-missing");
    const auto path=std::string("/dev/block/by-name/boot")+slot;
    fd_=open(path.c_str(),O_RDONLY|O_CLOEXEC|O_NONBLOCK);
    struct stat st{};uint64_t bytes=0;
    if(fd_<0 || fstat(fd_,&st) || !S_ISBLK(st.st_mode) || ioctl(fd_,BLKGETSIZE64,&bytes) ||
        bytes<64 || bytes>256*1024*1024)return Fail("kernel-container-open");
    mappingSize_=static_cast<size_t>(bytes);
    mapping_=mmap(nullptr,mappingSize_,PROT_READ,MAP_PRIVATE,fd_,0);
    if(mapping_==MAP_FAILED)return Fail("kernel-container-map");
    Bytes image{};
    if(!ExtractImage({static_cast<const unsigned char*>(mapping_),mappingSize_},image,why_))return false;
    const auto symbols=Read("/proc/kallsyms",8*1024*1024);
    const auto notes=Read("/sys/kernel/notes",4096);
    if(!evidence_.Parse(image,symbols,notes,why_,abi_))return false;
    prepared_=true;
    return true;
  }
  std::string why_;
  Abi abi_=Abi::V510;
  bool attempted_=false,prepared_=false;
  int fd_=-1;
  void* mapping_=MAP_FAILED;
  size_t mappingSize_=0;
  Evidence evidence_;
  std::set<std::string> providers_;
};
}  // namespace pen::gpu::kernel
