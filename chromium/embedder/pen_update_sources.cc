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
#include "pen_update_sources.h"

#include <algorithm>
#include <arpa/inet.h>
#include <limits>
#include <span>
#include <string_view>

namespace pen::update {
namespace {
constexpr size_t kMaximumDnsInputs = 64;
constexpr size_t kMaximumUrlBytes = 2048;
constexpr size_t kMaximumETagBytes = 1024;
static_assert(kSourceLowBytesPerSecond * 4 == 1000000);

std::optional<std::string> CanonicalIp(std::string_view ip) {
  if (ip.empty() || ip.size() >= INET6_ADDRSTRLEN ||
      ip.find('\0') != std::string_view::npos) return std::nullopt;
  std::string input(ip);
  in_addr v4{};
  in6_addr v6{};
  std::array<char, INET6_ADDRSTRLEN> text{};
  if (inet_pton(AF_INET, input.c_str(), &v4) == 1) {
    uint32_t host = ntohl(v4.s_addr);
    if (!host || host == 0xffffffff || (host >> 28) == 0xe) return std::nullopt;
    if (!inet_ntop(AF_INET, &v4, text.data(), text.size())) return std::nullopt;
    return std::string(text.data());
  }
  if (inet_pton(AF_INET6, input.c_str(), &v6) != 1 ||
      IN6_IS_ADDR_UNSPECIFIED(&v6) || IN6_IS_ADDR_MULTICAST(&v6)) return std::nullopt;
  if (IN6_IS_ADDR_V4MAPPED(&v6)) {
    uint32_t address = 0;
    for (const auto octet : std::span(v6.s6_addr).last<4>())
      address = (address << 8) | octet;
    v4.s_addr = htonl(address);
    if (!inet_ntop(AF_INET, &v4, text.data(), text.size())) return std::nullopt;
    return CanonicalIp(text.data());
  }
  if (!inet_ntop(AF_INET6, &v6, text.data(), text.size())) return std::nullopt;
  return std::string(text.data());
}

bool StrongETag(std::string_view tag) {
  if (tag.size() < 2 || tag.size() > kMaximumETagBytes ||
      tag.front() != '"' || tag.back() != '"') return false;
  for (unsigned char c : tag.substr(1, tag.size() - 2)) {
    if (c < 0x21 || c > 0x7e || c == '"') return false;
  }
  return true;
}
bool RangeProbe(const EndpointEvidence& e) {
  return e.success && e.latency_us >= 0 && e.requested_one_byte_range &&
         e.identity_encoding && e.status == 206 && e.has_content_range &&
         e.range_first == 0 && e.range_last == 0 && e.received_bytes == 1 &&
         e.total_bytes > 0;
}
bool SuccessfulProbe(const EndpointEvidence& e) {
  if (RangeProbe(e)) return true;
  // Header-arrival TTFB can favor a server ignoring Range; it stays primary-only.
  // Probe bodies remain bounded to one byte; body completion is not latency.
  return e.success && e.latency_us >= 0 && e.requested_one_byte_range &&
         e.identity_encoding && e.status == 200 && !e.has_content_range &&
         e.received_bytes == 1 && e.total_bytes > 0;
}
}  // namespace

SourcePolicy::SourcePolicy(std::string url, const std::vector<std::string>& resolved_ips)
    : url_(url.size() <= kMaximumUrlBytes ? std::move(url) : std::string()) {
  if (url_.empty() || url_.size() > kMaximumUrlBytes) return;
  size_t inspect = std::min(kMaximumDnsInputs, resolved_ips.size());
  for (size_t i = 0; i < inspect && count_ < endpoints_.size(); ++i) {
    auto ip = CanonicalIp(resolved_ips[i]);
    if (!ip) continue;
    bool duplicate = false;
    for (size_t j = 0; j < count_; ++j) if (endpoints_[j].ip == *ip) duplicate = true;
    if (!duplicate) endpoints_[count_++].ip = std::move(*ip);
  }
}
SourcePolicy::~SourcePolicy() = default;

RequestSource SourcePolicy::Route(size_t index) const {
  return {index, endpoints_[index].ip, secondary_ && *secondary_ == index};
}
std::optional<RequestSource> SourcePolicy::candidate(size_t index) const {
  if (cancelled_ || index >= count_) return std::nullopt;
  return Route(index);
}
std::optional<EndpointEvidence> SourcePolicy::probe_evidence(size_t index) const {
  if (cancelled_ || index >= count_) return std::nullopt;
  return endpoints_[index].evidence;
}
bool SourcePolicy::ObserveProbe(const EndpointEvidence& evidence) {
  if (cancelled_ || probes_finished_ || evidence.url != url_ ||
      evidence.etag.size() > kMaximumETagBytes) return false;
  auto ip = CanonicalIp(evidence.ip);
  if (!ip) return false;
  for (size_t i = 0; i < count_; ++i) {
    auto& endpoint = endpoints_[i];
    if (endpoint.ip != *ip) continue;
    if (endpoint.evidence) return false;
    endpoint.evidence = evidence;
    endpoint.evidence->ip = endpoint.ip;
    return true;
  }
  return false;
}
bool SourcePolicy::FinishProbe() {
  if (cancelled_ || probes_finished_) return false;
  probes_finished_ = true;
  for (size_t i = 0; i < count_; ++i) {
    const auto& e = endpoints_[i].evidence;
    if (!e || !SuccessfulProbe(*e)) continue;
    if (!primary_ || e->latency_us < endpoints_[*primary_].evidence->latency_us) primary_ = i;
  }
  if (!primary_) return false;
  const auto& primary = *endpoints_[*primary_].evidence;
  primary_only_ = primary_only_ || !RangeProbe(primary) || !StrongETag(primary.etag);
  if (!primary_only_ && !secondary_disabled_) {
    for (size_t i = 0; i < count_; ++i) {
      const auto& e = endpoints_[i].evidence;
      if (i != *primary_ && e && RangeProbe(*e) && StrongETag(e->etag) &&
          e->etag == primary.etag && e->total_bytes == primary.total_bytes)
        secondary_ = i;
    }
  }
  return true;
}
std::optional<RequestSource> SourcePolicy::primary() const {
  if (cancelled_ || !primary_) return std::nullopt;
  return Route(*primary_);
}
bool SourcePolicy::secondary_eligible() const {
  return !cancelled_ && probes_finished_ && secondary_.has_value() &&
         !primary_only_ && !secondary_disabled_;
}
bool SourcePolicy::secondary_enabled() const { return secondary_eligible() && enabled_; }

void SourcePolicy::ClearSampling(int64_t now_us) {
  window_start_us_ = last_observation_us_ = now_us;
  window_bytes_ = 0;
  low_samples_ = 0;
  enabled_ = false;
  next_secondary_ = true;
  measuring_ = !cancelled_ && primary_.has_value() && now_us >= 0;
}
void SourcePolicy::BeginPrimary(int64_t now_us) { ClearSampling(now_us); }
void SourcePolicy::ResetBandwidth(int64_t now_us) { ClearSampling(now_us); }
void SourcePolicy::ObservePrimaryBytes(int64_t now_us, uint64_t delta_bytes) {
  if (cancelled_ || !measuring_ || primary_only_ || primary_failed_ || trial_dual_) return;
  if (now_us < 0 || now_us < last_observation_us_ ||
      now_us - last_observation_us_ > kSourceSampleWindowUs ||
      delta_bytes > std::numeric_limits<uint64_t>::max() - window_bytes_) {
    ClearSampling(now_us);
    return;
  }
  last_observation_us_ = now_us;
  window_bytes_ += delta_bytes;
  int64_t elapsed = now_us - window_start_us_;
  if (elapsed < kSourceSampleWindowUs) return;
  // 250000 B/s = one byte per four microseconds. This exact integer comparison
  // avoids rounding equality into "low" and cannot overflow for large bursts.
  uint64_t elapsed_us = static_cast<uint64_t>(elapsed);
  uint64_t minimum_not_low = elapsed_us / 4 + (elapsed_us % 4 != 0);
  bool low = window_bytes_ < minimum_not_low;
  low_samples_ = low ? std::min(kSourceRequiredLowSamples, low_samples_ + 1) : 0;
  enabled_ = low_samples_ >= kSourceRequiredLowSamples;
  window_start_us_ = now_us;
  window_bytes_ = 0;
}
void SourcePolicy::SetTotalLimit(size_t limit) {
  total_limit_ = limit == 8 ? 8 : kSourceRouteLimit;
}
void SourcePolicy::PrimaryFailed() {
  if (secondary_eligible()) { primary_failed_=true; enabled_=true; }
}
bool SourcePolicy::PromoteSecondaryBeforeEntity() {
  if (!secondary_eligible()) return false;
  // Caller has no accepted entity/body yet, hence no parallel frame/route
  // ownership to relabel. The failed former primary is not retried this job.
  std::swap(primary_,secondary_);
  primary_failed_=false; secondary_disabled_=true; trial_dual_=false; enabled_=false;
  return true;
}
bool SourcePolicy::EnableSecondaryForTrial() {
  if (!secondary_eligible()) return false;
  trial_dual_=enabled_=true; return true;
}
std::optional<RequestSource> SourcePolicy::SourceForNextRequest(size_t active_routes,
    size_t active_primary, size_t active_secondary) {
  if (cancelled_ || !primary_ || active_routes >= total_limit_) return std::nullopt;
  const bool primary_available = !primary_failed_ && active_primary < kSourcePerServerLimit;
  const bool secondary_available = secondary_enabled() && active_secondary < kSourcePerServerLimit;
  if (!primary_available && !secondary_available) return std::nullopt;
  size_t next = secondary_available && (next_secondary_ || !primary_available) ?
      *secondary_ : *primary_;
  next_secondary_ = !next_secondary_;
  return Route(next);
}
void SourcePolicy::DisableSecondary() {
  secondary_disabled_ = true;
  enabled_ = false;
}
void SourcePolicy::UsePrimaryOnly() {
  primary_only_ = true;
  DisableSecondary();
  measuring_ = false;
}
void SourcePolicy::Cancel() {
  cancelled_ = true;
  enabled_ = false;
  measuring_ = false;
}
}  // namespace pen::update
