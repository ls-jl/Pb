// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
