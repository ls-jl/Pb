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
#ifndef PEN_BROWSER_UPDATE_RESUME_H_
#define PEN_BROWSER_UPDATE_RESUME_H_

#include <array>
#include <cstdint>
#include <functional>
#include <optional>
#include <string>
#include <vector>

namespace pen::update {
inline constexpr uint64_t kDownloadChunkBytes = 512 * 1024;
struct ResumeSnapshot {
  uint64_t total = 0;
  std::string etag;
  std::vector<uint64_t> complete_offsets;
};

// IO-sequence confined. The hasher reads an exact range using bounded memory;
// production supplies SHA-256. No network identity is inferred from file size.
class ResumeFile {
 public:
  using Digest = std::array<uint8_t, 32>;
  using Hasher = std::function<std::optional<Digest>(int, uint64_t, uint64_t)>;
  ResumeFile(std::string destination, std::string url, Hasher);
  ~ResumeFile();
  bool Open();
  bool Prepare(uint64_t total, std::string etag);
  bool Checkpoint(uint64_t offset, uint64_t length);
  bool Commit();
  // Invalidates resume identity, never a foreign inode. Partial data is not an
  // installable candidate. Pause/destruction close handles but retain evidence.
  void Invalidate();
  bool DiscardPartial();
  int fd() const { return fd_; }
  const ResumeSnapshot& snapshot() const { return snapshot_; }
 private:
  bool Save();
  bool Load();
  bool Owned(int fd) const;
  bool SameFile(const std::string& name, int fd) const;
  std::string destination_, url_, name_, part_, state_, lock_;
  Hasher hash_;
  int directory_ = -1, lock_fd_ = -1, fd_ = -1;
  bool final_ = false;
  ResumeSnapshot snapshot_;
  std::vector<std::optional<Digest>> hashes_;
};
}  // namespace pen::update
#endif
