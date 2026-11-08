// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_UPDATE_ARCHIVE_H_
#define PEN_BROWSER_UPDATE_ARCHIVE_H_

#include <atomic>
#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "base/files/file_path.h"
#include "pen_update_model.h"

namespace pen::update {
inline constexpr char kUpdateAppId[] = "8001779591038450";
enum class ArchiveError {
  kNone, kCancelled, kFile, kZip, kPath, kDuplicate, kLimit,
  kCrc, kMetadata, kAppIdentity, kStartup, kRuntime, kBinding
};
struct ArchiveFileFact {
  std::string path;
  uint64_t size = 0;
  std::string sha256;
};
struct ArchiveResult {
  ArchiveError error = ArchiveError::kFile;
  std::string app_id;
  Version target_version;
  uint64_t archive_size = 0;
  std::string archive_sha256;
  std::string launch_contract_sha256;
  std::vector<ArchiveFileFact> files;
  bool ok() const { return error == ArchiveError::kNone; }
  // Facts establish ZIP integrity/manifest consistency, NOT publisher identity.
  // No standalone publishing signature exists in the current package format.
};
struct ArchiveLimits {
  uint64_t archive_bytes = 0xffffffffULL;  // ZIP32 only; reject ZIP64 safely.
  uint64_t entry_bytes = 4ULL * 1024 * 1024 * 1024;
  uint64_t total_bytes = 8ULL * 1024 * 1024 * 1024;
  uint64_t metadata_bytes = 16 * 1024 * 1024;
  size_t entries = 20000;
};
// Blocking IO-worker entry point. Parent posts via ThreadPool MayBlock and
// replies to its owning sequence; no UI/network/install side effects here.
// Call ONLY after DownloadSchedule::kReadyToVerify and all file writes closed.
// Keep the private temporary file immutable through installer handoff. The
// installer must recheck archive_sha256/size immediately before consuming it.
// cancel must outlive the worker. A cancelled result never contains success.
ArchiveResult VerifyUpdateArchive(const base::FilePath& path,
                                  Version expected_version,
                                  const std::atomic_bool* cancel = nullptr,
                                  const ArchiveLimits& limits = {});
}  // namespace pen::update
#endif  // PEN_BROWSER_UPDATE_ARCHIVE_H_
