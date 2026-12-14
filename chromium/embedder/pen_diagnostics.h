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
#ifndef PEN_DIAGNOSTICS_H_
#define PEN_DIAGNOSTICS_H_

#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "base/files/file_path.h"
#include "base/files/scoped_file.h"
#include "base/sequence_checker.h"
#include "base/time/time.h"
#include "base/values.h"

namespace pen {

// All functions, including construction/destruction, belong to a blocking IO
// worker. No UI/network work, subprocesses, streaming, or media capture occurs.
struct DiagnosticsGeometry {
  // Values already resolved by native command parsing. No derivation from cfg
  // or fallback to panel dimensions is performed by diagnostics.
  int width = 0;
  int height = 0;
  int rotation = -1;
  int panel_width = 0;
  int panel_height = 0;
  int viewport_width = 0;
  int viewport_height = 0;
  int output_x = -16385;
  int output_y = -16385;
  int output_width = 0;
  int output_height = 0;
  int touch_rotation = -1;
  std::string drm_mode;
  std::string browser_mode;
};

struct DiagnosticsInputs {
  // Trusted native paths, never renderer/user input. system_root permits
  // fixture trees; missing sources are omitted, never replaced with guesses.
  base::FilePath system_root{FILE_PATH_LITERAL("/")};
  base::FilePath cfg_path{FILE_PATH_LITERAL("/etc/miniapp/resources/cfg.json")};
  base::FilePath log_directory;
  DiagnosticsGeometry geometry;
  // Build-system metadata only. Numeric dotted versions or full git hashes.
  std::string app_build;
  std::string engine_build;
  // Supplied from the GPU process; classified, never emitted verbatim.
  std::string gpu_renderer;
  std::string gpu_vendor;
  // Explicit user submissions only; never a webpage title/input value. Text
  // with sensitive/ambiguous syntax is omitted, never partially redacted.
  // Description <=1000 ASCII characters, label <=80; see implementation for
  // conservative grammar. Unknown model is tagged source=user, verified=false.
  std::string user_model_label;
  std::string description;
  bool previous_run_only = false;
  bool read_kernel_log = false;  // READ_ALL only; no clear/console operations.
};

enum class DiagnosticsLogSource { kApp, kWeston, kKernel };
// Produces canonical event names only, not redacted copies of raw lines.
base::ListValue SanitizeDiagnosticsLog(std::string_view input,
                                     DiagnosticsLogSource source);
base::DictValue CollectDeviceDiagnostics(const DiagnosticsInputs& inputs);
// Private receipt identity for local deduplication only, never report content.
bool ReadPreviousFailure(const base::FilePath& log_directory, std::string* receipt_key);

enum class DeviceReportTrigger { kManual, kAutomatic };
struct DeviceReportOptions {
  DeviceReportTrigger trigger = DeviceReportTrigger::kManual;
  bool guest = false;
  // Native confirmation only; never supplied by a renderer or persisted in the
  // report. Allows one manual submission without enabling automatic consent.
  bool confirmed = false;
  // Private SHA-256 of the archived receipt. Never serialized into the report.
  std::string previous_receipt = {};
};

struct ServerIssue {
  std::string version;
  // Fixed codes: manifest_invalid, manifest_unavailable, no_amr,
  // multiple_amr, version_invalid, http_error, download_failed,
  // release_note_missing, release_note_empty, release_note_failed, invalid_amr.
  std::string reason;
  int amr_count = 0;
  int http_status = 0;
};

// Reprojects the snapshot through the allowlist (does not trust arbitrary dict
// fields). UUIDs are generated here, retained unchanged by the queue/retries.
base::DictValue BuildDeviceReport(const base::DictValue& snapshot,
                                 DeviceReportOptions options,
                                 base::Time now);
// Independent schema: ONLY event_id, time, kind, issues. No common envelope,
// current device app version, profile, session, consent epoch, or device data.
base::DictValue BuildServerIssueReport(const std::vector<ServerIssue>& issues,
                                      base::Time now);

struct DiagnosticsConsent {
  bool enabled = false;
  std::string epoch;
};

struct PendingDiagnostics {
  std::string event_id;
  std::string kind;
  base::Time created;
  base::Time retry_after;
  int attempts = 0;
  int last_http_status = 0;
  bool guest_ephemeral = false;
  // 401/404/413 are parked, not automatically retried. Clear or an explicit
  // new submission is required after configuration/payload correction.
  bool automatic_retry = true;
};

enum class DiagnosticsEnqueueResult {
  kQueued,
  kConsentRequired,
  kConsentChanged,
  kGuestAutomaticDenied,
  kThrottled,
  kInvalid,
  kStorageError,
};

// Private global directory, NOT a profile/Guest directory. Existing parent
// must exist. One sequence; cross-process operations serialize with flock.
// Queue: <=3 .json.gz files, <=12 MiB total, <=4 MiB each, <=7 days.
// Private consent/index are atomic mode0600 files; directory mode0700.
// Automatic device reports: same fingerprint <=1/hour, total <=3/UTC day.
// Server issues: per-issue 24h suppression, <=16 distinct issues per batch.
class DiagnosticsQueue {
 public:
  DiagnosticsQueue();
  ~DiagnosticsQueue();
  DiagnosticsQueue(const DiagnosticsQueue&) = delete;
  DiagnosticsQueue& operator=(const DiagnosticsQueue&) = delete;

