// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// main: session exit matrix
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser_store.h"
#include <cassert>
#include <functional>
#include <filesystem>
#include <iostream>
#include <memory>
#include <optional>
#include "pen_capsule.h"
#include <string>
#include <tuple>
#include <utility>
#include <vector>
#include <sys/stat.h>

// Execute Window::Exit verbatim, with real BrowserStore/SQLite. Content,
// Views, timers and the sequenced runner are explicit synchronous boundaries.
namespace base {
template<class T> using WeakPtr = T*;
struct RepeatingClosure {
  std::function<void()> callback;
  void Run() const { callback(); }
};
template<class F, class... Args> auto BindOnce(F function, Args... args) {
  return [function, bound = std::make_tuple(std::move(args)...)](auto&&... rest) mutable {
    return std::apply([&](auto&... values) {
      return std::invoke(function, values..., std::forward<decltype(rest)>(rest)...);
    }, bound);
  };
}
inline int Seconds(int value) { return value; }
template<class F> RepeatingClosure BarrierClosure(size_t count, F finish) {
  if (!count) finish();
  auto pending = std::make_shared<size_t>(count);
  return {[pending, finish]() mutable { if (--*pending == 0) finish(); }};
}
}
#define FROM_HERE 0
namespace content {
struct StorageUsageInfo {};
struct DomStorage {
  template<class F> void GetLocalStorageUsage(F callback) { callback(std::vector<StorageUsageInfo>()); }
};
struct CookieManager {
  void FlushCookieStore(base::RepeatingClosure callback) { callback.Run(); }
};
struct StoragePartition {
  DomStorage dom;
  CookieManager cookies;
  void Flush() {}
  DomStorage* GetDOMStorageContext() { return &dom; }
  CookieManager* GetCookieManagerForBrowserProcess() { return &cookies; }
};
}
namespace pen {
struct Permissions { void RevokeAll() {} };
struct ExtensionBoundary { unsigned shutdowns = 0; void Shutdown() { ++shutdowns; } };
struct DownloadsBoundary {
  unsigned stops=0;
  std::function<void()> before_stop;
  template<class F>void Stop(F done){++stops;if(before_stop)before_stop();done(true);}
};
struct PortalBoundary {bool stopped=false;void Stop(){stopped=true;}};
struct BrowserContext {
  Permissions permissions;
  ExtensionBoundary extension_boundary;
  ExtensionBoundary* extensions() { return &extension_boundary; }
  DownloadsBoundary download_boundary;
  DownloadsBoundary* downloads(){return &download_boundary;}
  std::vector<content::StoragePartition> partitions;
  Permissions& capture_permissions() { return permissions; }
  template<class F> void ForEachLoadedStoragePartition(F callback) {
    for (auto& partition : partitions) callback(&partition);
  }
};
struct Surface { void Cancel() {} void ClearEditor() {} void Close() {} template<class T> void CancelDialogs(T*, bool) {} };
struct Contents { void Stop() {} void SetPageFrozen(bool frozen) { assert(frozen); } };
struct Timer { unsigned stops=0;void Stop() {++stops;} template<class F> void Start(int, int, F) {} };
struct Layout { void InvalidateLayout() {} };
struct Runner {
  template<class F, class R> void PostTaskAndReplyWithResult(int, F task, R reply) { reply(task()); }
};
struct Window {
  BrowserSnapshot state_;
  std::shared_ptr<BrowserStore> store_;
  bool exiting_ = false, closing_ = false, shutdown_finished_ = false, restoration_valid_ = true;
  bool downloads_stopped_=false;
  struct CatalogBoundary {void Stop(){}};CatalogBoundary* catalog_=nullptr;
  uint64_t close_epoch_ = 0;
  std::unique_ptr<BrowserContext> context_ = std::make_unique<BrowserContext>();
  Surface surface, tab_departure_;
  Surface* capture_prompt_ = &surface;
  Surface* extension_surface_ = nullptr;
  Surface* extension_permission_prompt_ = nullptr;
  Surface* dialogs_ = &surface;
  Surface* keyboard_ = &surface;
  Surface* file_chooser_ = &surface;
  Timer save_timer_, shutdown_timer_, toolbar_timer_, page_zoom_timer_;
  CapsuleState capsule_;bool capsule_web_gesture_=true;Timer capsule_animation_;
  CapsuleHorizontalSwipe capsule_direct_swipe_;bool capsule_direct_block_=false;
  std::unique_ptr<int> proxy_test_,portal_login_;
  PortalBoundary portal_state;PortalBoundary* portal_=&portal_state;
  PageHeadPull page_head_pull_;bool page_head_at_down_=false;
  bool capsule_controls_held_=true;
  const void* capsule_scroll_widget_=this;
  int capsule_scroll_begin_=1,capsule_scroll_sent_=2,capsule_scroll_ack_=2,capsule_release_=3;
  Layout layout;Layout* root_=&layout;
  uint64_t toolbar_visibility_epoch_=0;
  std::unique_ptr<Contents> contents_ = std::make_unique<Contents>();
  Runner runner;
  Runner* io_ = &runner;
  struct WeakFactory { Window* pointer; Window* GetWeakPtr() { return pointer; } } weak_factory_{this};
  int capture_count = 0, finish_count = 0, result = -1, extension_install_cancels=0;
  bool flushed = false;
  void CaptureTab() {
    ++capture_count;
    // Models a successful explicit launch URL after RestoreTab rejected the
    // stored navigation; the real save path must not publish this replacement.
    state_.tabs.front().url = "https://example.test/replacement";
    state_.tabs.front().back.clear();
    state_.tabs.front().forward.clear();
  }
  void FinishShutdown(int code, bool completed) {
    if (shutdown_finished_) return;
    shutdown_finished_ = true; ++finish_count; result = code; flushed = completed;
  }
  void Exit(int);
  void CancelToolbarVisibility();
  void StopUpdates() {}  // Actual update shutdown is covered by test_window_update.py.
  void CancelLocalExtensionInstall(){++extension_install_cancels;}
};
#include "session_exit.inc"
}

