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
// Explicit finite device test. This executable is never part of an AMR.
#include "../runtime/pen-session-swap.h"
#include <sys/utsname.h>
int main(int argc,char** argv) {
  struct utsname system{};
  if(argc!=2 || geteuid()!=0 || uname(&system) || std::string(system.machine)!="aarch64")return 2;
  const std::string work=argv[1];
  const std::string prefix="/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269/data/";
  if(work.compare(0,prefix.size(),prefix) || work.find("/pb-memory-check.")==std::string::npos ||
      work.find("..")!=std::string::npos)return 2;
  pen::memory::NativeSwapOperations operations;
  pen::memory::SessionSwap memory(work,operations);
  memory.Start();
  const auto end=std::chrono::steady_clock::now()+std::chrono::seconds(25);
  std::string status;
  do {
    std::ifstream file(work+"/platform-memory/status");
    status.assign(std::istreambuf_iterator<char>(file),std::istreambuf_iterator<char>());
    if(status.find("\"phase\":\"active\"")!=std::string::npos ||
        status.find("failed")!=std::string::npos || status.find("pending")!=std::string::npos)break;
    std::this_thread::sleep_for(std::chrono::milliseconds(25));
  }while(std::chrono::steady_clock::now()<end);
  const bool active=operations.Presence(work+"/platform-memory/session.swap")==pen::memory::SwapPresence::Active;
  const bool clean=memory.Finish();
  printf("{\"activated\":%s,\"cleaned\":%s,\"status_before_cleanup\":%s}\n",
      active?"true":"false",clean?"true":"false",status.empty()?"null":status.c_str());
  return active && clean?0:3;
}
