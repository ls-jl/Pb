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
#include "pen_update_model.h"

#include <algorithm>
#include <limits>

namespace pen::update {
namespace {
bool Number(std::string_view text, uint64_t* value) {
  if (text.empty()) return false;
  *value = 0;
  for (char c : text) {
    if (c < '0' || c > '9' ||
        *value > (std::numeric_limits<uint64_t>::max() - (c - '0')) / 10)
      return false;
    *value = *value * 10 + (c - '0');
  }
  return true;
}
bool Basename(std::string_view name) {
  if (name.empty() || name == "." || name == ".." || name.size() > 255)
    return false;
  return std::all_of(name.begin(), name.end(), [](char c) {
    return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
           (c >= '0' && c <= '9') || c == '_' || c == '-' || c == '.';
  });
}
bool Root(std::string_view root) {
  auto scheme = root.starts_with("https://") ? 8u :
                root.starts_with("http://") ? 7u : 0u;
  if (!scheme) return false;
  size_t slash = root.find('/', scheme);
  if (slash == std::string_view::npos ||
      (root.substr(slash) != "/chromium/" && root.substr(slash) != "/chromium-test/"))
    return false;
  auto authority = root.substr(scheme, slash - scheme);
  if (authority.empty()) return false;
  // Canonical ASCII DNS/IPv4 authority only. No userinfo, escapes or aliases.
  size_t colon = authority.find(':');
  auto host = authority.substr(0, colon);
  if (host.empty() || host.front() == '.' || host.back() == '.') return false;
  for (char c : host) {
    if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') ||
          c == '.' || c == '-')) return false;
  }
  uint64_t port;
  return colon == std::string_view::npos ||
         (Number(authority.substr(colon + 1), &port) && port > 0 && port <= 65535);
}
std::string Trim(std::string text) {
  auto space = [](char c) { return c == ' ' || c == '\t' || c == '\r' || c == '\n'; };
  auto first = std::find_if_not(text.begin(), text.end(), space);
  auto last = std::find_if_not(text.rbegin(), text.rend(), space).base();
  return first < last ? std::string(first, last) : std::string();
}
bool StrongETag(std::string_view tag) {
  if (tag.size() < 2 || tag.size() > 1024 || tag.front() != '"' || tag.back() != '"')
    return false;
  for (char c : tag.substr(1, tag.size() - 2)) {
    if (c < 0x21 || c > 0x7e || c == '"') return false;
  }
  return true;
}
bool ContentRange(std::string_view text, uint64_t* first, uint64_t* last,
                  uint64_t* total) {
  if (!text.starts_with("bytes ")) return false;
  text.remove_prefix(6);
  size_t dash = text.find('-'), slash = text.find('/');
  return dash != std::string_view::npos && slash != std::string_view::npos && dash < slash &&
         Number(text.substr(0, dash), first) &&
         Number(text.substr(dash + 1, slash - dash - 1), last) &&
         Number(text.substr(slash + 1), total) && *first <= *last && *last < *total;
}
}  // namespace

std::optional<Version> Version::Parse(std::string_view text) {
  Version result;
  for (size_t i = 0; i < 3; ++i) {
    size_t dot = text.find('.');
    auto part = text.substr(0, dot);
    uint64_t value;
    if ((part.size() > 1 && part.front() == '0') || !Number(part, &value) ||
        value > std::numeric_limits<uint32_t>::max() ||
        (i < 2 ? dot == std::string_view::npos : dot != std::string_view::npos))
      return std::nullopt;
    result.parts[i] = static_cast<uint32_t>(value);
    if (i < 2) text.remove_prefix(dot + 1);
  }
  return result;
}
std::string Version::ToString() const {
  return std::to_string(parts[0]) + "." + std::to_string(parts[1]) + "." +
         std::to_string(parts[2]);
}

