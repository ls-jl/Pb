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
// Private verifier completion channel; no native C++ value crosses an ABI.
#ifndef PEN_UPDATE_RESULT_H_
#define PEN_UPDATE_RESULT_H_
#include <cerrno>
#include <fcntl.h>
#include <string>
#include <sys/stat.h>
#include <unistd.h>

namespace pen_update_result {
inline bool Nonce(const std::string& value) {
  return value.size()==32&&value.find_first_not_of("0123456789abcdef")==value.npos;
}
inline bool Channel(int fd) {
  struct stat info{};const int flags=fcntl(fd,F_GETFL);
  return flags>=0&&(flags&O_ACCMODE)==O_WRONLY&&!fstat(fd,&info)&&S_ISFIFO(info.st_mode);
}
inline std::string Frame(const std::string& nonce,pid_t pid,int result) {
  return "pen-update-result-v1\n"+nonce+"\n"+std::to_string(pid)+"\n"+std::to_string(result)+"\n";
}
inline bool Send(int fd,const std::string& nonce,int result) {
  if(!Nonce(nonce)||!Channel(fd)||result<0||result>2)return false;
  auto rest=Frame(nonce,getpid(),result);
  while(!rest.empty()) {
    auto n=write(fd,rest.data(),rest.size());if(n<0&&errno==EINTR)continue;
    if(n<=0)return false;
    rest.erase(0,size_t(n));
  }
  return true;
}
inline bool Drain(int fd,std::string& bytes,bool& eof) {
  if(eof)return true;
  char data[128];
  for(;;) {
    const auto n=read(fd,data,sizeof(data));
    if(n<0&&errno==EINTR)continue;
    if(n<0&&(errno==EAGAIN||errno==EWOULDBLOCK))return true;
    if(n<0)return false;
    if(!n){eof=true;return true;}
    if(bytes.size()+size_t(n)>256)return false;
    bytes.append(data,size_t(n));
  }
}
inline bool Success(const std::string& bytes,bool eof,const std::string& nonce,pid_t pid) {
  return eof&&Nonce(nonce)&&pid>1&&bytes==Frame(nonce,pid,0);
}
} // namespace pen_update_result
#endif
