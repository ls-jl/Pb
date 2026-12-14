// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// UpdateController::ToggleTestChannel, UpdateController::RequestLauncherDiagnostics
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_update_controller.h"
#include "pen_browser/pen_update_catalog_parser.h"
#include "pen_browser/pen_service_network.h"
#include "pen_browser/pen_diagnostics.h"
#include "pen_browser/pen-launch-ui.h"
#include <fcntl.h>
#include <cerrno>
#include <sys/stat.h>
#include <unistd.h>
#include <algorithm>
#include <cmath>
#include "base/files/file_util.h"
#include "base/containers/span.h"
#include "base/command_line.h"
#include "base/files/scoped_file.h"
#include "base/functional/bind.h"
#include "base/json/json_reader.h"
#include "base/json/json_writer.h"
#include "base/rand_util.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/string_util.h"
#include "base/task/single_thread_task_runner.h"
#include "net/base/net_errors.h"
#include "net/http/http_util.h"
#include "crypto/hash.h"
#include "base/uuid.h"

namespace pen {
namespace {
constexpr char kStableRoot[] = "https://cdn.ls-jl.cn/chromium/";
constexpr char kTestRoot[] = "https://cdn.ls-jl.cn/chromium-test/";
constexpr size_t kCatalogBytes = 1024 * 1024;
constexpr size_t kNoteBytes = 8192;
bool Success(const ServiceResponse& response) {
  return response.net_error == net::OK && response.status == 200 && response.body;
}
base::ScopedFD OpenDirectory(const base::FilePath& path) {
  if (!path.IsAbsolute() || path.ReferencesParent()) return {};
  base::ScopedFD directory(open("/", O_RDONLY|O_DIRECTORY|O_CLOEXEC));
  for (const auto& component : path.GetComponents()) {
    if (component == "/" || component.empty()) continue;
    directory.reset(openat(directory.get(), component.c_str(),
        O_RDONLY|O_DIRECTORY|O_CLOEXEC|O_NOFOLLOW));
    if (!directory.is_valid()) return {};
  }
  struct stat info{};
  if (fstat(directory.get(), &info) || info.st_uid != geteuid() ||
      (info.st_mode & 0777) != 0700) return {};
  return directory;
}
bool PrivateChild(const base::FilePath& parent, const std::string& name) {
  auto directory = OpenDirectory(parent);
  if (!directory.is_valid() || name.empty() || name.find('/') != std::string::npos) return false;
  if (mkdirat(directory.get(), name.c_str(), 0700) && errno != EEXIST) return false;
  return OpenDirectory(parent.AppendASCII(name)).is_valid();
}
std::optional<std::string> ReadRegular(const base::FilePath& path, size_t limit,
    bool secret = false) {
  base::ScopedFD file(open(path.value().c_str(), O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK));
  struct stat info{};
  if (!file.is_valid() || fstat(file.get(), &info) || !S_ISREG(info.st_mode) ||
      info.st_uid != geteuid() || info.st_nlink != 1 || info.st_size < 0 ||
      static_cast<uint64_t>(info.st_size) > limit || (info.st_mode & 0022) ||
      (secret && (info.st_mode & 0777) != 0600)) return std::nullopt;
  std::string text(static_cast<size_t>(info.st_size), '\0');
  size_t offset = 0;
  while (offset < text.size()) {
    const auto remaining = base::span(text).subspan(offset);
    ssize_t count = read(file.get(), remaining.data(), remaining.size());
    if (count < 0 && errno == EINTR) continue;
    if (count <= 0) return std::nullopt;
    offset += count;
  }
  return text;
}
bool WriteUpdateState(const base::FilePath& root,const char* target,std::string_view value) {
  auto directory = OpenDirectory(root);
  if (!directory.is_valid()) return false;
  const std::string name = std::string(target)+"."+base::HexEncodeLower(base::RandBytesAsVector(8));
  base::ScopedFD file(openat(directory.get(), name.c_str(),
      O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC, 0600));
  if (!file.is_valid()) return false;
  bool ok = true;
  for (size_t offset = 0; offset < value.size();) {
    const auto remaining = value.substr(offset);
    const ssize_t count = write(file.get(), remaining.data(), remaining.size());
    if (count < 0 && errno == EINTR) continue;
    if (count <= 0) { ok = false; break; }
    offset += static_cast<size_t>(count);
  }
  if (ok) ok = !fsync(file.get());
  if (ok) ok = !renameat(directory.get(),name.c_str(),directory.get(),target) && !fsync(directory.get());
  unlinkat(directory.get(), name.c_str(), 0);
  return ok;
}

bool IsLowerHex(std::string_view value,size_t length) {
  return value.size()==length && value.find_first_not_of("0123456789abcdef")==value.npos;
}

bool RetainVerifiedReceipt(const base::FilePath& path,const update::ArchiveResult& archive,
    const std::string& current,const std::string& session,const std::string& generation,
    bool test_channel,const std::atomic_bool& cancelled) {
  unsigned epoch = 0;
  const auto version = update::Version::Parse(current);
  if (cancelled.load() || !version || archive.target_version <= *version ||
      archive.app_id != update::kUpdateAppId || !IsLowerHex(session,32) ||
      !base::StringToUint(generation,&epoch) || !epoch || base::NumberToString(epoch)!=generation ||
      !IsLowerHex(archive.archive_sha256,64) || !IsLowerHex(archive.launch_contract_sha256,64) ||
      !archive.archive_size || path.BaseName().value() != "candidate.amr") return false;
  const auto parent = path.DirName();
  auto dir = OpenDirectory(parent);
  base::ScopedFD package(dir.is_valid() ?
      openat(dir.get(),"candidate.amr",O_RDONLY|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK) : -1);
  struct stat st{};
  if (!package.is_valid() || fstat(package.get(),&st) || !S_ISREG(st.st_mode) ||
      st.st_uid != geteuid() || (st.st_mode & 0777)!=0600 || st.st_nlink!=1 ||
      st.st_size<=0 || static_cast<uint64_t>(st.st_size)!=archive.archive_size) return false;

  // Download evidence only. The launcher must not treat this record as a
  // teardown receipt, an install capability, or permission to replay an update.
  base::DictValue receipt;
  receipt.Set("kind","pen-update-verified-v1");
  receipt.Set("stage","verified");
  receipt.Set("id",base::HexEncodeLower(base::RandBytesAsVector(16)));
  receipt.Set("session",session);
  receipt.Set("generation",generation);
  receipt.Set("channel",test_channel ? "test" : "stable");
  receipt.Set("appId",archive.app_id);
  receipt.Set("current",current);
  receipt.Set("target",archive.target_version.ToString());
  receipt.Set("bytes",base::NumberToString(archive.archive_size));
  receipt.Set("sha256",archive.archive_sha256);
  receipt.Set("launchContractSha256",archive.launch_contract_sha256);
  const auto bytes = base::WriteJson(receipt);
  return bytes && !cancelled.load() && WriteUpdateState(parent,"verified.v1.json",*bytes);
}
const char* IssueReason(update::ServerIssueKind kind) {
  switch (kind) {
    case update::ServerIssueKind::kMultipleArchives: return "multiple_amr";
    case update::ServerIssueKind::kMissingReleaseNote: return "release_note_missing";
    case update::ServerIssueKind::kEmptyReleaseNote: return "release_note_empty";
    case update::ServerIssueKind::kFailedReleaseNote: return "release_note_failed";
    default: return "manifest_invalid";
  }
}
}  // namespace

struct UpdateController::Storage {
  base::FilePath workdir;
  base::FilePath assets;
  base::FilePath root;
  std::unique_ptr<DiagnosticsQueue> queue_;
  std::string launcher_request;
  DiagnosticsQueue* Queue() {
    if (queue_) return queue_.get();
    auto candidate = std::make_unique<DiagnosticsQueue>();
    if (!candidate->Open(workdir.AppendASCII("diagnostics"))) return nullptr;
    queue_ = std::move(candidate);
    return queue_.get();
  }
  struct Initial { bool ok = false; std::string version; base::Time checked; bool test_channel=false; bool install_available=false; };
  std::pair<bool,std::string> InstallCapability() {
    const auto session=base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("pen-session");
    if (!IsLowerHex(session,32)) return {false,"update_install_unavailable"};
    const auto note=ReadRegular(workdir.AppendASCII("update-bridge-capability"),128,true).value_or("");
    if (note==session+"\nfalcon-v1\n") return {true,{}};
    if (note==session+"\nunavailable\npackage_api_unavailable\n")
      return {false,"update_install_api_unavailable"};
    if (note==session+"\nunavailable\npackage_manager_unavailable\n")
      return {false,"update_install_manager_unavailable"};
    if (note==session+"\nunavailable\nverifier_unavailable\n")
      return {false,"update_install_verifier_unavailable"};
    if (note==session+"\nunavailable\ncontext_invalid\n")
      return {false,"update_install_context_invalid"};
    return {false,"update_install_pending"};
  }
  Initial Initialize() {
    Initial result;
    if (!OpenDirectory(workdir).is_valid() || !PrivateChild(workdir, "updates")) return result;
    root = workdir.AppendASCII("updates");
    const auto metadata = ReadRegular(assets.AppendASCII("browser-app.json"), 4096);
    auto app = metadata ? base::JSONReader::ReadDict(*metadata, base::JSON_PARSE_RFC) : std::nullopt;
    const auto* appid = app ? app->FindString("appid") : nullptr;
    const auto* version = app ? app->FindString("version") : nullptr;
    if (!appid || *appid != update::kUpdateAppId || !version || !update::Version::Parse(*version)) return result;
    result.version = *version;
    const auto session = base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("pen-session");
    result.install_available = IsLowerHex(session,32) &&
        ReadRegular(workdir.AppendASCII("update-bridge-capability"),128,true).value_or("") == session+"\nfalcon-v1\n";
    result.test_channel=ReadRegular(root.AppendASCII("channel"),8,true).value_or("")=="test";
    if (auto value = ReadRegular(root.AppendASCII(result.test_channel?"last-check-test":"last-check"),64,true)) {
      double seconds = 0;
      if (base::StringToDouble(*value, &seconds) && std::isfinite(seconds) && seconds > 0 &&
          seconds <= base::Time::Now().InSecondsFSinceUnixEpoch() + 86400)
        result.checked = base::Time::FromSecondsSinceUnixEpoch(seconds);
    }
    result.ok = true;
    return result;
  }
  std::string Bearer() {
    const auto raw = ReadRegular(assets.AppendASCII("browser-log-upload.json"), 8192, true);
    auto config = raw ? base::JSONReader::ReadDict(*raw, base::JSON_PARSE_RFC) : std::nullopt;
    const auto* endpoint = config ? config->FindString("endpoint") : nullptr;
    const auto* token = config ? config->FindString("token") : nullptr;
    if (!endpoint || *endpoint != "https://cdn.ls-jl.cn/api/logs" || !token ||
        token->size() < 32 || token->size() > 4096 ||
        token->find_first_not_of("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._~+/-=") != std::string::npos)
      return {};
    return *token;
  }
  DiagnosticsStatus Status() {
    DiagnosticsStatus status;
    auto* queue = Queue();
    DiagnosticsConsent consent;
    std::vector<PendingDiagnostics> pending;
    status.loaded = queue && queue->GetConsent(&consent) && queue->List(base::Time::Now(), &pending);
    status.enabled = status.loaded && consent.enabled;
    status.upload_configured = !Bearer().empty();
    status.pending = pending.size();
    for (const auto& item : pending) {
      status.last_http_status = std::max(status.last_http_status, item.last_http_status);
      status.attempts = std::max(status.attempts, item.attempts);
    }
    const auto session=base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("pen-session");
    const auto raw=ReadRegular(workdir.AppendASCII("launcher-diagnostics-status"),4096,true);
    if(IsLowerHex(session,32) && raw && raw->starts_with(session+"\n")) {
      const auto host=base::JSONReader::ReadDict(raw->substr(33),base::JSON_PARSE_RFC);
      const auto* choice=host?host->FindString("consent"):nullptr;
      if(choice && (*choice=="unset" || *choice=="on" || *choice=="off")) {
        status.launcher_loaded=true;
        status.enabled=*choice=="on";
        status.upload_configured=host->FindBool("uploadConfigured").value_or(false);
        status.log_storage_error=host->FindBool("logStorageError").value_or(true);
        status.consent_storage_error=host->FindBool("consentStorageError").value_or(true);
        status.cleanup_pending=host->FindBool("cleanupPending").value_or(false);
        status.log_bytes=static_cast<uint64_t>(std::clamp(host->FindInt("logBytes").value_or(0),0,2*1024*1024));
        const auto* manual=host->FindString("manualStatus");
        const auto* launch=host->FindString("status");
        if(manual && manual->size()<=128 && manual->find_first_not_of("0123456789abcdefghijklmnopqrstuvwxyz:")==manual->npos)
          status.manual_status=*manual;
        if(launch && launch->size()<=64 && launch->find_first_not_of("0123456789abcdefghijklmnopqrstuvwxyz:")==launch->npos)
          status.launch_status=*launch;
        const auto* acknowledged=host->FindString("request");
        if(acknowledged && *acknowledged==launcher_request)launcher_request.clear();
        status.busy=!launcher_request.empty();
      }
    }
    return status;
  }
  bool RequestLauncher(const std::string& action) {
    const auto session=base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("pen-session");
    if(!IsLowerHex(session,32) || !launch_ui::Action(action) || !launcher_request.empty())return false;
    const auto id=base::HexEncodeLower(base::RandBytesAsVector(16));
    if(!WriteUpdateState(workdir,"launcher-diagnostics-request",launch_ui::Encode({session,id,action})))return false;
    launcher_request=id;return true;
  }
  struct Upload { std::string id; std::string gzip; std::string bearer; base::Time retry; bool device = false; };
  Upload NextReport(bool allow_device, bool allow_server, bool guest,
                    const std::optional<std::string>& manual) {
    Upload result;
    const auto token = Bearer();
    if (token.empty()) return result;
    auto* queue = Queue();
    if (!queue) return result;
    std::vector<PendingDiagnostics> pending;
    const auto now = base::Time::Now();
    if (!queue->List(now, &pending)) return result;
    for (const auto& item : pending) {
      if (!item.automatic_retry) continue;
      if (item.kind == "device") {
        if (!allow_device || (guest && !item.guest_ephemeral) ||
            (manual && !manual->empty() && item.event_id != *manual)) continue;
      } else if (!allow_server || manual) continue;
      if (item.retry_after > now) {
        if (result.retry.is_null() || item.retry_after < result.retry) result.retry = item.retry_after;
        continue;
      }
      if (!queue->ReadGzip(item.event_id, now, &result.gzip)) continue;
      result.id = item.event_id; result.bearer = token; result.device = item.kind == "device";
      break;
    }
    return result;
  }
  DiagnosticsEnqueueResult Collect(DiagnosticsInputs inputs, DeviceReportOptions options,
      std::shared_ptr<std::atomic<uint64_t>> generation, uint64_t expected, std::string* id) {
    auto* queue = Queue();
    DiagnosticsConsent consent;
    if (!queue || !queue->GetConsent(&consent)) return DiagnosticsEnqueueResult::kStorageError;
    if (generation->load() != expected) return DiagnosticsEnqueueResult::kConsentChanged;
    if (options.trigger == DeviceReportTrigger::kAutomatic) {
      if (options.guest) return DiagnosticsEnqueueResult::kGuestAutomaticDenied;
      if (!consent.enabled) return DiagnosticsEnqueueResult::kConsentRequired;
      if (!ReadPreviousFailure(inputs.log_directory, &options.previous_receipt))
        return DiagnosticsEnqueueResult::kInvalid;
      inputs.previous_run_only = true;
    }
    if (auto metadata = ReadRegular(assets.AppendASCII("browser-app.json"), 4096)) {
      auto app = base::JSONReader::ReadDict(*metadata, base::JSON_PARSE_RFC);
      if (const auto* version = app ? app->FindString("version") : nullptr;
          version && update::Version::Parse(*version)) inputs.app_build = *version;
    }
    if (generation->load() != expected) return DiagnosticsEnqueueResult::kConsentChanged;
    const auto snapshot = CollectDeviceDiagnostics(inputs);
    if (generation->load() != expected) return DiagnosticsEnqueueResult::kConsentChanged;
    return queue->EnqueueDevice(snapshot, options, consent.epoch, base::Time::Now(), id);
  }
};

UpdateController::UpdateController(base::FilePath workdir, base::FilePath assets,
    scoped_refptr<base::SequencedTaskRunner> io, Changed changed,
    std::shared_ptr<net::ProxyConfigService> proxy)
    : io_(std::move(io)), storage_(new Storage(), [runner = io_](Storage* storage) {
        runner->DeleteSoon(FROM_HERE, storage);
      }),
      network_(std::make_unique<ServiceNetwork>(std::move(proxy))), workdir_(std::move(workdir)),
      changed_(std::move(changed)) {
  storage_->workdir = workdir_; storage_->assets = std::move(assets);
  Initialize();
}
UpdateController::~UpdateController() { Shutdown(); }
void UpdateController::Initialize() {
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(
      [](std::shared_ptr<Storage> storage) { return storage->Initialize(); }, storage_),
      base::BindOnce([](base::WeakPtr<UpdateController> self, Storage::Initial result) {
        if (!self || self->stopped_) return;
        self->initialized_ = result.ok;
        if (!result.ok) { self->Fail("update_storage_failed"); return; }
        self->state_.current = result.version; self->last_check_ = result.checked;
        self->state_.test_channel=result.test_channel;
        self->state_.install_available=result.install_available;
        self->Notify();
        if (!self || self->stopped_) return;
        if (self->manual_pending_) { self->manual_pending_ = false; self->StartCheck(false); }
        else if (self->ready_) self->BrowserReady();
      }, weak_factory_.GetWeakPtr()));
}
void UpdateController::CancelCatalogRequests() {
  for (const auto id : requests_) if (id != upload_request_) network_->Cancel(id);
  std::erase_if(requests_, [this](uint64_t id) { return id != upload_request_; });
}
void UpdateController::ClearServerIssues() {
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(
      [](std::shared_ptr<Storage> storage) {
        auto* queue = storage->Queue();
        return queue && queue->ClearServerIssues(base::Time::Now());
      }, storage_), base::BindOnce([](base::WeakPtr<UpdateController> self, bool ok) {
        if (!self || self->stopped_) return;
        if (!ok) self->diagnostics_.message = "diagnostics_storage_failed";
        self->RefreshDiagnostics();
      }, weak_factory_.GetWeakPtr()));
}
void UpdateController::SetPrivacyPolicy(bool paused, bool auto_update, bool server_reports) {
  if (stopped_) return;
  const bool updates = AutomaticUpdates();
  const bool devices = AutomaticDiagnostics();
  const bool reports = ServerReports();
  // Defer startup cleanup until ConfigureDiagnostics identifies Guest. A
  // session-only Guest restriction must not delete the owner's queued issues.
  const bool clear = server_reports_ && !server_reports &&
      (policy_set_ || diagnostics_configured_ || ready_) && !diagnostics_guest_;
  policy_set_ = true;
  paused_ = paused;
  auto_update_ = auto_update;
  server_reports_ = server_reports;
  bool changed = false;
  if (!AutomaticUpdates()) {
    auto_timer_.Stop();
    if (state_.stage == UpdateStage::kChecking && automatic_check_) {
      ++generation_;
      check_timer_.Stop();
      CancelCatalogRequests();
      catalog_.reset();
      state_.stage = UpdateStage::kIdle;
      state_.message.clear();
      changed = true;
    }
  } else if (!updates && state_.stage != UpdateStage::kCancelled) {
    ScheduleAutomaticCheck();
  }
  if (!ServerReports()) {
    report_check_ = false;
    ++*report_generation_;
  }
  if (clear) ClearServerIssues();
  if (!AutomaticDiagnostics() && diagnostics_collecting_ && collecting_automatic_) {
    ++*diagnostics_generation_;
    diagnostics_collecting_ = diagnostics_.busy = false;
    diagnostics_automatic_started_ = false;
    changed = true;
  }
  if (devices != AutomaticDiagnostics() || reports != ServerReports()) {
    retry_timer_.Stop();
    // A disk selection has no known category until its reply arrives.
    const bool allowed = upload_is_device_ ? AutomaticDiagnostics() : ServerReports();
    if (upload_active_ && !upload_manual_ && (!upload_request_ || !allowed)) CancelUpload();
    if (ready_) {
      UploadPending();
      if (!devices && AutomaticDiagnostics()) {
        auto alive = weak_factory_.GetWeakPtr();
        StartAutomaticDiagnostics();
        if (!alive || stopped_) return;
      }
    }
  }
  if (changed) Notify();
}
void UpdateController::StartAutomaticDiagnostics() {
  if (ready_ && diagnostics_configured_ && AutomaticDiagnostics() &&
      !diagnostics_automatic_started_ && !diagnostics_.busy) {
    diagnostics_automatic_started_ = true;
    CollectDiagnostics(true);
  }
}
void UpdateController::BrowserReady() {
  if (stopped_) return;
  if (!ready_ && !diagnostics_configured_ && !server_reports_) ClearServerIssues();
  ready_ = true;
  const auto alive = weak_factory_.GetWeakPtr();
  StartAutomaticDiagnostics();
  if (!alive || stopped_) return;
  UploadPending();
  if (!initialized_) return;
  if (!install_trial_.empty() && state_.stage == UpdateStage::kIdle) {
    auto target = update::Version::Parse(install_trial_);
    if (!target || *target <= *update::Version::Parse(state_.current) || !state_.install_available) {
      Fail("update_install_unavailable"); return;
    }
    state_.target = std::move(install_trial_); install_trial_.clear();
    download_path_ = storage_->root.AppendASCII("trial").AppendASCII("candidate.amr");
    state_.operation = base::Uuid::GenerateRandomV4().AsLowercaseString();
    const auto generation = ++generation_;
    cancelled_ = std::make_shared<std::atomic_bool>(false);
    DownloadFinished(generation,true,{}); return;
  }
  if (transport_trial_ && state_.stage==UpdateStage::kIdle) {
    const GURL url=*transport_trial_; transport_trial_.reset();
    StartDownload(url,Install()); return;
  }
  if (!AutomaticUpdates() || state_.stage != UpdateStage::kIdle || auto_timer_.IsRunning()) return;
  auto_timer_.Start(FROM_HERE, base::Seconds(5), base::BindOnce(
      &UpdateController::StartCheck, weak_factory_.GetWeakPtr(), true));
}
void UpdateController::ScheduleAutomaticCheck() {
  if (stopped_ || !ready_ || !initialized_ || !AutomaticUpdates()) return;
  const auto delay = last_check_.is_null() ? base::Seconds(5) :
      std::clamp(last_check_ + base::Days(1) - base::Time::Now(),
      base::Seconds(5), base::Days(1));
  auto_timer_.Start(FROM_HERE, delay, base::BindOnce(
      &UpdateController::StartCheck, weak_factory_.GetWeakPtr(), true));
}
void UpdateController::Check() {
  if (stopped_ || state_.channel_pending) return;
  if (!initialized_) {
    manual_pending_ = true;
    if (state_.stage == UpdateStage::kFailed) Initialize();
    return;
  }
  auto_timer_.Stop(); StartCheck(false);
}
const char* UpdateController::CatalogRoot() const {
  return state_.test_channel?kTestRoot:kStableRoot;
}
void UpdateController::ToggleTestChannel() {
  if (stopped_ || !initialized_ || state_.channel_pending || state_.stage==UpdateStage::kInstalling)
    return;
  state_.channel_pending=true;
  const bool enable=!state_.test_channel;
  const auto switching=++generation_;
  auto_timer_.Stop();check_timer_.Stop();
  if (cancelled_) *cancelled_=true;
  if (download_) download_->Cancel();
  CancelCatalogRequests();
  install_.Reset();catalog_.reset();transport_trial_.reset();
  dismissed_=false;state_.notice=false;state_.target.clear();state_.notes.clear();
  state_.progress={};state_.message.clear();state_.stage=UpdateStage::kIdle;
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(
      [](std::shared_ptr<Storage> storage,bool enable) {
        return WriteUpdateState(storage->root,"channel",enable?"test":"stable");
      },storage_,enable),base::BindOnce([](base::WeakPtr<UpdateController> self,uint64_t switching,bool enable,bool ok) {
        if (!self || self->stopped_) return;
        self->state_.channel_pending=false;
        if (!ok) { self->Fail("update_storage_failed"); return; }
        self->state_.test_channel=enable;self->last_check_={};
        if (self->generation_!=switching) { self->Notify();return; }
        self->StartCheck(false);
      },weak_factory_.GetWeakPtr(),switching,enable));
  Notify();
}
void UpdateController::StartCheck(bool automatic) {
  if (automatic && (!AutomaticUpdates() || state_.stage == UpdateStage::kVerified)) return;
  if (stopped_ || !initialized_ || state_.channel_pending || state_.stage == UpdateStage::kChecking ||
      state_.stage == UpdateStage::kDownloading || state_.stage == UpdateStage::kVerifying ||
      state_.stage == UpdateStage::kInstalling) return;
  const auto now = base::Time::Now();
  if (automatic && !last_check_.is_null() && now - last_check_ < base::Days(1) &&
      last_check_ - now < base::Days(1)) { ScheduleAutomaticCheck(); return; }
  last_check_ = now;
  automatic_check_ = automatic;
  report_check_ = ServerReports();
  io_->PostTask(FROM_HERE, base::BindOnce([](std::shared_ptr<Storage> storage,base::Time now,bool test) {
    WriteUpdateState(storage->root,test?"last-check-test":"last-check",
        base::NumberToString(now.InSecondsFSinceUnixEpoch()));
  },storage_,now,state_.test_channel));
  const auto generation = ++generation_;
  cancelled_ = std::make_shared<std::atomic_bool>(false);
  state_.stage = UpdateStage::kChecking; state_.message = "update_checking";
  state_.target.clear(); state_.notes.clear(); state_.notice = false;
  catalog_ = std::make_unique<update::Catalog>(CatalogRoot(), *update::Version::Parse(state_.current));
  pending_notes_.clear();
  active_notes_ = 0;
  release_request_pending_ = false;
  catalog_incomplete_ = false;
  check_timer_.Start(FROM_HERE, base::Minutes(2), base::BindOnce(
      [](base::WeakPtr<UpdateController> self, uint64_t generation) {
        if (self && !self->stopped_ && generation == self->generation_) {
          self->catalog_incomplete_ = true;
          self->CatalogComplete(generation);
        }
      }, weak_factory_.GetWeakPtr(), generation));
  const auto alive = weak_factory_.GetWeakPtr();
  Notify();
  if (!alive || stopped_ || generation != generation_) return;
  Fetch(GURL(CatalogRoot()), base::BindOnce(&UpdateController::RootFetched,
      weak_factory_.GetWeakPtr(), generation), kCatalogBytes);
}
void UpdateController::Fetch(const GURL& url, base::OnceCallback<void(ServiceResponse)> callback,
    size_t limit) {
  auto key = std::make_shared<uint64_t>(0);
  const auto id = network_->Fetch(url, base::BindOnce(
      [](base::WeakPtr<UpdateController> self, std::shared_ptr<uint64_t> key,
          base::OnceCallback<void(ServiceResponse)> callback, ServiceResponse response) {
        if (!self || self->stopped_) return;
        self->requests_.erase(*key);
        std::move(callback).Run(std::move(response));
      }, weak_factory_.GetWeakPtr(), key, std::move(callback)), limit);
  *key = id;
  if (id) requests_.insert(id);
}
void UpdateController::RootFetched(uint64_t generation, ServiceResponse response) {
  if (stopped_ || generation != generation_ || state_.stage != UpdateStage::kChecking) return;
  if (!Success(response)) { Fail("update_check_failed"); return; }
  update::ExtractUpdateHrefs(std::move(*response.body),
      base::BindOnce([](base::WeakPtr<UpdateController> self, uint64_t generation, update::CatalogLinks links) {
        if (!self || self->stopped_ || generation != self->generation_) return;
        if (!links.ok) { self->Fail("update_catalog_invalid"); return; }
        for (const auto& href : links.hrefs) self->catalog_->AddVersionHref(href);
        self->versions_.clear();
        const auto current = *update::Version::Parse(self->state_.current);
        for (const auto& [version, release] : self->catalog_->releases())
          if (version > current) self->versions_.push_back(version);
        if (self->versions_.size() > 64) { self->Fail("update_catalog_invalid"); return; }
        std::reverse(self->versions_.begin(), self->versions_.end());
        self->release_index_ = 0; self->NextRelease(generation);
      }, weak_factory_.GetWeakPtr(), generation));
}
void UpdateController::NextRelease(uint64_t generation) {
  if (stopped_ || generation != generation_ || state_.stage != UpdateStage::kChecking) return;
  if (release_index_ == versions_.size()) {
    if (pending_notes_.empty() && active_notes_ == 0) CatalogComplete(generation);
    return;
  }
  const auto version = versions_[release_index_++];
  release_request_pending_ = true;
  Fetch(GURL(catalog_->releases().at(version).directory_url), base::BindOnce(
      &UpdateController::ReleaseFetched, weak_factory_.GetWeakPtr(), generation, version), kCatalogBytes);
}
void UpdateController::ReleaseFetched(uint64_t generation, update::Version version,
    ServiceResponse response) {
  if (stopped_ || generation != generation_ || state_.stage != UpdateStage::kChecking) return;
  if (!Success(response)) {
    release_request_pending_ = false;
    catalog_incomplete_ = true;
    NextRelease(generation);
    return;
  }
  update::ExtractUpdateHrefs(std::move(*response.body),
      base::BindOnce([](base::WeakPtr<UpdateController> self, uint64_t generation,
          update::Version version, update::CatalogLinks links) {
        if (!self || self->stopped_ || generation != self->generation_ ||
            self->state_.stage != UpdateStage::kChecking) return;
        self->release_request_pending_ = false;
        if (!links.ok) { self->catalog_incomplete_ = true; self->NextRelease(generation); return; }
        bool note = false;
        const auto& release = self->catalog_->releases().at(version);
        for (const auto& href : links.hrefs) {
          if (update::ClassifyHref(self->CatalogRoot(), release.directory_url, href).kind == update::LinkKind::kReleaseNote)
            note = true;
          self->catalog_->AddReleaseHref(version, href);
        }
        if (release.amr_urls.size() == 1 && note) {
          self->catalog_->SetNote(version, update::NoteStatus::kPending);
          self->pending_notes_.push_back(version);
          self->PumpNotes(generation);
        }
        self->NextRelease(generation);
      }, weak_factory_.GetWeakPtr(), generation, version));
}
void UpdateController::PumpNotes(uint64_t generation) {
  while (active_notes_ < 3 && !pending_notes_.empty()) {
    const auto version = pending_notes_.front();
    pending_notes_.erase(pending_notes_.begin());
    ++active_notes_;
    Fetch(GURL(catalog_->releases().at(version).directory_url + "release_note.md"),
        base::BindOnce(&UpdateController::NoteFetched, weak_factory_.GetWeakPtr(),
                       generation, version), kNoteBytes);
  }
}
void UpdateController::NoteFetched(uint64_t generation, update::Version version,
    ServiceResponse response) {
  if (stopped_ || generation != generation_ || state_.stage != UpdateStage::kChecking) return;
  bool valid = Success(response) && base::IsStringUTF8(*response.body) &&
      response.body->find('\0') == std::string::npos;
  catalog_->SetNote(version, valid ? update::NoteStatus::kAvailable : update::NoteStatus::kFailed,
      valid ? std::move(*response.body) : std::string());
  --active_notes_;
  PumpNotes(generation);
  if (release_index_ == versions_.size() && active_notes_ == 0 && pending_notes_.empty() &&
      !release_request_pending_) CatalogComplete(generation);
}
void UpdateController::CatalogComplete(uint64_t generation) {
  if (stopped_ || generation != generation_ || state_.stage != UpdateStage::kChecking) return;
  check_timer_.Stop();
  CancelCatalogRequests();
  auto selected = catalog_->Select();
  if (!selected.target && catalog_incomplete_) { Fail("update_check_failed"); return; }
  state_.notes = std::move(selected.notes);
  state_.target = selected.target ? selected.target->version.ToString() : std::string();
  state_.stage = selected.target ? UpdateStage::kAvailable : UpdateStage::kCurrent;
  state_.message = selected.target ? "update_available" : "update_current";
  state_.notice = selected.target.has_value() && !dismissed_;
  const auto alive = weak_factory_.GetWeakPtr();
  Notify();
  if (!alive || stopped_ || generation != generation_) return;
  ScheduleAutomaticCheck();
  if (!report_check_ || !ServerReports()) return;
  std::vector<ServerIssue> issues;
  for (const auto& issue : selected.issues) {
    if (issues.size() == 16) break;
    issues.push_back({issue.version.ToString(), IssueReason(issue.kind),
        static_cast<int>(issue.distinct_archives), 0});
  }
  if (issues.empty()) return;
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(
      [](std::shared_ptr<Storage> storage, std::vector<ServerIssue> issues,
          std::shared_ptr<std::atomic<uint64_t>> gate, uint64_t expected) {
        if (gate->load() != expected) return false;
        auto* queue = storage->Queue(); std::string id;
        return queue && queue->EnqueueServerIssues(issues, base::Time::Now(), &id) == DiagnosticsEnqueueResult::kQueued;
      }, storage_, std::move(issues), report_generation_, report_generation_->load()), base::BindOnce(
      [](base::WeakPtr<UpdateController> self, uint64_t generation, uint64_t policy, bool queued) {
        if (self && !self->stopped_ && queued && generation == self->upload_generation_ &&
            policy == self->report_generation_->load())
          self->UploadPending();
      }, weak_factory_.GetWeakPtr(), upload_generation_, report_generation_->load()));
}
void UpdateController::UploadPending() {
  if (stopped_ || upload_active_) return;
  const bool device = ready_ && diagnostics_configured_ && (AutomaticDiagnostics() || manual_report_);
  if (!device && !ServerReports()) return;
  upload_active_ = true;
  upload_manual_ = manual_report_.has_value();
  upload_is_device_ = false;
  upload_request_ = 0;
  const auto generation = ++upload_generation_;
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(
      [](std::shared_ptr<Storage> storage, bool device, bool server, bool guest,
          std::optional<std::string> manual) {
        return storage->NextReport(device, server, guest, manual);
      }, storage_, device, ServerReports(), diagnostics_guest_, std::exchange(manual_report_, std::nullopt)),
      base::BindOnce([](base::WeakPtr<UpdateController> self, uint64_t generation, Storage::Upload report) {
        if (!self || self->stopped_ || generation != self->upload_generation_) return;
        if (report.id.empty()) {
          self->upload_active_ = false;
          if (self->upload_manual_ || self->manual_report_) {
            self->UploadPending();
            return;
          }
          if (!report.retry.is_null()) self->retry_timer_.Start(FROM_HERE,
              std::max(base::Seconds(1), report.retry - base::Time::Now()),
              self.get(), &UpdateController::UploadPending);
          return;
        }
        auto key = std::make_shared<uint64_t>(0);
        self->upload_is_device_ = report.device;
        const auto id = self->network_->Upload(std::move(report.gzip), report.bearer,
            base::BindOnce([](base::WeakPtr<UpdateController> self, uint64_t generation,
                std::shared_ptr<uint64_t> key, std::string event, ServiceResponse response) {
              if (!self || self->stopped_ || generation != self->upload_generation_) return;
              self->requests_.erase(*key);
              self->upload_request_ = 0;
              self->UploadComplete(generation, std::move(event), std::move(response));
            }, self, generation, key, report.id));
        *key = id;
        self->upload_request_ = id;
        if (id) self->requests_.insert(id);
        else self->upload_active_ = false;
      }, weak_factory_.GetWeakPtr(), generation));
}
void UpdateController::UploadComplete(uint64_t generation, std::string id, ServiceResponse response) {
  if (stopped_ || generation != upload_generation_) return;
  const auto json = response.body ? base::JSONReader::ReadDict(*response.body, base::JSON_PARSE_RFC) : std::nullopt;
  const bool accepted = response.net_error == net::OK && response.status == 201 &&
      json && json->FindBool("ok").value_or(false);
  std::optional<base::Time> retry;
  if (response.headers) {
    const auto value = response.headers->GetNormalizedHeader("retry-after");
    base::TimeDelta delay;
    if (value && net::HttpUtil::ParseRetryAfterHeader(*value, base::Time::Now(), &delay))
      retry = base::Time::Now() + delay;
  }
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(
      [](std::shared_ptr<Storage> storage, std::string id, bool ok, int status,
          std::optional<base::Time> retry) {
        auto* queue = storage->Queue();
        return queue && (ok ? queue->Success(id, base::Time::Now()) :
            queue->Failure(id, status, base::Time::Now(), retry));
      }, storage_, std::move(id), accepted, response.status, retry), base::BindOnce(
      [](base::WeakPtr<UpdateController> self, uint64_t generation, bool accepted, bool saved) {
        if (!self || self->stopped_ || generation != self->upload_generation_) return;
        self->upload_active_ = false;
        self->diagnostics_.message = !saved ? "diagnostics_storage_failed" :
            accepted ? "diagnostics_sent" : "diagnostics_upload_failed";
        self->RefreshDiagnostics();
        if (saved) self->UploadPending();
        else if (self->AutomaticDiagnostics()) self->retry_timer_.Start(FROM_HERE, base::Seconds(30),
            self.get(), &UpdateController::UploadPending);
      }, weak_factory_.GetWeakPtr(), generation, accepted));
}
void UpdateController::ConfigureDiagnostics(DiagnosticsInputs inputs, bool guest) {
  if (stopped_) return;
  CancelDeviceDiagnostics();
  diagnostics_inputs_ = std::move(inputs);
  diagnostics_guest_ = guest;
  diagnostics_configured_ = true;
  if (guest) {
    ++*report_generation_;
    report_check_ = false;
    CancelUpload();
  } else if (!server_reports_) {
    ClearServerIssues();
  }
  RefreshDiagnostics();
  diagnostics_timer_.Start(FROM_HERE,base::Seconds(1),this,&UpdateController::RefreshDiagnostics);
  StartAutomaticDiagnostics();
}
void UpdateController::RequestLauncherDiagnostics(std::string action) {
  if(stopped_ || (action=="enable" && diagnostics_guest_) || diagnostics_.busy)return;
  CancelDeviceDiagnostics();
  diagnostics_.busy=true;
  const auto generation=diagnostics_generation_->load();
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce(
      [](std::shared_ptr<Storage> storage,std::string action,
          std::shared_ptr<std::atomic<uint64_t>> gate,uint64_t expected) {
        if(gate->load()!=expected)return DiagnosticsStatus{};
        auto status=storage->Status();
        if(!status.launcher_loaded || !storage->RequestLauncher(action))status.message="diagnostics_host_unavailable";
        else {status=storage->Status();status.busy=true;}
        return status;
      },storage_,std::move(action),diagnostics_generation_,generation),base::BindOnce(
      [](base::WeakPtr<UpdateController> self,uint64_t generation,DiagnosticsStatus status) {
        if(!self || self->stopped_ || self->diagnostics_generation_->load()!=generation)return;
        self->diagnostics_=std::move(status);self->Notify();
      },weak_factory_.GetWeakPtr(),generation));
  Notify();
}
void UpdateController::SendRuntimeLogs() { RequestLauncherDiagnostics("manualUpload"); }
void UpdateController::CancelManualDiagnostics() { RequestLauncherDiagnostics("cancelManual"); }
void UpdateController::SetLauncherDiagnosticsConsent(bool enabled) { RequestLauncherDiagnostics(enabled?"enable":"disable"); }
void UpdateController::CancelUpload() {
  ++upload_generation_;
  if (upload_request_) {
    network_->Cancel(upload_request_);
    requests_.erase(upload_request_);
  }
  upload_request_ = 0;
  upload_active_ = false;
}
void UpdateController::CancelDeviceDiagnostics() {
  ++*diagnostics_generation_;
  manual_report_.reset();
  if (diagnostics_collecting_) diagnostics_.busy = false;
  diagnostics_collecting_=false;
  // A prepared disk reply has no request ID yet. Retire that reply as well as
  // live device uploads, without cancelling an independent server upload/GET.
  if (upload_active_ && (upload_is_device_ || !upload_request_)) CancelUpload();
  retry_timer_.Stop();
}
void UpdateController::RefreshDiagnostics() { DiagnosticsAction(0); }
void UpdateController::RetryDiagnostics() { DiagnosticsAction(3); }
void UpdateController::ClearDiagnostics() { DiagnosticsAction(4); }
void UpdateController::DiagnosticsAction(int action) {
  if (stopped_) return;
  if(!action && (diagnostics_refresh_pending_ || diagnostics_collecting_))return;
  if(!action)diagnostics_refresh_pending_=true;
  if (action) CancelDeviceDiagnostics();
  if (action == 4 && upload_request_) CancelUpload();
  const auto generation = diagnostics_generation_->load();
  if (action) diagnostics_.busy = true;
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(
      [](std::shared_ptr<Storage> storage, int action,
          std::shared_ptr<std::atomic<uint64_t>> gate, uint64_t generation) {
        DiagnosticsStatus status;
        if (gate->load() != generation) return status;
        auto* queue = storage->Queue();
        const auto now = base::Time::Now();
        bool ok = queue && (action == 0 ||
            (action == 1 ? queue->SetDeviceConsent(true, now) :
             action == 2 ? queue->Revoke(now) :
             action == 3 ? queue->RetryPending(now) : queue->ClearPending(now)));
        status = storage->Status();
        if (!ok) status.message = "diagnostics_storage_failed";
        return status;
      }, storage_, action, diagnostics_generation_, generation), base::BindOnce(
      [](base::WeakPtr<UpdateController> self, uint64_t generation, int action, DiagnosticsStatus status) {
        if (!self || self->stopped_)return;
        if(!action)self->diagnostics_refresh_pending_=false;
        if(generation != self->diagnostics_generation_->load())return;
        if (!action && self->diagnostics_collecting_) return;
        if (!action && status.message.empty()) status.message = self->diagnostics_.message;
        if (action == 3 && status.message.empty()) self->manual_report_ = std::string();
        const bool changed=self->diagnostics_!=status;
        self->diagnostics_ = std::move(status);
        const bool collect = action == 1 && self->diagnostics_.enabled && self->ready_ && !self->diagnostics_guest_;
        auto alive = self;
        if(changed)self->Notify();
        if (!alive || self->stopped_) return;
        if (collect) self->CollectDiagnostics(true);
        if (!alive || self->stopped_) return;
        self->UploadPending();
      }, weak_factory_.GetWeakPtr(), generation, action));
  if (action) Notify();
}
void UpdateController::CollectDiagnostics(bool automatic) {
  if (stopped_ || !ready_ || !diagnostics_configured_ || diagnostics_.busy ||
      (automatic && !AutomaticDiagnostics())) return;
  diagnostics_.busy = true;
  diagnostics_collecting_ = true;
  collecting_automatic_ = automatic;
  const auto generation = diagnostics_generation_->load();
  DeviceReportOptions options;
  options.trigger = automatic ? DeviceReportTrigger::kAutomatic : DeviceReportTrigger::kManual;
  options.guest = diagnostics_guest_;
  options.confirmed = !automatic;
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(
      [](std::shared_ptr<Storage> storage, DiagnosticsInputs inputs, DeviceReportOptions options,
          std::shared_ptr<std::atomic<uint64_t>> gate, uint64_t generation) {
        std::string id;
        auto result = storage->Collect(std::move(inputs), std::move(options), gate, generation, &id);
        return std::make_pair(result, std::move(id));
      }, storage_, diagnostics_inputs_, options, diagnostics_generation_, generation), base::BindOnce(
      [](base::WeakPtr<UpdateController> self, uint64_t generation, bool automatic,
          std::pair<DiagnosticsEnqueueResult, std::string> collected) {
        if (!self || self->stopped_ || generation != self->diagnostics_generation_->load()) return;
        self->diagnostics_collecting_ = false;
        self->diagnostics_.busy = false;
        if (collected.first == DiagnosticsEnqueueResult::kQueued) {
          self->diagnostics_.message = "diagnostics_queued";
          if (!automatic) self->manual_report_ = std::move(collected.second);
        } else if (!automatic) self->diagnostics_.message = "diagnostics_collect_failed";
        self->RefreshDiagnostics();
        self->UploadPending();
      }, weak_factory_.GetWeakPtr(), generation, automatic));
  Notify();
}

