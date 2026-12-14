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

#include <cassert>
#include <iostream>
#include <limits>

using namespace pen::update;
namespace {
constexpr char kUrl[] = "https://updates.example/chromium/1.2.3/browser.amr";
constexpr char kFirst[] = "192.0.2.1";
constexpr char kSecond[] = "192.0.2.2";
EndpointEvidence Evidence(std::string ip, int64_t latency = 100) {
  EndpointEvidence e;
  e.ip = std::move(ip);
  e.url = kUrl;
  e.latency_us = latency;
  e.status = 206;
  e.etag = "\"representation\"";
  e.total_bytes = 100000000;
  e.success = true;
  e.requested_one_byte_range = true;
  e.has_content_range = true;
  e.received_bytes = 1;
  return e;
}
void Probes(SourcePolicy& policy) {
  assert(policy.ObserveProbe(Evidence(kFirst, 100)));
  assert(policy.ObserveProbe(Evidence(kSecond, 200)));
  assert(policy.FinishProbe());
  assert(policy.primary()->ip == kFirst);
}
void TwoLow(SourcePolicy& policy, int64_t start = 0) {
  policy.BeginPrimary(start);
  policy.ObservePrimaryBytes(start + 3000000, 749999);
  assert(!policy.secondary_enabled());
  policy.ObservePrimaryBytes(start + 6000000, 749999);
}
void CannotMix(const EndpointEvidence& secondary) {
  SourcePolicy policy(kUrl, {kFirst, kSecond});
  assert(policy.ObserveProbe(Evidence(kFirst)));
  assert(policy.ObserveProbe(secondary));
  assert(policy.FinishProbe());
  TwoLow(policy);
  assert(!policy.secondary_eligible() && !policy.secondary_enabled());
  assert(policy.SourceForNextRequest(1)->ip == kFirst);
}
}

