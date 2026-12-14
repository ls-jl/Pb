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
inline constexpr char kUpdateAppId[] = "8001237796221269";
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
