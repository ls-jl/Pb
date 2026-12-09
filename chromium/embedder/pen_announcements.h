// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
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
  bool automatic_ = false, auto_pending_ = false;
  base::WeakPtrFactory<Announcements> weak_{this};
};
}  // namespace pen
#endif
