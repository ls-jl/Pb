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
#include "../shared/pen-process-identity.h"
#include <cstdio>
#include <fcntl.h>
#include <sys/wait.h>
#include <signal.h>
#include <poll.h>
#include <cstdlib>

int main() {
  if(geteuid()!=0)return 2;
  char path[]="/tmp/pb-identity-private-XXXXXX";
  if(!mkdtemp(path))return 8;
  int channel[2];if(pipe2(channel,O_CLOEXEC)){rmdir(path);return 3;}
  const auto child=fork();
  if(child==0) {
    close(channel[0]);
    if(prctl(PR_SET_PDEATHSIG,SIGKILL,0,0,0))_exit(10);
    const auto result=pen::security::DropIdentity(58973);
    errno=0;
    const bool cannot_regain=setuid(0)<0 && errno==EPERM;
    const bool checked=pen::security::InspectIdentity(58973).ok;
    int signal=0;
    const bool guarded=!prctl(PR_GET_PDEATHSIG,&signal,0,0,0) && signal==SIGKILL;
    const int denied=open(path,O_RDONLY|O_DIRECTORY|O_CLOEXEC);
    const bool private_denied=denied<0 && errno==EACCES;
    if(denied>=0)close(denied);
    char text[512];
    const int size=snprintf(text,sizeof(text),"{\"ok\":%s,\"stage\":\"%s\",\"errno\":%d,\"uid\":%u,\"cannot_regain_root\":%s,\"root_private_denied\":%s}\n",
        result.ok && cannot_regain && checked && private_denied && guarded?"true":"false",result.stage,result.error,
        static_cast<unsigned>(geteuid()),cannot_regain?"true":"false",private_denied?"true":"false");
    if(size>0)write(channel[1],text,static_cast<size_t>(size));
    _exit(result.ok && cannot_regain && checked && private_denied && guarded?0:4);
  }
  close(channel[1]);if(child<0){close(channel[0]);rmdir(path);return 5;}
  pollfd input{channel[0],POLLIN,0};
  if(poll(&input,1,5000)<=0){kill(child,SIGKILL);waitpid(child,nullptr,0);rmdir(path);return 6;}
  char text[512];auto size=read(channel[0],text,sizeof(text));
  if(size>0)write(STDOUT_FILENO,text,static_cast<size_t>(size));
  close(channel[0]);int status;
  if(waitpid(child,&status,0)!=child || !WIFEXITED(status)){rmdir(path);return 7;}
  if(rmdir(path))return 9;
  return WEXITSTATUS(status);
}