Link ClassifyHref(std::string_view root, std::string_view listing,
                  std::string_view href) {
  if (!Root(root) || href.empty() || href.size() > 2048 ||
      href.find_first_of("%\\?#\r\n\t ") != std::string_view::npos)
    return {};
  bool is_root = listing == root;
  Version version;
  if (!is_root) {
    if (!listing.starts_with(root) || !listing.ends_with('/')) return {};
    auto parsed = Version::Parse(listing.substr(root.size(), listing.size() - root.size() - 1));
    if (!parsed) return {};
    version = *parsed;
  }
  std::string url;
  if (href.starts_with("http://") || href.starts_with("https://")) {
    url = href;
  } else if (href.starts_with('/')) {
    if (href.starts_with("//")) return {};
    const size_t authority = root.find('/', root.find("://") + 3);
    url = std::string(root.substr(0, authority)) + std::string(href);
  } else {
    url = std::string(listing) + std::string(href);
  }
  if (!url.starts_with(listing)) return {};
  auto name = std::string_view(url).substr(listing.size());
  if (is_root) {
    if (!name.ends_with('/')) return {};
    auto parsed = Version::Parse(name.substr(0, name.size() - 1));
    if (!parsed) return {};
    return {LinkKind::kVersionDirectory, url, *parsed};
  }
  if (!Basename(name)) return {};
  if (name.ends_with(".amr")) return {LinkKind::kAmr, url, version};
  if (name == "release_note.md") return {LinkKind::kReleaseNote, url, version};
  return {};
}

Catalog::Catalog(std::string root, Version current)
    : root_(std::move(root)), current_(current) {}
Catalog::~Catalog() = default;
bool Catalog::AddVersionHref(std::string_view href) {
  auto link = ClassifyHref(root_, root_, href);
  if (link.kind != LinkKind::kVersionDirectory) return false;
  releases_.try_emplace(link.version, Release{link.version, link.url, {}, NoteStatus::kMissing, {}});
  return true;
}
bool Catalog::AddReleaseHref(Version version, std::string_view href) {
  auto it = releases_.find(version);
  if (it == releases_.end()) return false;
  auto link = ClassifyHref(root_, it->second.directory_url, href);
  if (link.kind == LinkKind::kAmr) it->second.amr_urls.insert(link.url);
  return link.kind == LinkKind::kAmr || link.kind == LinkKind::kReleaseNote;
}
void Catalog::SetNote(Version version, NoteStatus status, std::string text) {
  auto it = releases_.find(version);
  if (it == releases_.end()) return;
  it->second.note_status = status;
  it->second.note = status == NoteStatus::kAvailable ? Trim(std::move(text)) : "";
}
Selection Catalog::Select() const {
  Selection result;
  for (auto it = releases_.rbegin(); it != releases_.rend(); ++it) {
    const Release& release = it->second;
    if (release.version <= current_) continue;
    size_t count = release.amr_urls.size();
    auto issue = [&](ServerIssueKind kind) {
      result.issues.push_back({kind, release.directory_url, release.version, count});
    };
    if (count != 1) {
      if (count > 1) issue(ServerIssueKind::kMultipleArchives);
      continue;
    }
    if (!result.target) result.target = release;
    if (release.note_status == NoteStatus::kMissing) issue(ServerIssueKind::kMissingReleaseNote);
    else if (release.note_status == NoteStatus::kFailed) issue(ServerIssueKind::kFailedReleaseNote);
    else if (release.note_status == NoteStatus::kAvailable && release.note.empty())
      issue(ServerIssueKind::kEmptyReleaseNote);
  }
  if (result.target) {
    for (auto it = releases_.rbegin(); it != releases_.rend(); ++it) {
      const auto& release = it->second;
      if (release.version > current_ && release.version <= result.target->version &&
          release.amr_urls.size() == 1 && release.note_status == NoteStatus::kAvailable &&
          !release.note.empty()) result.notes.push_back({release.version, release.note});
    }
  }
  return result;
}

