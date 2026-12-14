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
// Loopback-only, isolated from Profile storage; accepts no paths or uploads.
#include "../shared/pen-process-identity.h"
#include <arpa/inet.h>
#include <cstdio>
#include <cstring>
#include <signal.h>
#include <sys/socket.h>

int main() {
  alarm(110);
  signal(SIGPIPE,SIG_IGN);
  if(!pen::security::DropIdentity(58738).ok)return 2;
  int fd=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0), one=1;
  sockaddr_in addr{};
  addr.sin_family=AF_INET;
  addr.sin_port=htons(49325);
  addr.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
  if(fd<0 || setsockopt(fd,SOL_SOCKET,SO_REUSEADDR,&one,sizeof(one)) ||
     bind(fd,reinterpret_cast<sockaddr*>(&addr),sizeof(addr)) || listen(fd,12))return 3;
  for(int request=0;request<120;++request) {
    int client=accept(fd,nullptr,nullptr);
    if(client<0)return 4;
    char line[2048]{};
    timeval deadline{1,0};
    setsockopt(client,SOL_SOCKET,SO_RCVTIMEO,&deadline,sizeof(deadline));
    if(read(client,line,sizeof(line)-1)>0) {
      const bool child=!strncmp(line,"GET /child ",11);
      const bool top=!strncmp(line,"GET /top ",9);
      if(top || child) {
        dprintf(client,"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n"
          "<!doctype html><meta charset=utf-8><title>UID check</title><body>%s"
          "<script>const role='%s';"
          "function step(n){for(let i=0;i<200000;i++) n=(Math.imul(1664525,n)+1013904223)>>>0;return n}"
          "const wasm=new WebAssembly.Instance(new WebAssembly.Module(new Uint8Array("
          "[0,97,115,109,1,0,0,0,1,7,1,96,2,127,127,1,127,3,2,1,0,7,7,1,3,97,100,100,0,0,10,9,1,7,0,32,0,32,1,106,11])));"
          "const result=wasm.exports.add(step(role==='top'?1:2),13);"
          "performance.mark('pb-uid-'+role);"
          "onmessage=e=>{if(role==='child'&&e.origin==='http://127.0.0.1:49325'&&e.source===parent&&e.data==='mark')performance.mark('pb-uid-child')};"
          "document.title=role+':'+result;"
          "if(role==='child')parent.postMessage(document.title,'http://127.0.0.1:49325');"
          "else {onmessage=e=>{if(e.origin==='http://localhost:49325'&&e.source===frames[0])window.proof=e.data};"
          "const f=document.createElement('iframe');f.src='http://localhost:49325/child';document.body.appendChild(f)}"
          "</script>",top?"top":"child",top?"top":"child");
      } else dprintf(client,"HTTP/1.1 404 Not Found\r\nConnection: close\r\nContent-Length: 0\r\n\r\n");
    }
    close(client);
  }
}
