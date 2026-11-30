// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// Read-only process boundary for the Falcon/libstdc++ installation bridge.
#include "pen_update_archive.h"
#include "pen-update-bridge.h"
#include "pen-update-elf.h"
#include "pen-update-result.h"
#include "base/files/file.h"
#include "base/files/file_util.h"
#include "base/containers/span.h"
#include "base/json/json_reader.h"
#include "base/strings/string_number_conversions.h"
#include "crypto/hash.h"
#include "third_party/zlib/google/zip_reader.h"
#include <array>
#include <cstdlib>
#include <cstdio>
#include <span>
#include <unistd.h>
#include <dirent.h>

namespace {
class JsapiWriter final:public zip::WriterDelegate {
 public:
  JsapiWriter();
  ~JsapiWriter() override;
  bool WriteBytes(base::span<const uint8_t> bytes) override;
  std::string text;
};
JsapiWriter::JsapiWriter()=default;
JsapiWriter::~JsapiWriter()=default;
bool JsapiWriter::WriteBytes(base::span<const uint8_t> bytes) {
  if(bytes.size()>128*1024*1024-text.size())return false;
  text.append(bytes.begin(),bytes.end());return true;
}
bool CloseInherited(int result_fd) {
  DIR* stream=opendir("/proc/self/fd");if(!stream)return false;
  const int preserved=dirfd(stream);
  while (auto* entry=readdir(stream)) {
    int fd=-1;
    if(base::StringToInt(entry->d_name,&fd)&&fd>2&&fd!=preserved&&fd!=result_fd)close(fd);
  }
  return closedir(stream)==0;
}
std::string Hash(const std::string& path) {
  base::File file(base::FilePath(path),base::File::FLAG_OPEN|base::File::FLAG_READ);
  pen_update_bridge::Need(file.IsValid(),"update_installed_file");
  crypto::hash::Hasher hash(crypto::hash::kSha256);
  std::array<uint8_t,65536> buffer{};
  for (int64_t at=0;;) {
    auto n=file.Read(at,buffer); pen_update_bridge::Need(n.has_value(),"update_hash_read");
    if (!*n) break;
    hash.Update(base::span(buffer).first(*n)); at+=static_cast<int64_t>(*n);
  }
  std::array<uint8_t,32> result{}; hash.Finish(result); return base::HexEncodeLower(result);
}
base::DictValue JsonFile(const std::string& path) {
  std::string text;
  pen_update_bridge::Need(base::ReadFileToStringWithMaxSize(base::FilePath(path),&text,4*1024*1024),"update_installed_metadata");
  auto value=base::JSONReader::ReadDict(text,base::JSON_PARSE_RFC);
  pen_update_bridge::Need(value.has_value(),"update_installed_metadata"); return std::move(*value);
}
void Archive(const std::string& path,const pen_update_bridge::Fields& job) {
  const auto target=pen::update::Version::Parse(job.at("target"));
  const auto current=pen::update::Version::Parse(job.at("current"));
  pen_update_bridge::Need(target && current && *target>*current,"update_not_an_upgrade");
  pen::update::ArchiveLimits limits;
  limits.archive_bytes=1024ULL*1024*1024; limits.total_bytes=2ULL*1024*1024*1024;
  auto result=pen::update::VerifyUpdateArchive(base::FilePath(path),*target,nullptr,limits);
  pen_update_bridge::Need(result.ok() && result.archive_sha256==job.at("sha256") &&
      result.archive_size==pen_update_bridge::Integer(job.at("bytes")) &&
      result.launch_contract_sha256==job.at("contract"),"update_archive_revalidation_failed");
  for (const auto& file:result.files) {
    if (file.path=="assets/browser-runtime/pen_browser") pen_update_bridge::Need(file.sha256==job.at("engine"),"update_engine_binding");
    if (file.path=="assets/browser-app.json") pen_update_bridge::Need(file.sha256==job.at("app"),"update_app_binding");
    if (file.path=="assets/browser-jsapi-build.json") pen_update_bridge::Need(file.sha256==job.at("jsapi_build"),"update_jsapi_binding");
    if (file.path=="libs/libjsapi_browser_12345.so") pen_update_bridge::Need(file.sha256==job.at("jsapi")&&file.size<=128*1024*1024,"update_jsapi_binding");
  }
}
std::string JsapiBytes(const std::string& path) {
  base::File file(base::FilePath(path),base::File::FLAG_OPEN|base::File::FLAG_READ);
  pen_update_bridge::Need(file.IsValid(),"update_archive_read");
  zip::ZipReader reader;pen_update_bridge::Need(reader.OpenFromPlatformFile(file.GetPlatformFile()),"update_archive_read");
  while (const auto* entry=reader.Next()) {
    if(entry->path.AsUTF8Unsafe()!="libs/libjsapi_browser_12345.so")continue;
    JsapiWriter writer;pen_update_bridge::Need(reader.ExtractCurrentEntry(&writer),"update_archive_read");return writer.text;
  }
  throw std::runtime_error("update_jsapi_missing");
}
std::string JsapiName(const std::string& directory) {
  DIR* stream=opendir(directory.c_str());
  pen_update_bridge::Need(stream!=nullptr,"update_installed_jsapi");
  std::string name;unsigned count=0;
  while (const auto* entry=readdir(stream)) {
    const std::string candidate=entry->d_name;
    if(candidate.starts_with("libjsapi_browser_")&&candidate.ends_with(".so")){name=candidate;++count;}
  }
  closedir(stream);pen_update_bridge::Need(count==1,"update_installed_jsapi");
  return name;
}
void InstalledJsapi(const std::string& installed,const pen_update_bridge::Fields& job,const std::string& work) {
  const auto package=pen_update_bridge::Package(work,job.at("operation"));
  const auto original=JsapiBytes(package);
  crypto::hash::Hasher hash(crypto::hash::kSha256);hash.Update(base::as_byte_span(original));
  std::array<uint8_t,32> digest{};hash.Finish(digest);
  pen_update_bridge::Need(base::HexEncodeLower(digest)==job.at("jsapi"),"update_jsapi_binding");
  const auto directory=installed+"/libs",name=JsapiName(directory);
  std::string bytes;pen_update_bridge::Need(base::ReadFileToStringWithMaxSize(base::FilePath(directory+"/"+name),&bytes,128*1024*1024),"update_installed_jsapi");
  pen_update_bridge::Need(pen_update_bridge::InstalledJsapiMatches(original,bytes,name,directory),"update_installed_jsapi_changed");
}
void Installed(const pen_update_bridge::Fields& job,const std::string& work,bool current=false) {
  // Firmware-controlled canonical registry, independent from JS and from the
  // old Page's workspace (which may now refer to the inactive slot).
  char resolved[4096];
  pen_update_bridge::Need(realpath("/userdata/miniapp/data/mini_app/pkg/packages.json",resolved)!=nullptr,"update_registry_missing");
  const auto registry=JsonFile(resolved); const auto* entries=registry.FindList("packages");
  pen_update_bridge::Need(entries!=nullptr,"update_registry_schema");
  std::string installed; size_t count=0;
  for (const auto& entry:*entries) {
    const auto* row=entry.GetIfDict(); if (!row) continue;
    const auto* app=row->FindString("appid"); if (!app || *app!=pen_update_bridge::kAppId) continue;
    const auto* version=row->FindString("version"); const auto* path=row->FindString("installPath");
    pen_update_bridge::Need(version && *version==job.at(current?"current":"target") && path,"update_version_unconfirmed");
    installed=*path; ++count;
  }
  if (!installed.empty() && installed.back()=='/') installed.pop_back();
  const std::string root="/userdisk/secondary/miniapp/data/mini_app/pkg/"+std::string(pen_update_bridge::kAppId);
  pen_update_bridge::Need(count==1 && (installed==root+"/a" || installed==root+"/b"),"update_installed_path");
  pen_update_bridge::Need(Hash(installed+"/assets/browser-app.json")==job.at(current?"old_app":"app") &&
      Hash(installed+"/assets/browser-launch-contract.json")==job.at(current?"old_contract":"contract") &&
      Hash(installed+"/assets/browser-jsapi-build.json")==job.at(current?"old_jsapi_build":"jsapi_build") &&
      Hash(installed+"/assets/browser-runtime/pen_browser")==job.at(current?"old_engine":"engine"),"update_installed_build_mismatch");
  const auto manifest=JsonFile(installed+"/manifest.json");
  const auto* app=manifest.FindString("appid"); const auto* version=manifest.FindString("version");
  pen_update_bridge::Need(app && *app==pen_update_bridge::kAppId && version && *version==job.at(current?"current":"target"),"update_installed_identity");
  if(!current)InstalledJsapi(installed,job,work);
  else {
    const auto name=JsapiName(installed+"/libs");
    pen_update_bridge::Need(name==job.at("old_jsapi_name")&&Hash(installed+"/libs/"+name)==job.at("old_jsapi"),"update_original_jsapi_changed");
  }
}
} // namespace

