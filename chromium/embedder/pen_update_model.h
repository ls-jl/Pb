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
#ifndef PEN_BROWSER_UPDATE_MODEL_H_
#define PEN_BROWSER_UPDATE_MODEL_H_

#include <array>
#include <compare>
#include <cstddef>
#include <cstdint>
#include <map>
#include <optional>
#include <set>
#include <string>
#include <string_view>
#include <vector>

namespace pen::update {

struct Version {
  std::array<uint32_t, 3> parts{};
  static std::optional<Version> Parse(std::string_view text);
  std::string ToString() const;
  auto operator<=>(const Version&) const = default;
};

enum class LinkKind { kRejected, kVersionDirectory, kAmr, kReleaseNote };
struct Link {
  LinkKind kind = LinkKind::kRejected;
  std::string url;
  Version version;
};
// root must be a canonical http(s) origin plus /chromium/. Pass raw hrefs,
// before URL resolution (which would erase traversal evidence). No decoding.
Link ClassifyHref(std::string_view root, std::string_view listing_url,
                  std::string_view href);

enum class ServerIssueKind {
  kMultipleArchives, kMissingReleaseNote,
  kEmptyReleaseNote, kFailedReleaseNote
};
// Anonymous reporting payload: server coordinates only; never attach browser,
// profile, device, navigation, local paths, response bodies or request headers.
struct ServerIssue {
  ServerIssueKind kind;
  std::string release_url;
  Version version;
  size_t distinct_archives = 0;
};
enum class NoteStatus { kMissing, kPending, kAvailable, kFailed };
struct Release {
  Version version;
  std::string directory_url;
  std::set<std::string> amr_urls;
  NoteStatus note_status = NoteStatus::kMissing;
  std::string note;
};
struct NoteSection { Version version; std::string text; };
struct Selection {
  std::optional<Release> target;
  std::vector<NoteSection> notes;
  std::vector<ServerIssue> issues;
};
// Caller supplies package.json version, not Chromium's engine version.
class Catalog {
 public:
  Catalog(std::string root, Version current);
  ~Catalog();
  bool AddVersionHref(std::string_view href);
  bool AddReleaseHref(Version version, std::string_view href);
  void SetNote(Version version, NoteStatus status, std::string text = {});
  const std::map<Version, Release>& releases() const { return releases_; }
  // Zero AMRs means publication may still be in progress: no automatic issue.
  Selection Select() const;
 private:
  std::string root_;
  Version current_;
  std::map<Version, Release> releases_;
};

enum class ChunkState { kPending, kNetwork, kWriting, kComplete, kAbandoned };
enum class DownloadState { kRunning, kCancelled, kFailed, kReadyToVerify };
struct DownloadRequest {
  uint64_t id = 0;
  uint64_t offset = 0;
  uint64_t length = 0;
  bool range = true;
  std::string if_range;  // Strong ETag, empty only for initial probe.
};
struct DownloadHeaders {
  int status = 0;
  std::optional<uint64_t> content_length;
  std::string content_range;
  std::string etag;
  bool identity_encoding = true;
};
enum class HeaderAction { kAccept, kRestartSingle, kReject };

// Sequence-confined state machine used by the actual network/writer owner.
// now_ms is monotonic time since download start. Call Poll on start, on a
// one-second timer, and after completions. Bound network bodies to request.length.
// Never write a body before OnHeaders accepts it. Read request(id) afterwards
// for the effective length (a probe may receive 200). Writes are positional.
// OnNetworkComplete follows ALL queued writes; OnWriterComplete acknowledges
// their completion (including failures). Retry overwrites the entire chunk.
// kRestartSingle means abort the request and do NOT reuse its bytes. Poll emits
// the non-Range retry only after all writers have drained. Truncate/reset the
// owned temporary file before starting that retry. Cancel/failed states require
// the parent to abort loaders and drain writers before deleting the file.
class DownloadSchedule {
 public:
  explicit DownloadSchedule(uint64_t chunk_bytes = 4 * 1024 * 1024,
                            uint64_t maximum_bytes = 4ULL * 1024 * 1024 * 1024,
                            unsigned retries = 2);
  ~DownloadSchedule();
  std::vector<DownloadRequest> Poll(int64_t now_ms);
  // Nonmutating preflight for secondary responses once the primary has fixed
  // range/strong-ETag/size preconditions. On false, write nothing, disable that
  // source and call OnNetworkComplete(id, false, 0) to retry on primary. This
  // does not poison the schedule or change any other active chunk.
  bool ValidateParallelHeaders(uint64_t id, const DownloadHeaders& headers) const;
  HeaderAction OnHeaders(uint64_t id, const DownloadHeaders& headers);
  bool OnNetworkComplete(uint64_t id, bool ok, uint64_t received_bytes);
  bool OnWriterComplete(uint64_t id, bool ok);
  void Cancel();
  bool Restore(uint64_t total, const std::string& etag,
               const std::vector<uint64_t>& complete_offsets);
  void SetConcurrencyLimit(size_t limit);
  DownloadState state() const { return state_; }
  uint64_t total_bytes() const { return total_; }
  const std::string& entity_tag() const { return etag_; }
  uint64_t completed_bytes() const;
  // Read AFTER kAccept: an initial ranged probe may receive a full-file 200.
  std::optional<DownloadRequest> request(uint64_t id) const;
  size_t concurrency(int64_t now_ms) const;
  bool writers_drained() const;
  std::optional<ChunkState> chunk_state(uint64_t id) const;
 private:
  struct Chunk {
    DownloadRequest request;
    ChunkState state = ChunkState::kPending;
    unsigned attempts = 0;
    bool headers = false;
    bool network_ok = false;
    bool writer_done = false;
    bool writer_ok = false;
  };
  void Finish(Chunk& chunk);
  bool RangeMatches(const DownloadRequest& request, const DownloadHeaders& headers,
                    uint64_t* total) const;
  HeaderAction Reject();
  HeaderAction RestartSingle(Chunk& chunk);
  const uint64_t chunk_bytes_;
  const uint64_t maximum_bytes_;
  const unsigned retries_;
  uint64_t next_id_ = 1;
  uint64_t total_ = 0;
  bool initialized_ = false;
  bool parallel_ = false;
  bool single_ = false;
  bool restart_single_ = false;
  std::string etag_;
  size_t concurrency_limit_ = 8;
  std::vector<Chunk> chunks_;
  DownloadState state_ = DownloadState::kRunning;
};

}  // namespace pen::update
#endif  // PEN_BROWSER_UPDATE_MODEL_H_
