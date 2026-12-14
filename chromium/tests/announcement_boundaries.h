// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// ServiceNetwork::Fetch
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Only transport is replaced; production JSON/callbacks/timers remain real.
#ifndef PEN_ANNOUNCEMENT_BOUNDARIES_H_
#define PEN_ANNOUNCEMENT_BOUNDARIES_H_
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include "base/functional/callback.h"
#include "url/gurl.h"
namespace net { class ProxyConfigService; }
namespace pen {
struct ServiceResponse {
  int net_error = 0, status = 0;
  std::optional<std::string> body;
};
class ServiceNetwork {
 public:
  using Callback = base::OnceCallback<void(ServiceResponse)>;
  struct Request {
    std::string url;
    size_t limit;
    Callback callback;
    bool cancelled = false;
  };
  static ServiceNetwork* instance;
  explicit ServiceNetwork(std::shared_ptr<net::ProxyConfigService> = nullptr) { instance = this; }
  ~ServiceNetwork() { instance = nullptr; }
  static bool Allowed(const GURL&, std::string_view);
  uint64_t Fetch(const GURL& url, Callback callback, size_t limit) {
    const auto id = ++next_;
    requests.emplace(id, Request{url.spec(), limit, std::move(callback), false});
    return id;
  }
  void Cancel(uint64_t id) { if (requests.contains(id)) requests.at(id).cancelled = true; }
  void CancelAll() { for (auto& [id, request] : requests) request.cancelled = true; }
  // Deliberately allow late delivery of cancelled replies to check weak binding.
  Callback Take(uint64_t id) { return std::move(requests.at(id).callback); }
  std::map<uint64_t, Request> requests;
 private:
  uint64_t next_ = 0;
};
}  // namespace pen
#endif