int RunRequest(int argc,char** argv,int result_fd) {
  if (argc!=4&&argc!=5) return 2;
#if defined(__clang__)
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wunsafe-buffer-usage"
#endif
  auto args=std::span<char*>(argv,static_cast<size_t>(argc));
#if defined(__clang__)
#pragma clang diagnostic pop
#endif
  try {
    if (!CloseInherited(result_fd) || chdir("/")) return 1;
    const std::string mode=args[1],work=args[2],id=args[3];
    if (mode=="capability") {
      const auto framework=Hash("/proc/"+std::to_string(getppid())+"/exe");
      const auto falcon=Hash("/usr/lib/libfalcon.so");
      const bool known=(framework=="2bb8b85ada7f84c1279be0f4d7edfdbc936d9130528bc3658f2c6430765ad6bb" &&
          falcon=="91e23dcef405d849e17757656cd2603ecc21cc9d20437bf38937c6b13b664a58") ||
          (framework=="676e7fdf580d919f0f49a7eae813cc9c51f884b80cf458a04632d2116da954ed" &&
          falcon=="5a1017889987de01315d685b28fb832e197359aad48b2e7b9b585eb8f3995e26");
      // Diagnostic callers can retain this bounded software-only observation.
      // It is never an installation or resource-release authorization ticket.
      std::printf("parent=%d\nframework=%s\nfalcon=%s\nknown=%d\n",
          int(getppid()),framework.c_str(),falcon.c_str(),known);
      // Only the two exact firmware pairs above passed this backend's native
      // install/reopen/restore and owned-resource acceptance on 2026-12-01.
      // See tools/CHROMIUM_UPDATE_BRIDGE_STATUS.md; legacy CLI cohorts stay shut.
      constexpr bool qualified=true;
      return known && (work=="trial" || (work=="qualified" && qualified)) ? 0 : 1;
    }
    if (mode=="prepare") {
      pen_update_bridge::Need(pen_update_bridge::Uuid(id),"update_operation_identity");
      pen_update_bridge::Fd root(pen_update_bridge::Directory(work));
      pen_update_bridge::Fd updates(pen_update_bridge::Child(root.value,"updates"));
      auto text=pen_update_bridge::Read(updates.value,"prepare-"+id+".json");
      auto value=base::JSONReader::ReadDict(text,base::JSON_PARSE_RFC);
      pen_update_bridge::Need(value.has_value(),"update_prepare_metadata");
      pen_update_bridge::Fields job;
      for (const auto entry:*value) {
        const auto* s=entry.second.GetIfString();pen_update_bridge::Need(s!=nullptr,"update_prepare_metadata");
        job[entry.first]=*s;
      }
      const auto candidate=job.at("candidate");job.erase("candidate");
      pen_update_bridge::Need(job.at("prepare_parent")==std::to_string(getppid()),"update_prepare_parent");
      job.erase("prepare_parent");
      const auto parent=base::FilePath(candidate).DirName().BaseName().value();
      pen_update_bridge::Need(base::FilePath(candidate).DirName().DirName().value()==work+"/updates" &&
          (parent=="trial" || (parent.starts_with("download-")&&pen_update_bridge::Hex(parent.substr(9),64))),"update_candidate_path");
      job["birth"]=std::to_string(pen_update_bridge::Birth(int(pen_update_bridge::Integer(job.at("supervisor")))));
      auto session=pen_update_bridge::Read(root.value,"browser-session",64);
      if (!session.empty()&&session.back()=='\n')session.pop_back();
      pen_update_bridge::Need(job.at("operation")==id&&job.at("session")==session,"update_prepare_session");
      char own[4096];const auto length=readlink("/proc/self/exe",own,sizeof(own));
      pen_update_bridge::Need(length>0&&static_cast<size_t>(length)<sizeof(own),"update_verifier_path");
      const auto assets=base::FilePath(std::string(own,static_cast<size_t>(length))).DirName().DirName().value();
      job["old_app"]=Hash(assets+"/browser-app.json");
      job["old_contract"]=Hash(assets+"/browser-launch-contract.json");
      job["old_jsapi_build"]=Hash(assets+"/browser-jsapi-build.json");
      job["old_engine"]=Hash(assets+"/browser-runtime/pen_browser");
      const auto library_directory=base::FilePath(assets).DirName().AppendASCII("libs").value();
      job["old_jsapi_name"]=JsapiName(library_directory);
      job["old_jsapi"]=Hash(library_directory+"/"+job.at("old_jsapi_name"));
      // Long validation must not hold the stop/cancel transaction lock. Home
      // records its session tombstone even before a job has been published.
      const auto parent_pid=getppid();const auto parent_birth=pen_update_bridge::Birth(parent_pid);
      Archive(candidate,job);
      pen_update_bridge::Journal journal(work);
      pen_update_bridge::Need(getppid()==parent_pid && pen_update_bridge::Birth(parent_pid)==parent_birth &&
          pen_update_bridge::Birth(int(pen_update_bridge::Integer(job.at("supervisor"))))==
              pen_update_bridge::Integer(job.at("birth")),"update_prepare_owner_gone");
      journal.Prepare(job,candidate);return 0;
    }
    pen_update_bridge::Journal journal(work);
    const auto job=journal.Load(id);
    if (mode=="installed") { Installed(job,work); return 0; }
    if (mode=="current") { Installed(job,work,true); return 0; }
    pen_update_bridge::Need(mode=="archive","update_verify_mode");
    Archive(pen_update_bridge::Package(work,id),job);
    return 0;
  } catch (const std::exception& error) {
    const std::string reason=error.what();
    std::fprintf(stderr,"Pen update verification failed: %s\n",reason.c_str());return 1;
  }
}

int main(int argc,char** argv) {
  if(argc==4)return RunRequest(argc,argv,-1);
  if(argc!=5)return 2;
#if defined(__clang__)
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wunsafe-buffer-usage"
#endif
  auto args=std::span<char*>(argv,static_cast<size_t>(argc));
#if defined(__clang__)
#pragma clang diagnostic pop
#endif
  const std::string nonce=args[4];
  if(!pen_update_result::Nonce(nonce)||!pen_update_result::Channel(3))return 2;
  const int result=RunRequest(argc,argv,3);
  // RunRequest has returned and destroyed all file/journal state. The private
  // pipe authenticates this invocation even when Falcon ignores SIGCHLD.
  fflush(stdout);fflush(stderr);
  const bool sent=pen_update_result::Send(3,nonce,result);close(3);
  _exit(sent?result:1);
}
