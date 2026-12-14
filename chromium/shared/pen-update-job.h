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
// Native-only update handoff. Never populate these records from JS callbacks.
#ifndef PEN_UPDATE_JOB_H_
#define PEN_UPDATE_JOB_H_

#include <cstdint>
#include <string>
#include <vector>

namespace pen_update {
constexpr int kInstallExitCode = 71;
constexpr char kAppId[] = "8001237796221269";
constexpr char kPackageName[] = "verified.amr";
constexpr char kHelperName[] = "pen-update-install";
constexpr char kIntentName[] = "intent.json";
constexpr char kControlName[] = "control.json";
constexpr char kLockName[] = "session.lock";
constexpr char kResultName[] = "result.json";
constexpr char kActiveName[] = "active.json";

struct Process {
  int pid = 0;
  uint64_t start_ticks = 0;
};
struct Payload {
  std::string path;  // ZIP-validated relative regular-file entry, no symlinks.
  uint64_t size = 0;
  std::string sha256;
};
struct ReleaseFlags {
  bool browser_group_gone = false;
  bool gpu_group_gone = false;
  bool weston_group_gone = false;
  bool owned_planes_released = false;
  bool owned_modules_released = false;
};
// Native admission result. reason/missing are stable identifiers for the UI to
// localize, not permission overrides or a claim that an update was installed.
struct InstallAdmission {
  bool allowed = false;
  std::string reason;
  std::vector<std::string> missing;
};
struct InstallExitState {
  bool exited_normally = false;
  int code = 0;
  bool home_cancelled = false;
  ReleaseFlags release;
};
enum class InstallSafety { kRetainedFrameworkAB, kNoPackageReferences };
struct Job {
  InstallSafety safety = InstallSafety::kRetainedFrameworkAB;
  std::string job_id;       // 32 lowercase hex characters, fresh per attempt.
  std::string session;      // 32 lowercase hex characters, native session nonce.
  std::string current;      // Canonical MAJOR.MINOR.PATCH; no prerelease/build.
  std::string target;
  std::string sha256;       // Parent's ZIP-validated entire AMR SHA-256.
  uint64_t size = 0;
  uint64_t home_epoch = 0;
  std::vector<Process> consumers;  // Complete supervisor/browser/GPU/Weston set.
  Process framework;             // Shared MiniApp PID/birth, not a consumer.
  std::vector<Payload> payloads;  // EVERY expanded ZIP file; supplied by verifier.
  // Native PrepareIntent fills these, never accept them from a JS callback.
  std::string package_root, active_slot, current_payload_sha256, target_payload_sha256;
  uint64_t active_device = 0, active_inode = 0;
  ReleaseFlags release;
};
// control.json: {jobId,session,intentSha256,stage,homeEpoch}.
// Stages: helper_ready -> update_install -> installing -> complete/error.
// cancelled is terminal. All writers MUST hold flock(LOCK_EX) on
// <workdir>/updates/session.lock (one lock across ALL jobs),
// compare jobId/session/intentSha256 and homeEpoch, then atomically replace the
// 0600 control AND updates/active.json, fsync both 0700 directories. Parent alone commits
// update_install after normal exit 71 and its complete native release fence.
// Home increments homeEpoch and cancels before installing; after installing it
// suppresses relaunch but cannot undo an already-submitted framework install.
// Never delete a verified AMR on failure. No retry by the one-shot helper.
}
#endif
