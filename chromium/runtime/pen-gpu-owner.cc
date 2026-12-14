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
// Native GPU/session owner. Kernel operations are synchronous and never forced.
#include "pen-gpu-owner-state.h"
#include "pen-firmware-mali.h"
#include "pen-kernel-admission.h"
#include "../shared/pen-drm-device.h"
#include "../shared/pen-gpu-diagnostics.h"
#ifdef PEN_GPU_DIAGNOSTIC_OWNER
#include "pen-gpu-diagnostic-profile.h"
#else
#include "pen-gpu-stock-profile.h"
#endif
#include "pen-system-heap-profile.h"
#include "pen-system-heap419-profile.h"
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
#include <functional>
#include <limits.h>
#include <memory>
#include <poll.h>
#include <signal.h>
#include <spawn.h>
#include <sstream>
#include <set>
#include <string>
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/sysmacros.h>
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
bool priorClear(const std::string& raw,const std::string& boot,unsigned count=3) {
  if(raw.empty())return true;
  if(count<1 || count>3 || raw.rfind("[owner]\nversion=1\n",0)!=0 || raw.find('\0')!=std::string::npos ||
      std::count(raw.begin(),raw.end(),'\n')!=13+count)return false;
  GKeyFile* file=g_key_file_new();GError* error=nullptr;
  bool ok=g_key_file_load_from_data(file,raw.data(),raw.size(),G_KEY_FILE_NONE,&error);
  if(error)g_error_free(error);
  gsize length=0;gchar** keys=ok?g_key_file_get_keys(file,"owner",&length,nullptr):nullptr;
  std::set<std::string> expected={"version","boot","session","generation","pid","birth","trial",
      "phase","operation","borrowed","uncertain","reason"};
  for(unsigned index=0;index<count;++index)expected.insert("module"+std::to_string(index));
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
  for(unsigned index=0;index<count;++index) {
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
std::string digestFd(int fd,size_t limit,int* error=nullptr) {
  if(error)*error=0;
  if(lseek(fd,0,SEEK_SET)<0){if(error)*error=errno;return {};}
  GChecksum* checksum=g_checksum_new(G_CHECKSUM_SHA256);
  if(!checksum)return {};
  char bytes[65536];size_t size=0;bool ok=true;
  for(;;) {
    ssize_t count=read(fd,bytes,sizeof(bytes));
    if(count<0 && errno==EINTR)continue;
    if(count<0 || size+static_cast<size_t>(count)>limit) {
      if(error && count<0)*error=errno;
      ok=false;break;
    }
    if(!count)break;
    size+=static_cast<size_t>(count);
    g_checksum_update(checksum,reinterpret_cast<const guchar*>(bytes),count);
  }
  std::string result=ok?g_checksum_get_string(checksum):"";
  g_checksum_free(checksum);return result;
}
[[maybe_unused]] bool matchFirmwareMali(const FirmwareLibrary& library) {
  if (canonical(library.soname) != library.file)
    return false;
  const int fd = open(library.file,O_RDONLY|O_NOFOLLOW|O_NONBLOCK|O_CLOEXEC);
  if (fd < 0)
    return false;
  struct stat st{};
  const bool match = !fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_uid==0 &&
      !(st.st_mode&0022) && st.st_size>0 && st.st_size<=64*1024*1024 &&
      digestFd(fd,static_cast<size_t>(st.st_size))==library.sha256;
  close(fd);
  return match;
}
struct BootCheck {
  const char* reason;unsigned stage;int error;std::string digest={};dev_t device=0;
};
template<class Inspect,class Hash>
BootCheck readBoot(int fd,int openError,Inspect inspect,Hash hash) {
  if(fd<0)return {"boot-open-failed",PEN_GPU_BOOT_OPEN,openError};
  struct stat st{};
  if(inspect(fd,&st))return {"boot-stat-failed",PEN_GPU_BOOT_STAT,errno};
  if(!S_ISBLK(st.st_mode))return {"boot-not-block-device",PEN_GPU_BOOT_TYPE,0};
  int error=0;
  const auto measured=hash(fd,256*1024*1024,&error);
  if(measured.empty())return {"boot-read-failed",PEN_GPU_BOOT_READ,error};
  return {nullptr,PEN_GPU_BOOT_HASH,0,measured,st.st_rdev};
}
template<size_t N>
const char* measuredBoard(const std::string& compatible,const StockTarget (&targets)[N],bool& ambiguous) {
  const char* found=nullptr;
  for(size_t start=0;start<compatible.size();){
    const auto end=compatible.find('\0',start);
    if(end==std::string::npos)break;
    for(const auto& target:targets)if(!compatible.compare(start,end-start,target.compatible)){
      if(found && std::strcmp(found,target.compatible)){ambiguous=true;return nullptr;}
      found=target.compatible;
    }
    start=end+1;
  }
  return found;
}
template<size_t N>
const StockTarget* measuredBoot(const char* board,const std::string& hash,const StockTarget (&targets)[N]) {
  const StockTarget* found=nullptr;
  for(const auto& target:targets)if(!std::strcmp(board,target.compatible) && hash==target.boot){
    if(found)return nullptr;
    found=&target;
  }
  return found;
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

bool storeOwnerFile(int directory,const std::string& token,unsigned& sequence,
    const char* name,const std::string& data) {
  if(!name || (std::strcmp(name,"gpu-owner-state") && std::strcmp(name,"gpu-owner-ready") &&
      std::strcmp(name,"gpu-owner-exit") && std::strcmp(name,"gpu-heap-state") &&
      std::strcmp(name,"gpu-owner-route")) || data.size()>4096)return false;
  const std::string stage=std::string(name)+"."+token+"."+std::to_string(++sequence);
  int fd=openat(directory,stage.c_str(),O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0600);
  if(fd<0)return false;
  bool ok=true;size_t at=0;
  while(at<data.size()) {
    ssize_t count=write(fd,data.data()+at,data.size()-at);
    if(count<0 && errno==EINTR)continue;
    if(count<=0) {ok=false;break;}
    at+=static_cast<size_t>(count);
  }
  ok=ok && !fsync(fd);close(fd);
  if(ok)ok=!renameat(directory,stage.c_str(),directory,name);
  if(ok)ok=!fsync(directory);
  unlinkat(directory,stage.c_str(),0);return ok;
}
template<unsigned Count> std::string ownerJournal(const ResourceSnapshot<Count>& state,
    const std::string& boot,const std::string& session,unsigned generation,const std::string& token,
    const std::string& reason,const ModulePin* pins) {
  std::string value="[owner]\nversion=1\nboot="+boot+"\nsession="+session+"\ngeneration="+std::to_string(generation)+
      "\npid="+std::to_string(getpid())+"\nbirth="+birth(getpid())+"\ntrial="+token+"\nphase="+phaseName(state.phase)+
      "\noperation="+std::to_string(state.operation)+"\nborrowed="+(state.borrowed?"1":"0")+
      "\nuncertain="+(state.uncertain?"1":"0")+"\nreason="+reason+"\n";
  for(unsigned index=0;index<Count;++index) {
    value+="module"+std::to_string(index)+"="+pins[index].sha;
    if(state.owned[index])value+=":"+std::to_string(state.owned[index]->device)+":"+
        std::to_string(state.owned[index]->inode)+":"+state.owned[index]->note;
    value+='\n';
  }
  return value;
}

constexpr ModulePin kHeapModule={kSystemHeapName,kSystemHeapSha,kSystemHeapNote};
constexpr ModulePin kHeap419Module={kSystemHeap419Name,kSystemHeap419Sha,kSystemHeap419Note};
class SystemHeapOperations final : public ResourceOperations<1> {
 public:
  SystemHeapOperations(std::string root,std::string boot,std::string session,unsigned generation,
      std::string token,int directory,std::function<bool()> cancelled,std::function<bool()> allowWait,
      std::function<bool(int)> features={},SystemHeapKind kind=SystemHeapKind::V510)
      :root_(std::move(root)),boot_(std::move(boot)),session_(std::move(session)),token_(std::move(token)),
       generation_(generation),directory_(directory),cancelled_(std::move(cancelled)),allowWait_(std::move(allowWait)),
       features_(std::move(features)) {
    kind_=kind;
    if(kind==SystemHeapKind::V419) {
      module_=&kHeap419Module;
      modulePath_="/gpu/modules/4.19.161/pen_system_heap419.ko";
      misc_="/sys/class/misc/pen-system-heap419";
    }
  }
  ~SystemHeapOperations() override {if(pinFd_>=0)close(pinFd_);if(moduleFd_>=0)close(moduleFd_);}
  void Allow(bool allowed) {allowed_=allowed;}
  bool Existing() override {return false;}
  bool Cancelled() override {return cancelled_();}
  bool Journal(const ResourceSnapshot<1>& state) override {
    return storeOwnerFile(directory_,token_,sequence_,"gpu-heap-state",
        ownerJournal(state,boot_,session_,generation_,token_,reason_,module_));
  }
  bool Admit() override {
    if(!allowed_ || kind_==SystemHeapKind::Unsupported || !absent(Module()) ||
        !absent("/dev/dma_heap") || !absent(misc_))return Denied("admission-or-foreign-heap");
    if(!decimal(text("/proc/sys/kernel/tainted"),beforeTaint_))return Denied("taint-unreadable");
    if(beforeTaint_&~((1ULL<<12)|(1ULL<<13)))return Denied("kernel-taint-present");
    const auto path=root_+modulePath_;
    if(canonical(path)!=path)return Denied("linked-module");
    moduleFd_=open(path.c_str(),O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    if(moduleFd_<0 || fstat(moduleFd_,&file_) || !S_ISREG(file_.st_mode) ||
        (file_.st_mode&0022) || (file_.st_uid!=0 && file_.st_uid!=geteuid()) ||
        digestFd(moduleFd_,16*1024*1024)!=module_->sha)return Denied("module-payload");
    if(!features_ || !features_(moduleFd_))return Denied("allocator-kernel-features");
    return true;
  }
  LoadResult Load(unsigned index,Identity& identity) override {
    struct stat now;
    if(index || moduleFd_<0 || fstat(moduleFd_,&now) || !sameFile(now,file_) ||
        lseek(moduleFd_,0,SEEK_SET)<0 || text("/proc/sys/kernel/random/boot_id")!=boot_ ||
        !absent(Module()) || !absent("/dev/dma_heap") || !absent(misc_))return LoadResult::Rejected;
    int result=static_cast<int>(syscall(SYS_finit_module,moduleFd_,"",0));
    auto observed=Inspect();unsigned long long taint=0;
    if(!decimal(text("/proc/sys/kernel/tainted"),taint) || ((taint&~beforeTaint_)&~((1ULL<<12)|(1ULL<<13))))
      return LoadResult::Unknown;
    if(result)return !observed && absent(Module()) && absent(misc_) && absent("/dev/dma_heap")?
        LoadResult::Rejected:LoadResult::Unknown;
    loaded_=true;
    if(!observed || observed->note!=module_->note || text(Module()+"/initstate")!="live")return LoadResult::Unknown;
    identity=*observed;
    nodeSeen_=!lstat(kNode,&node_);
    parentSeen_=!lstat("/dev/dma_heap",&parent_);
    if((!nodeSeen_ && !absent(kNode)) || (!parentSeen_ && !absent("/dev/dma_heap")) ||
        (parentSeen_ && !S_ISDIR(parent_.st_mode)) || (nodeSeen_ && !ValidNode(node_)))return LoadResult::Unknown;
    std::fprintf(stderr,"Pen system heap: loaded owned allocator module=%s\n",module_->name);
    return LoadResult::Loaded;
  }
  ProbeResult Probe() override {
    if(!nodeSeen_ || !NodeMatches())return ProbeResult::Failed;
    pinFd_=open(kNode,O_RDWR|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK);
    struct stat pinned;
    if(pinFd_<0 || fstat(pinFd_,&pinned) || !SameNode(pinned,node_))return ProbeResult::Failed;
    return text(Module()+"/parameters/allocated_bytes")=="0" && text(Module()+"/refcnt")=="1"?
        ProbeResult::Ready:ProbeResult::Failed;
  }
  bool Verify(unsigned index,const Identity& identity) override {
    if(index)return false;
    return AwaitModuleRemoval(allowWait_(),[&] {return Check(identity);},
        [] {return static_cast<uint64_t>(std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now().time_since_epoch()).count());},
        [](uint64_t ms) {std::this_thread::sleep_for(std::chrono::milliseconds(ms));},
        [&](const char* event,const RemovalCheck& check,uint64_t) {reason_=std::string(check.reason)+"-"+event;});
  }
  bool Remove(unsigned index,const Identity& identity) override {
    if(!Verify(index,identity))return false;
    if(pinFd_>=0) {int fd=pinFd_;pinFd_=-1;if(close(fd))return false;}
    if(Check(identity).status!=RemovalStatus::Ready)return false;
    if(syscall(SYS_delete_module,module_->name,O_NONBLOCK) || !absent(Module()) || !absent(misc_) || !absent(kNode))return false;
    if(parentSeen_) {
      struct stat now;
      if(!lstat("/dev/dma_heap",&now)) {
        if(now.st_dev!=parent_.st_dev || now.st_ino!=parent_.st_ino ||
            !S_ISDIR(now.st_mode) || rmdir("/dev/dma_heap"))return false;
      } else if(errno!=ENOENT)return false;  // devtmpfs can retire the empty parent itself.
    }
    std::fprintf(stderr,"Pen system heap: released owned allocator\n");return true;
  }
  bool Returned() override {
    return !loaded_ || (text("/proc/sys/kernel/random/boot_id")==boot_ && absent(Module()) &&
        absent(misc_) && absent("/dev/dma_heap"));
  }
 private:
#ifdef PEN_GPU_OWNER_HOST_TEST
  friend struct SystemHeapTestPeer;
#endif
  static constexpr const char* kNode="/dev/dma_heap/system";
  const char* misc_="/sys/class/misc/pen-system-heap";
  const char* modulePath_="/gpu/modules/5.10.160/pen_system_heap.ko";
  std::string Module() const {return std::string("/sys/module/")+module_->name;}
  std::optional<Identity> Inspect() const {
    struct stat now;if(lstat(Module().c_str(),&now) || !S_ISDIR(now.st_mode))return {};
    const auto note=readFile(Module()+"/notes/.note.gnu.build-id",256);
    if(note.empty())return {};
    return Identity{static_cast<uint64_t>(now.st_dev),static_cast<uint64_t>(now.st_ino),digest(note)};
  }
  bool ValidNode(const struct stat& node) const {
    const auto dev=text(std::string(misc_)+"/dev");const auto colon=dev.find(':');
    unsigned long long majorValue=0,minorValue=0;
    const auto mode=node.st_mode&07777;
    // Measured Y02 hotplug changes the owned node from 0600 to root:root 0660.
    return S_ISCHR(node.st_mode) && (mode==0600 || (mode==0660 && node.st_gid==0)) &&
        (node.st_uid==0 || node.st_uid==geteuid()) &&
        colon!=std::string::npos && decimal(dev.substr(0,colon),majorValue) && decimal(dev.substr(colon+1),minorValue) &&
        majorValue<=4095 && minorValue<=1048575 && node.st_rdev==makedev(majorValue,minorValue);
  }
  static bool SameNode(const struct stat& a,const struct stat& b) {
    return S_ISCHR(a.st_mode) && a.st_dev==b.st_dev && a.st_ino==b.st_ino && a.st_rdev==b.st_rdev &&
        a.st_uid==b.st_uid && a.st_gid==b.st_gid;
  }
  bool NodeMatches() const {
    struct stat now;
    return nodeSeen_?!lstat(kNode,&now) && SameNode(now,node_) && ValidNode(now):absent(kNode);
  }
  RemovalCheck Check(const Identity& identity) const {
    auto now=Inspect();
    if(!now || now->device!=identity.device || now->inode!=identity.inode || now->note!=identity.note ||
        text("/proc/sys/kernel/random/boot_id")!=boot_ || text(Module()+"/initstate")!="live" || !NodeMatches())
      return {RemovalStatus::Rejected,"heap-identity"};
    unsigned long long references=0,bytes=0;struct stat pinned;
    if((pinFd_>=0 && (fstat(pinFd_,&pinned) || !SameNode(pinned,node_))) ||
        !decimal(text(Module()+"/refcnt"),references) || !decimal(text(Module()+"/parameters/allocated_bytes"),bytes) ||
        references<static_cast<unsigned>(pinFd_>=0))return {RemovalStatus::Rejected,"heap-counters-or-pin"};
    if(references>static_cast<unsigned>(pinFd_>=0) || bytes)return {RemovalStatus::Referenced,"heap-consumers",references};
    return {RemovalStatus::Ready,"heap-ready",references};
  }
  bool Denied(const char* reason) {reason_=reason;return false;}
  std::string root_,boot_,session_,token_,reason_="initializing";
  unsigned generation_=0,sequence_=0;
  int directory_=-1,moduleFd_=-1,pinFd_=-1;
  bool allowed_=false,loaded_=false,nodeSeen_=false,parentSeen_=false;
  unsigned long long beforeTaint_=0;
  struct stat file_{},node_{},parent_{};
  const ModulePin* module_=&kHeapModule;
  SystemHeapKind kind_=SystemHeapKind::V510;
  std::function<bool()> cancelled_,allowWait_;
  std::function<bool(int)> features_;
};

// Exit codes from pen-gpu-probe.c. Keep these tokens free of paths, errno text
// and driver strings: the launch report only needs the failed stage.
const char* probeExitReason(int code) {
  switch(code) {
    case 10:return "probe-drm-open";
    case 11:return "probe-gbm-device";
    case 12:return "probe-egl-initialize";
    case 13:return "probe-egl-config";
    case 14:return "probe-egl-context";
    case 15:return "probe-not-mali";
    case 16:return "probe-gles-readback";
    case 17:return "probe-dmabuf-scanout";
    default:return "probe-exit";
  }
}

class LinuxOperations final : public Operations {
 public:
  LinuxOperations(std::string root,std::string work,std::string session,unsigned generation,int directory)
      :root_(std::move(root)),work_(std::move(work)),session_(std::move(session)),generation_(generation),directory_(directory) {
    pen_gpu_trace_open(&trace_,work_.c_str(),session_.c_str(),generation_,PEN_GPU_OWNER);
    boot_=text("/proc/sys/kernel/random/boot_id");
    int random=open("/dev/urandom",O_RDONLY|O_CLOEXEC);unsigned char bytes[8];
    if(random>=0 && read(random,bytes,sizeof(bytes))==static_cast<ssize_t>(sizeof(bytes))) {
      char token[17];for(unsigned index=0;index<8;++index)std::snprintf(token+index*2,3,"%02x",bytes[index]);
      token_=token;
    }
    if(random>=0)close(random);
    nativeHeap_=readFile(root_+"/gpu-system-heap-owner")==kSystemHeapMarker;
    // A development runtime can carry an allocator without replacing a
    // system-owned heap on another model. The real GPU probe still validates it.
    if(readFile(root_+"/mali-driver-profile")==kMaliDevelopmentProfile) {
      struct stat heap;
      if(!lstat("/dev/dma_heap/system",&heap) && S_ISCHR(heap.st_mode))nativeHeap_=false;
    }
  }
  ~LinuxOperations() override {pen_gpu_trace_close(&trace_);for(int fd:fds_)if(fd>=0)close(fd);}
  bool Store(const char* name,const std::string& data) {
    return storeOwnerFile(directory_,token_,sequence_,name,data);
  }
  std::string Ack(const std::string& result) const {
    return session_+"\n"+std::to_string(generation_)+"\n"+std::to_string(getpid())+"\n"+result;
  }
  const char* Route() const { return borrowed_ ? "borrowed" : "owned"; }
  const FirmwareMaliStack* FirmwareMali() const { return firmwareMali_; }
  bool Journal(const Snapshot& state) override {
    return Store("gpu-owner-state",ownerJournal(state,boot_,session_,generation_,token_,reason_,kModules));
  }
  bool Existing() override {
#ifdef PEN_GPU_DIAGNOSTIC_OWNER
    // A diagnostic owner never borrows a system/foreign driver or probes it.
    return false;
#else
    struct stat st;
    borrowed_=!lstat("/dev/mali0",&st) && S_ISCHR(st.st_mode);
    trace_.record.route=borrowed_?PEN_GPU_BORROWED:PEN_GPU_OWNED;
    pen_gpu_trace_event(&trace_,PEN_GPU_SELECT_ROUTE,PEN_GPU_OK,0,0);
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
#ifdef PEN_GPU_DIAGNOSTIC_OWNER
    bool ambiguous=false;
    const char* board=measuredBoard(readFile("/sys/firmware/devicetree/base/compatible"),kTargets,ambiguous);
    if(!board)return Denied(ambiguous?"ambiguous-board":"unmeasured-board");
    std::istringstream words(readFile("/proc/cmdline",65536));std::string word,slot;
    const std::string prefix="androidboot.slot_suffix=";
    while(words>>word)if(word.rfind(prefix,0)==0) {
      if(!slot.empty())return Denied("ambiguous-boot-slot");
      slot=word.substr(prefix.size());
    }
    if(slot!="_a" && slot!="_b")return Denied("missing-boot-slot");
    int fd=open(("/dev/block/by-name/boot"+slot).c_str(),O_RDONLY|O_CLOEXEC);
    const int openError=fd<0?errno:0;
    const auto boot=readBoot(fd,openError,fstat,digestFd);
    if(fd>=0)close(fd);
    if(boot.reason)return BootDenied(boot.reason,boot.stage,boot.error);
    target_=measuredBoot(board,boot.digest,kTargets);
    if(!target_){
      if(trace_.meter && boot.device && hex(boot.digest,64)){
        trace_.record.boot_slot=slot=="_a"?1:2;
        trace_.record.boot_device=boot.device;
        std::memcpy(trace_.record.boot_sha256,boot.digest.data(),sizeof(trace_.record.boot_sha256));
      }
      return BootDenied("stock-boot-mismatch",PEN_GPU_BOOT_HASH,0);
    }
#endif
    struct stat st;
    if(!decimal(text("/proc/sys/kernel/tainted"),beforeTaint_))return Denied("kernel-taint-unreadable");
    if(beforeTaint_&~((1ULL<<12)|(1ULL<<13)))return Denied("kernel-taint-present");
    for(const auto& module:kModules)if(!absent(std::string("/sys/module/")+module.name))return Denied("foreign-module-present");
    if(!absent("/dev/mali0") || !absent(std::string(kDevice)+"/driver"))return Denied("foreign-binding");
    beforePlatform_=!absent(kDevice);beforeOverride_=text(std::string(kDevice)+"/driver_override");
    beforeDt_=readFile("/sys/firmware/devicetree/base/gpu@ff320000/status");
#ifndef PEN_GPU_DIAGNOSTIC_OWNER
    if(sysconf(_SC_PAGESIZE)!=4096)return Denied("kernel-version-or-page");
    const auto compatible=readFile("/sys/firmware/devicetree/base/compatible");
    const std::string soc("rockchip,rk3562\0",16);
    if(compatible.find(soc)==std::string::npos)return Denied("gpu-soc-unsupported");
    const auto gpuCompatible=readFile("/sys/firmware/devicetree/base/gpu@ff320000/compatible");
    if(gpuCompatible.find(std::string("arm,mali-bifrost\0",17))==std::string::npos)return Denied("gpu-platform-compatible");
    selectedTarget_={"rockchip,rk3562",nullptr,beforePlatform_};target_=&selectedTarget_;
#endif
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
#ifndef PEN_GPU_DIAGNOSTIC_OWNER
    for(int fd:fds_)if(!KernelFeatures(fd,kernel::Role::OwnedGpu))return false;
#endif
    pen_gpu_trace_event(&trace_,PEN_GPU_OWNER_ADMIT,PEN_GPU_OK,0,0);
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
    pen_gpu_trace_event(&trace_,PEN_GPU_LOAD,result?PEN_GPU_FAILED:PEN_GPU_OK,PEN_GPU_ERRNO,result?error:0);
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
#ifdef PEN_GPU_DIAGNOSTIC_OWNER
    return ProbeUserland(nullptr);
#else
    const char* choice=getenv("CHROMIUM_GPU_USERLAND");
    if(choice && std::strcmp(choice,"packaged") && std::strcmp(choice,"firmware"))
      return ProbeFailed("invalid-userland-selection");
    if(!choice || !std::strcmp(choice,"packaged")) {
      auto result=ProbeUserland(nullptr);
      if(result!=ProbeResult::Failed || Cancelled())return result;
      if(nativeHeap_ && absent("/dev/dma_heap") && absent("/sys/class/dma_heap")) {
        auto heap=StartHeap();
        if(heap==Profile::Error)return ProbeResult::Unknown;
        if(heap==Profile::Gpu) {
          result=ProbeUserland(nullptr);
          if(result!=ProbeResult::Failed || Cancelled())return result;
        }
      }
    }
    if(!StopHeap())return ProbeResult::Unknown;
    if(readFile(root_+"/mali-driver-profile")!=kMaliDevelopmentProfile)return ProbeResult::Failed;
    const auto* firmware=SelectFirmwareMali(sysconf(_SC_PAGESIZE),matchFirmwareMali);
    return firmware?ProbeUserland(firmware):ProbeResult::Failed;
#endif
  }
  void ReleaseKernelEvidence(){kernelAdmission_.Release();}
  ProbeResult ProbeUserland(const FirmwareMaliStack* firmware) {
    if(probeBudget_==Clock::time_point::max())probeBudget_=Clock::now()+std::chrono::seconds(15);
    if(Clock::now()>=probeBudget_)return ProbeFailed("probe-budget-exhausted",0,0,PEN_GPU_PROBE_RESULT,PEN_GPU_TIMEOUT);
    const std::string executable=root_+"/libexec/pen-gpu-probe";
    firmwareMali_=firmware;
    pen_gpu_trace_event(&trace_,firmware?PEN_GPU_FIRMWARE_USERLAND:PEN_GPU_PACKAGED_USERLAND,PEN_GPU_OK,0,0);
    if (firmwareMali_) std::fprintf(stderr,"Pen GPU owner: probing measured firmware Mali userland profile=%s\n",firmwareMali_->ready);
    std::vector<std::string> entries={"PATH=/usr/bin:/bin","LANG=C","HOME="+work_,"TMPDIR="+work_,
      "LD_LIBRARY_PATH="+(firmwareMali_?root_+"/lib":root_+"/gpu/mali/lib:"+root_+"/lib"),
      "LD_PRELOAD="+(firmwareMali_?FirmwareMaliPreload(root_,*firmwareMali_):root_+"/gpu/mali/lib/libpen-mali-gbm-compat.so")};
    if(trace_.meter) {
      entries.push_back("PEN_GPU_PROBE_WORK="+work_);
      entries.push_back("PEN_GPU_PROBE_SESSION="+session_);
      entries.push_back("PEN_GPU_PROBE_GENERATION="+std::to_string(generation_));
    }
    std::vector<char*> environment;for(auto& value:entries)environment.push_back(value.data());environment.push_back(nullptr);
    char* card=getenv("CHROMIUM_DRM_DEVICE");
    if (!pen_drm_device_valid(card)) return ProbeFailed("invalid-probe-drm-device");
    char* argv[]={const_cast<char*>(executable.c_str()),card,nullptr};
    posix_spawnattr_t attr;posix_spawn_file_actions_t actions;
    if(posix_spawnattr_init(&attr))return ProbeFailed("probe-spawn");
    if(posix_spawn_file_actions_init(&actions)) {posix_spawnattr_destroy(&attr);return ProbeFailed("probe-spawn");}
    sigset_t mask,defaults;sigemptyset(&mask);sigemptyset(&defaults);
    for(int signal:{SIGTERM,SIGINT,SIGHUP,SIGPIPE})sigaddset(&defaults,signal);
    int result=posix_spawnattr_setsigmask(&attr,&mask);
    if(!result)result=posix_spawnattr_setsigdefault(&attr,&defaults);
    if(!result)result=posix_spawnattr_setpgroup(&attr,0);
    if(!result)result=posix_spawnattr_setflags(&attr,POSIX_SPAWN_SETPGROUP|POSIX_SPAWN_SETSIGMASK|POSIX_SPAWN_SETSIGDEF);
    if(!result)result=posix_spawn_file_actions_addopen(&actions,STDIN_FILENO,"/dev/null",O_RDONLY,0);
    if(!result)result=posix_spawn(&probe_,executable.c_str(),&actions,&attr,argv,environment.data());
    posix_spawn_file_actions_destroy(&actions);posix_spawnattr_destroy(&attr);
    if(result) {probe_=-1;return ProbeFailed("probe-spawn",PEN_GPU_ERRNO,result,PEN_GPU_PROBE_START);}
    pen_gpu_trace_event(&trace_,PEN_GPU_PROBE_START,PEN_GPU_OK,0,0);
    auto deadline=probeBudget_,termination=deadline;
    bool terminating=false,killed=false,groupReported=false,cancelled=false;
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
          if(terminating) return ProbeFailed(cancelled?"probe-cancelled":"probe-timeout",0,0,
              PEN_GPU_PROBE_RESULT,cancelled?PEN_GPU_CANCELLED:PEN_GPU_TIMEOUT);
          if(info.si_code!=CLD_EXITED)return ProbeFailed("probe-signal",0,0);
          if(info.si_status)return ProbeFailed(probeExitReason(info.si_status),PEN_GPU_EXIT,info.si_status);
          pen_gpu_trace_event(&trace_,PEN_GPU_PROBE_RESULT,PEN_GPU_OK,0,0);
          return ProbeResult::Ready;
        }
        if(!groupReported && (observation.error || Clock::now()>=deadline)) {
          reportGroupFailure(probe_,observation);groupReported=true;
        }
      }
      if(!terminating && ((cancelled=Cancelled()) || Clock::now()>=deadline)) {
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
    if(!borrowed_ && mutated_ && !DriverReturned())return false;
    if(!StopHeap()) {
      reason_="native-heap-retained";return false;
    }
    return true;
  }
  bool DriverReturned() const {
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
  bool KernelFeatures(int fd,kernel::Role role) {
    const bool ok=kernelAdmission_.Check(fd,role);
    pen_gpu_trace_event(&trace_,PEN_GPU_KERNEL_FEATURES,ok?PEN_GPU_OK:PEN_GPU_FAILED,0,0);
    if(!ok)Denied(kernelAdmission_.reason().c_str());
    std::fprintf(stderr,"Pen GPU kernel features: role=%s result=%s\n",role==kernel::Role::Allocator?"allocator":"gpu",ok?"matched":"rejected");
    return ok;
  }
  Profile StartHeap() {
    if(heapStarted_)return heapOwner_->state().phase==Phase::Ready?Profile::Gpu:Profile::Error;
    struct utsname system{};
    if(uname(&system)){reason_="heap-kernel-identity";return Profile::Unavailable;}
    const auto kind=SelectSystemHeap(system.release,system.machine,sysconf(_SC_PAGESIZE),
        readFile(root_+"/gpu-system-heap-legacy419")==kSystemHeap419Marker);
    if(kind==SystemHeapKind::Unsupported){reason_="heap-kernel-profile-unavailable";return Profile::Unavailable;}
    heapOps_=std::make_unique<SystemHeapOperations>(root_,boot_,session_,generation_,token_,directory_,
        [this]{return Cancelled();},[this]{return (releaseRequested_ || candidateRelease_) && !retain_ && !controlError_;},
        [this](int fd){return KernelFeatures(fd,kernel::Role::Allocator);},kind);
    heapOwner_=std::make_unique<ResourceOwner<1>>(*heapOps_);
    heapOps_->Allow(true);heapStarted_=true;
    const auto result=heapOwner_->Start();
    pen_gpu_trace_event(&trace_,PEN_GPU_HEAP,result==Profile::Gpu?PEN_GPU_OK:result==Profile::Error?PEN_GPU_RETAINED:PEN_GPU_FAILED,0,0);
    return result;
  }
  bool StopHeap() {
    if(!heapStarted_)return true;
    candidateRelease_=true;
    const bool returned=heapOwner_->Stop(retain_ || controlError_);
    candidateRelease_=false;
    if(returned)heapStarted_=false;
    return returned;
  }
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
  bool BootDenied(const char* reason,unsigned stage,int error) {
    pen_gpu_trace_event(&trace_,stage,PEN_GPU_FAILED,PEN_GPU_ERRNO,error);
    return Denied(reason);
  }
  ProbeResult ProbeFailed(const char* reason,unsigned type=0,int code=0,unsigned stage=PEN_GPU_PROBE_RESULT,
      unsigned status=PEN_GPU_FAILED) {
    reason_=reason;
    pen_gpu_trace_event(&trace_,stage,status,type,code);
    std::fprintf(stderr,"Pen GPU probe failed: stage=%s\n",reason);
    return ProbeResult::Failed;
  }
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
  struct pen_gpu_trace trace_{};
  unsigned generation_=0,sequence_=0;
  int directory_=-1;pid_t probe_=-1;
  std::array<int,3> fds_{{-1,-1,-1}};
  std::array<struct stat,3> fileStats_{};
  const StockTarget* target_=nullptr;
  StockTarget selectedTarget_{};
  bool borrowed_=false,mutated_=false,retain_=false,beforePlatform_=false,controlError_=false,releaseRequested_=false;
  bool nativeHeap_=false,heapStarted_=false;
  const FirmwareMaliStack* firmwareMali_=nullptr;
  bool candidateRelease_=false;
  kernel::Admission kernelAdmission_;
  Clock::time_point probeBudget_=Clock::time_point::max();
  std::unique_ptr<SystemHeapOperations> heapOps_;
  std::unique_ptr<ResourceOwner<1>> heapOwner_;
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
  if(!pen_drm_device_valid(getenv("CHROMIUM_DRM_DEVICE")))return 2;
  if(!mode || (std::strcmp(mode,"auto") && std::strcmp(mode,"required")))return 2;
  const char* userland=getenv("CHROMIUM_GPU_USERLAND");
  if(userland && std::strcmp(userland,"packaged") && std::strcmp(userland,"firmware"))return 2;
  bool developmentG29=false;
  if(!absent(root+"/mali-driver-profile")) {
    struct stat profile;
    if(lstat((root+"/mali-driver-profile").c_str(),&profile) || !S_ISREG(profile.st_mode) ||
        (profile.st_mode&0022) || (profile.st_uid!=0 && profile.st_uid!=geteuid()) ||
        readFile(root+"/mali-driver-profile")!=kMaliDevelopmentProfile ||
        !absent(root+"/mali-driver-experiment"))return 2;
    developmentG29=true;
  }
  int directory=open(work.c_str(),O_RDONLY|O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC);
  if(directory<0)return 2;
  int lock=openat(directory,"gpu-owner.lock",O_RDWR|O_CREAT|O_NOFOLLOW|O_CLOEXEC,0600);
  struct stat st;
  if(lock<0 || fstat(lock,&st) || !S_ISREG(st.st_mode) || st.st_uid!=geteuid() ||
      (st.st_mode&0777)!=0600 || flock(lock,LOCK_EX|LOCK_NB))return 93;
  const auto boot=text("/proc/sys/kernel/random/boot_id");
  if(!uuid(boot))return 93;
  for(const char* name:{"gpu-owner-state","gpu-heap-state"}) {
    const std::string path=work+"/"+name;struct stat info;
    if(absent(path))continue;
    if(lstat(path.c_str(),&info) || !S_ISREG(info.st_mode) || info.st_uid!=geteuid() ||
        (info.st_mode&0777)!=0600 || info.st_size<=0 || info.st_size>4096)return 93;
    const auto raw=readFile(path);
    if(raw.empty() || !priorClear(raw,boot,!std::strcmp(name,"gpu-heap-state")?1:3))return 93;
  }
  if(!absent(root+"/gpu-system-heap-owner")) {
#ifdef PEN_GPU_DIAGNOSTIC_OWNER
    return 2;
#endif
    struct stat info;unsigned long long timeout=0;
    const char* diagnostic=getenv("CHROMIUM_PEN_DIAGNOSTICS");
    const char* seconds=getenv("CHROMIUM_TEST_TIMEOUT");
    if(lstat((root+"/gpu-system-heap-owner").c_str(),&info) || !S_ISREG(info.st_mode) || (info.st_mode&0022) ||
        (info.st_uid!=0 && info.st_uid!=geteuid()) ||
        readFile(root+"/gpu-system-heap-owner")!=kSystemHeapMarker ||
        !seconds || !decimal(seconds,timeout) || (!developmentG29 && std::strcmp(mode,"auto")) ||
        !SystemHeapSessionAllowed(true,readFile(root+"/gpu-owner-protocol")=="native-v1\n",
            readFile(root+"/mali-driver-experiment")=="g29p1-gles-browser-experiment-v1\n",
            readFile(root+"/gpu-kernel-policy")=="stock-owned-development-v1\n",
            diagnostic && !std::strcmp(diagnostic,"1"),timeout,false,developmentG29))return 2;
  }
  if(!absent(root+"/gpu-system-heap-legacy419")) {
    struct stat info;
    const auto marker=root+"/gpu-system-heap-legacy419";
    if(!developmentG29 || readFile(root+"/gpu-system-heap-owner")!=kSystemHeapMarker ||
        lstat(marker.c_str(),&info) || !S_ISREG(info.st_mode) || (info.st_mode&0022) ||
        (info.st_uid!=0 && info.st_uid!=geteuid()) || readFile(marker)!=kSystemHeap419Marker)return 2;
  }
  struct sigaction action={};action.sa_handler=stopSignal;sigemptyset(&action.sa_mask);
  for(int signal:{SIGTERM,SIGINT,SIGHUP})if(sigaction(signal,&action,nullptr))return 2;
  struct sigaction childAction={};childAction.sa_handler=SIG_DFL;sigemptyset(&childAction.sa_mask);
  if(sigaction(SIGCHLD,&childAction,nullptr))return 2;
  signal(SIGPIPE,SIG_IGN);
  LinuxOperations operations(root,work,session,static_cast<unsigned>(generation),directory);
  if(!operations.identityReady())return 2;
  Owner owner(operations);const auto profile=owner.Start();
  operations.ReleaseKernelEvidence();
  if(profile==Profile::Error || stopping) {
    bool released=owner.Stop(operations.retain());
    if(released)operations.Store("gpu-owner-exit",operations.Ack("released"));
    return released?(operations.controlValid()?0:2):93;
  }
  const std::string value=profile==Profile::Gpu?"gpu":profile==Profile::Fallback?"cpu-fallback":"cpu-unavailable";
  // Evidence only. Release still requires the owner's independent cleanup ACK.
  if(!operations.Store("gpu-owner-route",operations.Ack(operations.Route())))
    std::fprintf(stderr,"Pen GPU owner: route evidence unavailable\n");
  const char* ready=profile==Profile::Gpu && operations.FirmwareMali()?operations.FirmwareMali()->ready:value.c_str();
  if(!pen::WriteSessionFile(work,"gpu-profile",value) || !operations.Store("gpu-owner-ready",operations.Ack(ready))) {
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