void UpdateController::Download(Install install) {
  if (stopped_ || state_.stage != UpdateStage::kAvailable || !catalog_) return;
  const auto selected = catalog_->Select();
  if (!selected.target || selected.target->version.ToString() != state_.target) return;
  StartDownload(GURL(*selected.target->amr_urls.begin()),std::move(install));
}
void UpdateController::RefreshInstallCapability() {
  if (stopped_) return;
  capability_retries_=0;capability_timer_.Stop();
  ReadInstallCapability();
}
void UpdateController::ReadInstallCapability() {
  if (stopped_ || capability_pending_) return;
  capability_pending_=true;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce(
      [](std::shared_ptr<Storage> storage){return storage->InstallCapability();},storage_),
      base::BindOnce([](base::WeakPtr<UpdateController> self,std::pair<bool,std::string> value){
        if (!self || self->stopped_) return;
        self->capability_pending_=false;
        if (!value.first && value.second=="update_install_pending" && self->capability_retries_++<15)
          self->capability_timer_.Start(FROM_HERE,base::Seconds(1),base::BindOnce(
              &UpdateController::ReadInstallCapability,self));
        if (self->state_.install_available==value.first && self->state_.install_reason==value.second) return;
        self->state_.install_available=value.first;self->state_.install_reason=std::move(value.second);
        self->Notify();
      },weak_factory_.GetWeakPtr()));
}
void UpdateController::InstallVerified(Install install) {
  if (stopped_ || state_.stage!=UpdateStage::kVerified || !state_.install_available ||
      download_path_.empty() || !install) return;
  // Re-run the real archive and binding checks; a stored path is not approval.
  ++generation_;cancelled_=std::make_shared<std::atomic_bool>(false);
  install_=std::move(install);
  DownloadFinished(generation_,true,{});
}
bool UpdateController::PrepareTransportTrial(const GURL& url) {
  if (stopped_ || state_.stage!=UpdateStage::kIdle ||
      !base::CommandLine::ForCurrentProcess()->HasSwitch("pen-diagnostics")) return false;
  const auto path=url.spec();
  const auto slash=path.rfind('/');
  if (slash==std::string::npos) return false;
  const auto directory=path.substr(0,slash+1);
  const auto release=update::ClassifyHref(kStableRoot,kStableRoot,directory);
  if (release.kind!=update::LinkKind::kVersionDirectory ||
      update::ClassifyHref(kStableRoot,directory,path).kind!=update::LinkKind::kAmr) return false;
  state_.target=release.version.ToString(); transport_trial_=url;
  return true;
}
bool UpdateController::PrepareInstallTrial(std::string target,Install install) {
  if (stopped_ || state_.stage!=UpdateStage::kIdle || !install ||
      !base::CommandLine::ForCurrentProcess()->HasSwitch("pen-diagnostics") ||
      !update::Version::Parse(target)) return false;
  install_trial_=std::move(target);install_=std::move(install);return true;
}
void UpdateController::StartDownload(const GURL& download_url,Install install) {
  state_.operation = install ? base::Uuid::GenerateRandomV4().AsLowercaseString() : std::string();
  install_ = std::move(install);
  const uint64_t generation = ++generation_;
  cancelled_ = std::make_shared<std::atomic_bool>(false);
  // Stable per exact vetted URL: a restart finds only this version's private
  // journal. Its strong ETag/size and every saved chunk are revalidated again.
  const auto directory = storage_->root.AppendASCII("download-" +
      base::HexEncodeLower(crypto::hash::Sha256(download_url.spec())));
  download_path_ = directory.AppendASCII("candidate.amr");
  state_.stage = UpdateStage::kDownloading; state_.message = "update_downloading";
  state_.notice = false; state_.progress = {};
  const auto alive = weak_factory_.GetWeakPtr();
  Notify();
  if (!alive || stopped_ || generation != generation_) return;
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(
      [](base::FilePath path) {
        if (!PrivateChild(path.DirName(),path.BaseName().value())) return false;
        auto dir=OpenDirectory(path);
        // A fresh transfer may replace candidate.amr, so invalidate the old
        // receipt before opening the downloader's journal for this URL.
        return dir.is_valid() &&
            (unlinkat(dir.get(),"verified.v1.json",0)==0 ? fsync(dir.get())==0 : errno==ENOENT);
      }, directory),
      base::BindOnce([](base::WeakPtr<UpdateController> self, uint64_t generation, GURL url, bool ok) {
        if (!self || self->stopped_ || generation != self->generation_) return;
        if (!ok) { self->Fail("update_storage_failed"); return; }
        self->download_ = std::make_unique<UpdateDownload>(self->network_.get(), self->io_);
        self->download_->Start(url, self->download_path_, base::BindRepeating(
            [](base::WeakPtr<UpdateController> self, uint64_t generation, DownloadProgress progress) {
              if (!self || self->stopped_ || generation != self->generation_) return;
              self->state_.progress = progress; self->Notify();
            }, self, generation), base::BindOnce(&UpdateController::DownloadFinished, self, generation));
      }, weak_factory_.GetWeakPtr(), generation, download_url));
}
void UpdateController::DownloadFinished(uint64_t generation, bool ok, std::string reason) {
  if (stopped_ || generation != generation_) return;
  if (!ok) { Fail(reason == "download_cancelled" ? "update_cancelled" : "update_download_failed"); return; }
  state_.stage = UpdateStage::kVerifying; state_.message = "update_verifying";
  const auto alive = weak_factory_.GetWeakPtr();
  Notify();
  if (!alive || stopped_ || generation != generation_) return;
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(
      [](base::FilePath path, update::Version target, std::shared_ptr<std::atomic_bool> cancel,
         std::string current,std::string session,std::string epoch,bool test_channel,bool retain) {
        update::ArchiveLimits limits;
        limits.archive_bytes = 1024ULL * 1024 * 1024; limits.total_bytes = 2ULL * 1024 * 1024 * 1024;
        auto result=update::VerifyUpdateArchive(path, target, cancel.get(), limits);
        const bool saved=!result.ok() || !retain ||
            RetainVerifiedReceipt(path,result,current,session,epoch,test_channel,*cancel);
        return std::make_pair(std::move(result),saved);
      }, download_path_, *update::Version::Parse(state_.target), cancelled_, state_.current,
      base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("pen-session"),
      base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("pen-control-generation"),
      state_.test_channel, base::CommandLine::ForCurrentProcess()->HasSwitch("pen-runtime") &&
          (!base::CommandLine::ForCurrentProcess()->HasSwitch("pen-diagnostics") || bool(install_))),
      base::BindOnce(&UpdateController::Verified, weak_factory_.GetWeakPtr(), generation));
}
void UpdateController::Verified(uint64_t generation,std::pair<update::ArchiveResult,bool> verified) {
  if (stopped_ || generation != generation_) return;
  auto& [result,saved]=verified;
  if (!result.ok()) {
    io_->PostTask(FROM_HERE, base::BindOnce([](base::FilePath path) {
      base::DeleteFile(path); base::DeleteFile(path.DirName());
    }, download_path_));
    Fail("update_invalid_archive"); return;
  }
  if (!saved) { InstallFailed("update_storage_failed"); return; }
  if (!install_) { InstallFailed("update_install_unavailable"); return; }
  state_.stage = UpdateStage::kInstalling; state_.message = "update_installing";
  const auto alive = weak_factory_.GetWeakPtr();
  Notify();
  if (!alive || stopped_ || generation != generation_) return;
  std::move(install_).Run(download_path_, std::move(result));
}
void UpdateController::InstallFailed(std::string message) {
  if (stopped_) return;
  // The validated archive is deliberately retained for a failed handoff.
  state_.stage = UpdateStage::kVerified; state_.message = std::move(message); Notify();
}
void UpdateController::Fail(std::string message) {
  ++generation_;
  check_timer_.Stop();
  if (cancelled_) *cancelled_ = true;
  if (download_) download_->Cancel();
  state_.stage = UpdateStage::kFailed; state_.message = std::move(message);
  ScheduleAutomaticCheck(); Notify();
}
void UpdateController::Notify() { if (!stopped_ && changed_) changed_.Run(); }
void UpdateController::Later() { dismissed_ = true; state_.notice = false; Notify(); }
void UpdateController::Cancel() {
  if (stopped_ || state_.stage == UpdateStage::kInstalling) return;
  CancelDeviceDiagnostics();
  diagnostics_.busy = false;
  auto_timer_.Stop(); retry_timer_.Stop(); check_timer_.Stop();
  ++generation_;
  ++upload_generation_; manual_pending_ = false;
  if (cancelled_) *cancelled_ = true;
  if (download_) download_->Cancel();
  for (const auto id : requests_) network_->Cancel(id);
  requests_.clear(); upload_active_ = false; upload_request_ = 0; install_.Reset();
  // Cancel/Home pause transport and drain IO; retain validated chunks for an
  // explicit future Download. No automatic background install or resume.
  state_.stage = UpdateStage::kCancelled; state_.message = "update_cancelled";
  state_.notice = false; Notify();
}
void UpdateController::Shutdown() {
  if (stopped_) return;
  capability_timer_.Stop();
  diagnostics_timer_.Stop();
  // Cancellation is silent during teardown; observers may themselves own us.
  changed_.Reset();
  // Even installation's Cancel guard must not retain diagnostic collection or
  // transport after this browser session ends.
  CancelDeviceDiagnostics();
  io_->PostTask(FROM_HERE, base::BindOnce([](std::shared_ptr<Storage> storage) {
    if (auto* queue = storage->Queue()) queue->ClearGuestReports(base::Time::Now());
  }, storage_));
  Cancel(); stopped_ = true; ++generation_;
  if (cancelled_) *cancelled_ = true;
  auto_timer_.Stop(); retry_timer_.Stop(); check_timer_.Stop();
  network_->CancelAll(); weak_factory_.InvalidateWeakPtrs(); changed_.Reset();
}
}  // namespace pen
