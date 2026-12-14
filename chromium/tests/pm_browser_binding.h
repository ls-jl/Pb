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
// Diagnostic binding only. A supervisor must retain/reap this actor and its probe
// before changing the owner generation; this is not a live-browser PM controller.
#ifndef PEN_PM_BROWSER_BINDING_H_
#define PEN_PM_BROWSER_BINDING_H_
#include "../runtime/pen-gpu-stock-profile.h"
#include "../shared/pen-process-stamp.h"
#include "pm_device_transaction.h"
#include "rtc_alarm_transaction.h"
#include <algorithm>
#include <array>
#include <climits>
#include <map>
#include <sys/stat.h>
#include <sys/utsname.h>
#include <vector>

namespace pen::diagnostic {
struct BrowserOptions {
  std::string root,work,operation,session,generation,pid,birth,boot,trial,inode;
  bool deep=false;
};
inline bool BrowserHex(const std::string& value,size_t length) {
  return value.size()==length && value.find_first_not_of("0123456789abcdef")==std::string::npos;
}
inline bool BrowserNumber(const std::string& value,uint64_t maximum=UINT64_MAX) {
  uint64_t number=0;
  return !value.empty() && value.front()!='0' && pen::StampNumber(value,number) && number<=maximum;
}
inline bool BrowserPath(const std::string& path) {
  if(path.size()<2 || path.size()>=PATH_MAX || path.front()!='/' || path.back()=='/' ||
      std::any_of(path.begin(),path.end(),[](unsigned char c) {return c<32 || c==127;}))return false;
  std::istringstream parts(path.substr(1));std::string part;
  while(std::getline(parts,part,'/'))if(part.empty() || part=="." || part=="..")return false;
  return true;
}
inline bool BrowserBelow(const std::string& path,const std::string& parent) {
  return path==parent || path.rfind(parent+"/",0)==0;
}
inline bool ValidBrowserOptions(const BrowserOptions& options) {
  std::string boot=options.boot;
  if(boot.size()!=36)return false;
  for(size_t at:{23u,18u,13u,8u}) {if(boot[at]!='-')return false;boot.erase(at,1);}
  return BrowserPath(options.root) && BrowserPath(options.work) && BrowserPath(options.operation) &&
    !BrowserBelow(options.work,options.root) && !BrowserBelow(options.root,options.work) &&
    options.operation.substr(0,options.operation.rfind('/'))==options.work &&
    options.operation.size()-options.work.size()-1<=NAME_MAX &&
    BrowserHex(options.session,32) && BrowserHex(options.trial,16) && BrowserHex(boot,32) &&
    BrowserNumber(options.generation,UINT_MAX) && BrowserNumber(options.pid,INT_MAX) && options.pid!="1" &&
    BrowserNumber(options.birth) && BrowserNumber(options.inode);
}
inline bool ParseBrowserOptions(int argc,char** argv,BrowserOptions& output) {
  if(argc!=24 || std::string(argv[1])!="--browser-operation")return false;
  std::map<std::string,std::string> fields;
  for(int n=2;n<argc;n+=2)if(!fields.emplace(argv[n],argv[n+1]).second)return false;
  const std::vector<std::string> keys={"--runtime-root","--browser-work","--operation-dir","--session",
    "--generation","--owner-pid","--owner-birth","--boot","--trial","--module-inode","--pm-mode"};
  // There are eleven named pairs; no positional aliases, inherited values or fallback paths.
  if(fields.size()!=keys.size())return false;
  for(const auto& key:keys)if(!fields.count(key))return false;
  BrowserOptions options;
  options.root=fields["--runtime-root"];options.work=fields["--browser-work"];
  options.operation=fields["--operation-dir"];options.session=fields["--session"];
  options.generation=fields["--generation"];options.pid=fields["--owner-pid"];
  options.birth=fields["--owner-birth"];options.boot=fields["--boot"];
  options.trial=fields["--trial"];options.inode=fields["--module-inode"];
  if(!ValidBrowserOptions(options) ||
      (fields["--pm-mode"]!="devices" && fields["--pm-mode"]!="deep"))return false;
  options.deep=fields["--pm-mode"]=="deep";output=options;return true;
}
inline std::string BrowserCanonical(const std::string& path) {
  char result[PATH_MAX];return realpath(path.c_str(),result)?result:"";
}
inline std::string BrowserReadFd(int fd,size_t maximum=65536) {
  std::string value;char buffer[4096];
  for(;;) {
    const auto count=::read(fd,buffer,sizeof(buffer));
    if(count<0 && errno==EINTR)continue;
    if(count<0 || value.size()+static_cast<size_t>(count)>maximum)return {};
    if(!count)return value;
    value.append(buffer,static_cast<size_t>(count));
  }
}
inline std::string BrowserRead(const std::string& path) {
  int fd=open(path.c_str(),O_RDONLY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC);
  if(fd<0)return {};
  const auto value=BrowserReadFd(fd);close(fd);return value;
}
inline std::string BrowserText(const std::string& path) {
  auto value=BrowserRead(path);if(!value.empty() && value.back()=='\n')value.pop_back();return value;
}
inline std::string BrowserExecutable(const std::string& pid) {
  char executable[PATH_MAX];
  const auto size=readlink(("/proc/"+pid+"/exe").c_str(),executable,sizeof(executable));
  return size>0 && size<static_cast<ssize_t>(sizeof(executable))?std::string(executable,size):std::string();
}
struct BrowserModuleIdentity {std::string device,inode;};
struct BrowserEvidence {
  uid_t uid=static_cast<uid_t>(-1);
  std::string machine,kernel,compatible,owner_executable,owner_birth,boot,driver_module,driver_override;
  uint32_t actor_parent=0,owner_parent=0;
  std::string supervisor_executable,supervisor_birth;
  bool supervisor_live=false;
  bool owner_live=false,mali=false;
  std::array<BrowserModuleIdentity,3> modules;
};
struct BrowserHost {
  virtual ~BrowserHost()=default;
  virtual bool Observe(const BrowserOptions&,BrowserEvidence&)=0;
};
struct LinuxBrowserHost final : BrowserHost {
  bool Observe(const BrowserOptions& options,BrowserEvidence& out) override {
    struct utsname info{};if(uname(&info))return false;
    out={};out.uid=geteuid();out.machine=info.machine;out.kernel=info.release;
    out.compatible=BrowserRead("/sys/firmware/devicetree/base/compatible");
    out.boot=BrowserText("/proc/sys/kernel/random/boot_id");
    uint64_t pid=0;if(!pen::StampNumber(options.pid,pid) || pid>INT_MAX)return false;
    pen::ProcessStamp stamp;
    out.owner_live=pen::ReadProcessStamp(static_cast<uint32_t>(pid),stamp);
    if(out.owner_live) {out.owner_birth=std::to_string(stamp.birth);out.owner_parent=stamp.parent;}
    out.owner_executable=BrowserExecutable(options.pid);
    out.actor_parent=static_cast<uint32_t>(getppid());
    out.supervisor_live=pen::ReadProcessStamp(out.actor_parent,stamp);
    if(out.supervisor_live)out.supervisor_birth=std::to_string(stamp.birth);
    out.supervisor_executable=BrowserExecutable(std::to_string(out.actor_parent));
    constexpr const char* device="/sys/bus/platform/devices/ff320000.gpu";
    out.driver_module=BrowserCanonical(std::string(device)+"/driver/module");
    out.driver_override=BrowserText(std::string(device)+"/driver_override");
    struct stat st{};out.mali=!lstat("/dev/mali0",&st) && S_ISCHR(st.st_mode);
    for(unsigned n=0;n<3;++n) {
      if(stat((std::string("/sys/module/")+pen::gpu::kModules[n].name).c_str(),&st) || !S_ISDIR(st.st_mode))return false;
      out.modules[n]={std::to_string(st.st_dev),std::to_string(st.st_ino)};
    }
    return out.actor_parent==static_cast<uint32_t>(getppid());
  }
};
inline bool BrowserDirectory(int fd,bool private_mode) {
  struct stat st{};
  return fd>=0 && !fstat(fd,&st) && S_ISDIR(st.st_mode) && !(st.st_mode&0022) &&
    (st.st_uid==0 || st.st_uid==geteuid()) &&
    (!private_mode || ((st.st_mode&07777)==0700 && st.st_uid==geteuid()));
}
inline bool BrowserSameDirectory(int fd,const std::string& path,bool private_mode) {
  struct stat held{},now{};
  return BrowserDirectory(fd,private_mode) && BrowserCanonical(path)==path &&
    !fstat(fd,&held) && !lstat(path.c_str(),&now) && S_ISDIR(now.st_mode) &&
    held.st_dev==now.st_dev && held.st_ino==now.st_ino;
}
inline std::string BrowserPrivateRead(int directory,const char* name,bool private_mode=true) {
  int fd=openat(directory,name,O_RDONLY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC);
  if(fd<0)return {};
  struct stat before{},after{};
  bool safe=!fstat(fd,&before) && S_ISREG(before.st_mode) && before.st_nlink==1 &&
    before.st_size>=0 && before.st_size<=65536 && !(before.st_mode&0022) &&
    (before.st_uid==0 || before.st_uid==geteuid()) &&
    (!private_mode || ((before.st_mode&07777)==0600 && before.st_uid==geteuid()));
  auto value=safe?BrowserReadFd(fd):std::string();
  safe=safe && !fstat(fd,&after) && before.st_dev==after.st_dev && before.st_ino==after.st_ino &&
    before.st_size==after.st_size && before.st_mtim.tv_sec==after.st_mtim.tv_sec &&
    before.st_mtim.tv_nsec==after.st_mtim.tv_nsec && before.st_ctim.tv_sec==after.st_ctim.tv_sec &&
    before.st_ctim.tv_nsec==after.st_ctim.tv_nsec;
  close(fd);return safe?value:std::string();
}
inline bool BrowserJournal(const std::string& text,std::map<std::string,std::string>& fields) {
  if(text.empty() || text.size()>65536 || text.back()!='\n' || text.find('\0')!=std::string::npos ||
      text.find('\r')!=std::string::npos)return false;
  std::istringstream lines(text);std::string line;
  if(!std::getline(lines,line) || line!="[owner]")return false;
  fields.clear();
  while(std::getline(lines,line)) {
    const auto equals=line.find('=');
    if(equals==std::string::npos || !fields.emplace(line.substr(0,equals),line.substr(equals+1)).second)return false;
  }
  const std::vector<std::string> keys={"version","boot","session","generation","pid","birth","trial",
    "phase","operation","borrowed","uncertain","reason","module0","module1","module2"};
  if(fields.size()!=keys.size())return false;
  for(const auto& key:keys)if(!fields.count(key))return false;
  return true;
}
class BrowserBinding {
 public:
  BrowserBinding(const BrowserOptions& options,BrowserHost& host):options_(options),host_(host) {}
  ~BrowserBinding() {if(root_>=0)close(root_);if(work_>=0)close(work_);}
  BrowserBinding(const BrowserBinding&)=delete;
  BrowserBinding& operator=(const BrowserBinding&)=delete;
  bool Open() {
    if(!ValidBrowserOptions(options_) || root_>=0 || work_>=0 || BrowserCanonical(options_.root)!=options_.root ||
        BrowserCanonical(options_.work)!=options_.work)return false;
    root_=open(options_.root.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    work_=open(options_.work.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    return BrowserDirectory(root_,false) && BrowserDirectory(work_,true);
  }
  bool Matches() {
    if(!BrowserSameDirectory(root_,options_.root,false) || !BrowserSameDirectory(work_,options_.work,true) ||
        BrowserPrivateRead(root_,"gpu-kernel-policy",false)!=std::string(pen::gpu::kKernelPolicy)+"\n" ||
        BrowserPrivateRead(root_,"gpu-owner-protocol",false)!="native-v1\n")return false;
    const auto journal=BrowserPrivateRead(work_,"gpu-owner-state");
    const auto ready=options_.session+"\n"+options_.generation+"\n"+options_.pid+"\ngpu";
    if(BrowserPrivateRead(work_,"browser-session")!=options_.session || BrowserPrivateRead(work_,"gpu-owner-ready")!=ready)return false;
    std::map<std::string,std::string> fields;
    if(!BrowserJournal(journal,fields) || fields["version"]!="1" || fields["boot"]!=options_.boot ||
        fields["session"]!=options_.session || fields["generation"]!=options_.generation ||
        fields["pid"]!=options_.pid || fields["birth"]!=options_.birth || fields["trial"]!=options_.trial ||
        fields["phase"]!="ready" || fields["operation"]!="-1" || fields["borrowed"]!="0" ||
        fields["uncertain"]!="0" || fields["reason"]!="stock-admitted")return false;
    BrowserEvidence evidence;
    if(!host_.Observe(options_,evidence) || evidence.uid!=0 || evidence.machine!="aarch64" || evidence.kernel!="5.10.160" ||
        evidence.boot!=options_.boot || !evidence.owner_live || evidence.owner_birth!=options_.birth ||
        evidence.actor_parent<=1 || evidence.actor_parent!=static_cast<uint32_t>(getppid()) ||
        evidence.owner_parent!=evidence.actor_parent || !evidence.supervisor_live ||
        evidence.supervisor_executable!=options_.root+"/browser-supervisor" ||
        !BrowserNumber(evidence.supervisor_birth) ||
        (!supervisor_birth_.empty() && (supervisor_birth_!=evidence.supervisor_birth || supervisor_pid_!=evidence.actor_parent)) ||
        evidence.owner_executable!=options_.root+"/libexec/pen-gpu-owner" || !evidence.mali ||
        evidence.driver_module!="/sys/module/bifrost_kbase" || evidence.driver_override!="pen-mali-"+options_.trial ||
        evidence.modules[2].inode!=options_.inode || evidence.compatible.empty() || evidence.compatible.back()!='\0')return false;
    unsigned targets=0;std::istringstream compatibles(evidence.compatible);std::string compatible;
    while(std::getline(compatibles,compatible,'\0')) {
      if(compatible=="rockchip,rk3562-y07-v10")return false;
      for(const auto& target:pen::gpu::kTargets)if(compatible==target.compatible)++targets;
    }
    if(targets!=1)return false;
    for(unsigned n=0;n<3;++n) {
      const auto& module=evidence.modules[n];const auto& pin=pen::gpu::kModules[n];
      if(!BrowserNumber(module.device) || !BrowserNumber(module.inode) ||
          fields["module"+std::to_string(n)]!=std::string(pin.sha)+":"+module.device+":"+module.inode+":"+pin.note)return false;
    }
    // Re-read the owner's atomic publications after the hardware observation.
    if(BrowserPrivateRead(work_,"gpu-owner-state")!=journal || BrowserPrivateRead(work_,"gpu-owner-ready")!=ready ||
        BrowserPrivateRead(work_,"browser-session")!=options_.session || !BrowserSameDirectory(work_,options_.work,true) ||
        evidence.actor_parent!=static_cast<uint32_t>(getppid()))return false;
    supervisor_pid_=evidence.actor_parent;supervisor_birth_=evidence.supervisor_birth;return true;
  }
  const BrowserOptions& options() const {return options_;}
  int work() const {return work_;}
  std::string Identity() const {
    return "runtime_root="+options_.root+"\nbrowser_work="+options_.work+
      "\nsession="+options_.session+"\ngeneration="+options_.generation+"\nowner_pid="+options_.pid+
      "\nowner_birth="+options_.birth+"\nboot="+options_.boot+"\ntrial="+options_.trial+
      "\nmodule_inode="+options_.inode+"\npm_mode="+(options_.deep?"deep":"devices")+
      "\nsupervisor_pid="+std::to_string(supervisor_pid_)+"\nsupervisor_birth="+supervisor_birth_+
      "\noperation_dir="+options_.operation+"\n";
  }
 private:
  const BrowserOptions options_;BrowserHost& host_;int root_=-1,work_=-1;
  uint32_t supervisor_pid_=0;std::string supervisor_birth_;
};
inline std::vector<std::string> BrowserProbeEnvironment(const std::string& root,const std::string& work) {
  return {"PATH=/usr/bin:/bin","LANG=C","HOME="+work,
    "LD_LIBRARY_PATH="+root+"/gpu/mali/lib:"+root+"/lib",
    "LD_PRELOAD="+root+"/gpu/mali/lib/libpen-mali-gbm-compat.so"};
}
class BrowserOperation {
 public:
  explicit BrowserOperation(BrowserBinding& binding):binding_(binding) {}
  ~BrowserOperation() {if(control_>=0)close(control_);if(directory_>=0)close(directory_);}
  BrowserOperation(const BrowserOperation&)=delete;
  BrowserOperation& operator=(const BrowserOperation&)=delete;
  bool Prepare() {
    if(prepared_ || !binding_.Matches())return false;
    prepared_=true;
    const auto& options=binding_.options();const auto name=options.operation.substr(options.work.size()+1);
    // Never remove this directory, even after failure: its existence prevents replay.
    if(mkdirat(binding_.work(),name.c_str(),0700))return false;
    directory_=openat(binding_.work(),name.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    if(!BrowserSameDirectory(directory_,options.operation,true) ||
        mkfifoat(directory_,"pm-device-control",0600))return false;
    control_=openat(directory_,"pm-device-control",O_RDWR|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC);
    struct stat st{};
    if(control_<0 || fstat(control_,&st) || !S_ISFIFO(st.st_mode) || st.st_nlink!=1 ||
        st.st_uid!=geteuid() || (st.st_mode&07777)!=0600)return false;
    const int flags=fcntl(control_,F_GETFL);
    return flags>=0 && !fcntl(control_,F_SETFL,flags&~O_NONBLOCK);
  }
  bool ConsumeGo() {
    if(consumed_ || control_<0)return false;
    consumed_=true;char bytes[4];ssize_t count;
    do {count=::read(control_,bytes,sizeof(bytes));}while(count<0 && errno==EINTR);
    close(control_);control_=-1;
    return count==3 && std::string(bytes,3)=="go\n" && binding_.Matches() &&
      BrowserSameDirectory(directory_,binding_.options().operation,true);
  }
  std::string ControlIdentity() const {
    struct stat st{};
    if(control_<0 || fstat(control_,&st) || !S_ISFIFO(st.st_mode))return {};
    return "control_device="+std::to_string(st.st_dev)+"\ncontrol_inode="+std::to_string(st.st_ino)+"\n";
  }
  bool Publish(const std::string& name,const std::string& value) {
    const std::vector<std::string> names={"pm-device-test-ready","pm-device-test-result","pm-device-deep-result.json",
      "pm-device-preflight-result",
      "pm-test.original","pm-print-times.original","gpu-power-control.original","pm-state.original",
      "mem-sleep.original","rtc-original.json","pm-original-ready"};
    if(directory_<0 || std::find(names.begin(),names.end(),name)==names.end() ||
        !BrowserSameDirectory(directory_,binding_.options().operation,true))return false;
    const auto temporary=name+".tmp";
    int fd=openat(directory_,temporary.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if(fd<0)return false;
    bool ok=write(fd,value.data(),value.size())==static_cast<ssize_t>(value.size()) && !fsync(fd);
    if(close(fd))ok=false;
    // Only the phase publication may change. Results and original evidence are immutable.
    if(ok)ok=name=="pm-device-test-ready" ? !renameat(directory_,temporary.c_str(),directory_,name.c_str()) :
      !linkat(directory_,temporary.c_str(),directory_,name.c_str(),0);
    unlinkat(directory_,temporary.c_str(),0);
    if(ok)ok=!fsync(directory_);
    return ok;
  }
 private:
  BrowserBinding& binding_;int directory_=-1,control_=-1;bool prepared_=false,consumed_=false;
};
struct BrowserAuditSource {
  virtual ~BrowserAuditSource()=default;
  virtual std::string Read(PmFile)=0;
  virtual std::string MemSleep()=0;
};
struct BrowserOriginal {
  std::string test,times,control,state,mem_sleep;
  bool deep=false;RtcAlarm alarm;
};
inline std::string BrowserStripNewline(std::string value) {
  if(!value.empty() && value.back()=='\n')value.pop_back();
  return value;
}
inline bool CaptureBrowserOriginal(BrowserAuditSource& io,RtcOperations* rtc,BrowserOriginal& output) {
  BrowserOriginal original;
  original.test=io.Read(PmFile::Test);original.times=io.Read(PmFile::Times);
  original.control=io.Read(PmFile::Control);original.state=io.Read(PmFile::State);
  const auto times=BrowserStripNewline(original.times),control=BrowserStripNewline(original.control);
  bool mem=false;std::istringstream states(original.state);std::string word;
  while(states>>word)if(word=="mem")mem=true;
  if(SelectedPmTest(original.test)!="none" || (times!="0" && times!="1") ||
      (control!="auto" && control!="on") || !mem)return false;
  original.deep=rtc!=nullptr;
  if(rtc) {
    original.mem_sleep=io.MemSleep();
    if(SelectedPmTest(original.mem_sleep)!="deep" || !rtc->ReadAlarm(original.alarm) ||
        original.alarm.enabled || original.alarm.pending)return false;
  }
  output=original;return true;
}
inline bool MatchesBrowserOriginal(BrowserAuditSource& io,RtcOperations* rtc,const BrowserOriginal& original) {
  BrowserOriginal now;
  return CaptureBrowserOriginal(io,rtc,now) && now.test==original.test && now.times==original.times &&
    now.control==original.control && now.state==original.state && now.deep==original.deep &&
    (!now.deep || (now.mem_sleep==original.mem_sleep && SameAlarm(now.alarm,original.alarm)));
}
inline bool PublishBrowserOriginal(BrowserOperation& operation,const std::string& identity,const BrowserOriginal& original) {
  if(!operation.Publish("pm-test.original",original.test) || !operation.Publish("pm-print-times.original",original.times) ||
      !operation.Publish("gpu-power-control.original",original.control) || !operation.Publish("pm-state.original",original.state))return false;
  if(original.deep && (!operation.Publish("mem-sleep.original",original.mem_sleep) ||
      !operation.Publish("rtc-original.json","{\"at\":"+std::to_string(original.alarm.at)+
        ",\"enabled\":false,\"pending\":false}\n")))return false;
  // This last, fsynced publication commits the complete original snapshot before ready/go.
  return operation.Publish("pm-original-ready",identity+"originals=committed\n");
}
}  // namespace pen::diagnostic
#endif
