// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// UpdateDownload::PrimaryProgress, UpdateDownload::Checkpoint, UpdateDownload::PublishProgress
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_update_download.h"
#include "pen_browser/pen_service_network.h"
#include <cerrno>
#include <array>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <unistd.h>
#include "base/check.h"
#include "base/command_line.h"
#include "base/logging.h"
#include "base/containers/span.h"
#include "base/files/file_util.h"
#include "base/functional/bind.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/string_util.h"
#include "crypto/hash.h"
#include "net/base/net_errors.h"
#include "net/http/http_util.h"
#include "services/network/public/cpp/simple_url_loader_stream_consumer.h"
#include "services/network/public/mojom/url_response_head.mojom.h"

namespace pen {
namespace {
std::optional<update::ResumeFile::Digest> HashDownloadRange(int fd, uint64_t at, uint64_t length) {
  crypto::hash::Hasher hash(crypto::hash::kSha256);
  std::array<uint8_t,64*1024> buffer{};
  while (length) {
    auto bytes=base::span(buffer).first(static_cast<size_t>(std::min<uint64_t>(buffer.size(),length)));
    const auto count=pread(fd,bytes.data(),bytes.size(),static_cast<off_t>(at));
    if (count<0 && errno==EINTR) continue;
    if (count<=0) return std::nullopt;
    hash.Update(bytes.first(static_cast<size_t>(count)));
    at+=count; length-=count;
  }
  update::ResumeFile::Digest result{}; hash.Finish(result); return result;
}
}  // namespace
struct UpdateDownload::Disk {
  ~Disk() {
    if (!retained) Close(false);
    if (directory_fd >= 0) close(directory_fd);
  }
  base::FilePath path;
  std::atomic_bool cancelled{false};
  std::atomic_bool stopped{false};
  std::atomic_bool delivered{false};
  std::atomic_bool retained{false};
  int fd = -1;  // IO sequence only.
  int directory_fd = -1;
  bool owns_file = false;
  bool cleanup_ok = true;
  dev_t device = 0;
  ino_t inode = 0;
  uint64_t allocated_size = 0;
  std::string resume_url;
  std::unique_ptr<update::ResumeFile> resume;
  update::ResumeSnapshot snapshot;
  bool invalid_identity = false;
  bool Open() {
    if (cancelled || stopped || path.empty()) return false;
    if (!resume_url.empty()) {
      resume=std::make_unique<update::ResumeFile>(path.value(),resume_url,HashDownloadRange);
      if (!resume->Open()) return false;
      fd=resume->fd(); snapshot=resume->snapshot(); return true;
    }
    directory_fd = open(path.DirName().value().c_str(), O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW);
    struct stat directory{};
    if (directory_fd < 0 || fstat(directory_fd, &directory) || !S_ISDIR(directory.st_mode) ||
        directory.st_uid != geteuid() || (directory.st_mode & 0777) != 0700) return false;
    fd = openat(directory_fd, path.BaseName().value().c_str(),
                O_CREAT|O_EXCL|O_WRONLY|O_CLOEXEC|O_NOFOLLOW, 0600);
    if (fd < 0) return false;
    struct stat file{};
    if (fstat(fd, &file) || !S_ISREG(file.st_mode)) return false;
    device = file.st_dev; inode = file.st_ino; owns_file = true;
    return true;
  }
  bool Resize(uint64_t size, std::string etag = {}) {
    if (cancelled || stopped || fd < 0 || !size || size > 1024ULL*1024*1024) return false;
    if (resume) {
      if (!resume->Prepare(size,std::move(etag))) return false;
      allocated_size=size; return true;
    }
    if (allocated_size == size) return true;
    struct statvfs space{};
    const uint64_t required = size + 64*1024*1024;
    if (fstatvfs(fd,&space) || !space.f_frsize ||
        space.f_bavail < required / space.f_frsize + (required % space.f_frsize != 0))
      return false;
    if (ftruncate(fd,static_cast<off_t>(size))) return false;
    allocated_size = size;
    return true;
  }
  bool Write(uint64_t offset, std::string bytes) {
    if (cancelled || stopped || fd < 0 || !allocated_size || offset > allocated_size ||
        bytes.size() > allocated_size - offset) return false;
    size_t done = 0;
    while (done < bytes.size() && !cancelled && !stopped) {
      const auto remaining = base::span(bytes).subspan(done);
      const auto count = pwrite(fd,remaining.data(),remaining.size(),
          static_cast<off_t>(offset+done));
      if (count < 0 && errno == EINTR) continue;
      if (count <= 0) return false;
      done += static_cast<size_t>(count);
    }
    return !cancelled && !stopped;
  }
  bool Close(bool keep) {
    if (!resume_url.empty()) {
      if (!resume) return false;
      const bool ok=keep && !cancelled && !stopped && resume->Commit();
      const auto& saved=resume->snapshot();
      if (!ok && fd >= 0 && !retained &&
          (invalid_identity || saved.etag.empty() || saved.complete_offsets.empty())) {
        cleanup_ok = resume->DiscardPartial();
      }
      fd=-1; resume.reset(); return ok;
    }
    bool ok = keep && !cancelled && !stopped && fd >= 0 && fsync(fd) == 0;
    if (fd >= 0) { if (close(fd)) ok=false; fd=-1; }
    if (!ok && owns_file) {
      struct stat file{};
      const auto name = path.BaseName().value();
      if (!fstatat(directory_fd, name.c_str(), &file, AT_SYMLINK_NOFOLLOW)) {
        // Never unlink a replacement/symlink installed at the candidate name.
        if (file.st_dev == device && file.st_ino == inode)
          cleanup_ok = unlinkat(directory_fd, name.c_str(), 0) == 0;
      } else {
        cleanup_ok = errno == ENOENT;
      }
      if (cleanup_ok) owns_file = false;
    }
    return ok;
  }
};
class UpdateDownload::Stream final : public network::SimpleURLLoaderStreamConsumer {
 public:
  Stream(base::WeakPtr<UpdateDownload> owner, update::DownloadRequest request,
      std::unique_ptr<network::SimpleURLLoader> loader, std::string server, bool secondary)
      : owner_(std::move(owner)), request_(std::move(request)), loader_(std::move(loader)),
        server_(std::move(server)), secondary_(secondary) {}
  ~Stream() override = default;
  void Start(network::mojom::URLLoaderFactory* factory) {
    loader_->SetOnResponseStartedCallback(base::BindOnce(&Stream::Response,
        weak_factory_.GetWeakPtr()));
    loader_->DownloadAsStream(factory,this);
  }
  void Response(const GURL&, const network::mojom::URLResponseHead& response) {
    if (!owner_ || !response.headers) {
      if (owner_) owner_->Complete(request_.id,false,0);
      return;
    }
    update::DownloadHeaders headers;
    headers.status=response.headers->response_code();
    auto length=response.headers->GetContentLength();
    if (length && length->InBytes() >= 0)
      headers.content_length=static_cast<uint64_t>(length->InBytes());
    headers.content_range=response.headers->GetNormalizedHeader("content-range").value_or("");
    headers.etag=response.headers->GetNormalizedHeader("etag").value_or("");
    auto encoding=response.headers->GetNormalizedHeader("content-encoding");
    headers.identity_encoding=!encoding || base::EqualsCaseInsensitiveASCII(*encoding,"identity");
    if (headers.status==429 || headers.status==503) {
      owner_->Throttled(request_.id,response.headers->GetNormalizedHeader("retry-after").value_or(""));
      return;
    }
    if (secondary_ && !owner_->schedule_.ValidateParallelHeaders(request_.id, headers)) {
      owner_->sources_->DisableSecondary();
      owner_->Complete(request_.id, false, 0);
      return;
    }
    if (!secondary_ && owner_->sources_) {
      const auto probe = owner_->probe_evidence_.find(server_);
      int64_t first=0,last=0,total=0;
      const bool valid_range=net::HttpUtil::ParseContentRangeHeaderFor206(
          headers.content_range,&first,&last,&total);
      if (headers.status != 206 || probe == owner_->probe_evidence_.end() ||
          headers.etag != probe->second.etag ||
          !valid_range || total<=0 ||
          static_cast<uint64_t>(total) != probe->second.total_bytes)
        owner_->sources_->UsePrimaryOnly();
    }
    const auto result=owner_->schedule_.OnHeaders(request_.id,headers);
    accepted_=result==update::HeaderAction::kAccept;
    if(accepted_) limit_=headers.content_length.value_or(0);
    owner_->Headers(request_.id,result,headers.status);
  }
  void OnDataReceived(std::string_view bytes,base::OnceClosure resume) override {
    // A data-pipe callback can contain a complete512KiB part. The old256KiB
    // ceiling rejected valid fast responses. Keep bounded backpressure (one
    // write per loader); only the single/full-file path can approach4MiB.
    if(!owner_ || owner_->finishing_ || !accepted_ || bytes.size()>4*1024*1024 || received_>limit_ ||
        bytes.size()>limit_-received_) {
      if (owner_ && owner_->trial_full_concurrency_)
        LOG(WARNING) << "Pen update trial rejected body bytes=" << bytes.size()
            << " received=" << received_ << " limit=" << limit_ << " accepted=" << accepted_;
      if(owner_)owner_->Finish(false,"download_failed");
      return;
    }
    auto disk=owner_->disk_;
    const uint64_t offset=request_.offset+received_;
    received_+=bytes.size();
    ++pending_writes_;
    const bool posted = owner_->io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce(
        [](std::shared_ptr<Disk> target,uint64_t at,std::string value){return target->Write(at,std::move(value));},
        std::move(disk),offset,std::string(bytes)),base::BindOnce(
        &Stream::WriteComplete,weak_factory_.GetWeakPtr(),std::move(resume)));
    if (!posted && owner_) owner_->Finish(false,"download_storage_failed");
  }
  void OnComplete(bool success) override {
    network_complete_ = true; network_success_ = success;
    CompleteAfterWrites();
  }
  void WriteComplete(base::OnceClosure resume, bool ok) {
    CHECK(pending_writes_ > 0);
    --pending_writes_;
    if (!owner_) return;
    if (!ok) { owner_->Finish(false,"download_storage_failed"); return; }
    if (!secondary_) owner_->PrimaryProgress(request_.offset, received_);
    if (network_complete_) { CompleteAfterWrites(); return; }
    std::move(resume).Run();
  }
  void CompleteAfterWrites() {
    if (network_complete_ && !pending_writes_ && owner_ && !checkpoint_queued_) {
      checkpoint_queued_=true;
      owner_->Checkpoint(request_.id,network_success_,received_);
    }
  }
  void OnRetry(base::OnceClosure) override { if(owner_)owner_->Finish(false,"download_failed"); }
  uint64_t received() const {return received_;}
  const std::string& server() const {return server_;}
  bool secondary() const {return secondary_;}
  bool accepted_live() const {return accepted_ && !network_complete_;}
 private:
  base::WeakPtr<UpdateDownload> owner_;
  update::DownloadRequest request_;
  std::unique_ptr<network::SimpleURLLoader> loader_;
  const std::string server_;
  const bool secondary_;
  bool accepted_=false;
  bool network_complete_=false, network_success_=false;
  bool checkpoint_queued_=false;
  size_t pending_writes_=0;
  uint64_t limit_=0, received_=0;
  base::WeakPtrFactory<Stream> weak_factory_{this};
};
UpdateDownload::UpdateDownload(ServiceNetwork* network,scoped_refptr<base::SequencedTaskRunner> io)
    :network_(network),io_(std::move(io)) { CHECK(network_ && io_); }