  bool Open(const base::FilePath& private_directory);
  bool GetConsent(DiagnosticsConsent* consent);
  bool SetDeviceConsent(bool enabled, base::Time now);
  // Changes the epoch and clears ALL pending device reports. In-flight
  // network requests must also be cancelled by the parent on revocation.
  bool Revoke(base::Time now);
  // User clear action: all pending categories, same consent epoch and throttle
  // histories. Does not silently authorize any collection or reset rate limits.
  bool ClearPending(base::Time now);
  // Preserve device reports, launcher groups, consent and throttle history.
  bool ClearServerIssues(base::Time now);
  bool RetryPending(base::Time now);
  // expected_epoch MUST be captured by GetConsent BEFORE starting collection.
  // A revoke/re-enable cycle rejects the old snapshot even when enabled again.
  DiagnosticsEnqueueResult EnqueueDevice(const base::DictValue& snapshot,
                                         DeviceReportOptions options,
                                         const std::string& expected_epoch,
                                         base::Time now,
                                         std::string* event_id);
  DiagnosticsEnqueueResult EnqueueServerIssues(
      const std::vector<ServerIssue>& issues,
      base::Time now,
      std::string* event_id);
  bool List(base::Time now, std::vector<PendingDiagnostics>* pending);
  // Reads validated gzip BYTES (not a pathname the network service reopens).
  // Rechecks consent/expiry/schema. Never exposes the private index/status.
  bool ReadGzip(const std::string& event_id, base::Time now, std::string* gzip);
  bool Success(const std::string& event_id, base::Time now);
  // Retries keep event_id/body unchanged. Status is private, bounded; no
  // server response text, URLs, or tokens are accepted/stored.
  bool Failure(const std::string& event_id, int http_status, base::Time now,
               std::optional<base::Time> server_retry_after = std::nullopt);
  // Call on Guest exit as well as normal shutdown; crash-left Guest reports
  // are purged at Open, never resurrected on the next browser instance.
  bool ClearGuestReports(base::Time now);

 private:
  bool Load(base::Time now, base::DictValue* state,
            DiagnosticsConsent* consent);
  bool Save(const base::DictValue& state);
  bool RemoveRecords(base::DictValue* state, std::string_view kind, bool guest_only);
  DiagnosticsEnqueueResult Store(base::DictValue report,
                                DeviceReportOptions options,
                                base::Time now,
                                base::DictValue state,
                                const DiagnosticsConsent& consent,
                                std::string* event_id);
  base::ScopedFD directory_;
  base::ScopedFD lock_;
  SEQUENCE_CHECKER(sequence_checker_);
};

}  // namespace pen
#endif  // PEN_DIAGNOSTICS_H_
