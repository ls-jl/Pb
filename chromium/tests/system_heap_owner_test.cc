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
// Actual native adapter/state machine; redirected sysfs and fake module syscalls.
#define PEN_GPU_OWNER_HOST_TEST 1
#define main pen_gpu_owner_entry
#include "../runtime/pen-gpu-owner.cc"
#undef main
#include <cassert>
#include <cstdarg>
#include <filesystem>
#include <fstream>

namespace fs=std::filesystem;
static std::string fixture;
static std::string moduleName="pen_system_heap",miscName="pen-system-heap";
static std::set<int> pins;
static unsigned extraRefs=0,releaseAfterReads=0,loads=0,removes=0;
static unsigned long long allocated=0;
static bool rejectLoad=false,unknownLoad=false,failJournal=false,denyPin=false;
static bool mdevMode=false,devtmpfsParent=false;
static gid_t nodeGroup=0;
static std::string mapped(const char* path) {
  if(fixture.empty())return path;
  const std::string value=path;
  for(const auto& prefix:std::vector<std::string>{"/dev/dma_heap","/sys/module/"+moduleName,"/sys/class/misc/"+miscName})
    if(value==prefix || value.rfind(prefix+"/",0)==0)return fixture+value;
  if(value=="/proc/sys/kernel/tainted")return fixture+"/taint";
  if(value=="/proc/sys/kernel/random/boot_id")return fixture+"/boot";
  return path;
}
static void put(const std::string& path,const std::string& value) {
  fs::create_directories(fs::path(path).parent_path());
  const auto stage=path+".stage";
  {std::ofstream stream(stage);stream<<value;assert(stream.good());}
  assert(!rename(stage.c_str(),path.c_str()));
}
static void counters() {
  if(!fixture.empty() && fs::is_directory(fixture+"/sys/module/"+moduleName)) {
    put(fixture+"/sys/module/"+moduleName+"/refcnt",std::to_string(pins.size()+extraRefs)+"\n");
    put(fixture+"/sys/module/"+moduleName+"/parameters/allocated_bytes",std::to_string(allocated)+"\n");
  }
}
extern "C" int __real_open(const char*,int,...);
extern "C" int __real_openat(int,const char*,int,...);
extern "C" int __real_lstat(const char*,struct stat*);
extern "C" int __real_fstat(int,struct stat*);
extern "C" int __real_close(int);
extern "C" int __real_rmdir(const char*);
extern "C" int __wrap_open(const char* path,int flags,...) {
  mode_t mode=0;if(flags&O_CREAT) {va_list args;va_start(args,flags);mode=va_arg(args,int);va_end(args);}
  const auto value=mapped(path);
  if(!fixture.empty() && value==fixture+"/sys/module/"+moduleName+"/refcnt" && releaseAfterReads && !--releaseAfterReads) {
    extraRefs=0;counters();
  }
  if(!fixture.empty() && value==fixture+"/dev/dma_heap/system" && denyPin) {errno=EACCES;return -1;}
  if(!fixture.empty() && value==fixture+"/dev/dma_heap/system" && mdevMode)assert(!chmod(value.c_str(),0660));
  int fd=__real_open(value.c_str(),flags,mode);
  if(fd>=0 && !fixture.empty() && value==fixture+"/dev/dma_heap/system") {pins.insert(fd);counters();}
  return fd;
}
extern "C" int __wrap_openat(int directory,const char* path,int flags,...) {
  mode_t mode=0;if(flags&O_CREAT) {va_list args;va_start(args,flags);mode=va_arg(args,int);va_end(args);}
  if(failJournal && std::string(path).rfind("gpu-heap-state.",0)==0) {errno=EIO;return -1;}
  return __real_openat(directory,path,flags,mode);
}
static void character(struct stat* value) {
  value->st_mode=(value->st_mode&0777)|S_IFCHR;value->st_rdev=makedev(10,241);
  value->st_gid=nodeGroup;
}
extern "C" int __wrap_lstat(const char* path,struct stat* value) {
  auto name=mapped(path);int result=__real_lstat(name.c_str(),value);
  if(!result && !fixture.empty() && name==fixture+"/dev/dma_heap/system")character(value);
  return result;
}
extern "C" int __wrap_fstat(int fd,struct stat* value) {
  int result=__real_fstat(fd,value);if(!result && pins.count(fd))character(value);return result;
}
extern "C" int __wrap_close(int fd) {
  bool pin=pins.erase(fd);int result=__real_close(fd);if(pin)counters();return result;
}
extern "C" int __wrap_rmdir(const char* path) {return __real_rmdir(mapped(path).c_str());}
extern "C" long __wrap_syscall(long number,...) {
  assert(!fixture.empty());va_list args;va_start(args,number);
  if(number==SYS_finit_module) {
    int fd=va_arg(args,int);const char* options=va_arg(args,const char*);int flags=va_arg(args,int);va_end(args);
    assert(fd>=0 && !*options && !flags);++loads;
    if(rejectLoad) {errno=ENOEXEC;return -1;}
    put(fixture+"/sys/module/"+moduleName+"/initstate","live\n");
    put(fixture+"/sys/module/"+moduleName+"/notes/.note.gnu.build-id","heap-note");
    put(fixture+"/sys/class/misc/"+miscName+"/dev","10:241\n");
    put(fixture+"/dev/dma_heap/system","");assert(!chmod((fixture+"/dev/dma_heap/system").c_str(),0600));
    counters();if(unknownLoad) {errno=EINTR;return -1;}return 0;
  }
  assert(number==SYS_delete_module);
  const char* name=va_arg(args,const char*);int flags=va_arg(args,int);va_end(args);
  assert(!std::strcmp(name,moduleName.c_str()) && flags==O_NONBLOCK);
  assert(pins.empty() && !extraRefs && !allocated);++removes;
  fs::remove_all(fixture+"/sys/module/"+moduleName);
  fs::remove_all(fixture+"/sys/class/misc/"+miscName);
  fs::remove(fixture+"/dev/dma_heap/system");
  if(devtmpfsParent)assert(fs::remove(fixture+"/dev/dma_heap"));
  return 0;
}
namespace {
struct SystemHeapTestPeer {
  static void Pin(SystemHeapOperations& ops,const ModulePin* pin) {ops.module_=pin;ops.features_=[](int){return true;};}
  static void DenyFeatures(SystemHeapOperations& ops) {ops.features_=[](int){return false;};}
};
}

