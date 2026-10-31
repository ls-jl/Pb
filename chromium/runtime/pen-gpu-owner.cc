// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Native GPU/session owner. Kernel operations are synchronous and never forced.
#include "pen-gpu-owner-state.h"
#ifdef PEN_GPU_DIAGNOSTIC_OWNER
#include "pen-gpu-diagnostic-profile.h"
#else
#include "pen-gpu-stock-profile.h"
#endif
#include "pen_exit.h"
#include <glib.h>
#include <cerrno>
#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <dirent.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <sstream>
#include <set>
#include <string>
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/utsname.h>
#include <sys/wait.h>
#include <thread>
#include <unistd.h>
#include <vector>

namespace {
using namespace pen::gpu;
using Clock=std::chrono::steady_clock;
volatile sig_atomic_t stopping=0;
void stopSignal(int) {stopping=1;}
constexpr const char* kDevice="/sys/bus/platform/devices/ff320000.gpu";
std::string readFile(const std::string& path,size_t maximum=4096) {
  int fd=open(path.c_str(),O_RDONLY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC);
  if(fd<0)return {};
  std::string result;char bytes[4096];
  for(;;) {
    ssize_t count=read(fd,bytes,sizeof(bytes));
    if(count<0 && errno==EINTR)continue;
    if(count<0 || result.size()+static_cast<size_t>(count)>maximum) {result.clear();break;}
    if(!count)break;
    result.append(bytes,static_cast<size_t>(count));
  }
  close(fd);return result;
}
std::string text(const std::string& path) {
  auto value=readFile(path);
  if(!value.empty() && value.back()=='\n')value.pop_back();
  return value;
}
bool absent(const std::string& path) {struct stat st;return lstat(path.c_str(),&st) && errno==ENOENT;}
std::string canonical(const std::string& path) {
  char resolved[PATH_MAX];return realpath(path.c_str(),resolved)?resolved:"";
}
bool decimal(const std::string& value,unsigned long long& number) {
  if(value.empty() || value.find_first_not_of("0123456789")!=std::string::npos)return false;
  char* end=nullptr;errno=0;number=std::strtoull(value.c_str(),&end,10);
  return !errno && end && !*end;
}
bool hex(const std::string& value,size_t size) {
  return value.size()==size && value.find_first_not_of("0123456789abcdef")==std::string::npos;
}
bool uuid(const std::string& value) {
  if(value.size()!=36)return false;
  std::string plain;
  for(size_t index=0;index<value.size();++index) {
    if(index==8 || index==13 || index==18 || index==23) {if(value[index]!='-')return false;}
    else plain+=value[index];
  }
  return hex(plain,32);
}
bool priorClear(const std::string& raw,const std::string& boot) {
  if(raw.empty())return true;
  if(raw.rfind("[owner]\nversion=1\n",0)!=0 || raw.find('\0')!=std::string::npos ||
      std::count(raw.begin(),raw.end(),'\n')!=16)return false;
  GKeyFile* file=g_key_file_new();GError* error=nullptr;
  bool ok=g_key_file_load_from_data(file,raw.data(),raw.size(),G_KEY_FILE_NONE,&error);
  if(error)g_error_free(error);
  gsize length=0;gchar** keys=ok?g_key_file_get_keys(file,"owner",&length,nullptr):nullptr;
  const std::set<std::string> expected={"version","boot","session","generation","pid","birth","trial",
      "phase","operation","borrowed","uncertain","reason","module0","module1","module2"};
  std::set<std::string> actual;for(gsize index=0;keys && index<length;++index)actual.insert(keys[index]);
  ok=ok && length==expected.size() && actual==expected;g_strfreev(keys);
  auto value=[&](const char* key) {
    gchar* text=g_key_file_get_string(file,"owner",key,nullptr);
    std::string result=text?text:"";g_free(text);return result;
  };
  unsigned long long parsed=0;
  const auto phase=value("phase");
  const std::set<std::string> phases={"idle","admitting","loading","probing","ready","removing","retained","complete"};
  ok=ok && uuid(value("boot")) && hex(value("session"),32) && hex(value("trial"),16) &&
      decimal(value("generation"),parsed) && parsed>0 && parsed<=UINT_MAX &&
      decimal(value("pid"),parsed) && parsed>1 && decimal(value("birth"),parsed) && parsed>0 &&
      phases.count(phase) && (value("borrowed")=="0" || value("borrowed")=="1") &&
      (value("uncertain")=="0" || value("uncertain")=="1");
  bool noOwned=true;
  for(unsigned index=0;index<3;++index) {
    auto record=value(("module"+std::to_string(index)).c_str());
    auto end=record.find(':');
    if(end==std::string::npos)ok=ok && hex(record,64);
    else {noOwned=false;ok=ok && end==64 && hex(record.substr(0,end),64);}
  }
  if(value("boot")==boot)ok=ok && phase=="complete" && value("uncertain")=="0" && value("operation")=="-1" && noOwned;
  g_key_file_free(file);return ok;
}
std::string digest(const std::string& bytes) {
  char* value=g_compute_checksum_for_data(G_CHECKSUM_SHA256,
      reinterpret_cast<const guchar*>(bytes.data()),bytes.size());
  std::string result=value?value:"";g_free(value);return result;
}
std::string digestFd(int fd,size_t limit) {
  if(lseek(fd,0,SEEK_SET)<0)return {};
  GChecksum* checksum=g_checksum_new(G_CHECKSUM_SHA256);
  if(!checksum)return {};
  char bytes[65536];size_t size=0;bool ok=true;
  for(;;) {
    ssize_t count=read(fd,bytes,sizeof(bytes));
    if(count<0 && errno==EINTR)continue;
    if(count<0 || size+static_cast<size_t>(count)>limit) {ok=false;break;}
    if(!count)break;
    size+=static_cast<size_t>(count);
    g_checksum_update(checksum,reinterpret_cast<const guchar*>(bytes),count);
  }
  std::string result=ok?g_checksum_get_string(checksum):"";
  g_checksum_free(checksum);return result;
}
bool sameFile(const struct stat& a,const struct stat& b) {
  return a.st_dev==b.st_dev && a.st_ino==b.st_ino && a.st_size==b.st_size &&
      a.st_mtim.tv_sec==b.st_mtim.tv_sec && a.st_mtim.tv_nsec==b.st_mtim.tv_nsec &&
      a.st_ctim.tv_sec==b.st_ctim.tv_sec && a.st_ctim.tv_nsec==b.st_ctim.tv_nsec;
}
bool safeDirectory(const std::string& path,bool privateMode=false) {
  struct stat st;
  return canonical(path)==path && !lstat(path.c_str(),&st) && S_ISDIR(st.st_mode) &&
      (st.st_uid==0 || st.st_uid==geteuid()) && !(st.st_mode&0022) &&
      (!privateMode || ((st.st_mode&0777)==0700 && st.st_uid==geteuid()));
}
bool verifySourceManifest(const std::string& root,const std::string& expected) {
  int directory=open(root.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
  if(directory<0)return false;
  for(const char* part:{"share","licenses","pen-gpu-kernel"}) {
    int next=openat(directory,part,O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
    close(directory);directory=next;
    struct stat st;
    if(directory<0)return false;
    if(fstat(directory,&st) || (st.st_mode&0022) || (st.st_uid!=0 && st.st_uid!=geteuid())) {
      close(directory);return false;
    }
  }
  int fd=openat(directory,"SOURCE-MANIFEST.json",O_RDONLY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC);
  close(directory);
  if(fd<0)return false;
  struct stat before,after;
  bool ok=!fstat(fd,&before) && S_ISREG(before.st_mode) && !(before.st_mode&0022) &&
      (before.st_uid==0 || before.st_uid==geteuid()) && digestFd(fd,1024*1024)==expected &&
      !fstat(fd,&after) && sameFile(before,after);
  close(fd);return ok;
}
std::string birth(pid_t pid) {
  std::string data=readFile("/proc/"+std::to_string(pid)+"/stat");
  auto end=data.rfind(')');
  if(end==std::string::npos)return {};
  std::istringstream fields(data.substr(end+1));std::string value;
  for(unsigned index=0;index<20;++index)if(!(fields>>value))return {};
  return value;
}
struct GroupObservation {
  pid_t pid=-1;
  const char* stage="none";
  int error=0;
  ssize_t count=-1;
};
void reportGroupFailure(pid_t group,const GroupObservation& observation) {
  std::fprintf(stderr,"Pen process group blocked: group=%ld pid=%ld stage=%s errno=%d count=%ld\n",
      static_cast<long>(group),static_cast<long>(observation.pid),observation.stage,
      observation.error,static_cast<long>(observation.count));
}
bool groupBusy(pid_t group,GroupObservation* observation=nullptr) {
  GroupObservation failure;
  bool busy=false;
  auto blocked=[&](pid_t pid,const char* stage,int error,ssize_t count=-1) {
    if(!busy)failure={pid,stage,error,count};
    busy=true;
  };
  if(group<=1) {
    if(observation)*observation={-1,"group",EINVAL,-1};
    return true;
  }
  DIR* directory=opendir("/proc");
  if(!directory) {
    if(observation)*observation={-1,"opendir",errno,-1};
    return true;
  }
  for(;;) {
    errno=0;dirent* entry=readdir(directory);
    if(!entry) {if(errno)blocked(-1,"readdir",errno);break;}
    char* end=nullptr;errno=0;
    long pid=std::strtol(entry->d_name,&end,10);
    if(!end || *end || pid<=1)continue;
    if(errno==ERANGE || pid>INT_MAX) {blocked(-1,"pid",ERANGE);break;}
    pid_t membership;
    do {membership=getpgid(static_cast<pid_t>(pid));}while(membership<0 && errno==EINTR);
    if(membership<0) {
      if(errno==ESRCH)continue;
      blocked(static_cast<pid_t>(pid),"getpgid",errno);break;
    }
    if(membership!=group)continue;
    int fd=open((std::string("/proc/")+entry->d_name+"/stat").c_str(),O_RDONLY|O_CLOEXEC);
    if(fd<0) {
      if(errno==ENOENT || errno==ESRCH)continue;
      blocked(static_cast<pid_t>(pid),"open",errno);break;
    }
    char data[4096];ssize_t count;
    do {count=read(fd,data,sizeof(data)-1);}while(count<0 && errno==EINTR);
    const int readError=count<0?errno:0;
    const bool closed=close(fd)==0;
    if(!closed) {blocked(static_cast<pid_t>(pid),"close",errno,count);break;}
    if(count<0 && readError==ESRCH)continue;
    if(count<1 || count>=static_cast<ssize_t>(sizeof(data)-1)) {
      blocked(static_cast<pid_t>(pid),"read",count<0?readError:(count?EOVERFLOW:EIO),count);break;
    }
    data[count]=0;
    const char* command=std::strrchr(data,')');
    char state=0;long parent=0,pgid=0;
    if(!command || std::sscanf(command+1," %c %ld %ld",&state,&parent,&pgid)!=3 || pgid<=0 || pgid>INT_MAX) {
      blocked(static_cast<pid_t>(pid),"parse",EINVAL,count);break;
    }
    if(pgid==group && state!='Z' && state!='X') {blocked(static_cast<pid_t>(pid),"member",0,count);break;}
  }
  if(closedir(directory))blocked(-1,"closedir",errno);
  if(observation)*observation=failure;
  return busy;
}
const char* phaseName(Phase phase) {
  switch(phase) {
    case Phase::Idle:return "idle";case Phase::Admitting:return "admitting";
    case Phase::Loading:return "loading";case Phase::Probing:return "probing";
    case Phase::Ready:return "ready";case Phase::Removing:return "removing";
    case Phase::Retained:return "retained";case Phase::Complete:return "complete";
  }
  return "invalid";
}

class LinuxOperations final : public Operations {
 public:
  LinuxOperations(std::string root,std::string work,std::string session,unsigned generation,int directory)
      :root_(std::move(root)),work_(std::move(work)),session_(std::move(session)),generation_(generation),directory_(directory) {
    boot_=text("/proc/sys/kernel/random/boot_id");
    int random=open("/dev/urandom",O_RDONLY|O_CLOEXEC);unsigned char bytes[8];
    if(random>=0 && read(random,bytes,sizeof(bytes))==static_cast<ssize_t>(sizeof(bytes))) {
      char token[17];for(unsigned index=0;index<8;++index)std::snprintf(token+index*2,3,"%02x",bytes[index]);
      token_=token;
    }
    if(random>=0)close(random);
  }
  ~LinuxOperations() override {for(int fd:fds_)if(fd>=0)close(fd);}
  bool Store(const char* name,const std::string& data) {
    if(!name || (std::strcmp(name,"gpu-owner-state") && std::strcmp(name,"gpu-owner-ready") &&
        std::strcmp(name,"gpu-owner-exit")) || data.size()>4096)return false;
    const std::string stage=std::string(name)+"."+token_+"."+std::to_string(++sequence_);
    int fd=openat(directory_,stage.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
    if(fd<0)return false;
    bool ok=true;size_t at=0;
    while(at<data.size()) {
      ssize_t count=write(fd,data.data()+at,data.size()-at);
      if(count<0 && errno==EINTR)continue;
      if(count<=0) {ok=false;break;}
      at+=static_cast<size_t>(count);
    }
    ok=ok && !fsync(fd);close(fd);
    if(ok)ok=!renameat(directory_,stage.c_str(),directory_,name);
    if(ok)ok=!fsync(directory_);
    unlinkat(directory_,stage.c_str(),0);return ok;
  }
  std::string Ack(const std::string& result) const {
    return session_+"\n"+std::to_string(generation_)+"\n"+std::to_string(getpid())+"\n"+result;
  }
  bool Journal(const Snapshot& state) override {
    std::string value="[owner]\nversion=1\nboot="+boot_+"\nsession="+session_+"\ngeneration="+std::to_string(generation_)+
      "\npid="+std::to_string(getpid())+"\nbirth="+birth(getpid())+"\ntrial="+token_+"\nphase="+phaseName(state.phase)+
      "\noperation="+std::to_string(state.operation)+"\nborrowed="+(state.borrowed?"1":"0")+
      "\nuncertain="+(state.uncertain?"1":"0")+"\nreason="+reason_+"\n";
    for(unsigned index=0;index<3;++index) {
      value+="module"+std::to_string(index)+"="+kModules[index].sha;
      if(state.owned[index])value+=":"+std::to_string(state.owned[index]->device)+":"+
          std::to_string(state.owned[index]->inode)+":"+state.owned[index]->note;
      value+='\n';
    }
    return Store("gpu-owner-state",value);
  }
  bool Existing() override {
#ifdef PEN_GPU_DIAGNOSTIC_OWNER
    // A diagnostic owner never borrows a system/foreign driver or probes it.
    return false;
#else
    struct stat st;
    borrowed_=!lstat("/dev/mali0",&st) && S_ISCHR(st.st_mode);
    if(borrowed_)std::fprintf(stderr,"Pen GPU owner: existing node, kernel driver remains system-owned\n");
    return borrowed_;
#endif
  }
  bool Admit() override {
    if(readFile(root_+"/gpu-kernel-policy")!=std::string(kKernelPolicy)+"\n")return Denied("existing-node-only");
    if(!verifySourceManifest(root_,kSourceManifestSha))return Denied("matching-source-manifest");
    struct utsname info;
    if(geteuid()!=0 || uname(&info) || std::strcmp(info.machine,"aarch64") || std::strcmp(info.release,"5.10.160") ||
        text("/proc/sys/kernel/modules_disabled")!="0")return Denied("kernel-or-privilege");
    if(token_.size()!=16 || boot_.size()!=36)return Denied("identity-unavailable");
    auto compatible=readFile("/sys/firmware/devicetree/base/compatible");
    for(const auto& target:kTargets)if(compatible.find(std::string(target.compatible)+'\0')!=std::string::npos) {
      if(target_)return Denied("ambiguous-board");
      target_=&target;
    }
    if(!target_)return Denied("unmeasured-board");
    std::istringstream words(readFile("/proc/cmdline",65536));std::string word,slot;
    const std::string prefix="androidboot.slot_suffix=";
    while(words>>word)if(word.rfind(prefix,0)==0) {
      if(!slot.empty())return Denied("ambiguous-boot-slot");
      slot=word.substr(prefix.size());
    }
    if(slot!="_a" && slot!="_b")return Denied("missing-boot-slot");
    int fd=open(("/dev/block/by-name/boot"+slot).c_str(),O_RDONLY|O_CLOEXEC);
    struct stat st;
    bool matched=fd>=0 && !fstat(fd,&st) && S_ISBLK(st.st_mode) && digestFd(fd,256*1024*1024)==target_->boot;
    if(fd>=0)close(fd);
    if(!matched)return Denied("stock-boot-mismatch");
    if(!decimal(text("/proc/sys/kernel/tainted"),beforeTaint_))return Denied("kernel-taint-unreadable");
    if(beforeTaint_&~((1ULL<<12)|(1ULL<<13)))return Denied("kernel-taint-present");
    for(const auto& module:kModules)if(!absent(std::string("/sys/module/")+module.name))return Denied("foreign-module-present");
    if(!absent("/dev/mali0") || !absent(std::string(kDevice)+"/driver"))return Denied("foreign-binding");
    beforePlatform_=!absent(kDevice);beforeOverride_=text(std::string(kDevice)+"/driver_override");
    beforeDt_=readFile("/sys/firmware/devicetree/base/gpu@ff320000/status");
    if(beforePlatform_!=target_->enabled || (target_->enabled ? beforeDt_!=std::string("okay\0",5) && beforeDt_!=std::string("ok\0",3) :
        beforeDt_!=std::string("disabled\0",9)))return Denied("stock-platform-shape");
    if(beforePlatform_) {if(stat(kDevice,&st))return Denied("platform-stat");beforeInode_=st.st_ino;}
    for(unsigned index=0;index<3;++index) {
      const auto path=root_+"/gpu/modules/5.10.160/"+kModules[index].name+".ko";
      if(canonical(path)!=path)return Denied("linked-module-path");
      fds_[index]=open(path.c_str(),O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
      if(fds_[index]<0 || fstat(fds_[index],&fileStats_[index]) || !S_ISREG(fileStats_[index].st_mode) ||
          (fileStats_[index].st_mode&0022) || (fileStats_[index].st_uid!=0 && fileStats_[index].st_uid!=geteuid()) ||
          digestFd(fds_[index],16*1024*1024)!=kModules[index].sha)return Denied("module-payload-mismatch");
    }
    reason_="stock-admitted";return true;
  }
  bool Cancelled() override {
    if(stopping)return true;
    struct pollfd input={STDIN_FILENO,POLLIN|POLLHUP,0};
    if(poll(&input,1,0)>0 && input.revents) {
      char byte;ssize_t count=read(STDIN_FILENO,&byte,1);
      if(count<=0 || (byte!='\n' && control_.size()>=32)) {
        if(!control_.empty() || count<0)controlError_=true;
        stopping=1;return true;
      }
      if(byte=='\n') {if(control_=="stop") {releaseRequested_=true;stopping=1;}else if(control_=="retain") {retain_=true;stopping=1;}
        else {controlError_=true;retain_=true;stopping=1;}control_.clear();}
      else control_+=byte;
    }
    return stopping;
  }
  LoadResult Load(unsigned index,Identity& identity) override {
    struct stat now;
    if(index>=3 || fds_[index]<0 || fstat(fds_[index],&now) || !sameFile(now,fileStats_[index]) || lseek(fds_[index],0,SEEK_SET)<0 ||
        text("/proc/sys/kernel/random/boot_id")!=boot_)return LoadResult::Rejected;
    std::string options;
    if(index==1)options=std::string(target_->enabled?"admit_enabled=1":"admit_disabled=1")+" trial="+token_;
    if(index==2)options="pen_platform_trial="+token_;
    // No busybox retry, module insertion fallback, CRC override or force flags.
    int result=static_cast<int>(syscall(SYS_finit_module,fds_[index],options.c_str(),0));
    int error=errno;
    auto observed=Inspect(index);
    unsigned long long taint=0;
    if(!decimal(text("/proc/sys/kernel/tainted"),taint) || ((taint&~beforeTaint_)&~((1ULL<<12)|(1ULL<<13)))) {
      reason_="kernel-taint-change";return LoadResult::Unknown;
    }
    if(result) {
      reason_="load-failed-"+std::to_string(index)+"-"+std::to_string(error);
      if(observed || !FailureReturned(index))return LoadResult::Unknown;
      return LoadResult::Rejected;
    }
    mutated_=true;
    if(!observed || observed->note!=kModules[index].note || text(Module(index)+"/initstate")!="live") {
      reason_="load-identity-unknown";return LoadResult::Unknown;
    }
    identity=*observed;
    if(index==1) {
      if(stat(kDevice,&now))return LoadResult::Unknown;
      platformInode_=now.st_ino;
      if(text(Module(1)+"/parameters/admission_status")!="0" || text(Module(1)+"/parameters/trial")!=token_ ||
          text(std::string(kDevice)+"/driver_override")!="pen-gpu-hold-"+token_)return LoadResult::Unknown;
    }
    if(index==2 && (!GpuBound() || !CharacterNode()))return LoadResult::Unknown;
    std::fprintf(stderr,"Pen GPU owner: loaded owned module=%s\n",kModules[index].name);
    return LoadResult::Loaded;
  }
  bool Verify(unsigned index,const Identity& identity) override {
    if(index>=3)return false;
    return AwaitModuleRemoval(releaseRequested_ && !retain_ && !controlError_,
        [&] {return CheckRemoval(index,identity);},
        [] {return static_cast<uint64_t>(std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count());},
        [](uint64_t milliseconds) {std::this_thread::sleep_for(std::chrono::milliseconds(milliseconds));},
        [&](const char* event,const RemovalCheck& observed,uint64_t elapsed) {
          reason_=std::string("verify-")+observed.reason+"-"+event;
          std::fprintf(stderr,"Pen GPU removal check: module=%s event=%s reason=%s references=%llu elapsed_ms=%llu stop_requested=%d\n",
              kModules[index].name,event,observed.reason,static_cast<unsigned long long>(observed.references),
              static_cast<unsigned long long>(elapsed),releaseRequested_?1:0);
        });
  }
  bool Remove(unsigned index,const Identity& identity) override {
    if(!Verify(index,identity))return false;
    int result=static_cast<int>(syscall(SYS_delete_module,kModules[index].name,O_NONBLOCK));
    if(result || !absent(Module(index))) {reason_="removal-unresolved-"+std::to_string(index);return false;}
    std::fprintf(stderr,"Pen GPU owner: removed owned module=%s\n",kModules[index].name);return true;
  }
  ProbeResult Probe() override {
    const std::string executable=root_+"/libexec/wpe-gpu-probe";
    std::vector<std::string> entries={"PATH=/usr/bin:/bin","LANG=C","HOME="+work_,"TMPDIR="+work_,
      "LD_LIBRARY_PATH="+root_+"/gpu/mali/lib:"+root_+"/lib",
      "LD_PRELOAD="+root_+"/gpu/mali/lib/libwpe-mali-gbm-compat.so"};
    std::vector<char*> environment;for(auto& value:entries)environment.push_back(value.data());environment.push_back(nullptr);
    char card[]="/dev/dri/card0";char* argv[]={const_cast<char*>(executable.c_str()),card,nullptr};
    posix_spawnattr_t attr;posix_spawn_file_actions_t actions;
    if(posix_spawnattr_init(&attr))return ProbeResult::Failed;
    if(posix_spawn_file_actions_init(&actions)) {posix_spawnattr_destroy(&attr);return ProbeResult::Failed;}
    sigset_t mask,defaults;sigemptyset(&mask);sigemptyset(&defaults);
    for(int signal:{SIGTERM,SIGINT,SIGHUP,SIGPIPE})sigaddset(&defaults,signal);
    int result=posix_spawnattr_setsigmask(&attr,&mask);
    if(!result)result=posix_spawnattr_setsigdefault(&attr,&defaults);
    if(!result)result=posix_spawnattr_setpgroup(&attr,0);
    if(!result)result=posix_spawnattr_setflags(&attr,POSIX_SPAWN_SETPGROUP|POSIX_SPAWN_SETSIGMASK|POSIX_SPAWN_SETSIGDEF);
    if(!result)result=posix_spawn_file_actions_addopen(&actions,STDIN_FILENO,"/dev/null",O_RDONLY,0);
    if(!result)result=posix_spawn(&probe_,executable.c_str(),&actions,&attr,argv,environment.data());
    posix_spawn_file_actions_destroy(&actions);posix_spawnattr_destroy(&attr);
    if(result) {probe_=-1;return ProbeResult::Failed;}
    auto deadline=Clock::now()+std::chrono::seconds(15),termination=deadline;
    bool terminating=false,killed=false,groupReported=false;
    for(;;) {
      siginfo_t info={};
      if(waitid(P_PID,probe_,&info,WEXITED|WNOHANG|WNOWAIT)) {
        if(errno==EINTR)continue;
        return ProbeResult::Unknown;
      }
      if(info.si_pid) {
        GroupObservation observation;
        if(!groupBusy(probe_,&observation)) {
          int status=0;while(waitpid(probe_,&status,0)<0 && errno==EINTR) {}
          const auto group=probe_;probe_=-1;while(waitpid(-group,&status,WNOHANG)>0) {}
          return !terminating && info.si_code==CLD_EXITED && !info.si_status?ProbeResult::Ready:ProbeResult::Failed;
        }
        if(!groupReported && (observation.error || Clock::now()>=deadline)) {
          reportGroupFailure(probe_,observation);groupReported=true;
        }
      }
      if(!terminating && (Cancelled() || Clock::now()>=deadline)) {
        kill(-probe_,SIGTERM);terminating=true;termination=Clock::now();
      }
      if(terminating && !killed && Clock::now()-termination>=std::chrono::seconds(2)) {
        kill(-probe_,SIGKILL);killed=true;
      }
      // Keep the leader waitable and every module owned until actual completion.
      // A D-state probe may outlive observation; never treat a timeout as gone.
      std::this_thread::sleep_for(std::chrono::milliseconds(25));
    }
  }
  bool Returned() override {
    if(probe_>1)return false;
    if(borrowed_ || !mutated_)return true;
    unsigned long long taint=0;
    if(!decimal(text("/proc/sys/kernel/tainted"),taint) || ((taint&~beforeTaint_)&~((1ULL<<12)|(1ULL<<13))))return false;
    for(unsigned index=0;index<3;++index)if(!absent(Module(index)))return false;
    if(text("/proc/sys/kernel/random/boot_id")!=boot_ || !absent("/dev/mali0") || !absent(std::string(kDevice)+"/driver"))return false;
    if(readFile("/sys/firmware/devicetree/base/gpu@ff320000/status")!=beforeDt_ || (!absent(kDevice))!=beforePlatform_)return false;
    struct stat st;
    return !beforePlatform_ || (!stat(kDevice,&st) && st.st_ino==beforeInode_ &&
        text(std::string(kDevice)+"/driver_override")==beforeOverride_);
  }
  bool retain() const {return retain_;}
  bool controlValid() const {return !controlError_;}
  const std::string& boot() const {return boot_;}
  bool identityReady() const {unsigned long long tick=0;return uuid(boot_) && hex(token_,16) && decimal(birth(getpid()),tick) && tick>0;}
 private:
#ifdef PEN_GPU_OWNER_HOST_TEST
  friend struct LinuxOperationsTestPeer;
#endif
  RemovalCheck CheckRemoval(unsigned index,const Identity& identity) const {
    auto current=Inspect(index);
    if(!current)return {RemovalStatus::Rejected,"module-unreadable"};
    if(current->device!=identity.device || current->inode!=identity.inode || current->note!=identity.note)
      return {RemovalStatus::Rejected,"module-identity"};
    if(text("/proc/sys/kernel/random/boot_id")!=boot_)return {RemovalStatus::Rejected,"boot-identity"};
    if(text(Module(index)+"/initstate")!="live")return {RemovalStatus::Rejected,"module-not-live"};
    struct stat st;
    if(index>0 && (stat(kDevice,&st) || st.st_ino!=platformInode_))return {RemovalStatus::Rejected,"platform-identity"};
    if(index==2 && (!GpuBound() || text(std::string(kDevice)+"/driver_override")!="pen-mali-"+token_))
      return {RemovalStatus::Rejected,"gpu-binding"};
    if(index==1 && (!absent(std::string(kDevice)+"/driver") || !absent("/dev/mali0") ||
        text(std::string(kDevice)+"/driver_override")!="pen-gpu-hold-"+token_))return {RemovalStatus::Rejected,"platform-not-held"};
    unsigned long long references=0;
    if(!decimal(text(Module(index)+"/refcnt"),references))return {RemovalStatus::Rejected,"refcount-unreadable"};
    return {references?RemovalStatus::Referenced:RemovalStatus::Ready,references?"references":"ready",references};
  }
  std::string Module(unsigned index) const {return std::string("/sys/module/")+kModules[index].name;}
  bool Denied(const char* reason) {reason_=reason;std::fprintf(stderr,"Pen GPU unavailable: reason=%s\n",reason);return false;}
  bool CharacterNode() const {struct stat st;return !lstat("/dev/mali0",&st) && S_ISCHR(st.st_mode);}
  bool GpuBound() const {
    return canonical(std::string(kDevice)+"/driver/module")=="/sys/module/bifrost_kbase" &&
        text(Module(2)+"/parameters/pen_platform_trial")==token_;
  }
  std::optional<Identity> Inspect(unsigned index) const {
    struct stat st;const auto module=Module(index);
    if(lstat(module.c_str(),&st) || !S_ISDIR(st.st_mode))return {};
    auto note=readFile(module+"/notes/.note.gnu.build-id",256);
    if(note.empty())return {};
    return Identity{static_cast<uint64_t>(st.st_dev),static_cast<uint64_t>(st.st_ino),digest(note)};
  }
  bool FailureReturned(unsigned index) const {
    if(!absent(Module(index)))return false;
    for(unsigned before=0;before<index;++before) {
      unsigned long long count=1;
      if(!decimal(text(Module(before)+"/refcnt"),count) || count)return false;
    }
    if(index==2)return absent(std::string(kDevice)+"/driver") && absent("/dev/mali0") &&
        text(std::string(kDevice)+"/driver_override")=="pen-gpu-hold-"+token_;
    return (!absent(kDevice))==beforePlatform_ && absent("/dev/mali0") &&
        (!beforePlatform_ || text(std::string(kDevice)+"/driver_override")==beforeOverride_);
  }
  std::string root_,work_,session_,boot_,token_,control_,reason_="initializing";
  unsigned generation_=0,sequence_=0;
  int directory_=-1;pid_t probe_=-1;
  std::array<int,3> fds_{{-1,-1,-1}};
  std::array<struct stat,3> fileStats_{};
  const StockTarget* target_=nullptr;
  bool borrowed_=false,mutated_=false,retain_=false,beforePlatform_=false,controlError_=false,releaseRequested_=false;
  ino_t beforeInode_=0,platformInode_=0;
  unsigned long long beforeTaint_=0;
  std::string beforeOverride_,beforeDt_;
};
}  // namespace

int main(int argc,char** argv) {
  if(argc!=5)return 2;
  const std::string root=argv[1],work=argv[2],session=argv[3];unsigned long long generation=0;
  if(root.find_first_of(":\n")!=std::string::npos || work.find_first_of(":\n")!=std::string::npos ||
      !safeDirectory(root) || !safeDirectory(work,true) || session.size()!=32 ||
      session.find_first_not_of("0123456789abcdef")!=std::string::npos ||
      !decimal(argv[4],generation) || !generation || generation>UINT_MAX || readFile(work+"/browser-session")!=session)return 2;
  const char* mode=getenv("CHROMIUM_GPU_MODE");
  if(!mode || (std::strcmp(mode,"auto") && std::strcmp(mode,"required")))return 2;
  int directory=open(work.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
  if(directory<0)return 2;
  int lock=openat(directory,"gpu-owner.lock",O_RDWR|O_CREAT|O_NOFOLLOW|O_CLOEXEC,0600);
  struct stat st;
  if(lock<0 || fstat(lock,&st) || !S_ISREG(st.st_mode) || st.st_uid!=geteuid() ||
      (st.st_mode&0777)!=0600 || flock(lock,LOCK_EX|LOCK_NB))return 93;
  const std::string statePath=work+"/gpu-owner-state";
  struct stat stateStat;
  const bool noState=absent(statePath);
  if(!noState && (lstat(statePath.c_str(),&stateStat) || !S_ISREG(stateStat.st_mode) ||
      stateStat.st_uid!=geteuid() || (stateStat.st_mode&0777)!=0600 || stateStat.st_size<=0 || stateStat.st_size>4096))return 93;
  const auto old=noState?std::string():readFile(statePath);
  const auto boot=text("/proc/sys/kernel/random/boot_id");
  if((!noState && old.empty()) || !uuid(boot) || !priorClear(old,boot))return 93;
  struct sigaction action={};action.sa_handler=stopSignal;sigemptyset(&action.sa_mask);
  for(int signal:{SIGTERM,SIGINT,SIGHUP})if(sigaction(signal,&action,nullptr))return 2;
  struct sigaction childAction={};childAction.sa_handler=SIG_DFL;sigemptyset(&childAction.sa_mask);
  if(sigaction(SIGCHLD,&childAction,nullptr))return 2;
  signal(SIGPIPE,SIG_IGN);
  LinuxOperations operations(root,work,session,static_cast<unsigned>(generation),directory);
  if(!operations.identityReady())return 2;
  Owner owner(operations);const auto profile=owner.Start();
  if(profile==Profile::Error || stopping) {
    bool released=owner.Stop(operations.retain());
    if(released)operations.Store("gpu-owner-exit",operations.Ack("released"));
    return released?(operations.controlValid()?0:2):93;
  }
  const std::string value=profile==Profile::Gpu?"gpu":profile==Profile::Fallback?"cpu-fallback":"cpu-unavailable";
  if(!pen::WriteSessionFile(work,"gpu-profile",value) || !operations.Store("gpu-owner-ready",operations.Ack(value))) {
    owner.Stop(false);return 93;
  }
  while(!operations.Cancelled()) {
    // No periodic sysfs/file IO while the browser is active. A finite poll also
    // bounds the signal-before-poll race without a per-frame wakeup timer.
    struct pollfd control={STDIN_FILENO,POLLIN|POLLHUP,0};
    poll(&control,1,1000);
  }
  const bool released=owner.Stop(operations.retain());
  const bool ack=released && operations.Store("gpu-owner-exit",operations.Ack("released"));
  close(lock);close(directory);
  return ack?(operations.controlValid()?0:2):93;
}