int main(int argc, char** argv) {
  assert(argc == 2);
  umask(0077);
  int cases = 0;
  for (bool valid : {false, true}) for (int code : {0, 71, 72, 73, 74, 75, 76}) for (size_t partitions : {0, 2}) {
    pen::Window window;
    const auto directory = std::string(argv[1]) + "/case-" + std::to_string(cases++);
    assert(std::filesystem::create_directories(directory));
    window.store_ = std::make_shared<pen::BrowserStore>();
    assert(window.store_->Open(directory) && window.store_->Load(false, &window.state_));
    pen::StoredTab first, second;
    first.id = 1; first.active = true;
    first.url = valid ? "https://example.test/original" : "javascript:invalid_saved_navigation";
    first.back = {"https://example.test/back"}; first.forward = {"https://example.test/forward"};
    second.id = 2; second.url = "https://example.test/inactive";
    assert(window.store_->SaveSession(1, {first, second}, 3, 0));
    assert(window.store_->Load(false, &window.state_));
    window.restoration_valid_ = valid;
    window.context_->partitions.resize(partitions);
    window.proxy_test_=std::make_unique<int>(1);window.portal_login_=std::make_unique<int>(1);
    window.capsule_direct_swipe_.Begin(3,100,20,40,true);window.capsule_direct_block_=true;
    window.context_->download_boundary.before_stop=[&]{
      assert(!window.proxy_test_&&!window.portal_login_&&window.portal_->stopped);
    };
    window.Exit(code);
    assert(!window.capsule_direct_swipe_.active()&&!window.capsule_direct_block_);
    assert(window.extension_install_cancels==1);
    assert(window.context_->download_boundary.stops==1);
    assert(window.context_->extension_boundary.shutdowns == 1);
    assert(window.toolbar_timer_.stops==1);
    assert(window.page_zoom_timer_.stops==1 && !window.capsule_controls_held_ &&
           !window.capsule_scroll_widget_ && !window.capsule_scroll_begin_ &&
           !window.capsule_scroll_sent_ && !window.capsule_scroll_ack_ && !window.capsule_release_);
    assert(!window.capsule_web_gesture_ && window.capsule_animation_.stops==1 && window.toolbar_visibility_epoch_==1);
    pen::BrowserSnapshot saved;
    assert(window.store_->Load(false, &saved));
    if (!valid && (saved.tabs.front().url != first.url || saved.tabs.front().back != first.back ||
                  saved.tabs.front().forward != first.forward || window.capture_count)) {
      std::cout << "INVALID_RESTORATION_OVERWRITTEN exit=" << code << '\n';
      return 5;
    }
    assert(saved.tabs.size() == 2 && saved.tabs[1].url == second.url);
    assert(window.result == (valid ? code : 76) && window.flushed == valid && window.finish_count == 1);
    assert(window.capture_count == int(valid));
    if (valid) assert(saved.tabs.front().url == "https://example.test/replacement");
    window.Exit(74);
    assert(window.extension_install_cancels==1);
    assert(window.context_->extension_boundary.shutdowns == 1);
    assert(window.finish_count == 1 && window.capture_count == int(valid));
    assert(window.toolbar_timer_.stops==1);
  }
  std::cout << "Actual Window::Exit + BrowserStore: " << cases << " restore/save/exit/partition cases passed\n";
}
