// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_UPDATE_CONTROLLER_H_
#define PEN_BROWSER_UPDATE_CONTROLLER_H_
#include <atomic>
#include <memory>
#include <set>
#include <string>
#include <vector>
#include "base/files/file_path.h"
#include "base/functional/callback.h"
#include "base/memory/weak_ptr.h"
#include "base/task/sequenced_task_runner.h"
#include "base/timer/timer.h"
#include "pen_browser/pen_update_archive.h"
#include "pen_browser/pen_update_download.h"
#include "pen_browser/pen_update_model.h"

namespace pen {
class ServiceNetwork;
struct ServiceResponse;
enum class UpdateStage { kIdle, kChecking, kCurrent, kAvailable, kDownloading,
  kVerifying, kVerified, kInstalling, kCancelled, kFailed };
struct UpdateSnapshot {
  UpdateStage stage = UpdateStage::kIdle;
  std::string current;
  std::string target;
  std::string message;  // Stable localized message ID, never response text.
  std::vector<update::NoteSection> notes;
  DownloadProgress progress;
  bool notice = false;
  // No firmware installer is source-qualified in this build. Do not promise
  // automatic installation until the native handoff and its cohort are admitted.
  bool install_available = false;
};
// One browser session, UI sequence. Blocking filesystem work belongs to io.
// Only native callbacks receive a verified archive; no renderer/JS installer API.
class UpdateController final {
 public:
  using Changed = base::RepeatingClosure;
  using Install = base::OnceCallback<void(base::FilePath, update::ArchiveResult)>;
  UpdateController(base::FilePath workdir, base::FilePath assets,
      scoped_refptr<base::SequencedTaskRunner> io, Changed);
  ~UpdateController();
  const UpdateSnapshot& snapshot() const { return state_; }
  void BrowserReady();
  void Check();
  void Download(Install);
  // Explicit native diagnostics only; the same downloader/verifier, but never
  // an installer callback. Does not fabricate application version or catalog.
  bool PrepareTransportTrial(const GURL&);
  void Cancel();
  void Later();
  void Shutdown();
  void InstallFailed(std::string message);
 private:
  struct Storage;
  void Initialize();
  void StartDownload(const GURL&, Install);
  void StartCheck(bool automatic);
  void ScheduleAutomaticCheck();
  void RootFetched(uint64_t, ServiceResponse);
  void NextRelease(uint64_t);
  void ReleaseFetched(uint64_t, update::Version, ServiceResponse);
  void NoteFetched(uint64_t, update::Version, ServiceResponse);
  void CatalogComplete(uint64_t);
  void Fetch(const GURL&, base::OnceCallback<void(ServiceResponse)>, size_t limit);
  void Fail(std::string message);
  void Notify();
  void UploadPending();
  void UploadComplete(uint64_t, std::string, ServiceResponse);
  void DownloadFinished(uint64_t, bool, std::string);
  void Verified(uint64_t, update::ArchiveResult);
  scoped_refptr<base::SequencedTaskRunner> io_;
  std::shared_ptr<Storage> storage_;
  std::unique_ptr<ServiceNetwork> network_;
  std::unique_ptr<UpdateDownload> download_;
  std::unique_ptr<update::Catalog> catalog_;
  std::optional<GURL> transport_trial_;
  std::vector<update::Version> versions_;
  size_t release_index_ = 0;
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
  bool ready_ = false;
  bool manual_pending_ = false;
  bool stopped_ = false;
  bool dismissed_ = false;
  bool upload_active_ = false;
  base::Time last_check_;
  base::OneShotTimer auto_timer_;
  base::OneShotTimer check_timer_;
  base::OneShotTimer retry_timer_;
  base::WeakPtrFactory<UpdateController> weak_factory_{this};
};
}  // namespace pen
#endif
