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
#include "pen_browser/pen_announcements.h"
#include <utility>
#include "base/functional/bind.h"
#include "net/base/net_errors.h"

namespace pen {
Announcements::Announcements(base::RepeatingClosure changed,
    std::shared_ptr<net::ProxyConfigService> proxy)
    : network_(std::move(proxy)), changed_(std::move(changed)) {}
Announcements::~Announcements() { Shutdown(); }
void Announcements::SetAutomaticEnabled(bool enabled) {
  if (stopped_ || automatic_enabled_ == enabled) return;
  automatic_enabled_ = enabled;
  if (enabled) {
    if (ready_ && !loading_) Begin(true);
    return;
  }
  if (!automatic_fetch_) return;
  timer_.Stop();
  weak_.InvalidateWeakPtrs();
  if (request_) network_.Cancel(request_);
  request_ = 0;
  loading_ = automatic_fetch_ = false;
  error_.clear();
  DismissAutomatic();
  Changed();
}
void Announcements::BrowserReady() {
  if (ready_ || stopped_) return;
  ready_ = true;
  if (automatic_enabled_) Begin(true);
}
void Announcements::Refresh() {
  if (ready_ && !stopped_ && !loading_) Begin(false);
}
void Announcements::Begin(bool automatic) {
  timer_.Stop();
  network_.CancelAll();
  weak_.InvalidateWeakPtrs();
  request_ = 0;
  attempts_ = 0;
  loading_ = true;
  automatic_fetch_ = automatic_ = automatic;
  auto_pending_ = false;
  error_.clear();
  Fetch();
}
void Announcements::Fetch() {
  if (stopped_ || !loading_ || attempts_ >= announcements::kMaxAttempts) return;
  ++attempts_;
  timer_.Start(FROM_HERE, base::Seconds(10), this, &Announcements::TimedOut);
  request_ = network_.Fetch(
      GURL(std::string("https://cdn.ls-jl.cn") + announcements::kFeedPath),
      base::BindOnce(&Announcements::Received, weak_.GetWeakPtr()), announcements::kFeedLimit);
  Changed();
}
void Announcements::TimedOut() {
  network_.Cancel(request_);
  request_ = 0;
  weak_.InvalidateWeakPtrs();
  Failed(true, "announcement_unreachable");
}
void Announcements::Received(ServiceResponse response) {
  if (stopped_ || !loading_) return;
  timer_.Stop();
  request_ = 0;
  if (response.net_error != net::OK || response.status != 200 || !response.body) {
    const bool retryable = response.net_error != net::OK || response.status == 408 ||
        response.status == 429 || response.status >= 500;
    Failed(retryable, "announcement_unreachable");
    return;
  }
  auto entries = announcements::ParseFeed(*response.body);
  if (!entries) { Failed(false, "announcement_invalid"); return; }
  const std::string retained = selected_ < entries_.size() ? entries_[selected_].id : std::string();
  entries_ = std::move(*entries);
  selected_ = 0;
  if (!automatic_) {
    for (size_t i = 0; i < entries_.size(); ++i)
      if (entries_[i].id == retained) selected_ = i;
  }
  loading_ = false;
  error_.clear();
  auto_pending_ = automatic_ && !entries_.empty();
  Changed();
}
void Announcements::Failed(bool retryable, std::string error) {
  if (stopped_) return;
  error_ = std::move(error);
  if (retryable && attempts_ < announcements::kMaxAttempts) {
    timer_.Start(FROM_HERE, base::Seconds(attempts_ == 1 ? 1 : 3), this, &Announcements::Fetch);
  } else {
    loading_ = false;
  }
  Changed();
}
bool Announcements::Select(size_t index) {
  if (stopped_ || index >= entries_.size()) return false;
  selected_ = index;
  Changed();
  return true;
}
void Announcements::Changed() { if (!stopped_ && changed_) changed_.Run(); }
void Announcements::Shutdown() {
  if (stopped_) return;
  stopped_ = true;
  timer_.Stop();
  network_.CancelAll();
  weak_.InvalidateWeakPtrs();
  request_ = 0;
  loading_ = false;
  auto_pending_ = false;
}
}  // namespace pen
