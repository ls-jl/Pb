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
// Real binding/parser/private-directory code; only read-only hardware observations are fake.
#include "pm_browser_binding.h"
#include "pm_device_transaction.h"
#define main pm_browser_actor_entry
#include "pm_device_test.cc"
#undef main
#include <cassert>
#include <fstream>
#include <vector>

using namespace pen::diagnostic;
namespace {
void store(const std::string& path,const std::string& data,mode_t mode=0600) {
  std::ofstream out(path,std::ios::binary);out<<data;out.close();assert(out.good());
  assert(!chmod(path.c_str(),mode));
}
struct Host final : BrowserHost {
  BrowserEvidence evidence;bool available=true;
  bool Observe(const BrowserOptions&,BrowserEvidence& out) override {out=evidence;return available;}
};
bool parse(std::vector<std::string> words,BrowserOptions& out) {
  std::vector<char*> args;for(auto& word:words)args.push_back(word.data());
  return ParseBrowserOptions(static_cast<int>(args.size()),args.data(),out);
}
struct Pm final : PmOperations {
  BrowserBinding& binding;unsigned writes=0;
  explicit Pm(BrowserBinding& value):binding(value) {}
  bool Admit() override {return binding.Matches();}
  std::string Read(PmFile) override {return {};}
  bool Write(PmFile,const std::string&) override {++writes;return false;}
};
struct Audit final : BrowserAuditSource {
  std::string test="[none] devices\n",times="0\n",control="auto\n",state="freeze mem\n",sleep="s2idle [deep]\n";
  std::string Read(PmFile file) override {
    switch(file) {
      case PmFile::Test:return test;case PmFile::Times:return times;
      case PmFile::Control:return control;case PmFile::State:return state;
    }
    std::abort();
  }
  std::string MemSleep() override {return sleep;}
};
struct Rtc final : RtcOperations {
  RtcAlarm alarm{1700000000,false,false};bool available=true;unsigned writes=0;
  bool exercise=false,fired=true,preflight_fired=true;int64_t now=1700000000;
  bool ReadAlarm(RtcAlarm& out) override {out=alarm;return available;}
  bool Now(int64_t& out) override {assert(exercise);out=now;return true;}
  bool SetAlarm(const RtcAlarm& value) override {assert(exercise);++writes;alarm=value;return true;}
  bool WaitAlarm(unsigned milliseconds) override {
    assert(exercise && (milliseconds==2000 || milliseconds==8000));
    if(!(milliseconds==8000?preflight_fired:fired))return false;
    now=alarm.at;alarm.enabled=false;return true;
  }
};
struct Transaction final : DeepPmOperations {
  BrowserBinding& binding;Audit& audit;unsigned writes=0;bool fail_restore=false;
  bool deep_clock=false;unsigned clocks=0;
  Transaction(BrowserBinding& value,Audit& source):binding(value),audit(source) {}
  bool Admit() override {return binding.Matches();}
  std::string Read(PmFile file) override {return BrowserStripNewline(audit.Read(file));}
  std::string MemSleep() override {return BrowserStripNewline(audit.MemSleep());}
  bool Clock(SuspendClock& out) override {
    assert(deep_clock && clocks<2);++clocks;
    out={1000000000LL*clocks,clocks==1?1000000000LL:16000000000LL};return true;
  }
  bool Write(PmFile file,const std::string& value) override {
    ++writes;
    switch(file) {
      case PmFile::Test:audit.test=value=="none"?"[none] devices\n":"none [devices]\n";break;
      case PmFile::Times:audit.times=value+"\n";break;
      case PmFile::Control:if(fail_restore && value=="auto")return false;audit.control=value+"\n";break;
      case PmFile::State:assert(value=="mem");break;
    }
    return true;
  }
};
}
int main(int argc,char** argv) {
  // Native, no-GPU probe stub executed only by the real posix_spawn/waitpid path.
  if(argc==2 && std::string(argv[1])=="/dev/dri/card0") {
    const char* home=getenv("HOME");if(!home)return 4;
    usleep(20000);store(std::string(home)+"/probe-witness",std::to_string(getpid())+" "+std::to_string(getpgrp()));return 0;
  }
  assert(argc==2);const std::string base=argv[1];
  BrowserOptions options;
  std::vector<std::string> args={"actor","--browser-operation","--runtime-root",base+"/runtime",
    "--browser-work",base+"/work","--operation-dir",base+"/work/operation-a",
    "--session",std::string(32,'a'),"--generation","7","--owner-pid","123",
    "--owner-birth","456","--boot","12345678-1234-1234-1234-123456789abc",
    "--trial",std::string(16,'b'),"--module-inode","33","--pm-mode","devices"};
  assert(parse(args,options));
  for(size_t n=2;n<args.size();n+=2) {
    auto bad=args;bad.erase(bad.begin()+n,bad.begin()+n+2);assert(!parse(bad,options));
    bad=args;bad.push_back(args[n]);bad.push_back(args[n+1]);assert(!parse(bad,options));
  }
  for(const auto& change:std::vector<std::pair<std::string,std::string>>{
      {"--generation","0"},{"--generation","07"},{"--generation","4294967296"},
      {"--owner-pid","1"},{"--owner-pid","2147483648"},{"--owner-birth","-1"},
      {"--owner-birth","18446744073709551616"},{"--module-inode","0"},
      {"--session",std::string(32,'A')},{"--boot","bad"},{"--trial","x"},
      {"--pm-mode","idle"},{"--runtime-root","relative"},{"--browser-work",base+"/runtime/work"},
      {"--operation-dir",base+"/work/../escape"},{"--operation-dir",base+"/work"}}) {
    auto bad=args;for(size_t n=2;n<bad.size();n+=2)if(bad[n]==change.first)bad[n+1]=change.second;
    assert(!parse(bad,options));
  }
  auto bad=args;bad.push_back("--deep");assert(!parse(bad,options));
  bad=args;bad[2]="--unknown";assert(!parse(bad,options));
  bad=args;bad.back()="deep";assert(parse(bad,options) && options.deep);
  assert(parse(args,options));
  assert(!mkdir(options.root.c_str(),0700));assert(!mkdir(options.work.c_str(),0700));
  store(options.root+"/gpu-kernel-policy",std::string(pen::gpu::kKernelPolicy)+"\n",0644);
  store(options.root+"/gpu-owner-protocol","native-v1\n",0644);
  Host host;auto& e=host.evidence;
  e.uid=0;e.machine="aarch64";e.kernel="5.10.160";
  e.compatible=std::string("rockchip,rk3562-orange-v10")+'\0';
  e.owner_executable=options.root+"/libexec/pen-gpu-owner";e.owner_birth=options.birth;
  e.actor_parent=static_cast<uint32_t>(getppid());e.owner_parent=e.actor_parent;
  e.supervisor_executable=options.root+"/browser-supervisor";e.supervisor_birth="789";e.supervisor_live=true;
  e.owner_live=true;e.boot=options.boot;e.mali=true;
  e.driver_module="/sys/module/bifrost_kbase";e.driver_override="pen-mali-"+options.trial;
  for(unsigned i=0;i<3;++i)e.modules[i]={"9",std::to_string(31+i)};
  std::string journal="[owner]\nversion=1\nboot="+options.boot+"\nsession="+options.session+
    "\ngeneration=7\npid=123\nbirth=456\ntrial="+options.trial+
    "\nphase=ready\noperation=-1\nborrowed=0\nuncertain=0\nreason=stock-admitted\n";
  for(unsigned i=0;i<3;++i)journal+="module"+std::to_string(i)+"="+pen::gpu::kModules[i].sha+
    ":9:"+std::to_string(31+i)+":"+pen::gpu::kModules[i].note+"\n";
  const auto ready=options.session+"\n7\n123\ngpu";
  auto reset=[&] {
    store(options.work+"/gpu-owner-state",journal);store(options.work+"/gpu-owner-ready",ready);
    store(options.work+"/browser-session",options.session);
  };
  reset();BrowserBinding binding(options,host);assert(binding.Open() && binding.Matches());
  const auto original=e;
  for(const auto& replacement:std::vector<std::pair<std::string,std::string>>{
      {"session="+options.session,"session="+std::string(32,'c')},{"generation=7","generation=6"},
      {"pid=123","pid=124"},{"birth=456","birth=457"},{"boot="+options.boot,"boot=old"},
      {"trial="+options.trial,"trial="+std::string(16,'c')},{"phase=ready","phase=complete"},
      {"borrowed=0","borrowed=1"},{"uncertain=0","uncertain=1"},{"operation=-1","operation=0"},
      {":9:33:",":9:34:"},{pen::gpu::kModules[0].sha,std::string(64,'0')},
      {pen::gpu::kModules[2].note,std::string(64,'0')}}) {
    auto text=journal;const auto at=text.find(replacement.first);assert(at!=std::string::npos);
    text.replace(at,replacement.first.size(),replacement.second);store(options.work+"/gpu-owner-state",text);
    assert(!binding.Matches());Pm pm(binding);assert(!RunDevicePmTest(pm).attempted && pm.writes==0);
  }
  for(const auto& malformed:std::vector<std::string>{"",journal+"session="+options.session+"\n",
      journal.substr(0,journal.size()-1),journal+"[foreign]\nx=y\n",journal+std::string(1,'\0'),
      std::string(65537,'x'),journal+"unknown=1\n"}) {
    store(options.work+"/gpu-owner-state",malformed);assert(!binding.Matches());
  }
  reset();store(options.work+"/gpu-owner-ready",std::string(32,'c')+"\n7\n123\ngpu");assert(!binding.Matches());
  reset();store(options.work+"/gpu-owner-ready",options.session+"\n7\n123\ncpu");assert(!binding.Matches());
  reset();store(options.work+"/browser-session",std::string(32,'c'));assert(!binding.Matches());
  reset();
  for(unsigned n=0;n<19;++n) {
    e=original;
    switch(n) {
      case 0:e.uid=1000;break;case 1:e.machine="x86_64";break;case 2:e.kernel="other";break;
      case 3:e.compatible=std::string("rockchip,rk3562-y07-v10")+'\0';break;
      case 4:e.compatible+=std::string("rockchip,rk3562-y02-v10")+'\0';break;
      case 5:e.owner_executable="/foreign/pen-gpu-owner";break;case 6:e.owner_birth="457";break;
      case 7:e.owner_live=false;break;case 8:e.boot="old";break;case 9:e.mali=false;break;
      case 10:e.driver_module="/sys/module/foreign";break;case 11:e.driver_override="foreign";break;
      case 12:e.modules[0].inode="99";break;
      case 13:e.owner_parent++;break;case 14:e.actor_parent=1;e.owner_parent=1;break;
      case 15:e.supervisor_executable="/foreign/browser-supervisor";break;
      case 16:e.supervisor_birth="790";break;case 17:e.supervisor_live=false;break;
      case 18:e.actor_parent++;e.owner_parent=e.actor_parent;break;
    }
    assert(!binding.Matches());
  }
  e=original;e.compatible=std::string("rockchip,rk3562-y02-v10")+'\0';assert(binding.Matches());e=original;
  host.available=false;assert(!binding.Matches());host.available=true;
  assert(!chmod((options.work+"/gpu-owner-state").c_str(),0644));assert(!binding.Matches());reset();
  assert(!unlink((options.work+"/gpu-owner-state").c_str()));
  assert(!symlink((options.work+"/gpu-owner-ready").c_str(),(options.work+"/gpu-owner-state").c_str()));
  assert(!binding.Matches());assert(!unlink((options.work+"/gpu-owner-state").c_str()));reset();
  assert(!unlink((options.work+"/gpu-owner-state").c_str()));
  assert(!mkfifo((options.work+"/gpu-owner-state").c_str(),0600));assert(!binding.Matches());
  assert(!unlink((options.work+"/gpu-owner-state").c_str()));reset();
  auto environment=BrowserProbeEnvironment(options.root,options.work);
  assert(std::find(environment.begin(),environment.end(),"HOME="+options.work)!=environment.end());
  assert(std::find(environment.begin(),environment.end(),"HOME="+options.root+"/work")==environment.end());
  BrowserOperation operation(binding);assert(operation.Prepare());
  Audit audit;Rtc rtc;BrowserOriginal original_pm;
  assert(CaptureBrowserOriginal(audit,nullptr,original_pm));
  assert(original_pm.test==audit.test && original_pm.times=="0\n" && original_pm.control=="auto\n");
  assert(PublishBrowserOriginal(operation,binding.Identity(),original_pm));
  assert(BrowserRead(options.operation+"/pm-test.original")==audit.test);
  assert(BrowserRead(options.operation+"/pm-print-times.original")==audit.times);
  assert(BrowserRead(options.operation+"/gpu-power-control.original")==audit.control);
  assert(BrowserRead(options.operation+"/pm-original-ready")==binding.Identity()+"originals=committed\n");
  assert(MatchesBrowserOriginal(audit,nullptr,original_pm));audit.times="1\n";
  assert(!MatchesBrowserOriginal(audit,nullptr,original_pm));audit.times="0\n";
  assert(!PublishBrowserOriginal(operation,binding.Identity(),original_pm));
  auto deep_options=options;deep_options.operation=options.work+"/operation-audit-deep";deep_options.deep=true;
  BrowserBinding deep_binding(deep_options,host);assert(deep_binding.Open());
  BrowserOperation deep_operation(deep_binding);assert(deep_operation.Prepare());
  assert(CaptureBrowserOriginal(audit,&rtc,original_pm));
  assert(PublishBrowserOriginal(deep_operation,deep_binding.Identity(),original_pm));
  assert(BrowserRead(deep_options.operation+"/mem-sleep.original")==audit.sleep);
  assert(BrowserRead(deep_options.operation+"/rtc-original.json")=="{\"at\":1700000000,\"enabled\":false,\"pending\":false}\n");
  assert(MatchesBrowserOriginal(audit,&rtc,original_pm));rtc.alarm.at++;
  assert(!MatchesBrowserOriginal(audit,&rtc,original_pm));rtc.alarm.at--;
  rtc.alarm.enabled=true;assert(!CaptureBrowserOriginal(audit,&rtc,original_pm));rtc.alarm.enabled=false;
  rtc.alarm.pending=true;assert(!CaptureBrowserOriginal(audit,&rtc,original_pm));rtc.alarm.pending=false;
  rtc.available=false;assert(!CaptureBrowserOriginal(audit,&rtc,original_pm));rtc.available=true;
  audit.sleep="[s2idle] deep\n";assert(!CaptureBrowserOriginal(audit,&rtc,original_pm));audit.sleep="s2idle [deep]\n";
  for(unsigned n=0;n<4;++n) {
    Audit invalid;
    switch(n) {case 0:invalid.test="none [devices]\n";break;case 1:invalid.times="garbage\n";break;
      case 2:invalid.control="\n";break;case 3:invalid.state="freeze\n";break;}
    assert(!CaptureBrowserOriginal(invalid,nullptr,original_pm));
  }
  assert(rtc.writes==0);
  struct stat st{};assert(!stat(options.operation.c_str(),&st) && (st.st_mode&07777)==0700);
  assert(!stat((options.operation+"/pm-device-control").c_str(),&st) && S_ISFIFO(st.st_mode) && (st.st_mode&07777)==0600);
  assert(operation.Publish("pm-device-test-ready","ready\n"));
  assert(!operation.Publish("../escape","bad") && !operation.Publish("gpu-owner-state","bad"));
  int control=open((options.operation+"/pm-device-control").c_str(),O_WRONLY|O_NONBLOCK|O_CLOEXEC);
  assert(control>=0 && write(control,"go\n",3)==3);close(control);
  assert(operation.ConsumeGo());assert(!operation.ConsumeGo());
  assert(operation.Publish("pm-device-test-result","done\n"));
  BrowserOperation replay(binding);assert(!replay.Prepare());
  options.operation=options.work+"/operation-b";
  BrowserBinding second(options,host);assert(second.Open());BrowserOperation duplicate(second);assert(duplicate.Prepare());
  control=open((options.operation+"/pm-device-control").c_str(),O_WRONLY|O_NONBLOCK|O_CLOEXEC);
  assert(control>=0 && write(control,"go\ngo\n",6)==6);close(control);
  assert(!duplicate.ConsumeGo() && !duplicate.ConsumeGo());
  options.operation=options.work+"/operation-cancel";
  BrowserBinding cancel_binding(options,host);assert(cancel_binding.Open());BrowserOperation cancel(cancel_binding);
  assert(cancel.Prepare());
  control=open((options.operation+"/pm-device-control").c_str(),O_WRONLY|O_NONBLOCK|O_CLOEXEC);
  assert(control>=0 && write(control,"cancel\n",7)==7);close(control);
  assert(!cancel.ConsumeGo() && !cancel.ConsumeGo());
  options.operation=options.work+"/operation-stale";
  BrowserBinding third(options,host);assert(third.Open());BrowserOperation stale(third);assert(stale.Prepare());
  store(options.work+"/browser-session",std::string(32,'c'));
  control=open((options.operation+"/pm-device-control").c_str(),O_WRONLY|O_NONBLOCK|O_CLOEXEC);
  assert(control>=0 && write(control,"go\n",3)==3);close(control);
  assert(!stale.ConsumeGo());Pm pm(third);assert(!RunDevicePmTest(pm).attempted && !pm.writes);reset();
  assert(!mkdir((options.root+"/libexec").c_str(),0700));
  assert(!link(BrowserExecutable(std::to_string(getpid())).c_str(),(options.root+"/libexec/pen-gpu-probe").c_str()));
  for(unsigned n=0;n<8;++n) {
    auto current=options;current.operation=options.work+"/actor-"+std::to_string(n);current.deep=n>=4;
    BrowserBinding actor(current,host);assert(actor.Open());Audit source;Rtc alarm;Transaction transaction(actor,source);
    transaction.fail_restore=n==3;
    alarm.exercise=transaction.deep_clock=n>=5;alarm.fired=n!=6;
    alarm.preflight_fired=n!=7;
    const auto controller=fork();assert(controller>=0);
    if(!controller) {
      for(unsigned attempt=0;attempt<2000;++attempt) {
        if(BrowserRead(current.operation+"/pm-device-test-ready").find("phase=ready\n")!=std::string::npos) {
          assert(!BrowserRead(current.operation+"/pm-original-ready").empty());
          assert(BrowserRead(current.operation+"/pm-test.original")=="[none] devices\n");
          if(n==2)store(current.work+"/browser-session",std::string(32,'c'));
          int fifo=open((current.operation+"/pm-device-control").c_str(),O_WRONLY|O_NONBLOCK|O_CLOEXEC);
          assert(fifo>=0);const std::string command=(n==0 || n==4)?"cancel\n":"go\n";
          assert(write(fifo,command.data(),command.size())==static_cast<ssize_t>(command.size()));close(fifo);_exit(0);
        }
        usleep(1000);
      }
      _exit(5);
    }
    const int result=browserOperationBound(actor,transaction,source,current.deep?&alarm:nullptr);
    int status=0;assert(waitpid(controller,&status,0)==controller && WIFEXITED(status) && WEXITSTATUS(status)==0);
    assert(result==((n==1 || n==5)?0:1));
    const auto receipt=BrowserRead(current.operation+"/pm-device-test-result");
    assert(receipt.find("session="+current.session+"\n")!=std::string::npos);
    assert(receipt.find((n==1 || n==5 || n==6)?"restored=1 probe_returned=1":"restored=0 probe_returned=0")!=std::string::npos);
    assert(BrowserRead(current.operation+"/pm-test.original")=="[none] devices\n");
    assert(BrowserRead(current.operation+"/gpu-power-control.original")=="auto\n");
    if(n==1 || n==5 || n==6) {
      std::istringstream witness(BrowserRead(current.work+"/probe-witness"));pid_t probe=0,group=0;
      assert(witness>>probe>>group);assert(group==getpgrp() && probe!=getpid());
      assert(waitpid(probe,&status,WNOHANG)==-1 && errno==ECHILD);
    } else if(n!=3)assert(transaction.writes==0);
    if(current.deep)assert(BrowserRead(current.operation+"/rtc-original.json")=="{\"at\":1700000000,\"enabled\":false,\"pending\":false}\n");
    if(n>=5) {
      const auto deep=BrowserRead(current.operation+"/pm-device-deep-result.json");
      assert(deep.find(n==5?"\"rtc_fired\":true":"\"rtc_fired\":false")!=std::string::npos);
      assert(deep.find(n==7?"\"suspended_ns\":-1":"\"suspended_ns\":14000000000")!=std::string::npos);
      const auto preflight=BrowserRead(current.operation+"/pm-device-preflight-result");
      assert(preflight.find(n==7?"RTC_PREFLIGHT fired=0 restored=1":"RTC_PREFLIGHT fired=1 restored=1")!=std::string::npos);
      assert(alarm.writes==(n==7?2u:4u) && !alarm.alarm.enabled && !alarm.alarm.pending && alarm.alarm.at==1700000000);
      if(n==7)assert(!transaction.writes && !transaction.clocks);
    } else assert(alarm.writes==0);
    reset();
  }
  assert(!chmod(options.work.c_str(),0755));assert(!binding.Matches());assert(!chmod(options.work.c_str(),0700));
  const auto moved=options.work+"-old";assert(!rename(options.work.c_str(),moved.c_str()));
  assert(!mkdir(options.work.c_str(),0700));assert(!binding.Matches());
  LinuxBrowserHost real;BrowserBinding rejected(options,real);assert(!rejected.Open() || !rejected.Matches());
  return 0;
}
