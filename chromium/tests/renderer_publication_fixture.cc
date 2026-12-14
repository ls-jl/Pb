// Copyright 2026 The Chromium Authors. BSD-style license in ../embedder/LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// validate, main: publication fault assertions
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Real Window publication methods and file writers; scheduling/Views/GPU query
// boundaries are explicit deterministic fixtures, not a rendered browser.
#include <algorithm>
#include <array>
#include <cassert>
#include <cerrno>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iterator>
#include <map>
#include <memory>
#include <span>
#include <string>
#include <sys/stat.h>
#include <tuple>
#include <unistd.h>
#include <utility>
#include <vector>
#include "pen_renderer_status.h"
#include "pen_renderer_evidence.h"
#include "pen_exit.h"
#include "pen-process-stamp.h"

enum class Fault { kNone, kReadyOnce, kRendererOnce, kReadyAlways, kRendererAlways,
                   kReadyDirectoryOnce, kRendererDirectoryOnce };
Fault fault=Fault::kNone;
unsigned failures=0;
unsigned last_synced_file=0;
extern "C" int __real_fsync(int);
extern "C" int __wrap_fsync(int fd) {
  char name[4096];
  auto length=readlink(("/proc/self/fd/"+std::to_string(fd)).c_str(),name,sizeof(name)-1);
  assert(length>0);name[length]=0;
  auto leaf=std::filesystem::path(name).filename().string();
  bool ready=leaf.starts_with("browser-ready."),renderer=leaf.starts_with("browser-renderer.");
  if(ready||renderer)last_synced_file=ready?1:2;
  struct stat info{};assert(fstat(fd,&info)==0);
  bool fail=(ready&&(fault==Fault::kReadyOnce||fault==Fault::kReadyAlways)) ||
      (renderer&&(fault==Fault::kRendererOnce||fault==Fault::kRendererAlways)) ||
      (S_ISDIR(info.st_mode)&&((last_synced_file==1&&fault==Fault::kReadyDirectoryOnce)||
                              (last_synced_file==2&&fault==Fault::kRendererDirectoryOnce)));
  if(fail) {
    ++failures;
    if(fault==Fault::kReadyOnce||fault==Fault::kRendererOnce||
        fault==Fault::kReadyDirectoryOnce||fault==Fault::kRendererDirectoryOnce)fault=Fault::kNone;
    errno=EIO;return -1;
  }
  return __real_fsync(fd);
}
struct Log { template<class T> Log& operator<<(const T&){return *this;} };
#define LOG(unused) Log()
#define FROM_HERE 0
namespace base {
class FilePath {
 public:
  FilePath()=default;
  explicit FilePath(std::string value):value_(std::move(value)){}
  bool empty() const {return value_.empty();}
  const std::string& value() const {return value_;}
 private:std::string value_;
};
struct CommandLine {
  std::map<std::string,std::string> switches;
  static CommandLine* ForCurrentProcess(){static CommandLine command;return &command;}
  bool HasSwitch(const char* name) const {return switches.contains(name);}
  std::string GetSwitchValueASCII(const char* name) const {
    auto it=switches.find(name);return it==switches.end()?std::string():it->second;
  }
  FilePath GetSwitchValuePath(const char* name) const {return FilePath(GetSwitchValueASCII(name));}
};
bool StringToUint(const std::string& text,unsigned* value) {
  if(text!="1")return false;
  *value=1;return true;
}
template<class Range> struct Span {
  Range& value;
  template<class Other> void copy_from(const Span<Other>& source) {
    assert(std::size(value)==std::size(source.value));
    std::copy(std::begin(source.value),std::end(source.value),std::begin(value));
  }
};
template<class Range> Span<Range> span(Range& value){return {value};}
struct Life {bool live=true;};
template<class T> struct WeakPtr {
  T* pointer;std::weak_ptr<Life> life;
  explicit operator bool() const {auto token=life.lock();return token&&token->live;}
  T* operator->() const {assert(bool(*this));return pointer;}
};
template<class T> class WeakPtrFactory {
 public:
  explicit WeakPtrFactory(T* pointer):pointer_(pointer){}
  ~WeakPtrFactory(){life_->live=false;}
  WeakPtr<T> GetWeakPtr(){return {pointer_,life_};}
 private:T* pointer_;std::shared_ptr<Life> life_=std::make_shared<Life>();
};
template<class Function,class... Args> auto BindOnce(Function function,Args... args) {
  return [function=std::move(function),bound=std::tuple(std::move(args)...)](auto... rest) mutable {
    return std::apply([&](auto&... values){return std::invoke(function,std::move(values)...,std::move(rest)...);},bound);
  };
}
int Milliseconds(int value){return value;}
class OneShotTimer {
 public:
  std::function<void()> callback;
  std::vector<int> delays;
  void Stop(){callback={};}
  template<class F> void Start(int,int delay,F next){delays.push_back(delay);callback=std::move(next);}
  bool IsRunning() const {return bool(callback);}
  void Fire(){assert(callback);auto task=std::move(callback);callback={};task();}
};
}
namespace viz {struct FrameTimingDetails {};}
namespace content {
struct GpuInfo {std::string gl_renderer="Mali-G52 fixture";};
struct GpuDataManager {
  static GpuDataManager* GetInstance(){static GpuDataManager manager;return &manager;}
  GpuInfo GetGPUInfo() const {return {};}
  bool IsEssentialGpuInfoAvailable() const {return true;}
  bool HardwareAccelerationEnabled() const {return true;}
};
struct Features {
  const Features& GetDict() const {return *this;}
  const std::string* FindString(const char*) const {static const std::string value="enabled";return &value;}
};
Features GetFeatureStatus(){return {};}
}
struct Compositor {
  std::function<void(const viz::FrameTimingDetails&)> callback;
  template<class F> void RequestSuccessfulPresentationTimeForNextFrame(F next){callback=std::move(next);}
  void Present(){auto task=std::move(callback);assert(task);task({});}
};
struct Widget {Compositor compositor;Compositor* GetCompositor(){return &compositor;}};
struct Io {
  std::deque<std::function<void()>> work,replies;
  bool reject=false;
  unsigned posts=0;
  template<class F> bool PostTask(int,F task) {
    ++posts;if(reject)return false;work.push_back(std::move(task));return true;
  }
  template<class F,class R> bool PostTaskAndReplyWithResult(int,F task,R reply) {
    ++posts;if(reject)return false;
    work.push_back([this,task=std::move(task),reply=std::move(reply)]() mutable {
      auto result=task();replies.push_back([reply=std::move(reply),result]() mutable {reply(result);});
    });return true;
  }
  void Work(){while(!work.empty()){auto task=std::move(work.front());work.pop_front();task();}}
  void Reply(){while(!replies.empty()){auto task=std::move(replies.front());replies.pop_front();task();}}
  void Drain(){Work();Reply();}
};
namespace pen {
enum class Panel {kNone,kAppearance,kAbout};
class Window {
 public:
  Widget widget;
  Widget* widget_=&widget;
  std::shared_ptr<Io> io_=std::make_shared<Io>();
  bool closing_=false,exiting_=false;
  Panel panel_=Panel::kNone;
  RendererPresentation renderer_presentation_;
  uint64_t renderer_sequence_=0;
  uint32_t renderer_last_flags_=UINT32_MAX,renderer_last_epoch_=0;
  bool renderer_ready_published_=false;
  unsigned update_ready_calls=0;
  void NotifyUpdateBrowserReady(){++update_ready_calls;}
  unsigned renderer_publish_retries_=0;
  base::OneShotTimer renderer_publish_retry_;
  unsigned rebuilds=0;
  int exit_code=0;
  base::WeakPtrFactory<Window> weak_factory_{this};
  uint32_t RendererEvidenceFlags() const;
  std::string Renderer() const;
  void RequestRendererPresentation();
  void PublishRendererEvidence();
  void RendererEvidenceWritten(uint64_t,bool,bool,bool);
  void OnGpuInfoUpdate();
  void OnGpuExtraInfoUpdate();
  void OnGpuProcessCrashed();
  void RebuildPanel(){++rebuilds;}
  void Exit(int code){exit_code=code;closing_=exiting_=true;}
};
}
PRODUCTION_RENDERER_SOURCE

