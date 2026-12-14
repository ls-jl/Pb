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
#ifndef PEN_GPU_BOUND_IDENTITY_H_
#define PEN_GPU_BOUND_IDENTITY_H_
#include <cerrno>
#include <cstdio>
#include <fcntl.h>
#include <fstream>
#include <sstream>
#include <string>
#include <sys/stat.h>
#include <sys/utsname.h>
#include <unistd.h>

namespace {
std::string read(const std::string& path) {
  std::ifstream in(path);std::string value((std::istreambuf_iterator<char>(in)),{});
  if(!in.is_open() || in.bad() || value.size()>65536)return {};
  while(!value.empty() && (value.back()=='\n' || value.back()=='\r'))value.pop_back();
  return value;
}
std::string birth(const std::string& pid) {
  const auto stat=read("/proc/"+pid+"/stat");auto end=stat.rfind(')');
  if(end==std::string::npos)return {};
  std::istringstream fields(stat.substr(end+1));std::string value;
  for(unsigned n=0;n<20;++n)if(!(fields>>value))return {};
  return value;
}
struct BoundGpuIdentity {
  std::string root,pid,start,boot,inode,trial;
  explicit BoundGpuIdentity(char** v):root(v[1]),pid(v[2]),start(v[3]),boot(v[4]),inode(v[5]),trial(v[6]) {}
  bool matches() {
    struct utsname info;struct stat module,node;
    char exe[4096];const auto link="/proc/"+pid+"/exe";
    const ssize_t count=readlink(link.c_str(),exe,sizeof(exe));
    return geteuid()==0 && !uname(&info) && std::string(info.machine)=="aarch64" &&
        std::string(info.release)=="5.10.160" && count>0 &&
        std::string(exe,count)==root+"/libexec/pen-gpu-owner" && birth(pid)==start &&
        read("/proc/sys/kernel/random/boot_id")==boot &&
        !stat("/sys/module/bifrost_kbase",&module) && std::to_string(module.st_ino)==inode &&
        !stat("/dev/mali0",&node) && S_ISCHR(node.st_mode) &&
        read("/sys/bus/platform/devices/ff320000.gpu/driver_override")=="pen-mali-"+trial;
  }
};
bool publish(const std::string& receipt,const std::string& text) {
  const auto temporary=receipt+".tmp."+std::to_string(getpid());
  int fd=open(temporary.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW,0600);
  if(fd<0)return false;
  bool ok=write(fd,text.data(),text.size())==static_cast<ssize_t>(text.size()) && !fsync(fd);
  if(close(fd))ok=false;
  if(ok)ok=rename(temporary.c_str(),receipt.c_str())==0;
  if(!ok)unlink(temporary.c_str());
  return ok;
}
}  // namespace
#endif
