// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Actual production Stream::Response/OnComplete and owner Complete/Poll/
// StartRequest/PrimaryProgress bodies are supplied by the fixture runner.
// Transport, header containers and completed disk writes are host boundaries.
#include "pen_update_model.h"
#include "pen_update_sources.h"

#include <cassert>
#include <charconv>
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <vector>
#include <strings.h>
#define CHECK assert
#define LOG(level) std::clog

constexpr char kUrl[] = "https://updates.example/chromium/1.2.3/browser.amr";
constexpr char kPrimary[] = "192.0.2.1";
constexpr char kSecondary[] = "192.0.2.2";
constexpr char kPayload[] = "ABCDEFGHIJKLMNOPQRST";
class GURL {
 public:
  std::string spec() const { return kUrl; }
};
namespace base {
struct TimeDelta {
  int64_t ms=0;
  int64_t InMilliseconds() const { return ms; }
  auto operator<=>(const TimeDelta&) const=default;
};
inline TimeDelta Seconds(int n) { return {n*1000}; }
inline TimeDelta Minutes(int n) { return Seconds(n*60); }
struct Time {static Time Now() {return {};}};
inline std::string NumberToString(uint64_t value) { return std::to_string(value); }
inline bool EqualsCaseInsensitiveASCII(const std::string& left, const std::string& right) {
  return !strcasecmp(left.c_str(), right.c_str());
}
struct OnceClosure {
  std::function<void()> callback;
  void Run() { auto run=std::move(callback); if(run)run(); }
};
}
namespace net {
struct ByteCount { int64_t count; int64_t InBytes() const { return count; } };
struct HttpRequestHeaders {
  std::map<std::string, std::string> fields;
  void SetHeader(std::string key, std::string value) { fields[std::move(key)] = std::move(value); }
};
struct ResponseHeaders {
  int code = 206;
  std::optional<int64_t> length = 4;
  std::map<std::string, std::string> fields;
  int response_code() const { return code; }
  std::optional<ByteCount> GetContentLength() const {
    return length ? std::optional<ByteCount>(ByteCount{*length}) : std::nullopt;
  }
  std::optional<std::string> GetNormalizedHeader(const std::string& key) const {
    auto it = fields.find(key);
    return it == fields.end() ? std::nullopt : std::optional(it->second);
  }
};
struct HttpUtil {
  static bool ParseRetryAfterHeader(std::string_view s,base::Time,base::TimeDelta* delay) {
    int n=0; auto result=std::from_chars(s.data(),s.data()+s.size(),n);
    if (result.ec!=std::errc() || result.ptr!=s.data()+s.size() || n<0) return false;
    *delay=base::Seconds(n); return true;
  }
  static bool ParseContentRangeHeaderFor206(std::string_view text, int64_t* first,
                                            int64_t* last, int64_t* total) {
    if (!text.starts_with("bytes ")) return false;
    text.remove_prefix(6);
    auto number = [&](int64_t* value, char separator) {
      auto result = std::from_chars(text.data(), text.data() + text.size(), *value);
      if (result.ec != std::errc()) return false;
      text.remove_prefix(result.ptr - text.data());
      if (!separator) return text.empty();
      if (text.empty() || text.front() != separator) return false;
      text.remove_prefix(1);
      return true;
    };
    return number(first, '-') && number(last, '/') && number(total, 0) &&
           *first >= 0 && *last >= *first && *total > *last;
  }
};
}
namespace network {
namespace mojom {
struct URLResponseHead { std::shared_ptr<net::ResponseHeaders> headers; };
struct URLLoaderFactory { std::string ip; };
}
struct SimpleURLLoader {
  net::HttpRequestHeaders headers;
  void SetTimeoutDuration(base::TimeDelta) {}
};
}
namespace pen {
class ServiceNetwork {
 public:
  network::mojom::URLLoaderFactory* FactoryForServer(const std::string& ip) {
    auto& factory = factories[ip]; factory.ip = ip; return &factory;
  }
  std::unique_ptr<network::SimpleURLLoader> CreateLoader(
      const GURL& url, const std::string& method, const net::HttpRequestHeaders& headers) {
    assert(url.spec() == kUrl && method == "GET");
    auto loader = std::make_unique<network::SimpleURLLoader>();
    loader->headers = headers; return loader;
  }
  std::map<std::string, network::mojom::URLLoaderFactory> factories;
};
class UpdateDownload {
 public:
  class Stream;
  explicit UpdateDownload(ServiceNetwork* network) : network_(network), weak_factory_{this} {}
  ~UpdateDownload();
  void StartRequest(update::DownloadRequest);
  void Complete(uint64_t, bool, uint64_t);
  void Checkpoint(uint64_t id,bool ok,uint64_t bytes) { Complete(id,ok,bytes); }
  void Throttled(uint64_t,std::string);
  void Poll();
  void PrimaryProgress(uint64_t, uint64_t);
  int64_t Elapsed() const { return now_ms_; }
  // Completed disk-IO boundary: production Headers schedules resize only.
  void Headers(uint64_t, update::HeaderAction action, int) {
    assert(action == update::HeaderAction::kAccept);
    ++accepted_headers_;
  }
  void PublishProgress() { ++progress_calls_; }
  void Finish(bool ok, std::string reason) {
    finishing_ = true; succeeded_ = ok; reason_ = std::move(reason);
  }
  ServiceNetwork* network_;
  update::DownloadSchedule schedule_{4, 100, 2};
  std::map<uint64_t, std::unique_ptr<Stream>> streams_;
  std::unique_ptr<update::SourcePolicy> sources_;
  std::map<std::string, update::EndpointEvidence> probe_evidence_;
  std::map<uint64_t, uint64_t> primary_progress_;
  std::set<uint64_t> throttled_requests_;
  int64_t retry_not_before_ms_=0;
  unsigned throttle_count_=0;
  bool trial_full_concurrency_=false;
  struct WeakFactory {
    UpdateDownload* owner;
    UpdateDownload* GetWeakPtr() { return owner; }
  } weak_factory_;
  GURL url_;
  int64_t now_ms_ = 0;
  bool finishing_ = false, succeeded_ = false;
  std::string reason_;
  int accepted_headers_ = 0, progress_calls_ = 0;
  std::string written_ = std::string(20, '?');
};
class UpdateDownload::Stream {
 public:
  Stream(UpdateDownload* owner, update::DownloadRequest request,
         std::unique_ptr<network::SimpleURLLoader> loader, std::string server, bool secondary)
      : owner_(owner), request_(std::move(request)), loader_(std::move(loader)),
        server_(std::move(server)), secondary_(secondary) {}
  void Start(network::mojom::URLLoaderFactory* factory) { assert(factory->ip == server_); }
  PRODUCTION_RESPONSE
  PRODUCTION_ON_COMPLETE
  PRODUCTION_WRITE_COMPLETE
  PRODUCTION_COMPLETE_AFTER_WRITES
  const std::string& server() const { return server_; }
  bool secondary() const { return secondary_; }
  // Synchronous stand-in for a successful, fully drained Disk::Write callback.
  void Write(size_t count) {
    assert(accepted_ && received_ + count <= limit_);
    owner_->written_.replace(request_.offset + received_, count,
        std::string(kPayload).substr(request_.offset + received_, count));
    received_ += count;
    if (!secondary_) owner_->PrimaryProgress(request_.offset, received_);
  }
  void QueueWrite(size_t count) {
    assert(accepted_ && pending_writes_==0 && received_+count<=limit_);
    pending_writes_++;
    queued_offset_=request_.offset+received_; queued_bytes_=count;
    received_+=count;
  }
  void Drain(bool ok, bool* resumed) {
    if(ok)owner_->written_.replace(queued_offset_, queued_bytes_,
        std::string(kPayload).substr(queued_offset_,queued_bytes_));
    WriteComplete(base::OnceClosure{[resumed] {*resumed=true;}},ok);
  }
  UpdateDownload* owner_;
  update::DownloadRequest request_;
  std::unique_ptr<network::SimpleURLLoader> loader_;
  const std::string server_;
  const bool secondary_;
  bool accepted_ = false;
  bool network_complete_ = false, network_success_ = false;
  bool checkpoint_queued_=false;
  size_t pending_writes_ = 0;
  uint64_t queued_offset_ = 0, queued_bytes_ = 0;
  uint64_t limit_ = 0, received_ = 0;
};
UpdateDownload::~UpdateDownload() = default;
PRODUCTION_COMPLETE
PRODUCTION_THROTTLED
PRODUCTION_POLL
PRODUCTION_START_REQUEST
PRODUCTION_PRIMARY_PROGRESS
}  // namespace pen

