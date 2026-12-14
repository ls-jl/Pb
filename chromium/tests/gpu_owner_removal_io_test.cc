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
// Host-only IO around the complete production owner, never real module syscalls.
#define PEN_GPU_OWNER_HOST_TEST 1
#define main pen_gpu_owner_entry
#include "../runtime/pen-gpu-owner.cc"
#undef main
#include <cassert>
#include <cstdarg>
#include <filesystem>

extern "C" int __real_open(const char*,int,...);
extern "C" int __real_lstat(const char*,struct stat*);
extern "C" int __real_stat(const char*,struct stat*);
extern "C" char* __real_realpath(const char*,char*);
extern "C" int __real_nanosleep(const struct timespec*,struct timespec*);

namespace {
struct LinuxOperationsTestPeer {
  static void SetPlatformInode(LinuxOperations& operations,ino_t inode) {
    operations.platformInode_=inode;
  }
  static bool ReleaseRequested(const LinuxOperations& operations) {
    return operations.releaseRequested_;
  }
};

const std::string module="/sys/module/bifrost_kbase";
std::string fixtureRoot,scenario;
unsigned sleeps=0,deletions=0,refReads=0;
uint64_t requestedSleep=0;
bool expectDeletion=false;

std::string Mapped(const char* path) {
  const std::string value(path);
  const std::set<std::string> paths={module,module+"/notes/.note.gnu.build-id",
      module+"/initstate",module+"/refcnt",module+"/parameters/pen_platform_trial",
      kDevice,std::string(kDevice)+"/driver_override",std::string(kDevice)+"/driver/module"};
  if(paths.count(value)) {
    assert(!fixtureRoot.empty());
    return fixtureRoot+value;
  }
  // An unexpected production device/sysfs access must never escape to the host.
  if(value=="/sys" || value.rfind("/sys/",0)==0 ||
      (value.rfind("/dev/",0)==0 && value!="/dev/urandom")) {
    std::fprintf(stderr,"Unexpected hardware path: %s\n",path);
    std::abort();
  }
  return value;
}

void Write(const std::string& path,const std::string& value) {
  const int fd=__real_open(path.c_str(),O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC,0600);
  assert(fd>=0);
  assert(write(fd,value.data(),value.size())==static_cast<ssize_t>(value.size()));
  assert(close(fd)==0);
}

void MakeModule(const std::string& path,const std::string& note,const std::string& token) {
  assert(std::filesystem::create_directories(path+"/notes"));
  assert(std::filesystem::create_directories(path+"/parameters"));
  Write(path+"/notes/.note.gnu.build-id",note);
  Write(path+"/parameters/pen_platform_trial",token+"\n");
  Write(path+"/initstate","live\n");
  Write(path+"/refcnt","2\n");
}

void ChangeDuringSleep() {
  const auto path=fixtureRoot+module;
  if(scenario=="drop" || scenario=="drop-at-deadline")Write(path+"/refcnt","0\n");
  else if(scenario=="missing-during-wait")assert(unlink((path+"/refcnt").c_str())==0);
  else if(scenario=="malformed-during-wait")Write(path+"/refcnt","unknown\n");
  else if(scenario=="identity-during-wait") {
    assert(rename(path.c_str(),(fixtureRoot+"/old-module").c_str())==0);
    assert(rename((fixtureRoot+"/replacement").c_str(),path.c_str())==0);
  } else if(scenario=="note-during-wait")Write(path+"/notes/.note.gnu.build-id","changed-note");
  else if(scenario=="platform-during-wait") {
    const auto device=fixtureRoot+kDevice;
    assert(rename(device.c_str(),(fixtureRoot+"/old-platform").c_str())==0);
    assert(std::filesystem::create_directory(device));
  } else if(scenario=="binding-during-wait") {
    const auto link=fixtureRoot+kDevice+"/driver/module";
    assert(unlink(link.c_str())==0);
    assert(symlink((fixtureRoot+"/sys/module/foreign_gpu").c_str(),link.c_str())==0);
  } else if(scenario=="override-during-wait")Write(fixtureRoot+kDevice+"/driver_override","foreign\n");
  else if(scenario=="trial-during-wait")Write(path+"/parameters/pen_platform_trial","foreign\n");
  else if(scenario=="state-during-wait")Write(path+"/initstate","going\n");
  // Set references to zero as well: identity rejection must take precedence.
  if(scenario=="identity-during-wait" || scenario=="note-during-wait" ||
      scenario=="platform-during-wait" || scenario=="binding-during-wait" ||
      scenario=="override-during-wait" || scenario=="trial-during-wait" || scenario=="state-during-wait")
    Write(path+"/refcnt","0\n");
}

void ParseControl(LinuxOperations& operations,const std::string& control) {
  int input[2];assert(pipe(input)==0);
  assert(dup2(input[0],STDIN_FILENO)==STDIN_FILENO);
  assert(close(input[0])==0);
  std::string message;
  if(control=="stop" || control=="retain")message=control+"\n";
  else if(control=="malformed")message="insmod\n";
  else if(control=="partial")message="sto";
  else assert(control=="eof" || control=="signal" || control=="none");
  if(!message.empty())assert(write(input[1],message.data(),message.size())==static_cast<ssize_t>(message.size()));
  if(control=="eof" || control=="partial") {assert(close(input[1])==0);input[1]=-1;}
  if(control=="signal") {
    struct sigaction action={};action.sa_handler=stopSignal;sigemptyset(&action.sa_mask);
    assert(sigaction(SIGTERM,&action,nullptr)==0);
    assert(raise(SIGTERM)==0);
  }
  if(control=="none")assert(!operations.Cancelled());
  else {
    bool cancelled=false;
    for(unsigned index=0;index<=message.size()+1 && !cancelled;++index)cancelled=operations.Cancelled();
    assert(cancelled);
  }
  assert(LinuxOperationsTestPeer::ReleaseRequested(operations)==(control=="stop"));
  assert(operations.retain()==(control=="retain" || control=="malformed"));
  assert(operations.controlValid()==(control!="malformed" && control!="partial"));
  if(input[1]>=0)assert(close(input[1])==0);
}
}  // namespace

