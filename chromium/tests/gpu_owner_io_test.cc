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
// Real parser/checksum/journal methods; never calls module or GPU operations.
#define PEN_GPU_OWNER_HOST_TEST 1
#define main pen_gpu_owner_entry
#include "../runtime/pen-gpu-owner.cc"
#undef main
#include <cassert>
extern "C" int __real_waitid(idtype_t,id_t,siginfo_t*,int);
static bool interrupt_wait=true;
static bool pretend_mali=false;
static mode_t pretend_heap=0;
static bool inspect_heap=false;
extern "C" int __real_lstat(const char*,struct stat*);
extern "C" int __wrap_lstat(const char* path,struct stat* info) {
  if(inspect_heap && !std::strcmp(path,"/dev/dma_heap/system")) {
    if(!pretend_heap) {errno=ENOENT;return -1;}
    std::memset(info,0,sizeof(*info));info->st_mode=pretend_heap|0600;return 0;
  }
  if(pretend_mali && !std::strcmp(path,"/dev/mali0")) {
    std::memset(info,0,sizeof(*info));info->st_mode=S_IFCHR|0600;return 0;
  }
  return __real_lstat(path,info);
}
namespace {
struct LinuxOperationsTestPeer {
  static bool needsHeap(const LinuxOperations& ops) {return ops.nativeHeap_;}
};
}
extern "C" int __wrap_waitid(idtype_t type,id_t id,siginfo_t* info,int options) {
  if(interrupt_wait) {interrupt_wait=false;errno=EINTR;return -1;}
  return __real_waitid(type,id,info,options);
}

