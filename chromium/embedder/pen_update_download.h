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
#ifndef PEN_BROWSER_UPDATE_DOWNLOAD_H_
#define PEN_BROWSER_UPDATE_DOWNLOAD_H_
#include <atomic>
#include <map>
#include <memory>
#include <set>
#include "base/files/file_path.h"
#include "base/functional/callback.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/weak_ptr.h"
#include "base/task/sequenced_task_runner.h"
#include "base/time/time.h"
#include "base/timer/timer.h"
#include "pen_browser/pen_update_model.h"
#include "pen_browser/pen_update_sources.h"
#include "pen_browser/pen_update_resume.h"
#include "url/gurl.h"

namespace pen {
class ServiceNetwork;
struct ServiceResponse;
struct DownloadProgress {
  uint64_t received = 0;
  uint64_t total = 0;
  unsigned concurrent = 1;
  bool single_connection = false;
  double bytes_per_second = 0;
  unsigned active_servers = 1;
  bool comparing_servers = false;
  uint64_t resumed_bytes = 0;
};
class UpdateDownload final {
 public:
  using ProgressCallback = base::RepeatingCallback<void(DownloadProgress)>;
  using CompletionCallback = base::OnceCallback<void(bool, std::string)>;
  UpdateDownload(ServiceNetwork*, scoped_refptr<base::SequencedTaskRunner> io);
  ~UpdateDownload();
  // Browser-sequence, one Start per instance. |network| must outlive this
  // instance. The supplied IO sequence must remain usable through completion.
  // Parent must be owned, mode0700, not a symlink. The deterministic private
  // .part/.resume cache is locked, rehashed and remotely revalidated. Success
  // atomically publishes the fsynced candidate for the separate archive verifier.
  void Start(const GURL&, const base::FilePath&, ProgressCallback, CompletionCallback);
  // Aborts transport immediately; the single completion follows queued file
  // work drains. Keeps only durable complete chunks for explicit future resume,
  // including Home/process restart. Never installs while cancelled/backgrounded.
  void Cancel();
 private:
  class Stream;
  struct Disk;
  void ServersResolved(std::vector<std::string>);
  void ProbeComplete(size_t index, ServiceResponse);
  void FinishProbes();
  void BeginTransfer();
  void PrimaryProgress(uint64_t chunk_offset, uint64_t received);
  void Poll();
  void StartRequest(update::DownloadRequest);
  void Headers(uint64_t, update::HeaderAction, int status);
  void Complete(uint64_t, bool success, uint64_t bytes);
  void Checkpoint(uint64_t, bool success, uint64_t bytes);
  void Throttled(uint64_t, std::string retry_after);
  void Finish(bool success, std::string reason);
  void PublishProgress();
  int64_t Elapsed() const;
  raw_ptr<ServiceNetwork> network_;
  scoped_refptr<base::SequencedTaskRunner> io_;
  std::shared_ptr<Disk> disk_;
  update::DownloadSchedule schedule_{update::kDownloadChunkBytes, 1024ULL*1024*1024, 2};
  std::map<uint64_t, std::unique_ptr<Stream>> streams_;
  std::unique_ptr<update::SourcePolicy> sources_;
  std::map<std::string, update::EndpointEvidence> probe_evidence_;
  std::set<uint64_t> probe_requests_;
  std::map<uint64_t, uint64_t> primary_progress_;
  size_t probes_remaining_ = 0;
  base::TimeTicks started_;
  base::OneShotTimer probe_deadline_;
  base::RepeatingTimer ramp_;
  base::RepeatingTimer progress_timer_;
  GURL url_;
  ProgressCallback progress_;
  CompletionCallback completed_;
  bool single_ = false;
  bool disk_ready_ = false;
  bool servers_ready_ = false;
  bool transferring_ = false;
  bool finishing_ = false;
  uint64_t resumed_bytes_ = 0;
  int64_t retry_not_before_ms_ = 0;
  unsigned throttle_count_ = 0;
  std::set<uint64_t> throttled_requests_;
  bool trial_full_concurrency_ = false;
  int64_t last_trial_log_ms_ = -2000;
  size_t peak_primary_transfers_ = 0, peak_secondary_transfers_ = 0;
  base::WeakPtrFactory<UpdateDownload> weak_factory_{this};
};
}  // namespace pen
#endif