extern "C" int __wrap_open(const char* path,int flags,...) {
  mode_t mode=0;
  if((flags&O_CREAT) || (flags&O_TMPFILE)==O_TMPFILE) {
    va_list args;va_start(args,flags);mode=va_arg(args,int);va_end(args);
  }
  const auto mapped=Mapped(path);
  if(path==module+"/refcnt") {
    ++refReads;
    if(scenario=="io-error" || (scenario=="io-error-during-wait" && sleeps)) {errno=EIO;return -1;}
  }
  return __real_open(mapped.c_str(),flags,mode);
}

extern "C" int __wrap_lstat(const char* path,struct stat* info) {
  return __real_lstat(Mapped(path).c_str(),info);
}

extern "C" int __wrap_stat(const char* path,struct stat* info) {
  return __real_stat(Mapped(path).c_str(),info);
}

extern "C" char* __wrap_realpath(const char* path,char* resolved) {
  char actual[PATH_MAX];
  if(!__real_realpath(Mapped(path).c_str(),actual))return nullptr;
  std::string value(actual);
  // Preserve canonical sysfs names, but resolve the real temporary symlink first.
  if(value.rfind(fixtureRoot+"/sys/",0)==0)value.erase(0,fixtureRoot.size());
  if(!resolved)return strdup(value.c_str());
  assert(value.size()<PATH_MAX);
  std::memcpy(resolved,value.c_str(),value.size()+1);return resolved;
}

extern "C" int __wrap_nanosleep(const struct timespec* duration,struct timespec* remaining) {
  assert(duration->tv_sec==0 && duration->tv_nsec>0 && duration->tv_nsec<=25000000);
  ++sleeps;
  requestedSleep+=static_cast<uint64_t>(duration->tv_nsec)/1000000;
  assert(requestedSleep<=2000);
  if(scenario=="drop-at-deadline") {
    assert(sleeps==1);
    // A delayed wakeup must still take the final identity/refcount sample.
    const struct timespec delayed={2,100000000};
    const int result=__real_nanosleep(&delayed,remaining);
    assert(result==0);
    ChangeDuringSleep();return result;
  }
  if(sleeps==1)ChangeDuringSleep();
  return __real_nanosleep(duration,remaining);
}

extern "C" long __wrap_syscall(long number,...) {
  // Never forward ANY syscall, even if the fixture accidentally reaches Load().
  assert(number==SYS_delete_module && expectDeletion && deletions==0);
  va_list args;va_start(args,number);
  const char* name=va_arg(args,const char*);
  const int flags=va_arg(args,int);va_end(args);
  assert(std::strcmp(name,"bifrost_kbase")==0 && flags==O_NONBLOCK);
  assert(text(fixtureRoot+module+"/refcnt")=="0");
  const auto journal=readFile(fixtureRoot+"/gpu-owner-state");
  assert(journal.find("phase=removing\noperation=2\n")!=std::string::npos);
  assert(journal.find("module2="+std::string(kModules[2].sha)+":")!=std::string::npos);
  ++deletions;
  assert(rename((fixtureRoot+module).c_str(),(fixtureRoot+"/removed-module").c_str())==0);
  return 0;
}

