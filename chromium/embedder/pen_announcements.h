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
#ifndef PEN_BROWSER_ANNOUNCEMENTS_H_
#define PEN_BROWSER_ANNOUNCEMENTS_H_
#include "pen_browser/pen_announcement_model.h"
#include "pen_browser/pen_service_network.h"
#include "base/timer/timer.h"

namespace pen {
// Owned by one browser Window; never started by the MiniApp launcher.
class Announcements final {
 public:
  explicit Announcements(base::RepeatingClosure changed,
      std::shared_ptr<net::ProxyConfigService> proxy = nullptr);
  ~Announcements();
  void SetAutomaticEnabled(bool enabled);
  void BrowserReady();
  void Refresh();
  void Shutdown();
  bool Select(size_t index);
  bool loading() const { return loading_; }
  const std::string& error() const { return error_; }
  unsigned attempts() const { return attempts_; }
  const std::vector<announcements::Entry>& entries() const { return entries_; }
  size_t selected() const { return selected_; }
  bool auto_pending() const { return auto_pending_; }
  void DismissAutomatic() { auto_pending_ = false; automatic_ = false; }
 private:
  void Begin(bool automatic);
  void Fetch();
  void Received(ServiceResponse);
  void TimedOut();
  void Failed(bool retryable, std::string error);
  void Changed();
  ServiceNetwork network_;
  base::RepeatingClosure changed_;
  base::OneShotTimer timer_;
  std::vector<announcements::Entry> entries_;
  std::string error_;
  uint64_t request_ = 0;
  size_t selected_ = 0;
  unsigned attempts_ = 0;
  bool ready_ = false, stopped_ = false, loading_ = false;
  bool automatic_enabled_ = true, automatic_fetch_ = false;
  bool automatic_ = false, auto_pending_ = false;
  base::WeakPtrFactory<Announcements> weak_{this};
};
}  // namespace pen
#endif