namespace {
pen::update::EndpointEvidence Probe(std::string ip, int64_t latency) {
  pen::update::EndpointEvidence e;
  e.ip = std::move(ip); e.url = kUrl; e.latency_us = latency;
  e.status = 206; e.etag = "\"stable\""; e.total_bytes = 20;
  e.success = true; e.requested_one_byte_range = true;
  e.has_content_range = true; e.received_bytes = 1;
  return e;
}
network::mojom::URLResponseHead Headers(const pen::update::DownloadRequest& request) {
  auto headers = std::make_shared<net::ResponseHeaders>();
  headers->length = request.length;
  headers->fields = {{"etag", "\"stable\""}, {"content-range", "bytes " +
      std::to_string(request.offset) + "-" + std::to_string(request.offset + request.length - 1) + "/20"}};
  return {headers};
}
void EnableSources(pen::UpdateDownload& owner) {
  owner.sources_ = std::make_unique<pen::update::SourcePolicy>(kUrl,
      std::vector<std::string>{kPrimary, kSecondary});
  for (auto e : {Probe(kPrimary, 100), Probe(kSecondary, 200)}) {
    owner.probe_evidence_[e.ip] = e;
    assert(owner.sources_->ObserveProbe(e));
  }
  assert(owner.sources_->FinishProbe());
  owner.sources_->BeginPrimary(0);
}
void AcceptAndComplete(pen::UpdateDownload& owner, uint64_t id) {
  auto* stream = owner.streams_.at(id).get();
  if (!stream->accepted_) stream->Response(GURL(), Headers(stream->request_));
  assert(stream->accepted_);
  stream->Write(stream->request_.length - stream->received_);
  stream->OnComplete(true);
}
void FailureCase(int fault) {
  pen::ServiceNetwork network;
  pen::UpdateDownload owner(&network);
  EnableSources(owner);
  owner.Poll();
  auto initial = owner.streams_.begin()->first;
  AcceptAndComplete(owner, initial);  // Actual Complete immediately polls next primary.
  assert(owner.schedule_.completed_bytes() == 4 && owner.streams_.size() == 1);
  auto* live_primary = owner.streams_.begin()->second.get();
  live_primary->Response(GURL(), Headers(live_primary->request_));
  owner.now_ms_ = 3000; live_primary->Write(1);
  owner.now_ms_ = 6000; live_primary->Write(1);
  assert(owner.sources_->secondary_enabled());
  owner.Poll();
  assert(owner.streams_.size() == 4);
  uint64_t rejected = 0;
  std::vector<uint64_t> others;
  for (const auto& [id, stream] : owner.streams_) {
    if (stream->secondary() && !rejected) rejected = id;
    else others.push_back(id);
  }
  assert(rejected && others.size() == 3);
  auto* bad_stream = owner.streams_.at(rejected).get();
  uint64_t offset = bad_stream->request_.offset;
  auto bad = Headers(bad_stream->request_);
  if (fault == 0) bad.headers->code = 404;
  if (fault == 1) bad.headers->fields["etag"] = "\"changed\"";
  if (fault == 2) bad.headers->fields["etag"] = "W/\"stable\"";
  if (fault == 3) bad.headers->fields["content-range"] = "bytes 8-11/21";
  if (fault == 4) bad.headers->fields["content-encoding"] = "gzip";
  if (fault == 5) bad.headers->length = 3;
  if (fault == 6) bad.headers->code = 200;
  if (fault == 8) bad.headers.reset();
  bad_stream->Response(GURL(), bad);
  if (fault == 7) {  // Valid headers, then a short network/body failure.
    assert(bad_stream->accepted_); bad_stream->Write(2); bad_stream->OnComplete(false);
  }
  assert(!owner.finishing_ && owner.reason_.empty());
  assert(owner.schedule_.state() == pen::update::DownloadState::kRunning);
  assert(owner.schedule_.completed_bytes() == 4 && owner.streams_.size() == 4);
  assert(!owner.streams_.contains(rejected) && !owner.sources_->secondary_eligible());
  uint64_t retry = 0;
  for (const auto& [id, stream] : owner.streams_) {
    if (stream->request_.offset == offset) {
      retry = id;
      assert(id != rejected && !stream->secondary() && stream->server() == kPrimary);
    }
  }
  assert(retry);
  // Real Complete/StartRequest left all other attempts intact, including an
  // already-routed secondary whose valid response must still be accepted.
  for (auto id : others) {
    assert(owner.streams_.contains(id));
    assert(owner.schedule_.chunk_state(id) == pen::update::ChunkState::kNetwork);
    AcceptAndComplete(owner, id);
  }
  assert(!owner.finishing_);
  AcceptAndComplete(owner, retry);
  assert(owner.finishing_ && owner.succeeded_ && owner.reason_.empty());
  assert(owner.schedule_.state() == pen::update::DownloadState::kReadyToVerify);
  assert(owner.written_ == kPayload && owner.streams_.empty());
}
void PrimaryRetrySamples() {
  pen::ServiceNetwork network;
  pen::UpdateDownload owner(&network);
  EnableSources(owner); owner.Poll();
  AcceptAndComplete(owner, owner.streams_.begin()->first);
  auto* live = owner.streams_.begin()->second.get();
  auto old_id = live->request_.id;
  auto offset = live->request_.offset;
  live->Response(GURL(), Headers(live->request_));
  owner.now_ms_ = 3000; live->Write(1);
  owner.now_ms_ = 6000; live->Write(1);
  assert(owner.sources_->secondary_enabled());
  live->OnComplete(false);  // Actual owner Complete resets the bandwidth window.
  assert(!owner.finishing_ && owner.sources_->secondary_enabled());
  assert(owner.sources_->consecutive_low_samples() == 0);
  pen::UpdateDownload::Stream* retry=nullptr;
  for (const auto& [id,stream]:owner.streams_)
    if (stream->request_.offset==offset) retry=stream.get();
  assert(retry);
  assert(retry->request_.id != old_id && retry->request_.offset == offset);
  assert(retry->secondary() && retry->server() == kSecondary);
  retry->Response(GURL(), Headers(retry->request_)); retry->Write(2);
  owner.now_ms_ = 9000;
  owner.sources_->ObservePrimaryBytes(9000000, 0);
  assert(owner.sources_->consecutive_low_samples() == 0);  // Repeated offsets not counted.
  assert(owner.primary_progress_.at(offset) == 2);
  retry->Write(2);
  owner.now_ms_ = 12000;
  owner.sources_->ObservePrimaryBytes(12000000, 0);
  assert(owner.sources_->consecutive_low_samples() == 0);
  assert(owner.primary_progress_.at(offset) == 2);
}
void DelayedWriter(bool network_success, bool writer_success) {
  pen::ServiceNetwork network;
  pen::UpdateDownload owner(&network);
  owner.Poll();
  auto old=owner.streams_.begin()->first;
  auto* stream=owner.streams_.at(old).get();
  auto headers=Headers(stream->request_);
  headers.headers->fields["content-encoding"]="Identity";
  stream->Response(GURL(),headers);
  stream->QueueWrite(4);
  stream->OnComplete(network_success);
  assert(owner.streams_.contains(old));
  assert(owner.schedule_.completed_bytes()==0);
  assert(owner.schedule_.chunk_state(old)==pen::update::ChunkState::kNetwork);
  assert(owner.written_==std::string(20,'?'));
  bool resumed=false;
  stream->Drain(writer_success,&resumed);
  assert(!resumed);  // The network is terminal: never resume its retired pipe.
  if(!writer_success) {
    assert(owner.finishing_ && !owner.succeeded_ && owner.reason_=="download_storage_failed");
    return;
  }
  assert(!owner.streams_.contains(old));
  assert(owner.schedule_.completed_bytes()==(network_success?4:0));
  assert(owner.streams_.size()==1);
  assert(owner.streams_.begin()->second->request_.offset==(network_success?4:0));
}
void TerminalBatchCannotStartMoreRequests() {
  pen::ServiceNetwork network;
  pen::UpdateDownload owner(&network);
  owner.Finish(false,"cancelled");
  owner.StartRequest(pen::update::DownloadRequest{1,0,4,true,{}});
  assert(owner.streams_.empty() && network.factories.empty());
}
void ActualRamp() {
  pen::ServiceNetwork network;
  pen::UpdateDownload owner(&network);
  owner.Poll();
  auto* first=owner.streams_.begin()->second.get();
  auto response=Headers(first->request_);
  response.headers->fields["content-range"]="bytes 0-3/100";
  first->Response(GURL(),response);
  for(int second=0;second<=7;++second) {
    owner.now_ms_=second*1000;
    owner.Poll();
    assert(owner.streams_.size()==static_cast<size_t>(second+1));
    for(const auto& [id,stream]:owner.streams_) {
      const auto& headers=stream->loader_->headers.fields;
      assert(headers.at("Range")=="bytes="+std::to_string(stream->request_.offset)+"-"+
          std::to_string(stream->request_.offset+stream->request_.length-1));
      if(stream->request_.offset)assert(headers.at("If-Range")=="\"stable\"");
    }
  }
  owner.now_ms_=60000;owner.Poll();assert(owner.streams_.size()==8);
}
void ThrottleBackoff() {
  pen::ServiceNetwork network; pen::UpdateDownload owner(&network);
  owner.Poll(); auto id=owner.streams_.begin()->first;
  auto response=Headers(owner.streams_.begin()->second->request_);
  response.headers->code=429; response.headers->fields["retry-after"]="5";
  owner.streams_.begin()->second->Response(GURL(),response);
  assert(!owner.finishing_ && owner.streams_.empty());
  owner.now_ms_=4999; owner.Poll(); assert(owner.streams_.empty());
  owner.now_ms_=5000; owner.Poll(); assert(owner.streams_.size()==1);
  assert(owner.streams_.begin()->first!=id);
  response.headers->fields["retry-after"]="1000";
  owner.streams_.begin()->second->Response(GURL(),response);
  assert(owner.finishing_ && owner.reason_=="download_server_busy");
}
void DualCapsAndRefill(bool trial,size_t limit) {
  pen::ServiceNetwork network;pen::UpdateDownload owner(&network);
  owner.sources_=std::make_unique<pen::update::SourcePolicy>(kUrl,std::vector<std::string>{kPrimary,kSecondary});
  for(auto e:{Probe(kPrimary,100),Probe(kSecondary,200)}) {
    e.total_bytes=100;owner.probe_evidence_[e.ip]=e;assert(owner.sources_->ObserveProbe(e));
  }
  assert(owner.sources_->FinishProbe());owner.sources_->BeginPrimary(0);
  owner.sources_->SetTotalLimit(limit);owner.trial_full_concurrency_=trial;
  if(trial)assert(owner.sources_->EnableSecondaryForTrial());
  owner.Poll();const auto first=owner.streams_.begin()->first;
  auto response=Headers(owner.streams_.begin()->second->request_);
  response.headers->fields["content-range"]="bytes 0-3/100";
  owner.streams_.begin()->second->Response(GURL(),response);
  for(int second=0;second<=12;++second) {
    owner.now_ms_=second*1000;
    if(second==3||second==6)owner.sources_->ObservePrimaryBytes(second*1000000,1);
    owner.Poll();size_t primary=0,secondary=0;
    for(const auto& [id,stream]:owner.streams_)if(stream->secondary())++secondary;else++primary;
    assert(primary<=8 && secondary<=8 && primary+secondary<=limit);
  }
  assert(owner.streams_.size()==limit);
  const auto sequence=network.factories.size();owner.Poll();
  assert(network.factories.size()==sequence); // A full pool cannot dispatch more.
  owner.Complete(first,true,4);
  assert(!owner.streams_.contains(first)&&owner.streams_.size()==limit);
}
void ForcedDualInitialEntity() {
  pen::ServiceNetwork network; pen::UpdateDownload owner(&network);
  EnableSources(owner);owner.trial_full_concurrency_=true;
  assert(owner.sources_->EnableSecondaryForTrial());owner.Poll();
  assert(owner.streams_.size()==1);
  auto* first=owner.streams_.begin()->second.get();
  assert(!first->secondary() && first->server()==kPrimary);
  first->Response(GURL(),Headers(first->request_));
  owner.Poll();
  std::vector<uint64_t> secondary;
  for (const auto& [id,stream]:owner.streams_) if (stream->secondary()) secondary.push_back(id);
  assert(secondary.size()==2 && owner.sources_->secondary_enabled());
  auto* rejected=owner.streams_.at(secondary[0]).get();
  auto invalid=Headers(rejected->request_);invalid.headers->fields["etag"]="\"wrong\"";
  rejected->Response(GURL(),invalid);
  assert(!owner.sources_->secondary_enabled() && !owner.finishing_);
  auto* retained=owner.streams_.at(secondary[1]).get();
  retained->Response(GURL(),Headers(retained->request_));
  assert(retained->accepted_ && retained->secondary() && !owner.finishing_);
}
void InitialNetworkFailureUsesValidatedBackup() {
  pen::ServiceNetwork network;pen::UpdateDownload owner(&network);
  EnableSources(owner);owner.Poll();
  auto* first=owner.streams_.begin()->second.get();assert(first->server()==kPrimary);
  first->OnComplete(false);  // No headers/body, not a changed entity.
  assert(!owner.finishing_ && owner.streams_.size()==1);
  auto* next=owner.streams_.begin()->second.get();
  assert(next->server()==kSecondary && !next->secondary());
  next->Response(GURL(),Headers(next->request_));assert(next->accepted_);
}
}
int main() {
  for (int fault = 0; fault < 9; ++fault) FailureCase(fault);
  PrimaryRetrySamples();
  DelayedWriter(true,true);
  DelayedWriter(false,true);
  DelayedWriter(false,false);
  TerminalBatchCannotStartMoreRequests();
  ActualRamp();
  DualCapsAndRefill(false,12);DualCapsAndRefill(true,12);DualCapsAndRefill(true,8);
  ThrottleBackoff();
  ForcedDualInitialEntity();
  InitialNetworkFailureUsesValidatedBackup();
  // No successful endpoint probe means normal hostname-DNS transfer, not a
  // route-unavailable failure. A partial-200 probe need not be manufactured.
  pen::ServiceNetwork network;
  pen::UpdateDownload dns(&network);
  dns.sources_ = std::make_unique<pen::update::SourcePolicy>(kUrl, std::vector<std::string>{});
  assert(!dns.sources_->FinishProbe());
  dns.Poll();
  auto* stream = dns.streams_.begin()->second.get();
  assert(stream->server().empty() && !stream->secondary());
  auto headers = Headers(stream->request_);
  headers.headers->code = 200; headers.headers->length = 20;
  headers.headers->fields.erase("content-range");
  stream->Response(GURL(), headers);
  assert(stream->accepted_ && dns.schedule_.concurrency(7000) == 1);
  stream->Write(20); stream->OnComplete(true);
  assert(dns.finishing_ && dns.succeeded_ && dns.written_ == kPayload);
  std::cout << "Production download handlers: secondary rejection/body failure -> primary retry; unrelated primary/secondary chunks continue; normal DNS fallback passed\n";
}
