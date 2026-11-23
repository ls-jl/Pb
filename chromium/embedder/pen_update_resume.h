// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
