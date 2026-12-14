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
#include "pen_renderer_evidence.h"
#include "pen_exit.h"
#include "pen-process-stamp.h"
#include <sys/stat.h>

namespace pen {
bool WriteRendererEvidence(const std::string& directory, pen_renderer_state state) {
  if(state.browser_pid!=static_cast<uint32_t>(getpid())||
      state.supervisor_pid!=static_cast<uint32_t>(getppid()))return false;
  ProcessStamp browser,supervisor;
  bool ok=ReadProcessStamp(state.browser_pid,browser)&&browser.group==browser.pid&&
      browser.parent==state.supervisor_pid&&ReadProcessStamp(state.supervisor_pid,supervisor);
  if(ok){state.browser_birth=browser.birth;state.supervisor_birth=supervisor.birth;}
  unsigned char wire[PEN_RENDERER_WIRE_SIZE];
  ok=ok&&pen_renderer_encode(&state,wire,sizeof(wire))&&WriteSessionFile(directory,"browser-renderer",
      std::string(reinterpret_cast<const char*>(wire),sizeof(wire)));
  if(!ok){
    // A failed crash/pending publication must not retain a previous GPU claim.
    int fd=open(directory.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    struct stat st;
    if(fd>=0){
      if(!fstat(fd,&st)&&st.st_uid==geteuid()&&(st.st_mode&0777)==0700)
        unlinkat(fd,"browser-renderer",0);
      close(fd);
    }
  }
  return ok;
}
}  // namespace pen
