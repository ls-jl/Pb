// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// Window::CancelRestart, Window::Persist, Window::SchedulePersist
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_window.h"

#include "pen_browser/pen_proxy_test.h"
#include "pen_browser/pen_portal.h"
#include "pen_browser/pen_portal_login.h"
#include "pen_browser/pen_file_chooser.h"
#include "pen_browser/pen_downloads.h"
#include "pen_browser/pen_web_dialog.h"
#include "pen_browser/pen_capture_prompt.h"
#include "pen_browser/pen_capture_permissions.h"
#include "pen_browser/pen_browser_context.h"
#include "pen_browser/pen_extension_surface.h"
#include "pen_browser/pen_extension_permission_prompt.h"
#include "pen_browser/pen_preferences.h"
#include "pen_browser/pen_exit.h"
#include "base/functional/bind.h"
#include "base/logging.h"
#include "base/strings/string_number_conversions.h"
#include "content/public/browser/storage_partition.h"
#include "content/public/browser/dom_storage_context.h"
#include "content/public/browser/storage_usage_info.h"
#include "services/network/public/mojom/cookie_manager.mojom.h"
#include "base/barrier_closure.h"
#include "content/public/browser/web_contents.h"
#include "pen_browser/pen_native_keyboard.h"


namespace pen {
bool Window::BeginRestart(int code) {
  if(exiting_ || pending_restart_ || tab_departure_.busy() || (code!=72 && code!=73 && code!=75)) return false;
  if(update_controller_ && update_controller_->snapshot().stage==UpdateStage::kInstalling)return false;
  proxy_test_.reset();
  portal_login_.reset();if(portal_)portal_->SetEnabled(false);
  CancelToolbarVisibility();
  pending_restart_=code;status_=Text("busy");
  file_chooser_->Cancel();
  if(update_controller_ && !updates_stopped_)update_controller_->Cancel();
  if (extension_surface_) extension_surface_->Close();
  if (extension_permission_prompt_) extension_permission_prompt_->Close();
  CancelLocalExtensionInstall();
  auto extension_window = weak_factory_.GetWeakPtr();
  if (auto* extensions = static_cast<BrowserContext*>(context_.get())->extensions())
    extensions->SetSuspended(true);
  if (!extension_window || closing_ || exiting_ || pending_restart_ != code) return false;
  static_cast<BrowserContext*>(context_.get())->capture_permissions().RevokeAll();
  capture_prompt_->Cancel();
  RebuildPanel();UpdateToolbar();
  LOG(INFO)<<"Pen restart pending code="<<code;
  return true;
}
void Window::CancelRestart() {
  if(closing_ || exiting_ || !pending_restart_) return;
  pending_restart_=0;
  if(portal_)portal_->SetEnabled(PreferenceEnabled(state_.profile.settings,"captive_portal_detection"));
  auto extension_window = weak_factory_.GetWeakPtr();
  if (auto* extensions = static_cast<BrowserContext*>(context_.get())->extensions())
    extensions->SetSuspended(false);
  if (!extension_window || closing_ || exiting_ || pending_restart_) return;
  ApplyPreferenceEffects(deferred_preference_effects_.Take());
  status_=Text("failed");RebuildPanel();UpdateToolbar();
}
void Window::Exit(int code) {
  if(exiting_) return;
  proxy_test_.reset();
  portal_login_.reset();if(portal_)portal_->Stop();
  file_chooser_->Cancel();
  if(!downloads_stopped_) {
    if(catalog_)catalog_->Stop();
    downloads_stopped_=true;exiting_=true;
    shutdown_timer_.Start(FROM_HERE,base::Seconds(2),base::BindOnce(
        &Window::FinishShutdown,weak_factory_.GetWeakPtr(),76,false));
    static_cast<BrowserContext*>(context_.get())->downloads()->Stop(base::BindOnce(
        [](base::WeakPtr<Window> window,int code,bool saved) {
          if(!window || window->shutdown_finished_)return;
          window->shutdown_timer_.Stop();window->exiting_=false;window->Exit(saved?code:76);
        },weak_factory_.GetWeakPtr(),code));
    return;
  }
  exiting_=true;
  page_zoom_timer_.Stop();
  StopUpdates();
  if (extension_surface_) extension_surface_->Close();
  if (extension_permission_prompt_) extension_permission_prompt_->Close();
  CancelLocalExtensionInstall();
  auto extension_window = weak_factory_.GetWeakPtr();
  if (auto* extensions = static_cast<BrowserContext*>(context_.get())->extensions())
    extensions->Shutdown();
  if (!extension_window) return;
  static_cast<BrowserContext*>(context_.get())->capture_permissions().RevokeAll();
  capture_prompt_->Cancel();
  tab_departure_.Cancel();
  dialogs_->CancelDialogs(contents_.get(),true);
  store_->BeginShutdown();
  if(keyboard_) keyboard_->ClearEditor();
  save_timer_.Stop();
  CancelToolbarVisibility();
  if(restoration_valid_) CaptureTab();
  closing_=true;
  contents_->Stop();
  contents_->SetPageFrozen(true);
  shutdown_timer_.Start(FROM_HERE,base::Seconds(2),base::BindOnce(
      &Window::FinishShutdown,weak_factory_.GetWeakPtr(),76,false));
  // Save the final snapshot after all earlier sequenced writes; failure is not
  // reported as a successful flush. Normal Content shutdown drains DB workers.
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](std::shared_ptr<BrowserStore> store,int64_t profile,
      std::vector<StoredTab> tabs,int64_t next,uint64_t epoch,bool restored) {
    return restored && store->SaveSession(profile,std::move(tabs),next,epoch);
  },store_,state_.profile.id,state_.tabs,state_.next_tab_id,close_epoch_,restoration_valid_),base::BindOnce([](base::WeakPtr<Window> window,int code,bool saved) {
    if(!window || window->shutdown_finished_) return;
    if(!saved) {window->FinishShutdown(76,false);return;}
    auto finish=base::BindOnce([](base::WeakPtr<Window> target,int result) {
      if(!target) return;
      target->FinishShutdown(result,true);
    },window,code);
    std::vector<content::StoragePartition*> partitions;
    window->context_->ForEachLoadedStoragePartition([&](content::StoragePartition* partition){partitions.push_back(partition);});
    auto done=base::BarrierClosure(partitions.size()*2,std::move(finish));
    for(auto* partition:partitions) {
      partition->Flush();
      partition->GetDOMStorageContext()->GetLocalStorageUsage(base::BindOnce(
          [](base::RepeatingClosure callback,const std::vector<content::StorageUsageInfo>&){callback.Run();},done));
      partition->GetCookieManagerForBrowserProcess()->FlushCookieStore(done);
    }
  },weak_factory_.GetWeakPtr(),code));
}
void Window::FinishShutdown(int code,bool completed) {
  if(shutdown_finished_) return;
  shutdown_finished_=true;shutdown_timer_.Stop();
  LOG(WARNING)<<"Pen shutdown: "<<(completed ? "browser database barrier and storage callbacks completed" : "storage save/flush incomplete; bounded failure");
  RequestExitCode(code);
  if(quit_) quit_.Run();
}
void Window::ShutdownFromHost() { Exit(0); }