int main(int argc,char** argv) {
  assert(argc==2 || argc==3);
  const std::string path=argv[1],session(32,'a');
  int directory=open(path.c_str(),O_RDONLY|O_DIRECTORY|O_CLOEXEC);assert(directory>=0);
  if(argc==3 && !std::strcmp(argv[2],"boot-evidence")){
    auto block=[](int,struct stat* st){st->st_mode=S_IFBLK;return 0;};
    auto file=[](int,struct stat* st){st->st_mode=S_IFREG;return 0;};
    auto statError=[](int,struct stat*){errno=EBADF;return -1;};
    auto hash=[](int,size_t,int*){return std::string("expected");};
    auto unreadable=[](int,size_t,int* error){*error=EIO;return std::string();};
    assert(readBoot(-1,EACCES,block,hash).error==EACCES);
    assert(readBoot(directory,0,block,unreadable).stage==PEN_GPU_BOOT_READ);
    assert(readBoot(directory,0,statError,hash).stage==PEN_GPU_BOOT_STAT);
    assert(readBoot(directory,0,file,hash).stage==PEN_GPU_BOOT_TYPE);
    const StockTarget rows[]={{"measured","old",true},{"measured","new",true},{"other","third",false}};
    bool clash=false;
    assert(!std::strcmp(measuredBoard(std::string("measured\0",9),rows,clash),"measured"));
    assert(!measuredBoard(std::string("not-measured\0",13),rows,clash) && !clash);
    assert(!measuredBoard(std::string("measured\0other\0",15),rows,clash) && clash);
    assert(measuredBoot("measured","old",rows)==&rows[0] && measuredBoot("measured","new",rows)==&rows[1]);
    assert(!measuredBoot("measured","third",rows) && !measuredBoot("other","new",rows));
    const StockTarget duplicate[]={{"measured","old",true},{"measured","old",false}};
    assert(!measuredBoot("measured","old",duplicate));
    assert(readBoot(directory,0,block,hash).digest=="expected");
    close(directory);return 0;
  }
  if(argc==3 && std::string(argv[2]).rfind("heap-",0)==0) {
    const auto store=[&](const char* name,const char* value) {
      int fd=open((path+"/"+name).c_str(),O_WRONLY|O_CREAT|O_EXCL,0600);assert(fd>=0);
      assert(write(fd,value,std::strlen(value))==static_cast<ssize_t>(std::strlen(value)));close(fd);
    };
    store("gpu-system-heap-owner",kSystemHeapMarker);store("mali-driver-profile",kMaliDevelopmentProfile);
    const std::string mode=argv[2];
    inspect_heap=true;
    if(mode=="heap-native")pretend_heap=S_IFCHR;
    else if(mode=="heap-file")pretend_heap=S_IFREG;
    else if(mode=="heap-link")pretend_heap=S_IFLNK;
    else assert(mode=="heap-missing");
    LinuxOperations ops(path,path,session,1,directory);
    assert(LinuxOperationsTestPeer::needsHeap(ops)==(mode!="heap-native"));
    pretend_mali=true;
    assert(ops.Existing());
    assert(LinuxOperationsTestPeer::needsHeap(ops)==(mode!="heap-native"));
    close(directory);return 0;
  }
  const bool borrowProbe=argc==3 && std::string(argv[2]).rfind("borrow-",0)==0;
  if(borrowProbe) {inspect_heap=true;pretend_mali=true;}
  LinuxOperations operations(path,path,session,1,directory);
  assert(operations.identityReady());
  if(argc==3 && !std::strcmp(argv[2],"wrong-policy")) {
    const std::string other=std::string(kKernelPolicy)=="stock-owned-development-v1"?
        "stock-owned-diagnostic-fault-v1\n":"stock-owned-development-v1\n";
    int out=open((path+"/gpu-kernel-policy").c_str(),O_WRONLY|O_CREAT|O_EXCL,0600);assert(out>=0);
    assert(write(out,other.data(),other.size())==static_cast<ssize_t>(other.size()));close(out);
    assert(!operations.Admit());Snapshot state;state.phase=Phase::Complete;
    assert(operations.Journal(state));assert(readFile(path+"/gpu-owner-state").find("reason=existing-node-only\n")!=std::string::npos);
    close(directory);return 0;
  }
  if(argc==3 && !std::strcmp(argv[2],"foreign-node")) {
    pretend_mali=true;
#ifdef PEN_GPU_DIAGNOSTIC_OWNER
    assert(!operations.Existing());
#else
    assert(operations.Existing());
#endif
    close(directory);return 0;
  }
  if(argc==3) {
    struct sigaction action={};action.sa_handler=stopSignal;sigemptyset(&action.sa_mask);
    assert(!sigaction(SIGTERM,&action,nullptr));
    int input[2];assert(!pipe(input) && dup2(input[0],STDIN_FILENO)==STDIN_FILENO);
    if(borrowProbe) {
      Owner owner(operations);
      const bool fail=std::string(argv[2])=="borrow-failed-probe";
      assert(owner.Start()==(fail?Profile::Fallback:Profile::Gpu));
      assert(owner.state().borrowed && !owner.state().count() && owner.Stop(false));
      assert(absent(path+"/gpu-heap-state"));
      close(input[0]);close(input[1]);close(directory);return 0;
    }
    std::thread signal;
    const bool cancel=!std::strcmp(argv[2],"cancel-probe");
    if(cancel)signal=std::thread([] {std::this_thread::sleep_for(std::chrono::milliseconds(20));kill(getpid(),SIGTERM);});
    const auto result=operations.Probe();
    if(signal.joinable())signal.join();
    assert(result==(cancel?ProbeResult::Failed:ProbeResult::Ready));
    assert(operations.Returned());close(input[0]);close(input[1]);close(directory);return 0;
  }
  Snapshot state;state.phase=Phase::Complete;
  assert(operations.Journal(state));
  auto raw=readFile(path+"/gpu-owner-state");assert(!raw.empty());
  const auto current=text("/proc/sys/kernel/random/boot_id");
  assert(priorClear(raw,current));
  auto pending=raw;pending.replace(pending.find("phase=complete"),14,"phase=retained");
  assert(!priorClear(pending,current));
  assert(priorClear(pending,"12345678-1234-1234-1234-123456789abc"));
  assert(!priorClear(raw.substr(0,raw.size()-1),current));
  assert(!priorClear(raw+"phase=complete\n",current));
  auto malformed=raw;malformed[5]='\0';assert(!priorClear(malformed,current));
  auto bad=raw;bad.replace(bad.find("version=1"),9,"version=2");assert(!priorClear(bad,current));
  assert(!priorClear("complete",current));
  assert(!operations.Store("../foreign","abc"));
  assert(operations.Store("gpu-owner-ready","abc"));
  int fd=openat(directory,"gpu-owner-ready",O_RDONLY|O_CLOEXEC);assert(fd>=0);
  assert(digestFd(fd,3)=="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  assert(digestFd(fd,2).empty());
  close(fd);
  const auto licenses=path+"/share/licenses/pen-gpu-kernel";
  assert(!mkdir((path+"/share").c_str(),0700));
  assert(!mkdir((path+"/share/licenses").c_str(),0700));
  assert(!mkdir(licenses.c_str(),0700));
  const auto manifest=licenses+"/SOURCE-MANIFEST.json";
  const std::string content="{\"source\":\"fixture\"}\n",expected=digest(content);
  auto writeManifest=[&](const std::string& bytes) {
    int out=open(manifest.c_str(),O_WRONLY|O_CREAT|O_TRUNC|O_CLOEXEC,0600);assert(out>=0);
    assert(write(out,bytes.data(),bytes.size())==static_cast<ssize_t>(bytes.size()));close(out);
  };
  assert(!verifySourceManifest(path,expected));
  writeManifest(content);
  assert(verifySourceManifest(path,expected));
  assert(!verifySourceManifest(path,std::string(64,'0')));
  assert(!chmod(manifest.c_str(),0666));assert(!verifySourceManifest(path,expected));
  assert(!chmod(manifest.c_str(),0600));
  assert(!rename(manifest.c_str(),(manifest+".real").c_str()));
  assert(!symlink((manifest+".real").c_str(),manifest.c_str()));
  assert(!verifySourceManifest(path,expected));assert(!unlink(manifest.c_str()));
  assert(!mkfifo(manifest.c_str(),0600));assert(!verifySourceManifest(path,expected));
  assert(!unlink(manifest.c_str()));
  writeManifest(std::string(1024*1024+1,'x'));
  assert(!verifySourceManifest(path,digest(std::string(1024*1024+1,'x'))));
  writeManifest(content);
  assert(!rename(licenses.c_str(),(licenses+".real").c_str()));
  assert(!symlink((licenses+".real").c_str(),licenses.c_str()));
  assert(!verifySourceManifest(path,expected));
  close(directory);
  return 0;
}
