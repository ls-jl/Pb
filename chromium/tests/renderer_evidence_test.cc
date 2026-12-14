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
#include "pen_renderer_status.h"
#include "pen_renderer_evidence.h"
#include "pen-process-stamp.h"
#include "pen_exit.h"
#include "BrowserRendererStatus.h"
#include "BrowserSpawn.h"
#include <cassert>
#include <csignal>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sys/stat.h>
#include <sys/prctl.h>
#include <sys/wait.h>

using namespace browser::process;
static bool fail_sync=false;
extern "C" int __real_fsync(int);
extern "C" int __wrap_fsync(int fd) {
  if(fail_sync){errno=EIO;return -1;}
  return __real_fsync(fd);
}
static pen_renderer_state state() {
  pen_renderer_state s{};
  s.flags=pen::RendererFlags(false,"gpu",true,true,"enabled","Mali-G52")|PEN_RENDERER_PRESENTED;
  s.kind=pen_renderer_classify(s.flags);s.generation=1;s.browser_pid=42;s.browser_birth=99;
  s.supervisor_pid=43;s.supervisor_birth=88;s.presentation_epoch=1;s.sequence=1;
  s.observed_us=pen::RendererMonotonicUs();memset(s.session,'a',sizeof(s.session));return s;
}
static std::string wire(const pen_renderer_state& s) {
  unsigned char bytes[PEN_RENDERER_WIRE_SIZE];assert(pen_renderer_encode(&s,bytes,sizeof(bytes)));
  return std::string(reinterpret_cast<char*>(bytes),sizeof(bytes));
}
static std::string read(const std::string& p) {
  std::ifstream stream(p,std::ios::binary);return {std::istreambuf_iterator<char>(stream),{}};
}
static void codec() {
  auto s=state();auto bytes=wire(s);pen_renderer_state decoded{};
  assert(bytes.substr(0,8)==std::string("PNRS\x01\x00\x60\x00",8));
  assert(pen_renderer_decode(bytes.data(),bytes.size(),&decoded)&&wire(decoded)==bytes);
  for(size_t size=0;size<PEN_RENDERER_WIRE_SIZE;++size)assert(!pen_renderer_decode(bytes.data(),size,&decoded));
  bytes+='x';assert(!pen_renderer_decode(bytes.data(),bytes.size(),&decoded));bytes.pop_back();
  for(unsigned index:{0u,4u,6u,8u,15u,16u,20u,24u,32u,36u,40u,48u,80u,88u}) {
    auto invalid=bytes;
    if(index==15)invalid[index]=char(0x80);
    else if(index==48)invalid[index]='z';
    else if(index==8)invalid[index]=99;
    else if(index==0||index==4||index==6)invalid[index]^=1;
    else memset(&invalid[index],0,(index==24||index==40||index==80||index==88)?8:4);
    assert(!pen_renderer_decode(invalid.data(),invalid.size(),&decoded));
  }
  for(uint32_t flag:{PEN_RENDERER_PRESENTED,PEN_RENDERER_DRIVER_MALI,PEN_RENDERER_DRIVER_KNOWN,PEN_RENDERER_FEATURE_KNOWN}) {
    auto bad=s;bad.flags&=~flag;bad.kind=pen_renderer_classify(bad.flags);assert(!pen_renderer_valid(&bad));
  }
  pen::RendererPresentation life;
  assert(!life.presented()&&!life.lost()&&life.epoch()==1);
  life.Crash();assert(!life.Presented(1)&&life.lost()&&!life.presented());
  assert(life.Presented(2)&&life.presented()&&!life.lost());
  life.Crash();assert(life.presented()&&life.lost()&&!life.Presented(2));
  assert(pen_renderer_classify(s.flags|PEN_RENDERER_CONTEXT_LOST)==PEN_RENDERER_PENDING);
  assert(life.Presented(3)&&!life.lost());
  for(const char* reason:{"cpu-off","cpu-fallback","cpu-unavailable"}) {
    s.flags=pen::RendererFlags(true,reason,false,false,"disabled_software","")|PEN_RENDERER_PRESENTED;
    s.kind=pen_renderer_classify(s.flags);assert(std::string(pen_renderer_name(s.kind))==reason);
    assert(pen_renderer_decode(wire(s).data(),PEN_RENDERER_WIRE_SIZE,&decoded));
  }
  uint64_t number=0;assert(!pen::StampNumber("-1",number)&&!pen::StampNumber("+1",number));
  assert(!pen::StampNumber("18446744073709551616",number));
  pen::ProcessStamp self;assert(pen::ReadProcessStamp(getpid(),self)&&self.pid==static_cast<uint32_t>(getpid()));
  assert(!pen::ReadProcessStamp(0,self)&&!pen::ParseProcessStamp("42 (bad) S 1",42,self));
}
int main(int argc,char** argv) {
  if(argc==2&&std::string(argv[1])=="--wire") {
    const auto bytes=wire(state());std::cout.write(bytes.data(),bytes.size());return 0;
  }
  if(argc>1&&std::string(argv[1])=="--fixture-child") {
    assert(prctl(PR_SET_PDEATHSIG,SIGTERM)==0);
    assert(argc>=6);assert(setpgid(0,0)==0);
    const std::string work=argv[2];auto s=state();
    s.browser_pid=getpid();s.supervisor_pid=getppid();
    assert(pen::WriteRendererEvidence(work,s));
    while(true)pause();
  }
  assert(argc==2);codec();assert(setpgid(0,0)==0);
  const std::string root=argv[1],work=root+"/var",session(32,'a');
  assert(writeSessionValue(work,"browser-session",session)&&writeSessionValue(work,"browser-ready",session));
  assert(!writeSessionValue(work,"browser-renderer","not bridge-owned"));
  Identity owner;assert(captureIdentity(getpid(),root,work,owner));
  auto sample=[&](){return rendererEvidenceJson(owner,session,"ready");};
  assert(sample()=="null");
  pid_t child=fork();assert(child>=0);
  if(child==0) {
    const std::string exe=root+"/pen_browser";
    execl(exe.c_str(),exe.c_str(),"--fixture-child",work.c_str(),("--pen-session="+session).c_str(),
        ("--pen-workdir="+work).c_str(),"--pen-control-generation=1",nullptr);
    _exit(91);
  }
  for(unsigned attempt=0;attempt<300&&sample()=="null";++attempt)usleep(10000);
  const auto actual=sample();assert(actual!="null");
  std::cout<<"RENDERER_JSON="<<actual<<'\n';
  assert(actual.find("\"status\":\"gpu\"")!=std::string::npos&&actual.find("\"gpu_compositing_enabled\":true")!=std::string::npos);
  auto original=read(work+"/browser-renderer");pen_renderer_state observed;
  assert(pen_renderer_decode(original.data(),original.size(),&observed));
  auto publish=[&](const pen_renderer_state& value){assert(pen::WriteSessionFile(work,"browser-renderer",wire(value)));};
  for(const char* phase:{"starting","stopping","exited","error"})assert(rendererEvidenceJson(owner,session,phase)=="null");
  assert(rendererEvidenceJson(owner,std::string(32,'b'),"ready")=="null");
  for(int fault=0;fault<7;++fault) {
    auto bad=observed;
    if(fault==0)++bad.browser_birth;
    if(fault==1)++bad.supervisor_birth;
    if(fault==2)bad.supervisor_pid=getppid();
    if(fault==3)bad.browser_pid=getppid();
    if(fault==4)++bad.generation;
    if(fault==5)bad.session[0]='b';
    if(fault==6)bad.observed_us=UINT64_MAX;
    publish(bad);assert(sample()=="null");
  }
  publish(observed);
  std::filesystem::rename(root+"/pen_browser",root+"/foreign-executable");assert(sample()=="null");
  std::filesystem::rename(root+"/foreign-executable",root+"/pen_browser");assert(sample()!="null");
  publish(observed);assert(chmod((work+"/browser-renderer").c_str(),0644)==0&&sample()=="null");
  assert(chmod((work+"/browser-renderer").c_str(),0600)==0&&sample()!="null");
  assert(writeSessionValue(work,"browser-stop.request",session)&&sample()=="null");
  unlink((work+"/browser-stop.request").c_str());
  assert(writeSessionValue(work,"browser-session",std::string(32,'b'))&&sample()=="null");
  assert(writeSessionValue(work,"browser-session",session));
  assert(writeSessionValue(work,"browser-ready",std::string(32,'b'))&&sample()=="null");
  assert(writeSessionValue(work,"browser-ready",session));
  assert(unlink((work+"/browser-renderer").c_str())==0);
  assert(symlink("browser-session",(work+"/browser-renderer").c_str())==0&&sample()=="null");
  unlink((work+"/browser-renderer").c_str());assert(mkfifo((work+"/browser-renderer").c_str(),0600)==0&&sample()=="null");
  unlink((work+"/browser-renderer").c_str());
  auto pending=observed;pending.flags|=PEN_RENDERER_CONTEXT_LOST;pending.kind=PEN_RENDERER_PENDING;
  ++pending.sequence;++pending.presentation_epoch;publish(pending);
  assert(sample().find("\"status\":\"busy\"")!=std::string::npos);
  assert(sample().find("\"context_lost\":true")!=std::string::npos);
  publish(observed);kill(child,SIGTERM);int status=0;assert(waitpid(child,&status,0)==child);
  assert(sample()=="null");
  unlink((work+"/browser-renderer").c_str());
  child=fork();assert(child>=0);
  if(child==0) {
    const std::string exe=root+"/pen_browser";
    execl(exe.c_str(),exe.c_str(),"--fixture-child",work.c_str(),("--pen-session="+session).c_str(),
        ("--pen-workdir="+work).c_str(),"--pen-control-generation=1","--pen-control-generation=1",nullptr);
    _exit(92);
  }
  bool duplicate_ready=false;
  for(unsigned attempt=0;attempt<300;++attempt) {
    auto bytes=read(work+"/browser-renderer");pen_renderer_state packet;
    if(pen_renderer_decode(bytes.data(),bytes.size(),&packet)&&packet.browser_pid==static_cast<uint32_t>(child)) {
      duplicate_ready=true;break;
    }
    usleep(10000);
  }
  assert(duplicate_ready&&sample()=="null");kill(child,SIGTERM);assert(waitpid(child,&status,0)==child);
  // Real producer writer failures remove stale evidence, without changing ready.
  auto own=state();own.browser_pid=getpid();own.supervisor_pid=getppid();
  fail_sync=true;assert(!pen::WriteRendererEvidence(work,own));fail_sync=false;
  assert(access((work+"/browser-renderer").c_str(),F_OK)!=0);
  assert(readSessionValue(work,"browser-ready")==session);
  assert(pen::WriteRendererEvidence(work,own));
  assert(readSessionValue(work,"browser-renderer").size()==PEN_RENDERER_WIRE_SIZE);
  assert(!pen::WriteRendererEvidence(root+"/missing",own));
  std::cout<<"Renderer evidence: actual producer/atomic file, codec, epochs, parent/birth/exe/argv, stale/stop/IO and no FIFO block passed\n";
}