std::string read(const std::filesystem::path& path) {
  std::ifstream file(path,std::ios::binary);
  return {std::istreambuf_iterator<char>(file),std::istreambuf_iterator<char>()};
}
std::string ready(const std::filesystem::path& directory) {
  return read(directory/"ipc/browser-ready");
}
std::string expected_ready() {
  return pen::PresentationReceipt(std::string(32,'a'),1,getpid());
}
void reset(const std::filesystem::path& directory,Fault next=Fault::kNone) {
  std::filesystem::remove_all(directory);std::filesystem::create_directory(directory);
  assert(chmod(directory.c_str(),0700)==0);
  auto ipc=directory/"ipc";std::filesystem::create_directory(ipc);
  assert(chmod(ipc.c_str(),0700)==0 && setenv("XDG_RUNTIME_DIR",ipc.c_str(),1)==0);
  auto* command=base::CommandLine::ForCurrentProcess();
  command->switches={{"pen-session",std::string(32,'a')},{"pen-workdir",directory.string()},{"pen-control-generation","1"}};
  fault=next;failures=last_synced_file=0;
}
void validate(const std::filesystem::path& directory,uint64_t sequence,uint32_t kind=PEN_RENDERER_GPU) {
  auto bytes=read(directory/"browser-renderer");pen_renderer_state state{};
  assert(pen_renderer_decode(bytes.data(),bytes.size(),&state));
  assert(state.sequence==sequence&&state.generation==1&&state.flags&PEN_RENDERER_PRESENTED);
  assert(state.kind==kind);
  assert(ready(directory)==expected_ready() && read(directory/"browser-ready").empty());
}
int main(int argc,char** argv) {
  assert(argc==2);std::filesystem::path directory=argv[1];unsigned cases=0;
  for(bool cpu:{false,true})for(Fault value:{Fault::kReadyOnce,Fault::kRendererOnce,
      Fault::kReadyDirectoryOnce,Fault::kRendererDirectoryOnce}) {
    reset(directory,value);pen::Window window;window.panel_=pen::Panel::kAbout;
    if(cpu) {
      base::CommandLine::ForCurrentProcess()->switches["disable-gpu"]="";
      base::CommandLine::ForCurrentProcess()->switches["pen-renderer-status"]="cpu-unavailable";
    }
    window.RequestRendererPresentation();assert(window.io_->posts==0);
    window.widget.compositor.Present();window.io_->Drain();
    if(!window.renderer_publish_retry_.IsRunning()) {
      std::printf("STATIC_PUBLICATION_NOT_RETRIED fault=%u ready=%zu renderer=%zu\n",
          unsigned(value),ready(directory).size(),read(directory/"browser-renderer").size());return 5;
    }
    assert(!window.exit_code&&failures==1);
    auto rebuilds=window.rebuilds;
    window.renderer_publish_retry_.Fire();window.io_->Drain();validate(directory,2,cpu?PEN_RENDERER_CPU_UNAVAILABLE:PEN_RENDERER_GPU);
    assert(window.rebuilds==rebuilds&&window.renderer_publish_retry_.delays==std::vector<int>{100});
    assert(window.update_ready_calls==1);
    auto count=window.io_->posts;
    for(unsigned i=0;i<100;++i)window.OnGpuInfoUpdate();
    assert(!window.renderer_publish_retry_.IsRunning()&&window.io_->posts==count&&!window.exit_code);++cases;
  }
  reset(directory,Fault::kReadyAlways);
  {
    pen::Window window;window.RequestRendererPresentation();window.widget.compositor.Present();window.io_->Drain();
    for(unsigned i=0;i<3;++i){assert(window.renderer_publish_retry_.IsRunning());window.renderer_publish_retry_.Fire();window.io_->Drain();}
    assert(window.exit_code==76&&failures==4&&!window.renderer_publish_retry_.IsRunning());
    assert((window.renderer_publish_retry_.delays==std::vector<int>{100,250,1000}));
    auto posts=window.io_->posts;window.OnGpuInfoUpdate();assert(window.io_->posts==posts);++cases;
  }
  reset(directory,Fault::kRendererAlways);
  {
    pen::Window window;
    window.RequestRendererPresentation();window.widget.compositor.Present();window.io_->Drain();
    if(ready(directory)!=expected_ready()) {
      std::puts("OPTIONAL_EVIDENCE_BLOCKS_UI_READY");return 6;
    }
    for(unsigned i=0;i<3;++i){assert(window.renderer_publish_retry_.IsRunning());window.renderer_publish_retry_.Fire();window.io_->Drain();}
    assert(!window.exit_code&&failures==4&&!window.renderer_publish_retry_.IsRunning());
    assert(read(directory/"browser-renderer").empty()&&ready(directory)==expected_ready());++cases;
  }
  reset(directory);
  {
    pen::Window window;window.RequestRendererPresentation();window.widget.compositor.Present();window.io_->Drain();validate(directory,1);
    fault=Fault::kRendererAlways;window.OnGpuProcessCrashed();window.io_->Drain();
    for(unsigned i=0;i<3;++i){assert(window.renderer_publish_retry_.IsRunning());window.renderer_publish_retry_.Fire();window.io_->Drain();}
    assert(!window.exit_code&&failures==4&&!window.renderer_publish_retry_.IsRunning());
    assert(read(directory/"browser-renderer").empty()&&ready(directory)==expected_ready());
    fault=Fault::kNone;window.widget.compositor.Present();window.io_->Drain();
    assert(!read(directory/"browser-renderer").empty()&&!window.exit_code);++cases;
  }
  for(bool closing:{false,true}) {
    reset(directory,Fault::kReadyOnce);pen::Window window;
    window.RequestRendererPresentation();window.widget.compositor.Present();window.io_->Drain();
    assert(window.renderer_publish_retry_.IsRunning());window.closing_=closing;window.exiting_=!closing;
    auto posts=window.io_->posts;window.renderer_publish_retry_.Fire();window.OnGpuProcessCrashed();
    assert(window.io_->posts==posts&&!window.exit_code);++cases;
  }
  for(bool closing:{false,true}) {
    reset(directory,Fault::kReadyOnce);pen::Window window;
    window.RequestRendererPresentation();window.widget.compositor.Present();
    window.closing_=closing;window.exiting_=!closing;window.io_->Drain();
    assert(window.io_->posts==1&&!window.renderer_publish_retry_.IsRunning()&&!window.exit_code);++cases;
  }
  reset(directory);
  {
    pen::Window window;window.RequestRendererPresentation();auto old=std::move(window.widget.compositor.callback);
    window.OnGpuProcessCrashed();old({});assert(window.io_->posts==0);
    window.widget.compositor.Present();window.io_->Drain();validate(directory,1);++cases;
  }
  reset(directory);
  {
    pen::Window window;window.io_->reject=true;window.RequestRendererPresentation();window.widget.compositor.Present();
    assert(window.renderer_publish_retry_.IsRunning()&&window.io_->work.empty());
    window.io_->reject=false;window.renderer_publish_retry_.Fire();window.io_->Drain();validate(directory,2);++cases;
  }
  reset(directory,Fault::kRendererOnce);
  {
    pen::Window window;window.RequestRendererPresentation();window.widget.compositor.Present();
    window.OnGpuProcessCrashed();window.widget.compositor.Present();
    window.io_->Work();assert(window.io_->replies.size()==3);
    auto newest=std::move(window.io_->replies.back());window.io_->replies.pop_back();newest();
    // Old replies cannot clear a newer publication or create extra IO.
    window.io_->Reply();
    assert(failures==1&&!window.renderer_publish_retry_.IsRunning());validate(directory,3);++cases;
  }
  reset(directory);
  {
    auto window=std::make_unique<pen::Window>();auto io=window->io_;
    window->RequestRendererPresentation();auto late=std::move(window->widget.compositor.callback);
    window.reset();late({});assert(io->posts==0);++cases;
    window=std::make_unique<pen::Window>();io=window->io_;
    window->RequestRendererPresentation();window->widget.compositor.Present();io->Work();
    window.reset();io->Reply();++cases;
  }
  std::printf("Actual renderer publication: %u static-retry/budget/runtime/stale/post-failure/teardown cases passed; real file writers\n",cases);
}
