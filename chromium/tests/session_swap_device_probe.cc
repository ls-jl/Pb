// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