int main(int argc,char** argv) {
  assert(argc==3);fixture=argv[1];const std::string label=argv[2];
  const bool legacy=label.rfind("legacy-",0)==0;
  const std::string mode=legacy?label.substr(7):label;
  if(legacy){moduleName="pen_system_heap419";miscName="pen-system-heap419";}
  static_assert(SelectSystemHeap("4.19.161","aarch64",4096,true)==SystemHeapKind::V419);
  static_assert(SelectSystemHeap("4.19.161","aarch64",4096,false)==SystemHeapKind::Unsupported);
  static_assert(SelectSystemHeap("5.10.160","aarch64",4096,false)==SystemHeapKind::V510);
  static_assert(SelectSystemHeap("4.19.161","aarch64",65536,true)==SystemHeapKind::Unsupported);
  static_assert(SelectSystemHeap("4.19.161","x86_64",4096,true)==SystemHeapKind::Unsupported);
  static_assert(SelectSystemHeap("4.19.162","aarch64",4096,true)==SystemHeapKind::Unsupported);
  const std::string boot="12345678-1234-1234-1234-123456789abc",session(32,'a'),token(16,'b');
  put(fixture+"/boot",boot+"\n");put(fixture+"/taint","4096\n");
  if(mode.rfind("entry-",0)==0) {
    const auto work=fixture+"/work";fs::create_directory(work);assert(!chmod(work.c_str(),0700));
    put(work+"/browser-session",session);assert(!chmod((work+"/browser-session").c_str(),0600));
    for(const auto& row:std::vector<std::pair<std::string,std::string>>{
        {"gpu-system-heap-owner",kSystemHeapMarker},{"mali-driver-experiment","g29p1-gles-browser-experiment-v1\n"},
        {"gpu-owner-protocol","native-v1\n"},{"gpu-kernel-policy","stock-owned-development-v1\n"}}) {
      put(fixture+"/"+row.first,row.second);assert(!chmod((fixture+"/"+row.first).c_str(),0600));
    }
    assert(!setenv("CHROMIUM_GPU_MODE","auto",1));
    assert(!setenv("CHROMIUM_PEN_DIAGNOSTICS","1",1));
    assert(!setenv("CHROMIUM_TEST_TIMEOUT","300",1));
    if(mode=="entry-policy")put(fixture+"/gpu-kernel-policy","stock-owned-diagnostic-fault-v1\n");
    else if(mode=="entry-protocol")put(fixture+"/gpu-owner-protocol","other\n");
    else if(mode=="entry-marker")put(fixture+"/gpu-system-heap-owner","other\n");
    else if(mode=="entry-diagnostics")assert(!setenv("CHROMIUM_PEN_DIAGNOSTICS","0",1));
    else if(mode=="entry-timeout")assert(!setenv("CHROMIUM_TEST_TIMEOUT","901",1));
    else if(mode=="entry-mode")assert(!setenv("CHROMIUM_GPU_MODE","required",1));
    else assert(false);
    char program[]="owner",generation[]="1";
    char* arguments[]={program,const_cast<char*>(fixture.c_str()),const_cast<char*>(work.c_str()),
        const_cast<char*>(session.c_str()),generation,nullptr};
    assert(pen_gpu_owner_entry(5,arguments)==2 && !loads && !removes && pins.empty());
    assert(!fs::exists(work+"/gpu-owner-state") && !fs::exists(work+"/gpu-heap-state"));
    std::printf("Actual system-heap owner: %s passed\n",label.c_str());return 0;
  }
  const auto payload=fixture+(legacy?"/gpu/modules/4.19.161/pen_system_heap419.ko":"/gpu/modules/5.10.160/pen_system_heap.ko");
  put(payload,"sealed-test-module");assert(!chmod(payload.c_str(),0600));
  const auto sha=digest("sealed-test-module"),note=digest("heap-note");
  const ModulePin pin={moduleName.c_str(),sha.c_str(),note.c_str()};
  int directory=__real_open(fixture.c_str(),O_RDONLY|O_DIRECTORY|O_CLOEXEC);assert(directory>=0);
  bool allowWait=mode=="wait",cancelled=mode=="cancel";
  {
    SystemHeapOperations ops(fixture,boot,session,1,token,directory,[&] {return cancelled;},[&] {return allowWait;},
        {},legacy?SystemHeapKind::V419:SystemHeapKind::V510);
    SystemHeapTestPeer::Pin(ops,&pin);ops.Allow(mode!="denied");
    if(mode=="features-denied")SystemHeapTestPeer::DenyFeatures(ops);
    ResourceOwner<1> owner(ops);
    if(mode=="foreign")fs::create_directories(fixture+"/dev/dma_heap");
    if(mode=="tainted")put(fixture+"/taint",std::to_string(4096|(1<<9))+"\n");
    if(mode=="hash")put(payload,"changed-module");
    rejectLoad=mode=="reject";unknownLoad=mode=="unknown";failJournal=mode=="journal";denyPin=mode=="probe";
    mdevMode=mode=="mdev";devtmpfsParent=mode=="devtmpfs";
    const auto start=owner.Start();
    if(mode=="normal" || mode=="busy" || mode=="wait" || mode=="node" || mode=="boot" ||
        mode=="mdev" || mode=="devtmpfs" || mode=="unsafe-mode" || mode=="node-group") {
      assert(start==Profile::Gpu && loads==1 && pins.size()==1 && owner.state().count()==1);
      if(mode=="busy") {
        extraRefs=1;allocated=4096;counters();assert(!owner.Stop(false) && !removes && pins.size()==1);
        allocated=0;extraRefs=0;counters();
      }
      if(mode=="node") {
        const auto path=fixture+"/dev/dma_heap/system";
        assert(!rename(path.c_str(),(path+".old").c_str()));put(path,"");assert(!chmod(path.c_str(),0600));
        assert(!owner.Stop(false) && !removes);
        fs::remove(path);assert(!rename((path+".old").c_str(),path.c_str()));
      }
      if(mode=="boot") {
        put(fixture+"/boot","aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa\n");assert(!owner.Stop(false) && !removes);
        put(fixture+"/boot",boot+"\n");
      }
      if(mode=="unsafe-mode") {
        assert(!chmod((fixture+"/dev/dma_heap/system").c_str(),0666));
        assert(!owner.Stop(false) && !removes);
        assert(!chmod((fixture+"/dev/dma_heap/system").c_str(),0600));
      }
      if(mode=="node-group") {
        nodeGroup=999;assert(!owner.Stop(false) && !removes);nodeGroup=0;
      }
      if(mode=="wait") {extraRefs=1;counters();releaseAfterReads=2;}
      assert(owner.Stop(false) && removes==1 && pins.empty());
      assert(owner.Stop(false) && removes==1);
      const auto raw=readFile(fixture+"/gpu-heap-state");assert(priorClear(raw,boot,1) && !priorClear(raw,boot));
      assert(!fs::exists(fixture+"/dev/dma_heap"));
    } else if(mode=="unknown") {
      assert(start==Profile::Error && owner.state().uncertain && !owner.Stop(false) && !removes);
      assert(fs::exists(fixture+"/sys/module/"+moduleName));
      assert(!priorClear(readFile(fixture+"/gpu-heap-state"),boot,1));
    } else if(mode=="probe") {
      assert(start==Profile::Fallback && loads==1 && removes==1 && pins.empty());
      assert(!fs::exists(fixture+"/dev/dma_heap"));
    } else {
      assert((start==Profile::Unavailable || start==Profile::Error) && !removes);
      assert(loads==static_cast<unsigned>(mode=="reject"));
      if(mode=="foreign")assert(fs::is_directory(fixture+"/dev/dma_heap"));
    }
  }
  assert(pins.empty());__real_close(directory);
  std::printf("Actual system-heap owner: %s passed\n",label.c_str());return 0;
}