void Window::Persist(const char* reason) {
  if (!restoration_valid_) return;
  save_timer_.Stop();
  // Do not even copy/capture another full logical-tab snapshot while IO is
  // behind. Destruction still posts its final owned snapshot without depending
  // on a reply.
  if (session_save_in_flight_ && !exiting_) {
    session_save_pending_ = true;
    return;
  }
  CaptureTab();
  session_save_pending_ = false;
  session_save_in_flight_ = true;
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce([](std::shared_ptr<BrowserStore> store, int64_t profile,
      std::vector<StoredTab> tabs, int64_t next_id, uint64_t epoch, std::string reason) {
    const size_t count = tabs.size();
    const bool saved = store->SaveSession(profile, std::move(tabs), next_id, epoch);
    if (!saved)
      LOG(ERROR) << "Pen session save failed reason=" << reason << " " << store->error();
    else LOG(INFO) << "Pen session saved profile=" << profile << " tabs=" << count << " reason=" << reason;
    return saved;
  }, store_, state_.profile.id, state_.tabs, state_.next_tab_id, close_epoch_, std::string(reason)),
      base::BindOnce([](base::WeakPtr<Window> window, bool saved) {
        if (!window || window->closing_ || window->exiting_) return;
        window->session_save_in_flight_ = false;
        // A mutation received during IO needs a newer snapshot. A failure on
        // its own stays dirty until another mutation/explicit save or exit;
        // persistent database faults must not create an endless retry loop.
        if (window->session_save_pending_) window->SchedulePersist();
        else if (!saved) window->session_save_pending_ = true;
      }, weak_factory_.GetWeakPtr()));
}
void Window::SchedulePersist() {
  if (closing_ || exiting_ || !restoration_valid_) return;
  session_save_pending_ = true;
  // A non-sliding window avoids starving disk persistence under a steady SPA
  // stream; an in-flight save rearms it once its IO reply arrives.
  if (save_timer_.IsRunning() || session_save_in_flight_) return;
  save_timer_.Start(FROM_HERE, base::Milliseconds(300), base::BindOnce([](base::WeakPtr<Window> window) {
    if (!window || window->closing_ || window->exiting_) return;
    window->Persist("navigation_or_title_changed");
    if (window->tabs_refresh_pending_) {
      window->tabs_refresh_pending_ = false;
      if (window->tabs_open_) window->UpdateVisibleTabRows();
    }
  }, weak_factory_.GetWeakPtr()));
}
}  // namespace pen