DownloadSchedule::DownloadSchedule(uint64_t chunk_bytes, uint64_t maximum_bytes,
                                   unsigned retries)
    : chunk_bytes_(chunk_bytes), maximum_bytes_(maximum_bytes), retries_(retries) {
  // Bound state allocation too, not just response bodies.
  if (!chunk_bytes || !maximum_bytes || maximum_bytes / chunk_bytes > 65536)
    state_ = DownloadState::kFailed;
}
DownloadSchedule::~DownloadSchedule() = default;
size_t DownloadSchedule::concurrency(int64_t now_ms) const {
  if (!parallel_ || single_) return 1;
  return 1 + static_cast<size_t>(std::min<int64_t>(concurrency_limit_-1,
      std::max<int64_t>(0, now_ms) / 1000));
}
void DownloadSchedule::SetConcurrencyLimit(size_t limit) {
  concurrency_limit_ = std::clamp<size_t>(limit,1,12);
}
bool DownloadSchedule::Restore(uint64_t total, const std::string& etag,
                                const std::vector<uint64_t>& complete_offsets) {
  if (!chunks_.empty() || initialized_ || state_ != DownloadState::kRunning ||
      !total || total > maximum_bytes_ || !StrongETag(etag)) return false;
  std::set<uint64_t> complete(complete_offsets.begin(),complete_offsets.end());
  if (complete.size() != complete_offsets.size()) return false;
  for (auto offset:complete) if (offset>=total || offset%chunk_bytes_) return false;
  for (uint64_t offset=0;offset<total;offset+=chunk_bytes_) {
    Chunk c; c.request.offset=offset; c.request.length=std::min(chunk_bytes_,total-offset);
    // Always re-fetch the first chunk to establish live server identity even
    // when every local chunk survived; never install from journal alone.
    if (offset && complete.contains(offset)) c.state=ChunkState::kComplete;
    chunks_.push_back(std::move(c));
  }
  total_=total; etag_=etag; initialized_=parallel_=true;
  return true;
}
bool DownloadSchedule::writers_drained() const {
  return std::none_of(chunks_.begin(), chunks_.end(), [](const Chunk& c) {
    return c.headers && !c.writer_done;
  });
}
std::vector<DownloadRequest> DownloadSchedule::Poll(int64_t now_ms) {
  std::vector<DownloadRequest> requests;
  if (state_ != DownloadState::kRunning) return requests;
  if (restart_single_) {
    if (!writers_drained()) return requests;
    chunks_.clear();
    total_ = 0;
    etag_.clear();
    parallel_ = false;
    single_ = true;
    initialized_ = false;
    restart_single_ = false;
  }
  if (chunks_.empty()) {
    Chunk chunk;
    chunk.request.length = single_ ? maximum_bytes_ : std::min(chunk_bytes_, maximum_bytes_);
    chunk.request.range = !single_;
    chunks_.push_back(std::move(chunk));
  }
  size_t active = std::count_if(chunks_.begin(), chunks_.end(), [](const Chunk& c) {
    return c.state == ChunkState::kNetwork || c.state == ChunkState::kWriting;
  });
  for (auto& chunk : chunks_) {
    if (active >= concurrency(now_ms)) break;
    if (chunk.state != ChunkState::kPending) continue;
    chunk.request.id = next_id_++;
    chunk.request.if_range = etag_;
    chunk.state = ChunkState::kNetwork;
    ++chunk.attempts;
    ++active;
    requests.push_back(chunk.request);
  }
  return requests;
}
HeaderAction DownloadSchedule::Reject() {
  state_ = DownloadState::kFailed;
  return HeaderAction::kReject;
}
HeaderAction DownloadSchedule::RestartSingle(Chunk& chunk) {
  chunk.state = ChunkState::kAbandoned;
  restart_single_ = true;
  return HeaderAction::kRestartSingle;
}
bool DownloadSchedule::RangeMatches(const DownloadRequest& request,
                                    const DownloadHeaders& h, uint64_t* total) const {
  if (!request.range || !request.length || h.status != 206 || !h.identity_encoding ||
      !h.content_length || !*h.content_length || *h.content_length > maximum_bytes_)
    return false;
  uint64_t first, last;
  return ContentRange(h.content_range, &first, &last, total) && *total <= maximum_bytes_ &&
         first == request.offset &&
         last == first + std::min(request.length, *total - first) - 1 &&
         *h.content_length == last - first + 1;
}
bool DownloadSchedule::ValidateParallelHeaders(uint64_t id, const DownloadHeaders& h) const {
  if (state_ != DownloadState::kRunning || !initialized_ || !parallel_ || single_ || restart_single_)
    return false;
  auto it = std::find_if(chunks_.begin(), chunks_.end(), [id](const Chunk& c) { return c.request.id == id; });
  if (it == chunks_.end() || it->state != ChunkState::kNetwork || it->headers) return false;
  uint64_t total;
  return RangeMatches(it->request, h, &total) && StrongETag(h.etag) &&
         total == total_ && h.etag == etag_;
}
HeaderAction DownloadSchedule::OnHeaders(uint64_t id, const DownloadHeaders& h) {
  if (state_ != DownloadState::kRunning) return HeaderAction::kReject;
  auto it = std::find_if(chunks_.begin(), chunks_.end(), [id](const Chunk& c) { return c.request.id == id; });
  if (it == chunks_.end() || it->state != ChunkState::kNetwork || it->headers)
    return HeaderAction::kReject;
  Chunk& c = *it;
  if (initialized_ && parallel_ && !single_) {
    if (!ValidateParallelHeaders(id, h)) return Reject();
    c.headers = true;
    return HeaderAction::kAccept;
  }
  if (!h.identity_encoding || !h.content_length || !*h.content_length ||
      *h.content_length > maximum_bytes_) return Reject();
  if (h.status == 200 && (!initialized_ || single_)) {
    if (!h.content_range.empty()) return Reject();
    if (initialized_ && total_ != *h.content_length) return Reject();
    single_ = true;
    total_ = *h.content_length;
    c.request.offset = 0;
    c.request.length = total_;
    c.request.range = false;
    c.headers = true;
    initialized_ = true;
    return HeaderAction::kAccept;
  }
  uint64_t total;
  if (!RangeMatches(c.request, h, &total)) return Reject();
  if (!StrongETag(h.etag)) return initialized_ ? Reject() : RestartSingle(c);
  if (initialized_ && (total_ != total || etag_ != h.etag)) return Reject();
  c.headers = true;
  c.request.length = *h.content_length;
  if (!initialized_) {
    initialized_ = true;
    parallel_ = true;
    etag_ = h.etag;
    total_ = total;
    for (uint64_t offset = c.request.length; offset < total; ) {
      Chunk next;
      next.request.offset = offset;
      next.request.length = std::min(chunk_bytes_, total - offset);
      offset += next.request.length;
      chunks_.push_back(std::move(next));
    }
  }
  return HeaderAction::kAccept;
}
void DownloadSchedule::Finish(Chunk& c) {
  if (state_ != DownloadState::kRunning || c.state != ChunkState::kWriting || !c.writer_done) return;
  if (!c.writer_ok) { state_ = DownloadState::kFailed; return; }
  if (!c.network_ok) {
    if (c.attempts > retries_) { state_ = DownloadState::kFailed; return; }
    c.state = ChunkState::kPending;
    c.request.id = 0;
    c.headers = c.writer_done = c.writer_ok = false;
    return;
  }
  c.state = ChunkState::kComplete;
  if (std::all_of(chunks_.begin(), chunks_.end(), [](const Chunk& row) {
        return row.state == ChunkState::kComplete;
      })) state_ = DownloadState::kReadyToVerify;
}
bool DownloadSchedule::OnNetworkComplete(uint64_t id, bool ok, uint64_t received) {
  for (auto& c : chunks_) {
    if (c.request.id != id || c.state != ChunkState::kNetwork) continue;
    c.state = ChunkState::kWriting;
    c.network_ok = ok && c.headers && received == c.request.length;
    // Without accepted headers there can be no queued writes to drain.
    if (!c.headers) { c.writer_done = true; c.writer_ok = true; }
    Finish(c);
    return state_ == DownloadState::kRunning || state_ == DownloadState::kReadyToVerify;
  }
  return false;
}
bool DownloadSchedule::OnWriterComplete(uint64_t id, bool ok) {
  for (auto& c : chunks_) {
    if (c.request.id != id || !c.headers || c.writer_done) continue;
    c.writer_done = true;
    c.writer_ok = ok;
    Finish(c);
    return state_ == DownloadState::kRunning || state_ == DownloadState::kReadyToVerify;
  }
  return false;
}
void DownloadSchedule::Cancel() { state_ = DownloadState::kCancelled; }
uint64_t DownloadSchedule::completed_bytes() const {
  uint64_t bytes = 0;
  for (const auto& c : chunks_) if (c.state == ChunkState::kComplete) bytes += c.request.length;
  return bytes;
}
std::optional<DownloadRequest> DownloadSchedule::request(uint64_t id) const {
  if (!id) return std::nullopt;
  for (const auto& c : chunks_) if (c.request.id == id) return c.request;
  return std::nullopt;
}
std::optional<ChunkState> DownloadSchedule::chunk_state(uint64_t id) const {
  if (!id) return std::nullopt;
  for (const auto& c : chunks_) if (c.request.id == id) return c.state;
  return std::nullopt;
}
}  // namespace pen::update
