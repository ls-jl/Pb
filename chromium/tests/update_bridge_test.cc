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
// Actual cross-process journal with real private files and locks.
#include "pen-update-bridge.h"
#include <cassert>
#include <functional>
#include <fstream>
#include <iostream>
#include <sys/wait.h>
#include <vector>
#include <filesystem>
namespace ub=pen_update_bridge;
namespace {
const std::string id="00000000-0000-4000-8000-000000000001";
const std::string other="00000000-0000-4000-8000-000000000002";
void Denied(const std::function<void()>& f) {bool denied=false;try{f();}catch(...){denied=true;}assert(denied);}
struct Root {
  std::string path;
  Root(){char value[]="/tmp/pen-update-bridge-XXXXXX";auto* dir=mkdtemp(value);assert(dir);path=dir;}
  ~Root(){std::filesystem::remove_all(path);}
  std::string Candidate() {
    const auto dir=path+"/download";assert(!mkdir(dir.c_str(),0700));
    ub::Fd f(open((dir+"/candidate.amr").c_str(),O_CREAT|O_EXCL|O_WRONLY|O_CLOEXEC,0600));
    assert(write(f.value,"archive",7)==7);return dir+"/candidate.amr";
  }
};
ub::Fields Job(const std::string& operation=id) {
  ub::Fields result{{"schema","1"},{"appid",ub::kAppId},{"operation",operation},{"current","1.1.1"},{"target","1.1.2"},
      {"session",std::string(32,'a')},{"generation","3"},{"supervisor","99999999"},{"birth","100"},
      {"sha256",std::string(64,'b')},{"contract",std::string(64,'c')},{"bytes","7"},{"stage","prepared"},{"reopen","1"}};
  for(const char* name:{"app","engine","jsapi","jsapi_build","old_app","old_engine","old_contract","old_jsapi_build","old_jsapi"})result[name]=std::string(64,'d');
  result["old_jsapi_name"]="libjsapi_browser_12345_1.so";
  return result;
}
void StateAndPersistence() {
  Root root;auto candidate=root.Candidate();
  {ub::Journal journal(root.path);assert(journal.Active().empty());journal.Prepare(Job(),candidate);}
  assert(!std::filesystem::exists(candidate));assert(std::filesystem::exists(ub::Package(root.path,id)));
  {
    ub::Journal journal(root.path);auto f=journal.Load(id);Denied([&]{journal.RequireReleased(f);});
    auto invalid=f;invalid["stage"]="accepted";Denied([&]{journal.Save(invalid);});
    invalid=f;invalid["sha256"]=std::string(64,'d');Denied([&]{journal.Save(invalid);});
    journal.Released(f);f=journal.Load(id);assert(f.at("stage")=="stopping");journal.RequireReleased(f);
    f["stage"]="accepted";journal.Save(f);
    f["stage"]="submitted";journal.Save(f);
    f["stage"]="unknown";journal.Save(f);
    f["stage"]="stopping";Denied([&]{journal.Save(f);});
    Denied([&]{journal.Prepare(Job(other),candidate);});
  }
  ub::Cancel(root.path,id);
  {
    ub::Journal journal(root.path);auto f=journal.Load(id);assert(f.at("stage")=="unknown"&&f.at("reopen")=="0");
    auto invalid=f;invalid["reopen"]="1";Denied([&]{journal.Save(invalid);});
    f["stage"]="installed";journal.Save(f);f["stage"]="complete";journal.Save(f);
  }
  {ub::Journal journal(root.path);assert(journal.Load(id).at("stage")=="complete");}
}
void CancellationAndLocks() {
  Root root;auto candidate=root.Candidate();
  {ub::Journal journal(root.path);journal.Prepare(Job(),candidate);}
  ub::Cancel(root.path,id);
  {
    ub::Journal journal(root.path);auto f=journal.Load(id);assert(f.at("stage")=="cancelled");
    f["stage"]="stopping";Denied([&]{journal.Save(f);});
    Denied([&]{journal.Load(other);});
    const auto child=fork();assert(child>=0);
    if(!child) {try{ub::Journal second(root.path);_exit(1);}catch(...){_exit(0);}}
    int status=0;assert(waitpid(child,&status,0)==child&&WIFEXITED(status)&&!WEXITSTATUS(status));
  }
  assert(std::filesystem::exists(ub::Package(root.path,id)));
}
void ReleaseIdentity() {
  Root root;auto candidate=root.Candidate();
  ub::Journal journal(root.path);auto f=Job();journal.Prepare(f,candidate);journal.Released(f);
  auto wrong=f;wrong["session"]=std::string(32,'d');Denied([&]{journal.RequireReleased(wrong);});
  wrong=f;wrong["generation"]="4";Denied([&]{journal.RequireReleased(wrong);});
  // A live supervisor (even a reused PID) never authorizes installation.
  Root live;auto file=live.Candidate();auto job=Job();job["supervisor"]=std::to_string(getpid());job["birth"]=std::to_string(ub::Birth(getpid()));
  ub::Journal second(live.path);second.Prepare(job,file);second.Released(job);Denied([&]{second.RequireReleased(job);});
}
void UnsafeFilesAndRecords() {
  assert(!ub::Uuid("../00000-0000-4000-8000-000000000001"));
  assert(!ub::Version("1.01.0")&&!ub::Version("1.1.1.")&&!ub::Version("1.1.1-beta"));
  Denied([]{ub::Decode("stage=prepared\nstage=submitted\n");});
  Denied([]{ub::Decode(std::string("stage=prepared\0x\n",17));});
  Root root;auto file=root.Candidate();assert(!chmod(file.c_str(),0644));
  ub::Journal journal(root.path);Denied([&]{journal.Prepare(Job(),file);});
  assert(std::filesystem::exists(file));
  Root linked;assert(!symlink(root.path.c_str(),(linked.path+"/alias").c_str()));
  Denied([&]{ub::Journal alias(linked.path+"/alias");});
}
void CrashAndWriteFailure() {
  Root root;auto file=root.Candidate();
  {ub::Journal journal(root.path);journal.Prepare(Job(),file);journal.Released(journal.Load(id));}
  // A killed pre-rename writer leaves an uncommitted accepted record. The
  // surviving stopping record remains authoritative; no PM call was allowed.
  {
    ub::Journal journal(root.path);ub::Fd dir(journal.Operation(id));
    auto pending=journal.Load(id);pending["stage"]="accepted";
    ub::Fd orphan(openat(dir.value,"install.v1.new",O_WRONLY|O_CREAT|O_EXCL,0600));
    const auto bytes=ub::Encode(pending);assert(write(orphan.value,bytes.data(),bytes.size())==ssize_t(bytes.size()));
  }
  {
    ub::Journal journal(root.path);auto record=journal.Load(id);assert(record.at("stage")=="stopping");
    record["stage"]="accepted";journal.Save(record);
  }
  // A crash after accepted is durable cannot become stopping or prepared.
  {
    ub::Journal journal(root.path);auto record=journal.Load(id);assert(record.at("stage")=="accepted");
    auto replay=record;replay["stage"]="stopping";Denied([&]{journal.Save(replay);});
    ub::Fd dir(journal.Operation(id));assert(!mkdirat(dir.value,"install.v1.new",0700));
    record["stage"]="unknown";Denied([&]{journal.Save(record);});
    assert(journal.Load(id).at("stage")=="accepted");
    assert(!unlinkat(dir.value,"install.v1.new",AT_REMOVEDIR));journal.Save(record);
    record["stage"]="failed";Denied([&]{journal.Save(record);});
    record["stage"]="unknown";record["pm_result"]="0";journal.Save(record);
    record["stage"]="failed";Denied([&]{journal.Save(record);});
    record["stage"]="installed";journal.Save(record);
  }
}
void EveryReleaseFence() {
  Root root;auto file=root.Candidate();ub::Journal journal(root.path);journal.Prepare(Job(),file);
  journal.Released(journal.Load(id));const auto record=journal.Load(id);
  ub::Fd dir(journal.Operation(id));const auto complete=ub::Decode(ub::Read(dir.value,"release.v1"));
  for(const char* field:{"browser","weston","gpu","planes","modules","capture","ipc"}) {
    auto missing=complete;missing.erase(field);ub::Atomic(dir.value,"release.v1",ub::Encode(missing));
    Denied([&]{journal.RequireReleased(record);});
    missing=complete;missing[field]="0";ub::Atomic(dir.value,"release.v1",ub::Encode(missing));
    Denied([&]{journal.RequireReleased(record);});
  }
  ub::Atomic(dir.value,"release.v1",ub::Encode(complete));journal.RequireReleased(record);
}
void HomeBeforePublication() {
  Root root;auto candidate=root.Candidate();
  {ub::Journal journal(root.path);journal.CancelSession(Job().at("session"));}
  {ub::Journal journal(root.path);Denied([&]{journal.Prepare(Job(),candidate);});assert(journal.Active().empty());}
  assert(std::filesystem::exists(candidate));
  auto next=Job();next["session"]=std::string(32,'e');
  {ub::Journal journal(root.path);journal.Prepare(next,candidate);journal.CancelSession(next.at("session"));}
  {ub::Journal journal(root.path);assert(journal.Load(id).at("stage")=="cancelled");}
}
void HomeAfterReleaseBeforePoll() {
  Root root;auto file=root.Candidate();
  ub::Journal journal(root.path);auto job=Job();journal.Prepare(job,file);journal.Released(job);
  ub::Fd dir(ub::Directory(root.path));ub::Atomic(dir.value,"browser-stop.request",job.at("session"));
  Denied([&]{journal.RequireReleased(journal.Load(id));});
  auto cancelled=journal.Load(id);assert(cancelled.at("stage")=="cancelled"&&cancelled.at("reopen")=="0");
  Root early;auto candidate=early.Candidate();ub::Fd early_dir(ub::Directory(early.path));
  ub::Atomic(early_dir.value,"browser-stop.request",job.at("session"));
  ub::Journal no_job(early.path);Denied([&]{no_job.Prepare(job,candidate);});
  assert(no_job.Active().empty()&&std::filesystem::exists(candidate));
}
}
int main(){StateAndPersistence();CancellationAndLocks();ReleaseIdentity();UnsafeFilesAndRecords();CrashAndWriteFailure();EveryReleaseFence();HomeBeforePublication();HomeAfterReleaseBeforePoll();
  std::cout<<"Actual update bridge journal: durable states, cross-process lock, cancellation, replay, immutable identity and release fences passed\n";}
