// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 以下双授权仅适用于 ls-jl 的 Pb 原创贡献。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// Only original Pb contributions by ls-jl are covered below.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
// Pb: ls-jl's original contributions only. Earlier PenChat Apache-2.0
// grants and third-party terms are unchanged. See docs/licensing/penchat-scope.md.
// Falcon package-manager invocation adapted from PenChat's native launcher.
// See chromium/licenses/PenChat-Update-NOTICE and PenChat-UI-NOTICE.
#include "BrowserUpdateBridge.h"
#include "BrowserSpawn.h"
#include "../../../chromium/shared/pen-update-result.h"
#include <chrono>
#include <dlfcn.h>
#include <signal.h>
#include <spawn.h>
#include <sys/wait.h>
#include <thread>
#include "JQuickContext.h"

namespace JQuick { class PackageInfo; }
namespace browser {
using namespace JQUTIL_NS;
namespace ub = pen_update_bridge;
namespace {
std::string Canonical(const std::string& path) {
  char* resolved=realpath(path.c_str(),nullptr); ub::Need(resolved!=nullptr,"update_context_path");
  std::string result(resolved); free(resolved); return result;
}
Bson Metadata(const std::string& path) {
  ub::Fd file(open(path.c_str(),O_RDONLY|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK));
  struct stat metadata{};
  ub::Need(!fstat(file.value,&metadata)&&S_ISREG(metadata.st_mode)&&metadata.st_size>=0&&
      uint64_t(metadata.st_size)<=4*1024*1024,"update_metadata_limit");
  std::string text; char bytes[1024];
  for (;;) {
    auto n=read(file.value,bytes,sizeof(bytes)); if(n<0&&errno==EINTR)continue;
    ub::Need(n>=0&&text.size()+(n>0?size_t(n):0)<=4*1024*1024,"update_metadata_limit");
    if(!n)break;
    text.append(bytes,size_t(n));
  }
  std::string error; auto value=Bson::parse(text,error);
  ub::Need(error.empty()&&value.is_object(),"update_metadata_invalid");return value;
}
constexpr const char* kInstance="_ZN6JQuick17IotPackageManager8instanceEv";
constexpr const char* kInstall="_ZN6JQuick17IotPackageManager14installPackageERKNSt7__cxx1112basic_stringIcSt11char_traitsIcESaIcEEESt8functionIFviRKNS_11PackageInfoEEEi";
void* PackageSymbol(const char* name) {
  if(auto* symbol=dlsym(RTLD_DEFAULT,name))return symbol;
  // Some Falcon loader scopes omit the core from RTLD_DEFAULT. NOLOAD may
  // reference only the already loaded, fixed firmware core; never load a new
  // package manager or accept a module path supplied by JavaScript.
  void* core=dlopen("/usr/lib/libfalcon.so",RTLD_NOW|RTLD_NOLOAD);
  if(!core)return nullptr;
  void* symbol=dlsym(core,name);dlclose(core);return symbol;
}
int ApiCapability() {
  using Instance=void*(*)();
  auto instance=reinterpret_cast<Instance>(PackageSymbol(kInstance));
  if(!instance || !PackageSymbol(kInstall))return 1;
  return instance()?0:2;
}
void ReapSupervisor(const ub::Fields& job) {
  const int pid=int(ub::Integer(job.at("supervisor")));
  for (;;) {
    struct stat process{};
    if(lstat(("/proc/"+std::to_string(pid)).c_str(),&process)) {
      ub::Need(errno==ENOENT,"update_supervisor_identity");return;
    }
    // Validate before waitpid: a reused PID must never reap another host child.
    ub::Need(ub::Birth(pid)==ub::Integer(job.at("birth")),"update_supervisor_identity");
    int status=0;const auto result=waitpid(pid,&status,WNOHANG);
    if(result==pid) { ub::Need(WIFEXITED(status)&&WEXITSTATUS(status)==71,"update_supervisor_exit");return; }
    if(result<0&&errno==EINTR)continue;
    // The existing browser watchdog may have reaped this exact child already.
    // Its bound release receipt plus an absent /proc PID are still required.
    if(result<0&&errno==ECHILD)return;
    ub::Need(result==0&&ub::Birth(pid)==ub::Integer(job.at("birth")),"update_supervisor_identity");
    throw std::runtime_error("update_supervisor_still_running");
  }
}
}
UpdateBridge::UpdateBridge(std::string appid,std::string data,std::string workspace,Schedule schedule)
    :appid_(std::move(appid)),schedule_(std::move(schedule)) {
  ub::Need(appid_==ub::kAppId,"update_application_identity");
  data_=Canonical(data);workdir_=data_+"/browser/chromium";
  workspace_=Canonical(workspace); runtime_=workspace_+"/assets/browser-runtime";
  Dl_info library{};
  ub::Need(dladdr(reinterpret_cast<void*>(&ApiCapability),&library)&&library.dli_fname,"update_bridge_library");
  library_pin_=dlopen(library.dli_fname,RTLD_NOW|RTLD_NODELETE);
  ub::Need(library_pin_!=nullptr,"update_bridge_library");
}
UpdateBridge::~UpdateBridge() {if(library_pin_)dlclose(library_pin_);}
std::string UpdateBridge::CapabilityNote() const {
  switch(capability_probe_.load()) {
    case 0:return "ready";
    case 1:return "package_api_unavailable";
    case 2:return "package_manager_unavailable";
    case 3:return "verifier_unavailable";
    case 4:return "context_invalid";
    default:return "pending";
  }
}
bool UpdateBridge::OwnsWorkdir(const std::string& path) const {
  try {return Canonical(path)==workdir_;}catch(...){return false;}
}
bool UpdateBridge::Helper(const std::string& mode,const std::string& operation,bool saved,int* startup_result) {
  const std::string executable=saved?workdir_+"/updates/operations/"+operation+"/verify":runtime_+"/pen-update-verify";
  struct stat binary{};
  if(lstat(executable.c_str(),&binary)||!S_ISREG(binary.st_mode)||binary.st_nlink!=1||
      binary.st_uid!=geteuid()||(binary.st_mode&0022))return false;
  // Falcon does not preserve archive execute bits. Only the native context's
  // fixed verifier path can have its execute permission restored here.
  if(!saved&&access(executable.c_str(),X_OK)&&chmod(executable.c_str(),0755))return false;
  std::string context=workdir_;
  std::string nonce;if(!process::newSessionId(nonce))return false;
  int channel[2];if(pipe2(channel,O_CLOEXEC|O_NONBLOCK))return false;
  ub::Fd reply(channel[0]),writer(channel[1]);
  ub::Fd safe_writer(fcntl(writer.value,F_DUPFD_CLOEXEC,10));
  std::vector<char*> argv{const_cast<char*>(executable.c_str()),const_cast<char*>(mode.c_str()),
      const_cast<char*>(context.c_str()),const_cast<char*>(operation.c_str()),const_cast<char*>(nonce.c_str()),nullptr};
  char* environment[]={const_cast<char*>("PATH=/usr/bin:/bin"),const_cast<char*>("HOME=/"),
      const_cast<char*>("LANG=C"),const_cast<char*>("LC_ALL=C"),nullptr};
  posix_spawn_file_actions_t actions; if(posix_spawn_file_actions_init(&actions))return false;
  posix_spawn_file_actions_addopen(&actions,0,"/dev/null",O_RDONLY,0);
  posix_spawn_file_actions_addopen(&actions,1,"/dev/null",O_WRONLY,0);
  posix_spawn_file_actions_addopen(&actions,2,"/dev/null",O_WRONLY,0);
  posix_spawn_file_actions_adddup2(&actions,safe_writer.value,3);
  pid_t pid=-1;const int error=posix_spawn(&pid,executable.c_str(),&actions,nullptr,argv.data(),environment);
  posix_spawn_file_actions_destroy(&actions); if(error)return false;
  // The parent must close every writer before EOF can authenticate completion.
  close(writer.value);writer.value=-1;close(safe_writer.value);safe_writer.value=-1;
  uint64_t birth=0;try{birth=ub::Birth(pid);}catch(...){}
  std::string bytes;bool eof=false,dead=false;int exit_code=-1;
  const auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(startup_result?5:120);
  for(;;) {
    struct stat live{};
    if(!dead) {
      if(lstat(("/proc/"+std::to_string(pid)).c_str(),&live)) {
        if(errno!=ENOENT)return false;
        dead=true;
      } else {
        try {if(!birth||ub::Birth(pid)!=birth)return false;}catch(...) {
          if(lstat(("/proc/"+std::to_string(pid)).c_str(),&live)&&errno==ENOENT)dead=true;
          else return false;
        }
        if(!dead) {
          int status=0;const auto result=waitpid(pid,&status,WNOHANG);
          if(result==pid){dead=true;exit_code=WIFEXITED(status)?WEXITSTATUS(status):128+WTERMSIG(status);}
          else if(result<0&&errno!=ECHILD&&errno!=EINTR)return false;
        }
      }
    }
    if(!pen_update_result::Drain(reply.value,bytes,eof))return false;
    if(dead&&eof) {
      if(startup_result) {
        for(int result:{0,2})if((exit_code<0||exit_code==result)&&bytes==pen_update_result::Frame(nonce,pid,result)) {
          *startup_result=result;return true;
        }
        return false;
      }
      return (exit_code<0||exit_code==0)&&pen_update_result::Success(bytes,eof,nonce,pid);
    }
    if(std::chrono::steady_clock::now()>=deadline) {
      try {if(birth&&ub::Birth(pid)==birth)kill(pid,SIGKILL);}catch(...){}
      const auto reap_until=std::chrono::steady_clock::now()+std::chrono::seconds(5);
      while(std::chrono::steady_clock::now()<reap_until) {
        if(lstat(("/proc/"+std::to_string(pid)).c_str(),&live)&&errno==ENOENT)break;
        try {if(!birth||ub::Birth(pid)!=birth)break;}catch(...){break;}
        int status=0;if(waitpid(pid,&status,WNOHANG)==pid)break;
        std::this_thread::sleep_for(std::chrono::milliseconds(25));
      }
      return false;
    }
    std::this_thread::sleep_for(std::chrono::milliseconds(25));
  }
}
void UpdateBridge::ReadStartupPreference(JQAsyncInfo info) {
  auto self=shared_from_this();
  std::thread([self,info] {
    int result=1;
    if(!self->Helper("startup-preference","",false,&result)) {info.postError("startup_preference_unavailable");return;}
    info.post(Bson::object{{"directBrowser",result==2}});
  }).detach();
}
void UpdateBridge::CopyVerifier(const std::string& operation) {
  ub::Journal journal(workdir_);auto job=journal.Load(operation);
  ub::Need(job.at("stage")=="stopping","update_not_stopped");
  ub::Fd dir(journal.Operation(operation)); struct stat exists{};
  if(!fstatat(dir.value,"verify",&exists,AT_SYMLINK_NOFOLLOW)) {
    ub::Need(S_ISREG(exists.st_mode)&&(exists.st_mode&07777)==0700&&exists.st_uid==geteuid()&&exists.st_nlink==1,"update_verifier_identity");return;
  }
  ub::Need(errno==ENOENT,"update_verifier_identity");
  ub::Fd input(open((runtime_+"/pen-update-verify").c_str(),O_RDONLY|O_NOFOLLOW|O_CLOEXEC));
  ub::Fd output(openat(dir.value,"verify",O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC,0700));
  char bytes[65536];size_t total=0;
  for(;;) {
    ssize_t n=read(input.value,bytes,sizeof(bytes)); if(n<0&&errno==EINTR)continue;
    ub::Need(n>=0,"update_verifier_copy");if(!n)break;total+=size_t(n);
    ub::Need(total<=128*1024*1024,"update_verifier_size");
    for(ssize_t at=0;at<n;) {auto written=write(output.value,bytes+at,size_t(n-at));if(written<0&&errno==EINTR)continue;ub::Need(written>0,"update_verifier_copy");at+=written;}
  }
  ub::Need(total&&!fsync(output.value)&&!fsync(dir.value),"update_verifier_sync");
}
void UpdateBridge::Prepare(const std::string& operation) {
  ub::Need(available_,"update_install_unavailable");
  const auto deadline=std::chrono::steady_clock::now()+std::chrono::seconds(30);
  for(;;) {
    try {
      ub::Journal journal(workdir_);auto job=journal.Load(operation);
      ub::Need(job.at("stage")=="prepared"||job.at("stage")=="stopping","update_not_prepared");
      try {ReapSupervisor(job);}catch(const std::exception& error) {
        const std::string reason=error.what();
        if(reason=="update_supervisor_exit"||reason=="update_supervisor_identity") {
          job["stage"]="failed";journal.Save(job);
        }
        throw;
      }
      journal.RequireReleased(job);
      ub::Need(job.at("stage")=="stopping","update_release_not_committed");break;
    } catch(const std::exception& error) {
      const std::string reason=error.what();
      if(reason=="update_not_prepared"||reason=="update_supervisor_exit"||reason=="update_supervisor_identity")throw;
      if(std::chrono::steady_clock::now()>=deadline)throw;
      std::this_thread::sleep_for(std::chrono::milliseconds(100));
    }
  }
  CopyVerifier(operation);
  ub::Need(Helper("archive",operation,true),"update_archive_revalidation_failed");
}
void UpdateBridge::Submit(JQAsyncInfo info,const std::string& operation) {
  Prepare(operation);
  auto self=shared_from_this();
  ub::Need(schedule_([self,info,operation] {
    try {
      ub::Journal journal(self->workdir_);auto job=journal.Load(operation);
      journal.RequireReleased(job);
      ub::Need(job.at("stage")=="stopping"&&job.at("reopen")=="1"&&self->available_,"update_submission_not_allowed");
      ub::Need(JQuick::getTopApp()==self->appid_,"update_app_not_foreground");
      using Instance=void*(*)();
      using Complete=std::function<void(int,const JQuick::PackageInfo&)>;
      using Install=void(*)(void*,const std::string&,Complete,int);
      auto instance=reinterpret_cast<Instance>(PackageSymbol(kInstance));
      auto install=reinterpret_cast<Install>(PackageSymbol(kInstall));
      ub::Need(instance&&install,"update_package_api_missing");auto manager=instance();ub::Need(manager,"update_package_api_missing");
      job["stage"]="accepted";journal.Save(job);
      // Callback may be synchronous. It posts persistence to a worker rather
      // than reentering this locked submission transaction or retaining Page.
      install(manager,ub::Package(self->workdir_,operation),[self,info,operation](int code,const JQuick::PackageInfo&) {
        std::thread([self,info,operation,code] {
          try {
            {
              ub::Journal completion(self->workdir_,true);auto record=completion.Load(operation);
              if(ub::Submitted(record)&&record.at("stage")!="installed"&&record.at("stage")!="complete") {
                record["stage"]="unknown";completion.Save(record);
                record["pm_result"]=std::to_string(code);completion.Save(record);
              }
            }
            info.post(Bson::object{{"operation",operation},{"stage","unknown"}});
          }catch(const std::exception& error){info.postError(error.what());}
        }).detach();
      },0);
      job["stage"]="submitted";journal.Save(job);
    } catch(const std::exception& error) { info.postError(error.what()); }
  }),"update_host_page_closed");
}
void UpdateBridge::Reconcile(const std::string& operation) {
  {ub::Journal journal(workdir_);ub::Need(ub::Submitted(journal.Load(operation)),"update_not_submitted");}
  ub::Need(Helper("installed",operation,true),"update_result_unconfirmed");
  ub::Journal journal(workdir_);auto record=journal.Load(operation);
  if(record.at("stage")!="complete") {record["stage"]="installed";journal.Save(record);}
}
Bson UpdateBridge::Status() {
  {
    std::lock_guard<std::mutex> lock(capability_mutex_);
    const auto now=std::chrono::steady_clock::now();
    if(!capability_checked_ || (!available_ && now>=capability_retry_)) {
      // Capture the original Page's identity on the background status worker,
      // before it can prepare or submit an update. Never reread a retired slot.
      int capability=4;
      try {
        if(current_version_.empty()) {
          const auto app=Metadata(workspace_+"/assets/browser-app.json");
          const auto manifest=Metadata(workspace_+"/manifest.json");
          const auto version=app["version"].string_value();
          ub::Need(app["appid"].string_value()==appid_ && manifest["appid"].string_value()==appid_ &&
              manifest["version"].string_value()==version && ub::Version(version),"update_context_identity");
          current_version_=version;
        }
        capability=ApiCapability();
        if(!capability && !Helper("capability","",false))capability=3;
      }catch(...){capability=4;}
      available_=capability==0;capability_probe_=capability;capability_checked_=true;
      capability_retry_=now+std::chrono::seconds(10);
    }
  }
  Bson::object result{{"available",bool(available_)},{"stage","idle"},{"operation",""},
      {"current",current_version_},{"capabilityReason",CapabilityNote()}};
  struct stat st{};if(lstat(workdir_.c_str(),&st))return result;
  ub::Journal journal(workdir_,true);
  // The browser can start while the asynchronous native capability probe is
  // pending. Publish its settled result for that live session as well.
  ub::Fd root(ub::Directory(workdir_));
  std::string session;
  try {session=ub::Read(root.value,"browser-session",64);} catch(...) {}
  if(!session.empty()&&session.back()=='\n')session.pop_back();
  if(ub::Hex(session,32)) {
    const auto note=session+(available_?"\nfalcon-v1\n":"\nunavailable\n"+CapabilityNote()+"\n");
    std::string previous;
    try {previous=ub::Read(root.value,"update-bridge-capability",128);}catch(...) {}
    if(previous!=note)ub::Atomic(root.value,"update-bridge-capability",note);
  }
  const auto id=journal.Active();if(id.empty())return result;
  const auto job=journal.Load(id);result["operation"]=id;result["stage"]=job.at("stage");
  result["target"]=job.at("target");result["session"]=job.at("session");
  result["generation"]=job.at("generation");result["reopen"]=job.at("reopen")=="1";
  return result;
}
void UpdateBridge::Invoke(JQAsyncInfo info) {
  const std::string action=info[0]["action"].string_value(),id=info[0]["operation"].string_value();
  const std::string session=info[0]["session"].string_value();
  auto self=shared_from_this();
  std::thread([self,info,action,id,session] {
    try {
      if(action=="status") {info.post(self->Status());return;}
      if(action=="cancel"&&id.empty()) {
        ub::Need(ub::Hex(session,32),"update_cancel_session");
        ub::Journal journal(self->workdir_,true);ub::Fd root(ub::Directory(self->workdir_));
        auto current=ub::Read(root.value,"browser-session",64);
        if(!current.empty()&&current.back()=='\n')current.pop_back();
        ub::Need(current==session,"update_stale_session");journal.CancelSession(session);
      } else {
      ub::Need(ub::Uuid(id),"update_operation_identity");
      if(action=="submit") {self->Submit(info,id);return;}
      if(action=="prepare")self->Prepare(id);
      else if(action=="cancel")ub::Cancel(self->workdir_,id);
      else if(action=="reconcile")self->Reconcile(id);
      else if(action=="unknown") {
        bool failed=false;
        {
          ub::Journal journal(self->workdir_);auto job=journal.Load(id);
          ub::Need(ub::Submitted(job),"update_not_submitted");
          if(job.at("stage")=="accepted"||job.at("stage")=="submitted") {job["stage"]="unknown";journal.Save(job);}
          failed=job.at("stage")=="unknown"&&job.count("pm_result")&&job.at("pm_result")!="0";
        }
        if(failed&&self->Helper("current",id,true)) {
          ub::Journal journal(self->workdir_);auto job=journal.Load(id);
          if(job.at("stage")=="unknown") {job["stage"]="failed";journal.Save(job);}
        }
      } else if(action=="reopen"||action=="open") {
        const bool manual=action=="open";
        self->Reconcile(id);
        {ub::Journal journal(self->workdir_);auto job=journal.Load(id);ub::Need(job.at("stage")=="installed"&&(job.at("reopen")=="1"||manual),"update_reopen_cancelled");}
        ub::Need(self->schedule_([self,info,manual,id] {
          try {
            ub::Journal journal(self->workdir_);auto job=journal.Load(id);
            ub::Need(job.at("stage")=="installed"&&(job.at("reopen")=="1"||manual)&&
                JQuick::getTopApp()==self->appid_,"update_reopen_cancelled");
            info.post(Bson::object{{"ok",true}});JQuick::closeApp(self->appid_);JQuick::startApp(self->appid_,"",{});
          }catch(const std::exception& error){info.postError(error.what());}
        }),"update_host_page_closed");return;
      } else if(action=="ack") {
        self->Reconcile(id);ub::Journal journal(self->workdir_);auto job=journal.Load(id);
        // The package manager may already have removed the previous slot.
        // Only this Page's immutable construction identity can acknowledge it.
        {std::lock_guard<std::mutex> identity(self->capability_mutex_);
          ub::Need(self->current_version_==job.at("target"),"update_old_page_ack");}
        job["stage"]="complete";journal.Save(job);
      } else throw std::runtime_error("update_invalid_action");
      }
      info.post(self->Status());
    } catch(const std::exception& error) { info.postError(error.what()); }
  }).detach();
}
} // namespace browser
