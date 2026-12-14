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
#ifndef PEN_BROWSER_UPDATE_SOURCES_H_
#define PEN_BROWSER_UPDATE_SOURCES_H_

#include <array>
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace pen::update {

inline constexpr size_t kSourceCandidateLimit = 2;
inline constexpr size_t kSourceRouteLimit = 12;
inline constexpr size_t kSourcePerServerLimit = 8;
inline constexpr int64_t kSourceSampleWindowUs = 3000000;
// Decimal 2,000,000 bit/s, not 2 Mibit/s. Equality is NOT a low sample.
inline constexpr uint64_t kSourceLowBytesPerSecond = 250000;
inline constexpr unsigned kSourceRequiredLowSamples = 2;

struct EndpointEvidence {
  std::string ip;
  std::string url;  // Exact original hostname URL, including after redirects.
  // Request start through HTTPS connect/TLS/response-header arrival (TTFB),
  // captured by OnResponseStarted, never full-body/probe completion elapsed.
  int64_t latency_us = -1;
  int status = 0;
  std::string etag;
  uint64_t total_bytes = 0;
  bool success = false;  // Valid headers/first byte; a 200 probe may be partial.
  bool identity_encoding = true;
  bool requested_one_byte_range = false;  // GET Range: bytes=0-0.
  bool has_content_range = false;
  uint64_t range_first = 0;
  uint64_t range_last = 0;
  uint64_t received_bytes = 0;  // Exactly one byte; never sample probe bandwidth.
};

struct RequestSource {
  size_t endpoint = 0;
  std::string ip;  // Connection routing only. NEVER substitute into the URL/SNI.
  bool secondary = false;
};

// Sequence-confined policy, no network, DNS, disk, logging or chunk ownership.
// Construct once per download from the vetted AMR hostname URL and DNS results.
// Candidates are at most two unique canonical IPs, inspecting at most 64 input
// addresses. Both probes use the SAME original hostname URL, TLS certificate
// checks, Host and SNI. Parent alone owns connection-level IP routing.
class SourcePolicy {
 public:
  SourcePolicy(std::string url, const std::vector<std::string>& resolved_ips);
  ~SourcePolicy();

  const std::string& url() const { return url_; }
  size_t candidate_count() const { return count_; }
  std::optional<RequestSource> candidate(size_t index) const;
  // Immutable probe preconditions for the parent's actual response validators.
  // Disabling a route does not erase them; cancellation suppresses new access.
  std::optional<EndpointEvidence> probe_evidence(size_t index) const;
  // One terminal probe result per candidate. Out-of-scope/duplicate/late
  // evidence is rejected. FinishProbe freezes primary choice; ties use DNS order.
  bool ObserveProbe(const EndpointEvidence& evidence);
  bool FinishProbe();
  std::optional<RequestSource> primary() const;

  // Call when the actual primary transfer starts, AFTER probes; use monotonic
  // microseconds. Feed only bytes from primary AMR transfer(s), never secondary,
  // probe or retry-discarded bytes. Tick with delta=0 as needed. Nonoverlapping
  // >=3s windows need positive byte progress and two consecutive low samples.
  // Clock regression or a >3s observation gap resets sampling (drops delta),
  // preventing stale/probe/stall intervals from enabling a second source.
  void BeginPrimary(int64_t now_us);
  void ObservePrimaryBytes(int64_t now_us, uint64_t delta_bytes);
  // Clears measurement/eligibility only, NEVER changes primary or active parts.
  void ResetBandwidth(int64_t now_us);

  // active_routes includes BOTH sources and all outstanding network requests.
  // Caller serializes selection+route registration, updating this count before
  // selecting again. No route is returned at >=12 or above the per-node cap.
  // Pass actual per-source counts; existing assignments are
  // immutable: this policy selects only NEW requests, not the baseline ramp.
  std::optional<RequestSource> SourceForNextRequest(size_t active_routes,
      size_t active_primary = 0, size_t active_secondary = 0);
  void SetTotalLimit(size_t limit);
  size_t routing_limit() const {
    return std::min(total_limit_, kSourcePerServerLimit *
        ((primary_failed_ ? 0 : 1) + (secondary_enabled() ? 1 : 0)));
  }
  void PrimaryFailed();
  bool PromoteSecondaryBeforeEntity();
  bool EnableSecondaryForTrial();  // Still requires matching validated probes.
  bool secondary_eligible() const;
  bool secondary_enabled() const;
  unsigned consecutive_low_samples() const { return low_samples_; }

  // Missing/changed/failed secondary is permanent for this operation, but
  // does not cancel primary or reset/reassign active parts. Parent must still
  // validate every in-flight response's range/strong ETag/length/identity before
  // accepting bytes, and retry rejected secondary parts against the primary.
  void DisableSecondary();
  // Invoke if the actual primary response is single/full-file fallback. Never
  // mix it with secondary bytes, even if probes previously supported ranges.
  // "Primary only" means one SERVER, not one connection: DownloadSchedule
  // remains the sole owner of single-connection fallback versus ranged ramp.
  void UsePrimaryOnly();
  void Cancel();  // Terminal: late probes/samples cannot revive this policy.

 private:
  struct Endpoint {
    std::string ip;
    std::optional<EndpointEvidence> evidence;
  };
  RequestSource Route(size_t index) const;
  void ClearSampling(int64_t now_us);
  std::string url_;
  std::array<Endpoint, kSourceCandidateLimit> endpoints_;
  size_t count_ = 0;
  std::optional<size_t> primary_;
  std::optional<size_t> secondary_;
  bool probes_finished_ = false;
  bool secondary_disabled_ = false;
  bool primary_only_ = false;
  bool cancelled_ = false;
  bool measuring_ = false;
  bool enabled_ = false;
  bool next_secondary_ = true;
  int64_t window_start_us_ = 0;
  int64_t last_observation_us_ = 0;
  uint64_t window_bytes_ = 0;
  unsigned low_samples_ = 0;
  size_t total_limit_ = kSourceRouteLimit;
  bool primary_failed_ = false;
  bool trial_dual_ = false;
};

}  // namespace pen::update
#endif  // PEN_BROWSER_UPDATE_SOURCES_H_
