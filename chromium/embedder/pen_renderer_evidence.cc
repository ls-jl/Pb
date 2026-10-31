// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
