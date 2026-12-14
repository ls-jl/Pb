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
// Execute the actual key reader against a named pipe, with a bounded child.
#include "pen_cookie_key.h"
#include <cassert>
#include <chrono>
#include <cstdio>
#include <csignal>
#include <sys/wait.h>
#include <thread>

int main(int argc, char** argv) {
  assert(argc==2);
  const std::string path=std::string(argv[1])+"/CookieKey";
  assert(mkfifo(path.c_str(),0600)==0);
  const pid_t child=fork();assert(child>=0);
  if(!child) {
    pen::CookieKey generated{},key{};
    const bool accepted=pen::LoadOrCreateCookieKey(path,generated,&key);
    _exit(accepted?9:0);
  }
  int status=0;
  for(unsigned i=0;i<100;++i) {
    if(waitpid(child,&status,WNOHANG)==child) {
      assert(WIFEXITED(status)&&WEXITSTATUS(status)==0);
      std::puts("Actual CookieKey reader rejects FIFO without blocking");return 0;
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(10));
  }
  assert(kill(child,SIGKILL)==0&&waitpid(child,&status,0)==child);
  std::puts("COOKIE_KEY_FIFO_BLOCKED: killed only the bounded fixture child");
  return 5;
}