UpdateDownload::~UpdateDownload() {Cancel();}
int64_t UpdateDownload::Elapsed() const {return (base::TimeTicks::Now()-started_).InMilliseconds();}
void UpdateDownload::Start(const GURL& url,const base::FilePath& path,
    ProgressCallback progress,CompletionCallback completion) {
  CHECK(!disk_ && !finishing_);
  url_=url;progress_=std::move(progress);completed_=std::move(completion);
  disk_=std::make_shared<Disk>();disk_->path=path;started_=base::TimeTicks::Now();
  disk_->resume_url=url.spec();
  trial_full_concurrency_=base::CommandLine::ForCurrentProcess()->HasSwitch("pen-diagnostics") &&
      base::CommandLine::ForCurrentProcess()->HasSwitch("pen-update-download-trial");
  network_->ResolveUpdateServers(base::BindOnce(&UpdateDownload::ServersResolved,
      weak_factory_.GetWeakPtr()));
  const bool posted = io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce(
      [](std::shared_ptr<Disk> disk){return disk->Open();},disk_),base::BindOnce(
      [](base::WeakPtr<UpdateDownload> owner,bool ok){
        if(!owner || owner->finishing_)return;
        if(!ok){owner->Finish(false,"download_storage_failed");return;}
        const auto& snapshot=owner->disk_->snapshot;
        if (snapshot.total && owner->schedule_.Restore(snapshot.total,snapshot.etag,snapshot.complete_offsets))
          owner->resumed_bytes_=owner->schedule_.completed_bytes();
        owner->disk_ready_ = true; owner->BeginTransfer();
      },weak_factory_.GetWeakPtr()));
  if (!posted) { Finish(false,"download_storage_failed"); return; }
  PublishProgress();
}
void UpdateDownload::ServersResolved(std::vector<std::string> addresses) {
  if (finishing_) return;
  sources_ = std::make_unique<update::SourcePolicy>(url_.spec(), addresses);
  if (trial_full_concurrency_ && base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII(
          "pen-update-connections-total") == "8") sources_->SetTotalLimit(8);
  probes_remaining_ = sources_->candidate_count();
  if (probes_remaining_<2) {
    sources_.reset(); servers_ready_=true; BeginTransfer(); return;
  }
  probe_deadline_.Start(FROM_HERE, base::Seconds(3), this, &UpdateDownload::FinishProbes);
  for (size_t index=0; index<sources_->candidate_count(); ++index) {
    net::HttpRequestHeaders headers; headers.SetHeader("Range", "bytes=0-0");
    const auto candidate = sources_->candidate(index);
    const auto id = network_->FetchFromServer(url_, candidate->ip,
        base::BindOnce(&UpdateDownload::ProbeComplete, weak_factory_.GetWeakPtr(), index),
        1, headers);
    if (id) probe_requests_.insert(id);
  }
}
void UpdateDownload::ProbeComplete(size_t index, ServiceResponse response) {
  if (finishing_ || !sources_ || !probes_remaining_) return;
  auto candidate = sources_->candidate(index);
  if (!candidate) return;
  update::EndpointEvidence evidence;
  evidence.ip=candidate->ip; evidence.url=url_.spec(); evidence.status=response.status;
  evidence.latency_us=response.headers_latency.is_positive() ?
      response.headers_latency.InMicroseconds() : -1;
  evidence.requested_one_byte_range=true;
  evidence.received_bytes=response.body ? response.body->size() : 0;
  if (response.headers) {
    evidence.etag=response.headers->GetNormalizedHeader("etag").value_or("");
    const auto encoding=response.headers->GetNormalizedHeader("content-encoding");
    evidence.identity_encoding=!encoding || base::EqualsCaseInsensitiveASCII(*encoding,"identity");
    int64_t first=0,last=0,total=0;
    const auto range=response.headers->GetNormalizedHeader("content-range");
    if (range && net::HttpUtil::ParseContentRangeHeaderFor206(*range,&first,&last,&total) &&
        first>=0 && last>=first && total>last) {
      evidence.has_content_range=true; evidence.range_first=first;
      evidence.range_last=last; evidence.total_bytes=total;
    } else if (auto length=response.headers->GetContentLength(); length && length->InBytes()>0) {
      evidence.total_bytes=static_cast<uint64_t>(length->InBytes());
    }
  }
  evidence.success=(response.net_error==net::OK && evidence.status==206 &&
      evidence.received_bytes==1) || (evidence.status==200 && evidence.latency_us>=0 &&
      (response.net_error==net::OK || response.net_error==net::ERR_INSUFFICIENT_RESOURCES));
  if (trial_full_concurrency_)
    LOG(WARNING) << "Pen update trial probe endpoint=" << index << " status=" << evidence.status
        << " net_error=" << response.net_error << " success=" << evidence.success
        << " bytes=" << evidence.received_bytes << " total=" << evidence.total_bytes
        << " latency_us=" << evidence.latency_us << " range=" << evidence.has_content_range;
  probe_evidence_[evidence.ip]=evidence;
  sources_->ObserveProbe(evidence);
  if (!--probes_remaining_) FinishProbes();
}
void UpdateDownload::FinishProbes() {
  if (finishing_ || servers_ready_ || !sources_) return;
  probe_deadline_.Stop();
  probes_remaining_ = 0;
  for (auto id : probe_requests_) network_->Cancel(id);
  probe_requests_.clear();
  sources_->FinishProbe();
  servers_ready_ = true;
  BeginTransfer();
}
void UpdateDownload::BeginTransfer() {
  if (finishing_ || transferring_ || !disk_ready_ || !servers_ready_) return;
  transferring_=true; started_=base::TimeTicks::Now();
  if (sources_) sources_->BeginPrimary(0);
  if (sources_ && trial_full_concurrency_) sources_->EnableSecondaryForTrial();
  ramp_.Start(FROM_HERE,base::Seconds(1),this,&UpdateDownload::Poll);
  progress_timer_.Start(FROM_HERE,base::Milliseconds(250),this,&UpdateDownload::PublishProgress);
  Poll();
}
void UpdateDownload::PrimaryProgress(uint64_t offset, uint64_t received) {
  if (!sources_ || finishing_) return;
  auto& previous = primary_progress_[offset];
  if (received>previous) {
    sources_->ObservePrimaryBytes(Elapsed()*1000,received-previous); previous=received;
  }
}
void UpdateDownload::Poll() {
  if(finishing_)return;
  if (Elapsed()<retry_not_before_ms_) return;
  if(schedule_.state()==update::DownloadState::kFailed) {Finish(false,"download_failed");return;}
  if(schedule_.state()==update::DownloadState::kReadyToVerify) {Finish(true,"");return;}
  if (Elapsed()>45*60*1000) { Finish(false,"download_timeout"); return; }
  if (sources_ && sources_->primary()) {
    if (!sources_->routing_limit()) { Finish(false,"download_route_unavailable"); return; }
    schedule_.SetConcurrencyLimit(sources_->routing_limit());
  }
  for(auto request:schedule_.Poll(trial_full_concurrency_ ? 23000+Elapsed() : Elapsed()))
    StartRequest(std::move(request));
}
void UpdateDownload::Throttled(uint64_t id,std::string retry_after) {
  base::TimeDelta delay=base::Seconds(2 << std::min<unsigned>(throttle_count_++,5));
  base::TimeDelta server_delay;
  if (!retry_after.empty() && net::HttpUtil::ParseRetryAfterHeader(
          retry_after,base::Time::Now(),&server_delay)) delay=std::max(delay,server_delay);
  if (delay>base::Minutes(5)) { Finish(false,"download_server_busy"); return; }
  retry_not_before_ms_=std::max(retry_not_before_ms_,Elapsed()+delay.InMilliseconds());
  throttled_requests_.insert(id);
  Complete(id,false,0);
}
void UpdateDownload::StartRequest(update::DownloadRequest request) {
  if (finishing_) return;
  net::HttpRequestHeaders headers;
  if(request.range) headers.SetHeader("Range","bytes="+base::NumberToString(request.offset)+"-"+
      base::NumberToString(request.offset+request.length-1));
  if(!request.if_range.empty()) headers.SetHeader("If-Range",request.if_range);
  std::string server;
  bool secondary=false;
  if (sources_) {
    size_t primary=0, secondary_count=0;
    for (const auto& [id,stream]:streams_) {
      if (stream->secondary()) ++secondary_count; else ++primary;
    }
    // Establish the schedule's live entity on primary before routing a fresh
    // probe to secondary. Secondary preflight intentionally requires an
    // initialized schedule; an unconditioned first response cannot satisfy it.
    auto selected=request.if_range.empty() ? sources_->primary() :
        sources_->SourceForNextRequest(streams_.size(),primary,secondary_count);
    if (selected) {
      server=selected->ip; secondary=selected->secondary;
    } else if (sources_->primary()) {
      Finish(false,"download_route_unavailable"); return;
    }
  }
  auto* factory=network_->FactoryForServer(server);
  if (!factory) { Finish(false,"download_network_changed"); return; }
  auto loader=network_->CreateLoader(url_,"GET",headers);
  if(!loader){Finish(false,"download_failed");return;}
  loader->SetTimeoutDuration(request.range ? base::Seconds(120) : base::Minutes(30));
  auto stream=std::make_unique<Stream>(weak_factory_.GetWeakPtr(),request,std::move(loader),server,secondary);
  auto* raw=stream.get();streams_[request.id]=std::move(stream);
  raw->Start(factory);
}
void UpdateDownload::Headers(uint64_t id,update::HeaderAction action,int status) {
  if (finishing_) return;
  if(action==update::HeaderAction::kReject) {
    disk_->invalid_identity=true; Finish(false,"download_changed");return;
  }
  if(action==update::HeaderAction::kRestartSingle) {
    if (sources_) sources_->UsePrimaryOnly();
    streams_.erase(id);single_=true;Poll();return;
  }
  single_=single_||status==200;
  auto disk=disk_;
  auto request=schedule_.request(id);
  const std::string etag=request && request->range ? schedule_.entity_tag() : std::string();
  // Same-size truncation preserves earlier chunks; this task precedes all body
  // writes on the single disk sequence. No network bytes are accepted first.
  const bool posted = io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce(
      [](std::shared_ptr<Disk> target,uint64_t size,std::string etag){return target->Resize(size,std::move(etag));},
      std::move(disk),schedule_.total_bytes(),etag),base::BindOnce(
      [](base::WeakPtr<UpdateDownload> owner,bool ok){
        if(owner && !ok)owner->Finish(false,"download_storage_failed");
      },weak_factory_.GetWeakPtr()));
  if (!posted) Finish(false,"download_storage_failed");
  PublishProgress();
}
void UpdateDownload::Checkpoint(uint64_t id,bool success,uint64_t bytes) {
  if (finishing_) return;
  auto request=schedule_.request(id);
  if (!success || !request || bytes!=request->length) { Complete(id,false,bytes); return; }
  const bool posted=io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce(
      [](std::shared_ptr<Disk> disk,uint64_t offset,uint64_t length) {
        return !disk->cancelled && !disk->stopped && disk->resume &&
            disk->resume->Checkpoint(offset,length);
      },disk_,request->offset,request->length),base::BindOnce(
      [](base::WeakPtr<UpdateDownload> owner,uint64_t id,uint64_t bytes,bool ok) {
        if (!owner || owner->finishing_) return;
        if (!ok) owner->Finish(false,"download_storage_failed");
        else owner->Complete(id,true,bytes);
      },weak_factory_.GetWeakPtr(),id,bytes));
  if (!posted) Finish(false,"download_storage_failed");
}
void UpdateDownload::Complete(uint64_t id,bool success,uint64_t bytes) {
  if(finishing_)return;
  auto stream=streams_.find(id);
  const bool throttled=throttled_requests_.erase(id)>0;
  if (!success && !throttled && sources_ && stream!=streams_.end()) {
    if (stream->second->secondary()) sources_->DisableSecondary();
    else {
      sources_->ResetBandwidth(Elapsed()*1000);
      if (!schedule_.entity_tag().empty() || !sources_->PromoteSecondaryBeforeEntity())
        sources_->PrimaryFailed();
    }
  }
  schedule_.OnNetworkComplete(id,success,bytes);
  // Stream retains network completion until every posted writer has replied.
  schedule_.OnWriterComplete(id,true);
  streams_.erase(id);Poll();PublishProgress();
}
void UpdateDownload::PublishProgress() {
  if(!progress_ || finishing_)return;
  if (sources_) sources_->ObservePrimaryBytes(Elapsed()*1000,0);
  DownloadProgress p;
  p.total=schedule_.total_bytes();p.received=schedule_.completed_bytes();
  p.resumed_bytes=resumed_bytes_;
  std::set<std::string> servers;
  for(const auto& [id,stream]:streams_) {
    p.received+=stream->received(); servers.insert(stream->server());
  }
  p.concurrent=static_cast<unsigned>(streams_.size());p.single_connection=single_;
  p.active_servers=static_cast<unsigned>(servers.size());
  p.comparing_servers=!servers_ready_;
  p.bytes_per_second=Elapsed()>0 ? static_cast<double>(p.received-resumed_bytes_)*1000/Elapsed() : 0;
  size_t primary_live=0,secondary_live=0;
  for (const auto& [id,stream]:streams_) {
    if (!stream->accepted_live()) continue;
    if (stream->secondary()) ++secondary_live; else ++primary_live;
  }
  peak_primary_transfers_=std::max(peak_primary_transfers_,primary_live);
  peak_secondary_transfers_=std::max(peak_secondary_transfers_,secondary_live);
  if (trial_full_concurrency_ && Elapsed()-last_trial_log_ms_>=2000) {
    last_trial_log_ms_=Elapsed();
    size_t primary=0,secondary=0;
    for (const auto& [id,stream]:streams_)
      if (stream->secondary()) ++secondary; else ++primary;
    LOG(WARNING) << "Pen update transport trial elapsed_ms=" << Elapsed()
        << " received=" << p.received << " total=" << p.total
        << " resumed=" << p.resumed_bytes << " primary_loaders=" << primary
        << " secondary_loaders=" << secondary << " servers=" << p.active_servers
        << " primary_live=" << primary_live << " secondary_live=" << secondary_live
        << " primary_peak=" << peak_primary_transfers_ << " secondary_peak=" << peak_secondary_transfers_
        << " bps=" << p.bytes_per_second;
  }
  progress_.Run(p);
}
void UpdateDownload::Finish(bool success,std::string reason) {
  if(finishing_)return;
  if (trial_full_concurrency_) {
    LOG(WARNING) << "Pen update trial completion success=" << success << " reason=" << reason;
    last_trial_log_ms_=-2000; PublishProgress();
  }
  finishing_=true;probe_deadline_.Stop();ramp_.Stop();progress_timer_.Stop();streams_.clear();
  if (!success) disk_->stopped=true;
  if (sources_) sources_->Cancel();
  for (auto id : probe_requests_) network_->Cancel(id);
  probe_requests_.clear(); network_->ReleaseUpdateServers();
  auto disk = disk_;
  auto completion = std::make_shared<CompletionCallback>(std::move(completed_));
  auto deliver = [disk, completion](bool wanted, std::string error, bool kept) {
    if (disk->delivered.exchange(true)) return;
    const bool cancelled = disk->cancelled;
    const bool ok = wanted && kept && !cancelled;
    disk->retained = ok;
    if (!disk->cleanup_ok) error = "download_cleanup_failed";
    else if (cancelled) error = "download_cancelled";
    else if (wanted && !kept) error = "download_storage_failed";
    if (*completion) std::move(*completion).Run(ok, std::move(error));
  };
  using Deliver = decltype(deliver);
  const bool posted = io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce(
      [](std::shared_ptr<Disk> disk,bool keep){return disk->Close(keep);},disk_,success),
      base::BindOnce([](scoped_refptr<base::SequencedTaskRunner> io, std::shared_ptr<Disk> disk,
                       Deliver deliver, bool success, std::string reason, bool kept) {
        // Cancel may arrive after fsync/close but before this browser reply.
        // Discard on IO and await that second fence before reporting cancel.
        if (disk->cancelled) {
          const bool discarded = io->PostTaskAndReplyWithResult(FROM_HERE,
              base::BindOnce([](std::shared_ptr<Disk> target) { return target->Close(false); }, disk),
              base::BindOnce([](Deliver reply, bool) { reply(false,"download_cancelled",false); }, deliver));
          if (!discarded) deliver(false,"download_storage_failed",false);
          return;
        }
        deliver(success, std::move(reason), kept);
      }, io_, disk, deliver, success, std::move(reason)));
  if (!posted) {
    disk->stopped=true;
    deliver(false,"download_storage_failed",false);
  }
}
void UpdateDownload::Cancel() {
  if(!disk_ || disk_->delivered)return;
  disk_->cancelled=true;disk_->stopped=true;
  if (finishing_) return;
  schedule_.Cancel();Finish(false,"download_cancelled");
}
}  // namespace pen