int main() {
  static_assert(kSourceLowBytesPerSecond == 250000);
  static_assert(kSourceSampleWindowUs == 3000000 && kSourceRequiredLowSamples == 2);
  static_assert(kSourceRouteLimit == 12 && kSourcePerServerLimit == 8 && kSourceCandidateLimit == 2);
  SourcePolicy empty(kUrl, {});
  assert(!empty.FinishProbe() && !empty.primary() && !empty.SourceForNextRequest(0));
  SourcePolicy invalid(kUrl, {"", "host.example", "127.1", "192.0.2.1:443", "01.2.3.4",
                               "0.0.0.0", "::", "224.0.0.1", "ff02::1", "fe80::1%eth0"});
  assert(invalid.candidate_count() == 0);
  SourcePolicy long_url(std::string(2049, 'x'), {kFirst});
  assert(long_url.candidate_count() == 0);
  SourcePolicy mapped(kUrl, {kFirst, "::ffff:192.0.2.1", kFirst});
  assert(mapped.candidate_count() == 1);
  assert(mapped.ObserveProbe(Evidence("::ffff:192.0.2.1")) && mapped.FinishProbe());
  TwoLow(mapped);
  assert(!mapped.secondary_enabled() && mapped.SourceForNextRequest(7)->ip == kFirst);
  SourcePolicy v6(kUrl, {"2001:0DB8:0:0:0:0:0:1", "2001:db8::1", "2001:db8::2", kFirst});
  assert(v6.candidate_count() == 2 && v6.candidate(0)->ip == "2001:db8::1");
  assert(!v6.candidate(2));
  assert(v6.ObserveProbe(Evidence("2001:db8::1", 200)));
  assert(v6.ObserveProbe(Evidence("2001:db8::2", 100)));
  assert(v6.FinishProbe() && v6.primary()->endpoint == 1);
  std::vector<std::string> many(64, "invalid");
  many.push_back(kFirst);
  SourcePolicy bounded(kUrl, many);
  assert(bounded.candidate_count() == 0);

  SourcePolicy fastest(kUrl, {kFirst, kSecond, "192.0.2.3"});
  assert(fastest.candidate_count() == 2);
  assert(!fastest.ObserveProbe(Evidence("192.0.2.3")));
  assert(fastest.ObserveProbe(Evidence(kFirst, 200)));
  assert(!fastest.ObserveProbe(Evidence(kFirst, 1)));  // Duplicate cannot rewrite TTFB.
  assert(fastest.ObserveProbe(Evidence(kSecond, 100)));
  assert(fastest.FinishProbe() && fastest.primary()->endpoint == 1);
  assert(fastest.url() == kUrl && fastest.secondary_eligible());
  assert(!fastest.FinishProbe() && !fastest.ObserveProbe(Evidence(kSecond)));
  SourcePolicy tie(kUrl, {kFirst, kSecond});
  assert(tie.ObserveProbe(Evidence(kSecond)) && tie.ObserveProbe(Evidence(kFirst)));
  assert(tie.FinishProbe() && tie.primary()->endpoint == 0);
  SourcePolicy missing(kUrl, {kFirst, kSecond});
  assert(missing.ObserveProbe(Evidence(kFirst)) && missing.FinishProbe());
  TwoLow(missing);
  assert(!missing.secondary_enabled() && missing.SourceForNextRequest(0)->ip == kFirst);
  SourcePolicy failed_first(kUrl, {kFirst, kSecond});
  auto failed = Evidence(kFirst, 1); failed.success = false;
  assert(failed_first.ObserveProbe(failed));
  assert(failed_first.ObserveProbe(Evidence(kSecond, 200)));
  assert(failed_first.FinishProbe() && failed_first.primary()->ip == kSecond);

  for (int fault = 0; fault < 15; ++fault) {
    auto e = Evidence(kSecond, 200);
    if (fault == 0) e.status = 404;
    if (fault == 1) e.etag = "\"different\"";
    if (fault == 2) e.total_bytes++;
    if (fault == 3) e.etag = "W/\"representation\"";
    if (fault == 4) e.etag.clear();
    if (fault == 5) e.identity_encoding = false;
    if (fault == 6) e.success = false;
    if (fault == 7) e.has_content_range = false;
    if (fault == 8) e.requested_one_byte_range = false;
    if (fault == 9) e.range_first = 1;
    if (fault == 10) e.range_last = 1;
    if (fault == 11) e.received_bytes = 2;
    if (fault == 12) e.latency_us = -1;
    if (fault == 13) e.total_bytes = 0;
    if (fault == 14) { e.status = 200; e.has_content_range = false; }
    CannotMix(e);
  }
  SourcePolicy wrong_url(kUrl, {kFirst, kSecond});
  auto other_url = Evidence(kSecond); other_url.url += "?different";
  assert(!wrong_url.ObserveProbe(other_url));
  auto long_tag = Evidence(kSecond); long_tag.etag.assign(1025, 'x');
  assert(!wrong_url.ObserveProbe(long_tag));
  assert(wrong_url.ObserveProbe(Evidence(kFirst)) && wrong_url.FinishProbe());
  assert(!wrong_url.secondary_eligible());

  for (int fallback = 0; fallback < 2; ++fallback) {
    SourcePolicy policy(kUrl, {kFirst, kSecond});
    auto first = Evidence(kFirst);
    if (fallback == 0) { first.status = 200; first.has_content_range = false; }
    else first.etag = "W/\"representation\"";
    assert(policy.ObserveProbe(first) && policy.ObserveProbe(Evidence(kSecond, 200)));
    assert(policy.FinishProbe() && policy.primary()->ip == kFirst);
    TwoLow(policy);
    assert(!policy.secondary_enabled());
    for (size_t active = 0; active < kSourceRouteLimit; ++active)
      assert(policy.SourceForNextRequest(active)->ip == kFirst);
    assert(!policy.SourceForNextRequest(kSourceRouteLimit));
  }

  SourcePolicy low(kUrl, {kFirst, kSecond}); Probes(low);
  for (size_t cap:{8u,12u}) {
    SourcePolicy capped(kUrl,{kFirst,kSecond}); Probes(capped);
    capped.SetTotalLimit(cap); assert(capped.EnableSecondaryForTrial());
    size_t primary=0,secondary=0;
    for (size_t active=0;active<cap;++active) {
      auto route=capped.SourceForNextRequest(active,primary,secondary); assert(route);
      if (route->secondary) ++secondary; else ++primary;
      assert(primary<=8 && secondary<=8);
    }
    assert(primary+secondary==cap);
    assert(!capped.SourceForNextRequest(cap,primary,secondary));
    assert(capped.SourceForNextRequest(cap-1,primary-1,secondary));
    if(cap==12) assert(capped.SourceForNextRequest(8,8,0)->secondary);
    capped.PrimaryFailed(); assert(capped.routing_limit()==8);
    assert(capped.SourceForNextRequest(0,0,0)->secondary);
    capped.DisableSecondary(); assert(!capped.routing_limit());
  }
  low.ObservePrimaryBytes(3000000, 1);  // Probes/pre-start are not bandwidth.
  low.ObservePrimaryBytes(6000000, 1);
  assert(!low.secondary_enabled() && low.consecutive_low_samples() == 0);
  TwoLow(low);
  assert(low.secondary_enabled());
  auto active_secondary = *low.SourceForNextRequest(1);
  assert(active_secondary.secondary && active_secondary.ip == kSecond);
  assert(!low.SourceForNextRequest(2)->secondary);
  assert(low.SourceForNextRequest(3)->secondary);
  assert(!low.SourceForNextRequest(4)->secondary);
  assert(low.SourceForNextRequest(5)->secondary);
  assert(!low.SourceForNextRequest(6)->secondary);
  assert(low.SourceForNextRequest(7)->secondary);
  assert(!low.SourceForNextRequest(12) && !low.SourceForNextRequest(100));
  auto preconditions = *low.probe_evidence(active_secondary.endpoint);
  low.DisableSecondary();
  assert(!low.secondary_enabled() && !low.secondary_eligible());
  assert(low.SourceForNextRequest(7)->ip == kFirst);
  assert(low.probe_evidence(active_secondary.endpoint)->etag == preconditions.etag);
  assert(active_secondary.secondary);  // In-flight assignment remains untouched.
  TwoLow(low, 6000000);
  assert(!low.secondary_enabled());  // Failure cannot be revived by new samples.

  SourcePolicy equal(kUrl, {kFirst, kSecond}); Probes(equal);
  equal.BeginPrimary(0);
  equal.ObservePrimaryBytes(3000000, 750000);
  equal.ObservePrimaryBytes(6000000, 750000);
  assert(!equal.secondary_enabled() && equal.consecutive_low_samples() == 0);
  equal.ObservePrimaryBytes(9000000, 749999);
  equal.ObservePrimaryBytes(12000000, 750000);  // Equality breaks consecutive lows.
  equal.ObservePrimaryBytes(15000000, 749999);
  assert(!equal.secondary_enabled() && equal.consecutive_low_samples() == 1);
  equal.ObservePrimaryBytes(18000000, 749999);
  assert(equal.secondary_enabled());
  equal.ObservePrimaryBytes(21000000, 750001);  // Recovery affects NEW routes only.
  assert(!equal.secondary_enabled() && equal.secondary_eligible());

  SourcePolicy burst(kUrl, {kFirst, kSecond}); Probes(burst);
  burst.BeginPrimary(0);
  burst.ObservePrimaryBytes(1, 1000000);
  burst.ObservePrimaryBytes(3000000, 0);
  burst.ObservePrimaryBytes(6000000, 1);
  assert(!burst.secondary_enabled() && burst.consecutive_low_samples() == 1);
  burst.ObservePrimaryBytes(9000000, 0);
  assert(burst.secondary_enabled() && burst.consecutive_low_samples() == 2);
  burst.ObservePrimaryBytes(12000000, 1);
  burst.ObservePrimaryBytes(15000001, 1);  // Observation gap >3s drops stale delta.
  assert(burst.consecutive_low_samples() == 0 && !burst.secondary_enabled());
  burst.ObservePrimaryBytes(18000001, 1);
  burst.ObservePrimaryBytes(17000000, 1);  // Regression resets measurement.
  assert(burst.consecutive_low_samples() == 0);
  burst.ResetBandwidth(0);
  burst.ObservePrimaryBytes(0, std::numeric_limits<uint64_t>::max());
  burst.ObservePrimaryBytes(1, 1);  // Byte overflow cannot fabricate a low window.
  assert(!burst.secondary_enabled() && burst.consecutive_low_samples() == 0);
  burst.ResetBandwidth(-1);
  burst.ObservePrimaryBytes(3000000, 1);
  assert(burst.consecutive_low_samples() == 0);

  SourcePolicy reset(kUrl, {kFirst, kSecond}); Probes(reset);
  TwoLow(reset);
  auto retained = *reset.SourceForNextRequest(0);
  reset.ResetBandwidth(6000000);
  assert(reset.secondary_eligible() && !reset.secondary_enabled());
  assert(retained.secondary && reset.primary()->ip == kFirst);
  reset.ObservePrimaryBytes(9000000, 1);
  assert(!reset.secondary_enabled());
  reset.ObservePrimaryBytes(12000000, 1);
  assert(reset.secondary_enabled());
  reset.UsePrimaryOnly();
  assert(!reset.secondary_eligible() && reset.SourceForNextRequest(1)->ip == kFirst);
  assert(reset.SourceForNextRequest(0)->ip == kFirst);
  TwoLow(reset, 12000000);
  assert(!reset.secondary_enabled());

  SourcePolicy cancelled(kUrl, {kFirst, kSecond}); Probes(cancelled);
  TwoLow(cancelled);
  cancelled.Cancel();
  cancelled.ResetBandwidth(6000000);
  cancelled.ObservePrimaryBytes(9000000, 1);
  cancelled.ObservePrimaryBytes(12000000, 1);
  assert(!cancelled.primary() && !cancelled.candidate(0) && !cancelled.probe_evidence(0));
  assert(!cancelled.secondary_enabled() && !cancelled.SourceForNextRequest(0));
  assert(!cancelled.ObserveProbe(Evidence(kFirst)) && !cancelled.FinishProbe());
  SourcePolicy before_probe(kUrl, {kFirst}); before_probe.Cancel();
  assert(!before_probe.ObserveProbe(Evidence(kFirst)) && !before_probe.FinishProbe());
  std::cout << "Actual source policy: DNS/probes/TTFB/validators/decimal bandwidth/windows/route cap/fallback/reset/cancel passed\n";
}
