// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// Downloads::Job::Encode, Downloads::ReadPartial, Downloads::ResumePrepared, Downloads::Checkpoint
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_downloads.h"
#include "pen_browser_context.h"
#include "pen_download_database.h"
#include "pen_download_policy.h"
#include <algorithm>
#include <array>
#include <tuple>
#include <sys/stat.h>
#include <unistd.h>
#include "base/files/file_util.h"
#include "base/functional/bind.h"
#include "base/json/json_reader.h"
#include "base/json/json_writer.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/string_util.h"
#include "base/strings/utf_string_conversions.h"
#include "base/uuid.h"
#include "base/values.h"
#include "content/public/browser/browser_context.h"
#include "content/public/browser/render_frame_host.h"
#include "crypto/hash.h"
#include "net/base/filename_util.h"
#include "net/http/http_response_headers.h"
#include "net/traffic_annotation/network_traffic_annotation.h"

namespace pen {
namespace {
using Info=download::DownloadCreateInfo;
using Item=download::DownloadItem;
using Ready=base::OnceCallback<void(std::unique_ptr<Info>)>;
constexpr net::NetworkTrafficAnnotationTag kDownloadTraffic=net::DefineNetworkTrafficAnnotation(
    "pb_user_confirmed_download",R"(semantics {sender:"Pb downloads" description:"Resumes a file explicitly requested by the user."
    trigger:"User selects Resume." data:"The previously accepted URL and normal site credentials." destination:WEBSITE}
    policy {cookies_allowed:YES cookies_store:"Current Profile" setting:"Every download requires confirmation."
    policy_exception_justification:"Standalone browser."})");
std::string NewId() {auto id=base::Uuid::GenerateRandomV4().AsLowercaseString();std::erase(id,'-');return id;}
bool Strong(const std::string& etag){return downloads::StrongEtag(etag);}
std::string String(const base::DictValue& value,const char* name) {const auto* s=value.FindString(name);return s?*s:std::string();}
int64_t Number(const base::DictValue& value,const char* name) {
  int64_t result=0;return base::StringToInt64(String(value,name),&result) && result>=0?result:0;
}
bool Active(const std::string& state){return state=="starting" || state=="downloading";}
}
struct Downloads::Job {
  Job();~Job();
  DownloadRow row;
  std::string guid,url,etag,method,hash;
  downloads::FileIdentity file;
  raw_ptr<Item> item=nullptr;
  bool accepted=false,resume_queued=false;
  int64_t retained=0;
  std::optional<uint64_t> resume_operation;
  int resume_fd=-1;
  std::shared_ptr<std::atomic_bool> resume_read;
  GURL store_root;
  std::optional<catalog::Detail> package;
  std::unique_ptr<catalog::Transfer> transfer;
  StoreDone store_done;
  int64_t transferred=0,saved_bytes=0,saved_total=0;
  base::TimeTicks sampled_at,saved_at;
  bool CanForget() const {
    return row.state=="complete" || row.state=="cancelled" ||
           (row.state=="failed" && file.name.empty());
  }
  bool CanReopen() const {
    return accepted && method=="GET" && GURL(url).SchemeIsHTTPOrHTTPS() && Strong(etag) &&
        hash.size()==64 && row.received>0 && file.name==".pb-download-"+row.id+".part";
  }
  base::DictValue Encode() const;
};
Downloads::Job::Job()=default;
Downloads::Job::~Job()=default;
base::DictValue Downloads::Job::Encode() const {
  base::DictValue value;
  value.Set("version",1);value.Set("name",row.name);value.Set("url",url);value.Set("origin",row.origin);
  value.Set("etag",etag);value.Set("method",method);value.Set("hash",hash);value.Set("state",row.state);
  value.Set("bytes",base::NumberToString(row.received));value.Set("total",base::NumberToString(row.total));
  value.Set("file",file.name);value.Set("device",base::NumberToString(file.device));value.Set("inode",base::NumberToString(file.inode));
  value.Set("error",row.error);
  if(package) {
    base::DictValue entry;entry.Set("root",store_root.spec());entry.Set("id",package->id);
    entry.Set("version",package->version);entry.Set("format",package->format);entry.Set("sha256",package->sha256);
    entry.Set("size",static_cast<int>(package->size));entry.Set("url",package->package.spec());value.Set("store",std::move(entry));
  }
  return value;
}
struct Downloads::Pending {
  Pending();~Pending();
  std::unique_ptr<Info> info;
  Ready done;
  content::WeakDocumentPtr document;
};
Downloads::Pending::Pending()=default;
Downloads::Pending::~Pending()=default;
struct Downloads::Disk {
  Disk();~Disk();
  std::shared_ptr<downloads::Directory> directory=std::make_shared<downloads::Directory>();
  downloads::Database database;
};
Downloads::Disk::Disk()=default;
Downloads::Disk::~Disk()=default;
Downloads::Downloads(content::BrowserContext* context,base::FilePath directory,bool guest)
    :context_(context),guest_(guest),io_(content::DownloadManager::GetTaskRunner()),
     disk_(new Disk,[io=io_](Disk* disk){io->DeleteSoon(FROM_HERE,disk);}),
     leases_(std::make_shared<downloads::Leases>()),
     catalog_network_(static_cast<BrowserContext*>(context)->proxy_config()) {
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<Disk> disk,base::FilePath path,bool guest) {
    std::map<std::string,std::string> records;
    const bool ok=disk->directory->Open() && disk->database.Open(path.value(),guest) && disk->database.Read(&records);
    return std::make_pair(ok,std::move(records));
  },disk_,directory,guest_),base::BindOnce([](base::WeakPtr<Downloads> owner,std::pair<bool,std::map<std::string,std::string>> loaded) {
    if(!owner || owner->stopping_)return;
    if(!loaded.first){owner->error_="download_storage_failed";owner->Notify();return;}
    for(const auto& [id,raw]:loaded.second) {
      auto value=base::JSONReader::ReadDict(raw,base::JSON_PARSE_RFC);
      if(!value || value->FindInt("version")!=1 || !downloads::JobId(id))continue;
      auto job=std::make_unique<Job>();job->row.id=id;job->row.name=String(*value,"name");
      job->url=String(*value,"url");job->row.origin=String(*value,"origin");job->etag=String(*value,"etag");
      job->method=String(*value,"method");job->hash=String(*value,"hash");job->row.state=String(*value,"state");
      if(const auto* entry=value->FindDict("store")) {
        job->store_root=catalog::SourceRoot(String(*entry,"root"));
        catalog::Detail package;package.id=String(*entry,"id");package.version=String(*entry,"version");
        package.format=String(*entry,"format");package.sha256=String(*entry,"sha256");
        package.size=entry->FindInt("size").value_or(0);package.package=GURL(String(*entry,"url"));
        if(!catalog::WithinRoot(job->store_root,package.package) || package.id.size()!=32 ||
            package.id.find_first_not_of("abcdefghijklmnop")!=std::string::npos || !catalog::Version(package.version) ||
            package.sha256.size()!=64 || package.sha256.find_first_not_of("0123456789abcdef")!=std::string::npos ||
            package.size<=0 || package.size>static_cast<int64_t>(catalog::kPackageLimit) ||
            (package.format!="crx3" && package.format!="zip"))continue;
        job->package=std::move(package);
      }
      job->row.error=String(*value,"error");job->row.received=Number(*value,"bytes");job->row.total=Number(*value,"total");
      job->file={String(*value,"file"),static_cast<uint64_t>(Number(*value,"device")),static_cast<uint64_t>(Number(*value,"inode")),job->row.received,0};
      if(!downloads::Leaf(job->row.name) || (!job->file.name.empty() && !downloads::Leaf(job->file.name)))continue;
      if(job->row.state!="complete" && job->row.state!="cancelled" && job->row.state!="failed")job->row.state="paused";
      job->accepted=true;job->row.resumable=job->CanReopen();
      if(job->row.state=="paused" && !job->row.resumable)job->row.error="download_restart_required";
      owner->jobs_.emplace(id,std::move(job));
    }
    owner->ready_=true;owner->RefreshFiles();owner->Notify();owner->Pump();
  },weak_.GetWeakPtr()));
}
Downloads::~Downloads(){Shutdown();}
bool Downloads::ShouldAutomaticallyOpenFile(const GURL&,const base::FilePath&) {return false;}
bool Downloads::OwnsDownloadFileOperations(){return true;}
bool Downloads::ShouldOpenDownload(Item*,content::DownloadOpenDelayedCallback) {return true;}
void Downloads::DownloadStore(content::WeakDocumentPtr document,const GURL& root,catalog::Detail package,StoreDone done) {
  if(stopping_ || !ready_ || !prompt_ || AtCapacity() ||
      !document.AsRenderFrameHostIfValid() || !catalog::WithinRoot(root,package.package)) {
    std::move(done).Run({},"store_network_error");return;
  }
  auto job=std::make_unique<Job>();const auto id=NewId();job->row.id=id;
  job->row.name=package.id+"-"+package.version+(package.format=="zip"?".zip":".crx");
  job->row.origin=root.spec();job->row.total=package.size;job->row.state="awaiting_confirmation";
  job->url=package.package.spec();job->method="GET";job->store_root=root;
  job->package=std::move(package);job->store_done=std::move(done);
  auto pending=std::make_unique<Pending>();pending->document=document;
  jobs_.emplace(id,std::move(job));pending_.emplace(id,std::move(pending));consent_queue_.push_back(id);Pump();
}
Downloads::Job* Downloads::Find(const std::string& id){auto it=jobs_.find(id);return it==jobs_.end()?nullptr:it->second.get();}
Downloads::Job* Downloads::ByGuid(const std::string& guid) {
  const auto found=guid_index_.find(guid);
  return found==guid_index_.end()?nullptr:Find(found->second);
}
void Downloads::ClearGuid(Job& job) {
  if(!job.guid.empty())guid_index_.erase(job.guid);
  job.guid.clear();job.resume_operation.reset();job.resume_fd=-1;
}
void Downloads::AssignGuid(Job& job) {
  ClearGuid(job);
  do {
    job.guid=base::Uuid::GenerateRandomV4().AsLowercaseString();
  } while(!guid_index_.emplace(job.guid,job.row.id).second);
}
bool Downloads::AtCapacity() const {return pending_.size()>=8 || jobs_.size()>=1000;}
void Downloads::BindManager(content::DownloadManager* manager){if(!stopping_)manager_=manager;}
void Downloads::Attach(Prompt prompt,base::RepeatingClosure changed,base::RepeatingClosure dismiss) {
  prompt_=std::move(prompt);changed_=std::move(changed);dismiss_=std::move(dismiss);
  if(!manager_)manager_=context_->GetDownloadManager();
  if(!observing_){manager_->AddObserver(this);observing_=true;}
  Pump();
}
void Downloads::Tick() {
  if(stopping_)return;
  const auto now=base::TimeTicks::Now();
  for(auto& [id,job]:jobs_) {
    if(job->row.state!="downloading")continue;
    if(job->transfer) {
      const auto elapsed=(now-job->sampled_at).InSecondsF();
      job->row.speed=elapsed>0?static_cast<int64_t>((job->transferred-job->row.received)/elapsed):0;
      job->row.received=job->transferred;job->sampled_at=now;
    } else if(job->item)SampleItem(*job);
    Snapshot(*job,true);
  }
  if(pending_.empty())Notify();else Pump();
}
void Downloads::Notify(bool files_changed) {
  if(stopping_)return;
  if(error_=="download_queue_full" && !AtCapacity())error_.clear();
  bool poll=!pending_.empty(),changed=files_changed || ready_!=notified_ready_ ||
      error_!=notified_error_ || rows_.size()!=jobs_.size();
  rows_.resize(jobs_.size());
  size_t index=0;
  for(const auto& [id,job]:jobs_) {
    poll|=job->row.state=="downloading";
    auto& row=rows_[index++];
    if(row!=job->row){row=job->row;changed=true;}
  }
  if(poll && !timer_.IsRunning())
    timer_.Start(FROM_HERE,base::Seconds(1),base::BindRepeating(&Downloads::Tick,weak_.GetWeakPtr()));
  else if(!poll)timer_.Stop();
  if(!changed)return;
  notified_ready_=ready_;notified_error_=error_;
  if(changed_)changed_.Run();
}
void Downloads::GetNextId(content::DownloadIdCallback done){std::move(done).Run(next_id_++);}
void Downloads::GetSaveDir(content::BrowserContext*,base::FilePath* website,base::FilePath* target){*website=*target=base::FilePath(downloads::kDirectory);}
std::unique_ptr<download::DownloadFileFactory> Downloads::CreateDownloadFileFactory(){return std::make_unique<downloads::FileFactory>(leases_);}
void Downloads::CheckDownloadAllowed(const content::WebContents::Getter& getter,const GURL& url,const std::string&,
    std::optional<url::Origin>,bool,bool,const std::string&,std::optional<ui::PageTransition>,content::CheckDownloadAllowedCallback done) {
  // This preflight has no GUID. Enforce capacity only once we know whether
  // the response belongs to an already accepted operation.
  std::move(done).Run(!stopping_ && ready_ && getter.Run() &&
      (url.SchemeIsHTTPOrHTTPS() || url.SchemeIsBlob() || url.SchemeIs("data")));
}
bool Downloads::AdmitResume(const Info& info) {
  auto* job=ByGuid(info.guid);
  if(!job || !job->accepted || job->package || job->item || job->row.state!="starting" ||
      job->resume_operation!=job->row.operation)return false;

  // A fresh GUID is issued per attempt. Consume its admission exactly once,
  // before handing control back to Chromium (which can call us synchronously).
  job->resume_operation.reset();
  const auto* save=info.save_info.get();
  const auto* headers=info.response_headers.get();
  const auto path=disk_->directory->Path(job->file.name);
  int64_t first=0,last=0,total=0;
  if(info.result!=download::DOWNLOAD_INTERRUPT_REASON_NONE || !info.is_new_download ||
      !save || !headers || info.method!="GET" || job->method!="GET" ||
      info.url_chain.empty() || info.url()!=GURL(job->url) || !info.url().SchemeIsHTTPOrHTTPS() ||
      info.offset!=job->row.received || save->offset!=info.offset ||
      save->GetStartingFileWriteOffset()!=info.offset || save->file_path.value()!=path ||
      !leases_->contains(path) || !save->file.IsValid() || save->file.GetPlatformFile()!=job->resume_fd ||
      base::HexEncodeLower(save->hash_of_partial_file)!=job->hash ||
      !headers->GetContentRangeFor206(&first,&last,&total) ||
      !downloads::ResumeEntity(job->etag,info.etag,headers->response_code(),job->row.received,
                               first,last,total,job->row.total) ||
      (info.total_bytes>0 && info.total_bytes!=total-first)) {
    FailStart(*job,"download_entity_changed");
    return false;
  }
  job->resume_fd=-1;
  // Chromium creates a new item whose Content-Length covers only the suffix.
  job->retained=first;job->row.total=total;
  return true;
}
void Downloads::PrepareDownloadFile(std::unique_ptr<Info> info,Ready done) {
  if(stopping_ || !ready_ || !prompt_) {
    info->result=download::DOWNLOAD_INTERRUPT_REASON_USER_CANCELED;std::move(done).Run(std::move(info));return;
  }
  if(!info->guid.empty()) {
    if(!AdmitResume(*info))info->result=download::DOWNLOAD_INTERRUPT_REASON_USER_CANCELED;
    std::move(done).Run(std::move(info));return;
  }
  if(!info->is_new_download || !info->save_info || info->offset!=0 || info->save_info->offset!=0 ||
      info->url_chain.empty() || AtCapacity()) {
    if(AtCapacity()){error_="download_queue_full";Notify();}
    info->result=download::DOWNLOAD_INTERRUPT_REASON_USER_CANCELED;std::move(done).Run(std::move(info));return;
  }
  auto* frame=content::RenderFrameHost::FromID(info->render_process_id,info->render_frame_id);
  if(!frame || !frame->IsActive()) {
    info->result=download::DOWNLOAD_INTERRUPT_REASON_USER_CANCELED;std::move(done).Run(std::move(info));return;
  }
  auto job=std::make_unique<Job>();const auto id=NewId();job->row.id=id;
  job->url=info->url().SchemeIsHTTPOrHTTPS() && info->url().spec().size()<=8192?info->url().spec():std::string();
  job->method=info->method;
  if(info->etag.size()<=4096 && base::IsStringUTF8(info->etag))job->etag=info->etag;
  job->row.name=downloads::SafeFilename(net::GenerateFileName(info->url(),info->content_disposition,"",
      base::UTF16ToUTF8(info->save_info->suggested_name),info->mime_type,"download").value());
  job->row.origin=frame->GetLastCommittedOrigin().Serialize();job->row.total=std::max<int64_t>(0,info->total_bytes);
  if(info->result!=download::DOWNLOAD_INTERRUPT_REASON_NONE) {
    job->row.state="failed";job->row.error=download::DownloadInterruptReasonToString(info->result);
    Snapshot(*job);jobs_.emplace(id,std::move(job));
    info->result=download::DOWNLOAD_INTERRUPT_REASON_USER_CANCELED;std::move(done).Run(std::move(info));Notify();return;
  }
  job->row.state="awaiting_confirmation";
  auto pending=std::make_unique<Pending>();pending->document=frame->GetWeakDocumentPtr();
  pending->info=std::move(info);pending->done=std::move(done);
  jobs_.emplace(id,std::move(job));pending_.emplace(id,std::move(pending));consent_queue_.push_back(id);Pump();
}
void Downloads::ResolveConsent(std::string id,bool accept) {
  if(shown_!=id)return;shown_.clear();
  const auto pending=pending_.find(id);auto* job=Find(id);
  if(!job || pending==pending_.end())return;
  if(!accept || stopping_ || !pending->second->document.AsRenderFrameHostIfValid())Reject(id,"download_cancelled");
  else {job->accepted=true;job->row.state="queued";start_queue_.push_back(id);}
  Pump();
}
void Downloads::Reject(std::string id,std::string reason) {
  auto pending=pending_.find(id);auto* job=Find(id);
  if(pending==pending_.end())return;
  auto value=std::move(pending->second);pending_.erase(pending);
  if(job) {
    job->row.state=reason=="download_cancelled"?"cancelled":"failed";job->row.error=std::move(reason);
    if(job->accepted)Snapshot(*job);
  }
  if(shown_==id){shown_.clear();if(dismiss_)dismiss_.Run();}
  if(!value->info) {
    if(job && job->store_done && !stopping_)std::move(job->store_done).Run({},job->row.error);
    return;
  }
  value->info->result=download::DOWNLOAD_INTERRUPT_REASON_USER_CANCELED;
  std::move(value->done).Run(std::move(value->info));
}
void Downloads::Pump() {
  if(stopping_ || !ready_ || !prompt_)return;
  // Rejection may synchronously invoke a client. Do not hold iterators over it.
  std::vector<std::string> expired;
  for(const auto& [id,pending]:pending_)
    if(!pending->document.AsRenderFrameHostIfValid())expired.push_back(id);
  for(const auto& id:expired)Reject(id,"download_cancelled");
  while(shown_.empty() && !consent_queue_.empty()) {
    const auto id=consent_queue_.front();consent_queue_.pop_front();
    auto* job=Find(id);auto pending=pending_.find(id);
    if(!job || pending==pending_.end())continue;
    if(!pending->second->document.AsRenderFrameHostIfValid()){Reject(id,"download_cancelled");continue;}
    shown_=id;prompt_.Run(job->row,base::BindOnce(&Downloads::ResolveConsent,weak_.GetWeakPtr(),id));
    break;
  }
  while(!start_queue_.empty()) {
    size_t active=0;for(const auto& [key,value]:jobs_)if(Active(value->row.state))++active;
    if(active>=2)break;
    const auto id=start_queue_.front();start_queue_.pop_front();
    auto* job=Find(id);if(!job || job->row.state!="queued")continue;
    if(job->resume_queued){job->resume_queued=false;job->row.state="paused";Resume(id);}
    else {job->row.state="starting";Begin(id);}
  }
  Notify();
}
void Downloads::Begin(std::string id) {
  auto* job=Find(id);if(!job)return;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<Disk> disk,std::string id,std::string name,int64_t total) {
    auto lease=std::make_shared<downloads::Lease>();lease->directory=disk->directory;lease->suggested=std::move(name);
    if(!disk->directory->HasSpace(static_cast<uint64_t>(total)))return std::shared_ptr<downloads::Lease>();
    lease->fd.reset(disk->directory->CreatePartial(id,&lease->identity));
    lease->hash=crypto::SecureHash::Create(crypto::SecureHash::SHA256);
    return lease->fd.is_valid()?lease:std::shared_ptr<downloads::Lease>();
  },disk_,id,job->row.name,job->row.total),base::BindOnce(&Downloads::Opened,weak_.GetWeakPtr(),id));
}
void Downloads::Opened(std::string id,std::shared_ptr<downloads::Lease> lease) {
  auto pending=pending_.find(id);auto* job=Find(id);
  if(!lease){Reject(id,"download_storage_failed");Pump();return;}
  if(!job || stopping_ || pending==pending_.end() || !job->accepted || job->row.state!="starting" ||
      !pending->second->document.AsRenderFrameHostIfValid()) {
    io_->PostTask(FROM_HERE,base::BindOnce([](std::shared_ptr<downloads::Lease> file){file->directory->Delete(file->identity);},lease));
    Reject(id,"download_cancelled");Pump();return;
  }
  lease->keep=true;
  job->file=lease->identity;const auto path=lease->directory->Path(lease->identity.name);(*leases_)[path]=lease;
  auto value=std::move(pending->second);pending_.erase(pending);
  if(job->package){StartStore(*job,std::move(lease));return;}
  value->info->save_info->file_path=base::FilePath(path);
  value->info->save_info->file=base::File(dup(lease->fd.get()));
  if(!value->info->save_info->file.IsValid()) {
    job->row.state="failed";job->row.error="download_storage_failed";
    value->info->result=download::DOWNLOAD_INTERRUPT_REASON_USER_CANCELED;
    io_->PostTask(FROM_HERE,base::BindOnce([](std::shared_ptr<downloads::Lease> file){file->directory->Delete(file->identity);},lease));
    leases_->erase(path);job->file={};Snapshot(*job);
  } else {AssignGuid(*job);value->info->guid=job->guid;}
  std::move(value->done).Run(std::move(value->info));
  Pump();
}
void Downloads::FailStart(Job& job,std::string error) {
  ClearGuid(job);
  leases_->erase(disk_->directory->Path(job.file.name));
  job.row.state="failed";job.row.error=std::move(error);job.row.speed=0;
  Snapshot(job);Pump();
}
bool Downloads::DetermineDownloadTarget(Item* item,download::DownloadTargetCallback* callback) {
  download::DownloadTargetInfo target;auto* job=ByGuid(item->GetGuid());
  if(job && job->accepted && !stopping_ && !job->resume_operation &&
      (job->item==item || (!job->item && job->row.state=="starting"))) {
    target.target_path=base::FilePath(disk_->directory->Path(job->row.name));
    target.intermediate_path=base::FilePath(disk_->directory->Path(job->file.name));
    target.display_name=base::FilePath(job->row.name);target.target_disposition=Item::TARGET_DISPOSITION_PROMPT;
  }
  std::move(*callback).Run(std::move(target));return true;
}
void Downloads::OnDownloadCreated(content::DownloadManager* manager,Item* item) {
  auto* job=ByGuid(item->GetGuid());
  if(stopping_ || manager!=manager_ || !job || !job->accepted || job->item ||
      job->resume_operation || job->row.state!="starting")return;
  job->item=item;item->AddObserver(this);OnDownloadUpdated(item);
}
void Downloads::SampleItem(Job& job) {
  job.row.received=std::max(job.retained,job.item->GetReceivedBytes());
  if(!job.retained)job.row.total=job.item->GetTotalBytes();
  job.row.speed=job.row.state=="downloading"?job.item->CurrentSpeed():0;
}
void Downloads::Snapshot(Job& job,bool progress) {
  const auto now=base::TimeTicks::Now();
  if(progress && ((job.row.received==job.saved_bytes && job.row.total==job.saved_total) ||
                  now-job.saved_at<base::Seconds(5)))return;
  const auto json=base::WriteJson(job.Encode());if(!json)return;
  job.saved_at=now;job.saved_bytes=job.row.received;job.saved_total=job.row.total;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<Disk> disk,std::string id,std::string json){return disk->database.Put(id,json);},disk_,job.row.id,*json),
      base::BindOnce([](base::WeakPtr<Downloads> owner,bool ok){if(owner && !ok){owner->error_="download_storage_failed";owner->Notify();}},weak_.GetWeakPtr()));
}
void Downloads::OnDownloadUpdated(Item* item) {
  if(stopping_)return;
  auto* job=ByGuid(item->GetGuid());if(!job || job->item!=item)return;
  const auto state=item->GetState();
  if(job->resume_queued && (state==Item::INTERRUPTED || item->IsPaused()))return;
  const char* next=state==Item::COMPLETE?"complete":state==Item::CANCELLED?"cancelled":
      state==Item::INTERRUPTED?"failed":item->IsPaused()?"paused":"downloading";
  if(job->row.state==next)return;
  job->row.state=next;job->row.resumable=job->row.state=="paused";
  SampleItem(*job);
  if(state==Item::COMPLETE) {
    leases_->erase(disk_->directory->Path(job->file.name));
    job->row.name=item->GetTargetFilePath().BaseName().value();
    job->file.name=job->row.name;job->hash=base::HexEncodeLower(item->GetHash());
    RefreshFiles();
  } else if(state==Item::INTERRUPTED) {
    job->row.error=download::DownloadInterruptReasonToString(item->GetLastReason());
  } else if(state==Item::CANCELLED) {
    DiscardPartial(*job);
  } else if(state==Item::IN_PROGRESS) {
    job->row.error.clear();
  }
  Snapshot(*job);
  if(state==Item::INTERRUPTED || job->row.state=="paused")Checkpoint(job->row.id);
  Pump();
}
void Downloads::OnDownloadDestroyed(Item* item) {
  auto* job=ByGuid(item->GetGuid());if(!job || job->item!=item)return;
  job->item=nullptr;ClearGuid(*job);
  if(!stopping_ && Active(job->row.state))FailStart(*job,"download_interrupted");
}
void Downloads::ManagerGoingDown(content::DownloadManager*){manager_=nullptr;observing_=false;}
void Downloads::Pause(const std::string& id) {
  auto* job=Find(id);if(!job || stopping_ || job->row.state!="downloading")return;
  ++job->row.operation;
  if(job->item){job->item->Pause();return;}
  if(!job->transfer)return;
  job->transfer.reset();job->row.state="paused";job->row.received=job->transferred;
  job->row.speed=0;job->row.resumable=false;
  Snapshot(*job);Checkpoint(id);Pump();
}
void Downloads::DiscardPartial(Job& job) {
  if(job.file.name.empty())return;
  io_->PostTask(FROM_HERE,base::BindOnce([](std::shared_ptr<Disk> disk,downloads::FileIdentity file){
    disk->directory->Delete(file);
  },disk_,job.file));
  leases_->erase(disk_->directory->Path(job.file.name));
}
void Downloads::Cancel(const std::string& id,uint64_t operation) {
  auto* job=Find(id);
  if(!job || stopping_ || job->row.operation!=operation ||
      job->row.state=="complete" || job->row.state=="cancelled")return;
  ++job->row.operation;ClearGuid(*job);
  job->transfer.reset();job->store_done.Reset();
  if(job->resume_read)*job->resume_read=false;
  if(pending_.contains(id)){Reject(id,"download_cancelled");Pump();return;}
  if(job->item) {
    SampleItem(*job);
    Item* item=job->item;job->item=nullptr;
    item->RemoveObserver(this);item->Remove();
  }
  DiscardPartial(*job);
  job->row.state="cancelled";job->row.resumable=false;job->row.speed=0;
  job->row.error="download_cancelled";Snapshot(*job);Pump();
}
void Downloads::RefreshFiles() {
  if(!ready_ || stopping_)return;
  if(listing_){refresh_pending_=true;return;}
  listing_=true;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<Disk> disk){
    std::vector<downloads::FileIdentity> files;const bool ok=disk->directory->List(&files);return std::make_pair(ok,std::move(files));
  },disk_),base::BindOnce([](base::WeakPtr<Downloads> owner,std::pair<bool,std::vector<downloads::FileIdentity>> result){
    if(!owner || owner->stopping_)return;
    owner->listing_=false;
    if(owner->refresh_pending_) {
      owner->refresh_pending_=false;owner->RefreshFiles();return;
    }
    const bool changed=result.first && owner->files_!=result.second;
    if(changed)owner->files_=std::move(result.second);
    if(!result.first)owner->error_="download_directory_changed";
    else if(owner->error_=="download_directory_changed")owner->error_.clear();
    owner->Notify(changed);
  },weak_.GetWeakPtr()));
}
bool Downloads::CanForgetFinished() const {
  return std::ranges::any_of(jobs_,[](const auto& entry){return entry.second->CanForget();});
}
void Downloads::ForgetFinished() {
  if(stopping_)return;
  std::vector<std::string> ids;
  for(auto it=jobs_.begin();it!=jobs_.end();) {
    if(!it->second->CanForget()){++it;continue;}
    ClearGuid(*it->second);
    if(it->second->item){it->second->item->RemoveObserver(this);it->second->item->Remove();}
    ids.push_back(it->first);
    it=jobs_.erase(it);
  }
  if(ids.empty())return;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<Disk> disk,std::vector<std::string> ids){return disk->database.EraseMany(ids);},disk_,std::move(ids)),
      base::BindOnce([](base::WeakPtr<Downloads> owner,bool ok){if(owner && !ok){owner->error_="download_storage_failed";owner->Notify();}},weak_.GetWeakPtr()));
  Notify();
}
void Downloads::DeleteFile(downloads::FileIdentity file) {
  if(stopping_ || !ready_)return;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<Disk> disk,downloads::FileIdentity file){return disk->directory->Delete(file);},disk_,std::move(file)),
      base::BindOnce([](base::WeakPtr<Downloads> owner,bool ok){if(owner){if(!ok)owner->error_="download_file_changed";owner->RefreshFiles();}},weak_.GetWeakPtr()));
}
void Downloads::Resume(const std::string& id) {
  auto* job=Find(id);
  if(!job || stopping_ || !manager_ || !job->accepted || !job->row.resumable ||
      (job->row.state!="paused" && job->row.state!="failed"))return;
  const bool live=job->item && job->item->GetState()==Item::IN_PROGRESS && job->item->IsPaused();
  if(!live && !job->CanReopen()) {
    job->row.error="download_restart_required";job->row.resumable=false;Notify();return;
  }
  ++job->row.operation;
  if(job->resume_read)*job->resume_read=false;
  size_t active=0;for(const auto& [key,value]:jobs_)if(Active(value->row.state))++active;
  if(active>=2){job->resume_queued=true;job->row.state="queued";start_queue_.push_back(id);Notify();return;}
  if(live){job->item->Resume(true);return;}
  ClearGuid(*job);
  if(const auto old=leases_->find(disk_->directory->Path(job->file.name));old!=leases_->end())old->second->keep=true;
  if(job->item){job->item->RemoveObserver(this);job->item->Remove();job->item=nullptr;}
  leases_->erase(disk_->directory->Path(job->file.name));
  job->row.state="starting";job->row.error.clear();
  job->resume_read=std::make_shared<std::atomic_bool>(true);
  ReadPartial(*job);
  Notify();
}
void Downloads::ReadPartial(Job& job) {
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<Disk> disk,downloads::FileIdentity file,std::string name,std::string expected,
      std::shared_ptr<std::atomic_bool> reading) {
    auto lease=std::make_shared<downloads::Lease>();lease->directory=disk->directory;lease->identity=file;lease->suggested=std::move(name);
    lease->fd.reset(disk->directory->ReopenPartial(file));
    std::array<uint8_t,crypto::hash::kSha256Size> hash{};
    base::File input(lease->fd.is_valid()?dup(lease->fd.get()):-1);
    struct stat st{};
    if(!input.IsValid() || fstat(input.GetPlatformFile(),&st) || st.st_size<=0 || st.st_size!=file.size)
      return std::tuple(std::shared_ptr<downloads::Lease>(),int64_t{0},std::string());
    lease->hash=crypto::SecureHash::Create(crypto::SecureHash::SHA256);
    std::array<uint8_t,65536> block{};
    while(lease->bytes<st.st_size) {
      if(!reading->load())return std::tuple(std::shared_ptr<downloads::Lease>(),int64_t{0},std::string());
      const auto count=input.Read(lease->bytes,base::span(block).first(std::min(block.size(),static_cast<size_t>(st.st_size-lease->bytes))));
      if(!count || !*count)return std::tuple(std::shared_ptr<downloads::Lease>(),int64_t{0},std::string());
      lease->hash->Update(base::span(block).first(*count));lease->bytes+=static_cast<int64_t>(*count);
    }
    downloads::FileIdentity after;
    lease->hash->Clone()->Finish(hash);
    if(!reading->load() || base::HexEncodeLower(hash)!=expected || !disk->directory->Inspect(file.name,&after) ||
        after.device!=file.device || after.inode!=file.inode || after.size!=st.st_size)
      return std::tuple(std::shared_ptr<downloads::Lease>(),int64_t{0},std::string());
    return std::tuple(lease,static_cast<int64_t>(st.st_size),std::string(reinterpret_cast<const char*>(hash.data()),hash.size()));
  },disk_,job.file,job.row.name,job.hash,job.resume_read),
      base::BindOnce(&Downloads::ResumePrepared,weak_.GetWeakPtr(),job.row.id,job.row.operation));
}
void Downloads::ResumePrepared(std::string id,uint64_t operation,std::shared_ptr<downloads::Lease> lease,int64_t bytes,std::string hash) {
  auto* job=Find(id);
  if(!job || stopping_ || !job->accepted || job->row.operation!=operation || job->row.state!="starting" ||
      !job->resume_read || !job->resume_read->exchange(false))return;
  job->resume_read.reset();
  if(!manager_){FailStart(*job,"download_interrupted");return;}
  if(!lease || !lease->hash || !job->CanReopen() || bytes!=job->row.received || lease->bytes!=bytes ||
      lease->directory!=disk_->directory || lease->identity!=job->file || base::HexEncodeLower(hash)!=job->hash) {
    FailStart(*job,"download_file_changed");return;
  }
  base::File file(dup(lease->fd.get()));
  if(!file.IsValid()){FailStart(*job,"download_storage_failed");return;}
  lease->keep=true;
  const auto path=lease->directory->Path(lease->identity.name);(*leases_)[path]=lease;
  if(job->package){StartStore(*job,std::move(lease));return;}
  AssignGuid(*job);job->resume_operation=operation;job->resume_fd=file.GetPlatformFile();
  auto request=std::make_unique<download::DownloadUrlParameters>(GURL(job->url),kDownloadTraffic);
  request->set_guid(job->guid);request->set_method("GET");request->set_etag(job->etag);request->set_use_if_range(true);
  request->set_offset(bytes);request->set_hash_of_partial_file(hash);request->set_file_path(base::FilePath(path));
  request->set_hash_state(lease->hash->Clone());
  request->set_file(std::move(file));request->set_content_initiated(false);
  request->set_callback(base::BindOnce([](base::WeakPtr<Downloads> owner,std::string guid,uint64_t operation,
      Item* item,download::DownloadInterruptReason) {
    if(!owner || owner->stopping_ || item)return;
    auto* job=owner->ByGuid(guid);
    if(job && job->row.operation==operation && job->row.state=="starting")
      owner->FailStart(*job,"download_interrupted");
  },weak_.GetWeakPtr(),job->guid,operation));
  manager_->DownloadUrl(std::move(request));
}
void Downloads::Stop(base::OnceCallback<void(bool)> done) {
  if(stopping_){std::move(done).Run(false);return;}
  stopping_=true;timer_.Stop();prompt_.Reset();changed_.Reset();shown_.clear();
  if(dismiss_){auto dismiss=std::move(dismiss_);dismiss.Run();}
  while(!pending_.empty())Reject(pending_.begin()->first,"download_cancelled");
  std::vector<std::tuple<std::string,base::DictValue,std::shared_ptr<downloads::Lease>>> snapshots;
  for(auto& [id,job]:jobs_) {
    ClearGuid(*job);
    if(job->resume_read)*job->resume_read=false;
    job->transfer.reset();job->store_done.Reset();
    if(job->row.state=="downloading" && job->package)job->row.state="paused";
    if(job->item && job->item->GetState()==Item::IN_PROGRESS) {
      const auto found=leases_->find(disk_->directory->Path(job->file.name));
      if(found!=leases_->end())found->second->keep=!guest_;
      job->item->Cancel(false);job->row.state="paused";
    }
    if(job->item){job->item->RemoveObserver(this);job->item=nullptr;}
    const auto found=leases_->find(disk_->directory->Path(job->file.name));
    if(!job->file.name.empty() && job->row.state!="complete" && job->row.state!="cancelled" &&
        (guest_ || found!=leases_->end()))
      snapshots.emplace_back(id,job->Encode(),found==leases_->end()?nullptr:found->second);
  }
  catalog_network_.Cancel();
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<Disk> disk,
      std::vector<std::tuple<std::string,base::DictValue,std::shared_ptr<downloads::Lease>>> snapshots,bool guest) {
    bool ok=true;
    for(auto& [id,value,lease]:snapshots) {
      downloads::FileIdentity file;
      if(!disk->directory->Inspect(String(value,"file"),&file))continue;
      if(file.device!=static_cast<uint64_t>(Number(value,"device")) || file.inode!=static_cast<uint64_t>(Number(value,"inode"))){ok=false;continue;}
      if(guest){ok=disk->directory->Delete(file)&&ok;continue;}
      if(!lease)continue;
      std::array<uint8_t,crypto::hash::kSha256Size> hash{};
      if(!lease->hash || lease->bytes!=file.size || fsync(lease->fd.get())){ok=false;continue;}
      lease->hash->Clone()->Finish(hash);
      value.Set("bytes",base::NumberToString(file.size));value.Set("hash",base::HexEncodeLower(hash));
      if(String(value,"state")!="failed")value.Set("state","paused");
      auto encoded=base::WriteJson(value);ok=encoded && disk->database.Put(id,*encoded) && ok;
    }
    return ok;
  },disk_,std::move(snapshots),guest_),std::move(done));
}
void Downloads::Shutdown() {
  if(!stopping_)Stop(base::BindOnce([](bool){}));
  if(manager_) {
    auto* manager=manager_.get();manager_=nullptr;
    if(observing_)manager->RemoveObserver(this);
    observing_=false;
    // Clear its delegate while this object is still alive. BrowserContext's
    // base destructor otherwise shuts down after derived members are gone.
    manager->Shutdown();
  }
}
void Downloads::StartStore(Job& job,std::shared_ptr<downloads::Lease> lease) {
  job.row.state="downloading";job.row.resumable=false;
  job.transferred=job.row.received;job.sampled_at=base::TimeTicks::Now();
  const auto id=job.row.id;
  job.transfer=std::make_unique<catalog::Transfer>(&catalog_network_,job.store_root,*job.package,lease,io_,job.etag,
      base::BindRepeating([](base::WeakPtr<Downloads> owner,std::string id,uint64_t operation,int64_t count,std::string etag){
        if(!owner || owner->stopping_)return;
        auto* job=owner->Find(id);if(!job || job->row.operation!=operation || !job->transfer)return;
        job->transferred=count;job->etag=std::move(etag);
      },weak_.GetWeakPtr(),id,job.row.operation),base::BindOnce(&Downloads::StoreFinished,weak_.GetWeakPtr(),id,job.row.operation));
  Snapshot(job);
  job.transfer->Start();
  Notify();
}
void Downloads::StoreFinished(std::string id,uint64_t operation,downloads::FileIdentity file,std::string error) {
  auto* job=Find(id);if(!job || stopping_ || job->row.operation!=operation || !job->transfer)return;
  job->transfer.reset();job->row.error=std::move(error);
  job->row.speed=0;job->row.received=job->transferred;
  job->row.state=job->row.error.empty()?"complete":"failed";
  if(!file.name.empty()) {
    const auto partial=disk_->directory->Path(job->file.name);
    job->file=std::move(file);job->row.name=job->file.name;job->row.received=job->file.size;
    job->hash=job->package->sha256;leases_->erase(partial);
  } else Checkpoint(id);
  auto done=std::move(job->store_done);
  const auto path=job->row.state=="complete"?disk_->directory->Path(job->file.name):std::string();
  const auto result=job->row.error;
  Snapshot(*job);RefreshFiles();Pump();
  if(done)std::move(done).Run(path,result);
}
void Downloads::Checkpoint(std::string id) {
  auto* job=Find(id);if(!job)return;
  auto found=leases_->find(disk_->directory->Path(job->file.name));if(found==leases_->end())return;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<downloads::Lease> lease){
    downloads::FileIdentity file;std::array<uint8_t,crypto::hash::kSha256Size> hash{};
    if(!lease->hash || !lease->directory->Inspect(lease->identity.name,&file) || file.inode!=lease->identity.inode ||
        file.device!=lease->identity.device || lease->bytes!=file.size || fsync(lease->fd.get()))return std::pair(file,std::string());
    lease->hash->Clone()->Finish(hash);return std::pair(file,base::HexEncodeLower(hash));
  },found->second),base::BindOnce([](base::WeakPtr<Downloads> owner,std::string id,uint64_t operation,std::pair<downloads::FileIdentity,std::string> result){
    if(!owner || owner->stopping_)return;
    auto* job=owner->Find(id);if(!job || job->row.operation!=operation || (job->row.state!="paused" && job->row.state!="failed"))return;
    if(result.second.empty()){job->row.error="download_storage_failed";owner->Snapshot(*job);owner->Notify();return;}
    job->file=result.first;job->row.received=result.first.size;job->hash=std::move(result.second);
    job->row.resumable=job->CanReopen() || (job->item && job->item->GetState()==Item::IN_PROGRESS &&
        job->method=="GET" && GURL(job->url).SchemeIsHTTPOrHTTPS() && Strong(job->etag));
    if(!job->row.resumable)job->row.error="download_restart_required";
    owner->Snapshot(*job);
    if(!job->item || job->item->GetState()!=Item::IN_PROGRESS)owner->leases_->erase(owner->disk_->directory->Path(job->file.name));
    owner->Notify();
  },weak_.GetWeakPtr(),id,job->row.operation));
}
} // namespace pen