int main(int argc,char** argv) {
  assert(argc==4);
  fixtureRoot=argv[1];scenario=argv[2];const std::string control=argv[3];
  const std::set<std::string> scenarios={"ready","drop","drop-at-deadline","busy","io-error","missing","malformed",
      "negative","overflow","io-error-during-wait","missing-during-wait","malformed-during-wait",
      "identity-during-wait","note-during-wait","platform-during-wait","binding-during-wait",
      "override-during-wait","trial-during-wait","state-during-wait"};
  assert(scenarios.count(scenario));
  char canonicalRoot[PATH_MAX];assert(__real_realpath(fixtureRoot.c_str(),canonicalRoot));
  assert(fixtureRoot==canonicalRoot);
  const int directory=__real_open(fixtureRoot.c_str(),O_RDONLY|O_DIRECTORY|O_CLOEXEC);assert(directory>=0);
  LinuxOperations operations(fixtureRoot,fixtureRoot,std::string(32,'a'),1,directory);
  assert(operations.identityReady());
  Owner owner(operations);
  assert(operations.Journal(owner.state()));
  GKeyFile* journal=g_key_file_new();
  assert(g_key_file_load_from_file(journal,(fixtureRoot+"/gpu-owner-state").c_str(),G_KEY_FILE_NONE,nullptr));
  char* trial=g_key_file_get_string(journal,"owner","trial",nullptr);assert(trial);
  const std::string token(trial);g_free(trial);g_key_file_free(journal);
  assert(hex(token,16));

  // A real GNU build-id note; Verify hashes these bytes through production Inspect.
  const unsigned char bytes[]={4,0,0,0,20,0,0,0,3,0,0,0,'G','N','U',0,
      1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20};
  const std::string note(reinterpret_cast<const char*>(bytes),sizeof(bytes));
  MakeModule(fixtureRoot+module,note,token);
  MakeModule(fixtureRoot+"/replacement",note,token);
  assert(std::filesystem::create_directories(fixtureRoot+kDevice+"/driver"));
  assert(std::filesystem::create_directory(fixtureRoot+"/sys/module/foreign_gpu"));
  assert(symlink((fixtureRoot+module).c_str(),(fixtureRoot+kDevice+"/driver/module").c_str())==0);
  Write(fixtureRoot+kDevice+"/driver_override","pen-mali-"+token+"\n");
  struct stat platform,moduleInfo;
  assert(__real_stat((fixtureRoot+kDevice).c_str(),&platform)==0);
  LinuxOperationsTestPeer::SetPlatformInode(operations,platform.st_ino);
  assert(__real_lstat((fixtureRoot+module).c_str(),&moduleInfo)==0);
  auto& snapshot=const_cast<Snapshot&>(owner.state());
  snapshot.phase=Phase::Ready;
  snapshot.owned[2]=Identity{static_cast<uint64_t>(moduleInfo.st_dev),static_cast<uint64_t>(moduleInfo.st_ino),digest(note)};
  assert(operations.Journal(snapshot));

  if(scenario=="ready")Write(fixtureRoot+module+"/refcnt","0\n");
  else if(scenario=="missing")assert(unlink((fixtureRoot+module+"/refcnt").c_str())==0);
  else if(scenario=="malformed")Write(fixtureRoot+module+"/refcnt","unknown\n");
  else if(scenario=="negative")Write(fixtureRoot+module+"/refcnt","-1\n");
  else if(scenario=="overflow")Write(fixtureRoot+module+"/refcnt","18446744073709551616\n");
  ParseControl(operations,control);
  const bool explicitStop=control=="stop";
  expectDeletion=explicitStop && (scenario=="ready" || scenario=="drop" || scenario=="drop-at-deadline");
  const auto began=Clock::now();
  assert(owner.Stop(operations.retain())==expectDeletion);
  const auto elapsed=std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now()-began).count();
  assert(deletions==(expectDeletion?1u:0u));
  assert(owner.state().count()==(expectDeletion?0u:1u));
  assert(owner.state().phase==(expectDeletion?Phase::Complete:Phase::Retained));
  assert(!owner.state().uncertain && owner.state().operation==-1);
  const auto state=readFile(fixtureRoot+"/gpu-owner-state");
  assert(state.find(expectDeletion?"phase=complete\n":"phase=retained\n")!=std::string::npos);
  const std::string owned="module2="+std::string(kModules[2].sha)+(expectDeletion?"\n":":");
  assert(state.find(owned)!=std::string::npos);
  if(!explicitStop || scenario=="ready" || scenario=="io-error" || scenario=="missing" ||
      scenario=="malformed" || scenario=="negative" || scenario=="overflow")assert(sleeps==0);
  // The production deadline uses floor(monotonic milliseconds); the outer
  // duration floors a difference, so their boundaries may differ by 1ms.
  else if(scenario=="busy") {assert(sleeps>0 && elapsed>=1999);}
  else assert(sleeps==1);
  if(scenario=="drop-at-deadline")assert(elapsed>=2000);
  if(control=="retain" || control=="malformed")assert(refReads==0);
  else if(expectDeletion)assert(refReads==(scenario=="ready"?2u:3u));
  else if(sleeps<=1)assert(refReads<=2);
  assert(close(directory)==0);
  std::printf("released=%d owned=%u deletes=%u sleeps=%u ref_reads=%u\n",
      expectDeletion?1:0,owner.state().count(),deletions,sleeps,refReads);
}
