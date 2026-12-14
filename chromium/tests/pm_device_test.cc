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
// Explicit development diagnostic; deep sleep additionally requires an owned RTC alarm.
#include "pm_device_transaction.h"
#include "pm_deep_transaction.h"
#include "rtc_alarm_linux.h"
#include "gpu_bound_identity.h"
#include "pm_browser_binding.h"
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <fcntl.h>
#include <fstream>
#include <memory>
#include <sstream>
#include <spawn.h>
#include <sys/stat.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <unistd.h>
#include <vector>

namespace {
struct LinuxPmFiles : pen::diagnostic::DeepPmOperations {
  const char* path(pen::diagnostic::PmFile file) {
    using pen::diagnostic::PmFile;
    switch(file) {
      case PmFile::Test:return "/sys/power/pm_test";
      case PmFile::Times:return "/sys/power/pm_print_times";
      case PmFile::Control:return "/sys/bus/platform/devices/ff320000.gpu/power/control";
      case PmFile::State:return "/sys/power/state";
    }
    std::abort();
  }
  std::string Read(pen::diagnostic::PmFile file) override {return read(path(file));}
  std::string MemSleep() override {return read("/sys/power/mem_sleep");}
  bool Clock(pen::diagnostic::SuspendClock& out) override {
    timespec mono{},boot{};
    if(clock_gettime(CLOCK_MONOTONIC,&mono) || clock_gettime(CLOCK_BOOTTIME,&boot))return false;
    out={mono.tv_sec*1000000000LL+mono.tv_nsec,boot.tv_sec*1000000000LL+boot.tv_nsec};return true;
  }
  bool Write(pen::diagnostic::PmFile file,const std::string& value) override {
    int fd=open(path(file),O_WRONLY|O_CLOEXEC|O_NOFOLLOW);if(fd<0)return false;
    // PM sysfs stores are single transactions; a short/error return is never retried.
    const auto count=write(fd,value.data(),value.size());const int error=errno;
    const bool closed=close(fd)==0;
    if(count!=static_cast<ssize_t>(value.size()))std::fprintf(stderr,"PM write failed file=%d errno=%d\n",static_cast<int>(file),error);
    return count==static_cast<ssize_t>(value.size()) && closed;
  }
};
struct LinuxPm final : LinuxPmFiles,BoundGpuIdentity {
  explicit LinuxPm(char** v):BoundGpuIdentity(v) {}
  bool Admit() override {return matches();}
};
struct BrowserPm final : LinuxPmFiles {
  explicit BrowserPm(pen::diagnostic::BrowserBinding& value):binding(value) {}
  bool Admit() override {return binding.Matches();}
  pen::diagnostic::BrowserBinding& binding;
};
struct LinuxBrowserAudit final : pen::diagnostic::BrowserAuditSource {
  explicit LinuxBrowserAudit(LinuxPmFiles& value):io(value) {}
  std::string Read(pen::diagnostic::PmFile file) override {return pen::diagnostic::BrowserRead(io.path(file));}
  std::string MemSleep() override {return pen::diagnostic::BrowserRead("/sys/power/mem_sleep");}
  LinuxPmFiles& io;
};
bool resumeProbe(const std::string& root,const std::string& work) {
  const auto executable=root+"/libexec/pen-gpu-probe";
  auto entries=pen::diagnostic::BrowserProbeEnvironment(root,work);
  std::vector<char*> environment;
  for(auto& entry:entries)environment.push_back(entry.data());
  environment.push_back(nullptr);
  char card[]="/dev/dri/card0";char* arguments[]={const_cast<char*>(executable.c_str()),card,nullptr};
  pid_t child=-1;
  if(posix_spawn(&child,executable.c_str(),nullptr,nullptr,arguments,environment.data()))return false;
  int status=0;pid_t returned;
  do {returned=waitpid(child,&status,0);}while(returned<0 && errno==EINTR);
  // Actual child return is mandatory; no timeout is treated as resource return.
  return returned==child && WIFEXITED(status) && WEXITSTATUS(status)==0;
}
bool resumeProbe(const std::string& root) {return resumeProbe(root,root+"/work");}
int browserOperationBound(pen::diagnostic::BrowserBinding& binding,pen::diagnostic::DeepPmOperations& io,
    pen::diagnostic::BrowserAuditSource& audit,pen::diagnostic::RtcOperations* rtc) {
  using namespace pen::diagnostic;
  const auto& options=binding.options();if(options.deep!=(rtc!=nullptr))return 2;
  BrowserOperation operation(binding);if(!operation.Prepare())return 2;
  const auto control_identity=operation.ControlIdentity();if(control_identity.empty())return 2;
  const auto actor_birth=birth(std::to_string(getpid()));if(actor_birth.empty())return 2;
  const auto identity=binding.Identity()+"actor_pid="+std::to_string(getpid())+"\nactor_birth="+actor_birth+"\n"+control_identity;
  BrowserOriginal original;
  if(!CaptureBrowserOriginal(audit,rtc,original))return 2;
  if(!PublishBrowserOriginal(operation,identity,original))return 3;
  if(!binding.Matches())return 2;
  if(!operation.Publish("pm-device-test-ready",identity+"phase=ready\n"))return 3;
  // Any non-go command (including cancel\n) ends this one-shot operation without PM IO.
  const bool run=operation.ConsumeGo();
  if(!operation.Publish("pm-device-test-ready",identity+(run?"phase=running\n":"phase=not-run\n")))return 3;
  PmResult result;DeepPmResult deep_result;
  const bool unchanged=run && MatchesBrowserOriginal(audit,rtc,original);
  if(unchanged && options.deep) {
    if(!operation.Publish("pm-device-test-ready",identity+"phase=preflight\n"))return 3;
    const auto preflight=RunRtcProbe(*rtc);
    const std::string record="RTC_PREFLIGHT fired="+std::to_string(preflight.fired)+
      " restored="+std::to_string(preflight.restored)+"\n";
    if(!operation.Publish("pm-device-preflight-result",identity+record))return 3;
    if(preflight.success() && binding.Matches() && MatchesBrowserOriginal(audit,rtc,original)) {
      if(!operation.Publish("pm-device-test-ready",identity+"phase=running\n"))return 3;
      deep_result=RunDeepPmTest(io,*rtc);result=deep_result;
    }
  } else if(unchanged)result=RunDevicePmTest(io);
  if(result.restored && !MatchesBrowserOriginal(audit,rtc,original)) {
    result.restored=false;deep_result.restored=false;
  }
  // The probe is an actual actor child. Its waitpid completes before publishing a result.
  const bool probed=result.success() && binding.Matches() && resumeProbe(options.root,options.work) && binding.Matches();
  if(options.deep) {
    std::ostringstream json;
    json<<"{\"session\":\""<<options.session<<"\",\"generation\":\""<<options.generation
      <<"\",\"owner_pid\":\""<<options.pid<<"\",\"owner_birth\":\""<<options.birth
      <<"\",\"boot\":\""<<options.boot<<"\",\"trial\":\""<<options.trial
      <<"\",\"module_inode\":\""<<options.inode<<"\",\"actor_pid\":\""<<getpid()
      <<"\",\"actor_birth\":\""<<actor_birth<<"\",\"attempted\":"<<(deep_result.attempted?"true":"false")
      <<",\"kernel_returned\":"<<(deep_result.kernel_returned?"true":"false")
      <<",\"restored\":"<<(deep_result.restored?"true":"false")<<",\"rtc_fired\":"<<(deep_result.rtc_fired?"true":"false")
      <<",\"suspended_ns\":"<<deep_result.suspended_ns<<"}\n";
    if(!operation.Publish("pm-device-deep-result.json",json.str()))return 3;
  }
  char text[160];const int size=std::snprintf(text,sizeof(text),
    "PM_DEVICE_TEST attempted=%d kernel_returned=%d restored=%d probe_returned=%d\n",
    result.attempted,result.kernel_returned,result.restored,probed);
  const bool success=result.success() && probed && (!options.deep || deep_result.success());
  if(!operation.Publish("pm-device-test-result",identity+(run?"phase=complete\n":"phase=not-run\n")+std::string(text,size)) ||
      !operation.Publish("pm-device-test-ready",identity+(run?"phase=complete\n":"phase=not-run\n")))return 3;
  std::fputs(text,stdout);return success?0:1;
}
int browserOperation(int argc,char** argv) {
  using namespace pen::diagnostic;
  BrowserOptions options;if(!ParseBrowserOptions(argc,argv,options))return 2;
  LinuxBrowserHost host;BrowserBinding binding(options,host);
  if(!binding.Open() || !binding.Matches())return 2;
  BrowserPm io(binding);LinuxBrowserAudit audit(io);std::unique_ptr<LinuxRtc> rtc;
  if(options.deep) {
    if(read("/sys/class/rtc/rtc0/name")!="rk808-rtc rk808-rtc" ||
        read("/sys/class/rtc/rtc0/device/power/wakeup")!="enabled")return 2;
    rtc=std::make_unique<LinuxRtc>();
  }
  return browserOperationBound(binding,io,audit,rtc.get());
}
}
int main(int argc,char** argv) {
  if(argc>1 && std::string(argv[1])=="--browser-operation")return browserOperation(argc,argv);
  if(argc==3 && std::string(argv[1])=="--rtc-preflight") {
    struct utsname info;
    const auto compatible=read("/sys/firmware/devicetree/base/compatible");
    if(geteuid()!=0 || uname(&info) || std::string(info.machine)!="aarch64" ||
        std::string(info.release)!="5.10.160" || read("/proc/sys/kernel/random/boot_id")!=argv[2] ||
        (compatible.find(std::string("rockchip,rk3562-orange-v10")+'\0')==std::string::npos &&
         compatible.find(std::string("rockchip,rk3562-y02-v10")+'\0')==std::string::npos) ||
        read("/sys/class/rtc/rtc0/name")!="rk808-rtc rk808-rtc" ||
        read("/sys/class/rtc/rtc0/device/power/wakeup")!="enabled")return 2;
    pen::diagnostic::LinuxRtc rtc;
    const auto result=pen::diagnostic::RunRtcProbe(rtc);
    std::printf("RTC_PREFLIGHT fired=%d restored=%d\n",result.fired,result.restored);
    return result.success()?0:1;
  }
  const bool deep=argc==8 && std::string(argv[7])=="--deep";
  if(argc!=7 && !deep)return 2;
  LinuxPm io(argv);
  if(!io.Admit())return 2;
  const auto receipt=io.root+"/work/pm-device-test-result";
  struct stat previous;
  if(!lstat(receipt.c_str(),&previous) || errno!=ENOENT)return 2;
  int control=open((io.root+"/work/pm-device-control").c_str(),O_RDWR|O_CLOEXEC|O_NOFOLLOW);
  if(control<0)return 2;
  struct stat pipe;
  if(fstat(control,&pipe) || !S_ISFIFO(pipe.st_mode) || (pipe.st_mode&0777)!=0600) {close(control);return 2;}
  const auto identity=std::to_string(getpid())+"\n"+birth(std::to_string(getpid()))+"\n"+io.boot+"\n"+io.inode+"\n"+io.trial+"\n";
  if(!publish(io.root+"/work/pm-device-test-ready",identity+"ready\n")) {close(control);return 3;}
  // Only one command is consumed. A repeated go cannot execute a second PM cycle.
  char command[3];ssize_t count;
  do {count=::read(control,command,sizeof(command));}while(count<0 && errno==EINTR);
  close(control);
  const bool run=count==3 && std::string(command,count)=="go\n";
  if(!publish(io.root+"/work/pm-device-test-ready",identity+"running\n"))return 3;
  pen::diagnostic::PmResult result;pen::diagnostic::DeepPmResult deep_result;
  if(run && deep) {
    if(read("/sys/class/rtc/rtc0/name")!="rk808-rtc rk808-rtc" ||
        read("/sys/class/rtc/rtc0/device/power/wakeup")!="enabled")return 2;
    pen::diagnostic::LinuxRtc rtc;
    deep_result=pen::diagnostic::RunDeepPmTest(io,rtc);result=deep_result;
  } else if(run)result=pen::diagnostic::RunDevicePmTest(io);
  const bool probed=result.success() && io.Admit() && resumeProbe(io.root);
  bool deep_published=true;
  if(deep) {
    char json[256];std::snprintf(json,sizeof(json),
        "{\"attempted\":%s,\"kernel_returned\":%s,\"restored\":%s,\"rtc_fired\":%s,\"suspended_ns\":%lld}\n",
        deep_result.attempted?"true":"false",deep_result.kernel_returned?"true":"false",
        deep_result.restored?"true":"false",deep_result.rtc_fired?"true":"false",
        static_cast<long long>(deep_result.suspended_ns));
    deep_published=publish(io.root+"/work/pm-device-deep-result.json",json);
  }
  char text[160];
  const int size=std::snprintf(text,sizeof(text),"PM_DEVICE_TEST attempted=%d kernel_returned=%d restored=%d probe_returned=%d\n",
      result.attempted,result.kernel_returned,result.restored,probed);
  const bool published=publish(receipt,std::string(text,size));
  std::fputs(text,stdout);
  if(!published || !deep_published)return 3;
  return result.success() && probed && (!deep || deep_result.success())?0:1;
}
