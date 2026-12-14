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
#ifndef PEN_BROWSER_UPDATE_CONTROLLER_H_
#define PEN_BROWSER_UPDATE_CONTROLLER_H_
#include <atomic>
#include <memory>
#include <set>
#include <string>
#include <utility>
#include <vector>
#include "base/files/file_path.h"
#include "base/functional/callback.h"
#include "base/memory/weak_ptr.h"
#include "base/task/sequenced_task_runner.h"
#include "base/timer/timer.h"
#include "pen_browser/pen_update_archive.h"
#include "pen_browser/pen_update_download.h"
#include "pen_browser/pen_update_model.h"
#include "pen_browser/pen_diagnostics.h"

namespace net { class ProxyConfigService; }
namespace pen {
class ServiceNetwork;
struct ServiceResponse;
enum class UpdateStage { kIdle, kChecking, kCurrent, kAvailable, kDownloading,
  kVerifying, kVerified, kInstalling, kCancelled, kFailed };
struct UpdateSnapshot {
  UpdateStage stage = UpdateStage::kIdle;
  std::string current;
  std::string target;
  std::string operation; // Native install UUID; never an arbitrary package path.
  std::string message;  // Stable localized message ID, never response text.
  std::vector<update::NoteSection> notes;
  DownloadProgress progress;
  bool notice = false;
  bool test_channel = false;
  bool channel_pending = false;
  // Session-bound native Falcon installer capability, separate from download.
  bool install_available = false;
  std::string install_reason;
};
struct DiagnosticsStatus {
  bool loaded = false;
  bool enabled = false;
  bool busy = false;
  bool upload_configured = false;
  size_t pending = 0;
  int last_http_status = 0;
  int attempts = 0;
  std::string message;
  bool launcher_loaded = false;
  bool log_storage_error = false;
  bool consent_storage_error = false;
  bool cleanup_pending = false;
  uint64_t log_bytes = 0;
  std::string manual_status;
  std::string launch_status;
  bool operator==(const DiagnosticsStatus&) const = default;
};
// One browser session, UI sequence. Blocking filesystem work belongs to io.
// Only native callbacks receive a verified archive; no renderer/JS installer API.
class UpdateController final {
 public:
  using Changed = base::RepeatingClosure;
  using Install = base::OnceCallback<void(base::FilePath, update::ArchiveResult)>;
  UpdateController(base::FilePath workdir, base::FilePath assets,
      scoped_refptr<base::SequencedTaskRunner> io, Changed,
      std::shared_ptr<net::ProxyConfigService> proxy = nullptr);
  ~UpdateController();
  const UpdateSnapshot& snapshot() const { return state_; }
  uint64_t generation() const { return generation_; }
  const char* CatalogRoot() const;
  // Automatic work waits for the initial policy. Set before ConfigureDiagnostics
  // and BrowserReady, then again whenever a preference changes.
  void SetPrivacyPolicy(bool paused, bool auto_update, bool server_reports);
  void BrowserReady();
  void Check();
  void RefreshInstallCapability();
  void InstallVerified(Install);
  void ToggleTestChannel();
  void Download(Install);
  // Explicit native diagnostics only; the same downloader/verifier, but never
  // an installer callback. Does not fabricate application version or catalog.
  bool PrepareTransportTrial(const GURL&);
  bool PrepareInstallTrial(std::string target, Install);
  void Cancel();
  void Later();
  void Shutdown();
  void InstallFailed(std::string message);
  const DiagnosticsStatus& diagnostics() const { return diagnostics_; }
  void ConfigureDiagnostics(DiagnosticsInputs, bool guest);
  void RefreshDiagnostics();
  // Only called from a separately confirmed native action.
  void RetryDiagnostics();
  void ClearDiagnostics();
  void CancelManualDiagnostics();
  void SendRuntimeLogs();
  void SetLauncherDiagnosticsConsent(bool enabled);
 private:
  friend class DiagnosticsQueueTestPeer;
  struct Storage;
  void Initialize();
  void ReadInstallCapability();
  void StartDownload(const GURL&, Install);
  void StartCheck(bool automatic);
  bool AutomaticUpdates() const { return policy_set_ && !paused_ && auto_update_; }
  bool AutomaticDiagnostics() const { return policy_set_ && !paused_ && !diagnostics_guest_; }
  bool ServerReports() const { return AutomaticDiagnostics() && server_reports_; }
  void ClearServerIssues();
  void CancelCatalogRequests();
  void CancelUpload();
  void StartAutomaticDiagnostics();
  void ScheduleAutomaticCheck();
  void RootFetched(uint64_t, ServiceResponse);
  void NextRelease(uint64_t);
  void ReleaseFetched(uint64_t, update::Version, ServiceResponse);
  void PumpNotes(uint64_t);
  void NoteFetched(uint64_t, update::Version, ServiceResponse);
  void CatalogComplete(uint64_t);
  void Fetch(const GURL&, base::OnceCallback<void(ServiceResponse)>, size_t limit);
  void Fail(std::string message);
  void Notify();
  void UploadPending();
  void UploadComplete(uint64_t, std::string, ServiceResponse);
  void CollectDiagnostics(bool automatic);
  void DiagnosticsAction(int action);
  void RequestLauncherDiagnostics(std::string action);
  void CancelDeviceDiagnostics();
  void DownloadFinished(uint64_t, bool, std::string);
  void Verified(uint64_t, std::pair<update::ArchiveResult,bool>);
  scoped_refptr<base::SequencedTaskRunner> io_;
  std::shared_ptr<Storage> storage_;
  std::unique_ptr<ServiceNetwork> network_;
  std::unique_ptr<UpdateDownload> download_;
  std::unique_ptr<update::Catalog> catalog_;
  std::optional<GURL> transport_trial_;
  std::string install_trial_;
  std::vector<update::Version> versions_;
  std::vector<update::Version> pending_notes_;
  size_t release_index_ = 0;
  size_t active_notes_ = 0;
  bool release_request_pending_ = false;
  bool catalog_incomplete_ = false;
  UpdateSnapshot state_;
  base::FilePath workdir_;
  base::FilePath download_path_;
  Changed changed_;
  Install install_;
  std::shared_ptr<std::atomic_bool> cancelled_;
  std::set<uint64_t> requests_;
  uint64_t generation_ = 0;
  uint64_t upload_generation_ = 0;
  bool initialized_ = false;
  bool capability_pending_ = false;
  unsigned capability_retries_ = 0;
  bool ready_ = false;
  bool policy_set_ = false;
  bool paused_ = false;
  bool auto_update_ = true;
  bool server_reports_ = true;
  bool automatic_check_ = false;
  bool report_check_ = false;
  std::shared_ptr<std::atomic<uint64_t>> report_generation_ =
      std::make_shared<std::atomic<uint64_t>>(0);
  bool manual_pending_ = false;
  bool stopped_ = false;
  bool dismissed_ = false;
  bool upload_active_ = false;
  uint64_t upload_request_ = 0;
  bool upload_is_device_ = false;
  bool upload_manual_ = false;
  // One confirmed device submission, or an explicit retry (empty ID).
  std::optional<std::string> manual_report_;
  bool diagnostics_configured_ = false;
  bool diagnostics_guest_ = false;
  bool diagnostics_automatic_started_ = false;
  bool diagnostics_refresh_pending_ = false;
  bool diagnostics_collecting_ = false;
  bool collecting_automatic_ = false;
  base::RepeatingTimer diagnostics_timer_;
  DiagnosticsInputs diagnostics_inputs_;
  DiagnosticsStatus diagnostics_;
  std::shared_ptr<std::atomic<uint64_t>> diagnostics_generation_ =
      std::make_shared<std::atomic<uint64_t>>(0);
  base::Time last_check_;
  base::OneShotTimer auto_timer_;
  base::OneShotTimer check_timer_;
  base::OneShotTimer retry_timer_;
  base::OneShotTimer capability_timer_;
  base::WeakPtrFactory<UpdateController> weak_factory_{this};
};
}  // namespace pen
#endif
