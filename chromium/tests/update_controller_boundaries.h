// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// ServiceNetwork::Take, ServiceNetwork::Add
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Host test boundaries only. Never include this header in a production target.
#ifndef PEN_UPDATE_CONTROLLER_BOUNDARIES_H_
#define PEN_UPDATE_CONTROLLER_BOUNDARIES_H_

#include <atomic>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "base/files/file_path.h"
#include "base/functional/callback.h"
#include "base/memory/scoped_refptr.h"
#include "base/strings/string_number_conversions.h"
#include "base/task/sequenced_task_runner.h"
#include "base/time/time.h"
#include "pen_browser/pen_update_archive.h"
#include "pen_browser/pen_update_catalog_parser.h"

class GURL {
 public:
  explicit GURL(std::string value) : value_(std::move(value)) {}
  const std::string& spec() const { return value_; }
 private:
  std::string value_;
};

namespace net {
class ProxyConfigService;
inline constexpr int OK = 0;
// Only Retry-After's integer form is adapted. HTTP-date parsing is not tested.
struct HttpUtil {
  static bool ParseRetryAfterHeader(std::string_view text, base::Time,
                                    base::TimeDelta* result) {
    int seconds = 0;
    if (!base::StringToInt(text, &seconds) || seconds < 0) return false;
    *result = base::Seconds(seconds);
    return true;
  }
};
struct HttpResponseHeaders {
  std::map<std::string, std::string> fields;
  std::optional<std::string> GetNormalizedHeader(const std::string& key) const {
    const auto found = fields.find(key);
    return found == fields.end() ? std::nullopt : std::optional(found->second);
  }
};
}  // namespace net

namespace pen {
struct ServiceResponse {
  int net_error = 0;
  int status = 0;
  std::shared_ptr<net::HttpResponseHeaders> headers;
  std::optional<std::string> body;
};

class ServiceNetwork {
 public:
  using Callback = base::OnceCallback<void(ServiceResponse)>;
  struct Request {
    uint64_t id;
    std::string url, gzip, bearer;
    size_t limit;
    Callback callback;
    bool cancelled = false;
  };
  static ServiceNetwork* instance;
  explicit ServiceNetwork(std::shared_ptr<net::ProxyConfigService> = nullptr) { instance = this; }
  ~ServiceNetwork() { instance = nullptr; }
  uint64_t Fetch(const GURL& url, Callback callback, size_t limit) {
    return Add(url.spec(), {}, {}, limit, std::move(callback));
  }
  uint64_t Upload(std::string gzip, std::string_view bearer, Callback callback) {
    return Add("https://cdn.ls-jl.cn/api/logs", std::move(gzip),
               std::string(bearer), 0, std::move(callback));
  }
  void Cancel(uint64_t id) { requests.at(id).cancelled = true; }
  void CancelAll() { for (auto& [id, request] : requests) request.cancelled = true; }
  // Keep cancelled callbacks deliverable to test already-posted completions.
  Callback Take(uint64_t id) { return std::move(requests.at(id).callback); }
  std::map<uint64_t, Request> requests;
  bool reject_next = false;
 private:
  uint64_t Add(std::string url, std::string gzip, std::string bearer,
               size_t limit, Callback callback) {
    if (std::exchange(reject_next, false)) return 0;
    const auto id = ++next_;
    requests.emplace(id, Request{id, std::move(url), std::move(gzip),
        std::move(bearer), limit, std::move(callback), false});
    return id;
  }
  uint64_t next_ = 0;
};

struct DownloadProgress {
  uint64_t received = 0, total = 0;
  unsigned concurrent = 1;
  bool single_connection = false;
  double bytes_per_second = 0;
  unsigned active_servers = 1;
  bool comparing_servers = false;
};
class UpdateDownload {
 public:
  using ProgressCallback = base::RepeatingCallback<void(DownloadProgress)>;
  using CompletionCallback = base::OnceCallback<void(bool, std::string)>;
  struct Job {
    base::FilePath path;
    std::string url;
    ProgressCallback progress;
    CompletionCallback completion;
    bool cancelled = false;
  };
  static std::vector<std::shared_ptr<Job>> jobs;
  UpdateDownload(ServiceNetwork*, scoped_refptr<base::SequencedTaskRunner>) {}
  ~UpdateDownload() { Cancel(); }
  void Start(const GURL& url, const base::FilePath& path,
             ProgressCallback progress, CompletionCallback completion) {
    job_ = std::make_shared<Job>(Job{path, url.spec(), std::move(progress),
                                   std::move(completion), false});
    jobs.push_back(job_);
  }
  void Cancel() { if (job_) job_->cancelled = true; }
 private:
  std::shared_ptr<Job> job_;
};

// A named response token maps to raw hrefs. No HTML parser is simulated, and
// malformed/empty responses remain distinct via the agreed CatalogLinks API.
extern std::map<std::string, update::CatalogLinks> controller_listings;
}  // namespace pen
#endif
