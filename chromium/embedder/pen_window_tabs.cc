// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// Window::EffectiveSiteMode, Window::CaptureTab
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_window.h"

#include "pen_browser/pen_preferences.h"
#include <algorithm>
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/logging.h"
#include "base/strings/utf_string_conversions.h"
#include "base/task/single_thread_task_runner.h"
#include "content/public/browser/page_navigator.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/render_process_host.h"
#include "content/public/browser/site_instance.h"
#include "content/public/browser/web_contents.h"
#include "pen_browser/pen_session_restore.h"
#include "pen_browser/pen_chrome_controls.h"
#include "content/public/browser/navigation_controller.h"
#include "content/public/browser/navigation_entry.h"
#include "services/network/public/cpp/shared_url_loader_factory.h"

namespace pen {
SiteMode Window::EffectiveSiteMode() const {
  const SiteMode profile=ProfileSiteMode(state_.profile.settings);
  return active_tab_<state_.tabs.size() ?
      tab_site_modes_.Resolve(state_.tabs[active_tab_].id,profile) : profile;
}
bool Window::IsWebContentsCreationOverridden(content::RenderFrameHost* opener,content::SiteInstance*,
    content::mojom::WindowContainerType,const GURL&,const std::string&,const GURL& target) {
  const auto ticket = std::exchange(deferred_popup_ticket_, std::nullopt);
  if (!ticket || !CanStageDeferredPopup(opener, target) || *ticket != opener->GetGlobalId())
    return true;
  deferred_popup_creation_ = *ticket;
  return false;
}
content::WebContents* Window::CreateCustomWebContents(content::RenderFrameHost* opener,content::SiteInstance* source,
    bool,const GURL& opener_url,const std::string&,const GURL& target,WindowOpenDisposition disposition,
    const blink::mojom::WindowFeatures&,const content::StoragePartitionConfig&,content::SessionStorageNamespace*) {
  if(closing_ || exiting_ || pending_restart_ || tab_departure_.busy() || content::WebContents::FromRenderFrameHost(opener)!=contents_.get() ||
      !CanCreateLogicalTab(state_.next_tab_id,pending_popups_)) return nullptr;
  if(disposition!=WindowOpenDisposition::NEW_FOREGROUND_TAB && disposition!=WindowOpenDisposition::NEW_BACKGROUND_TAB &&
      disposition!=WindowOpenDisposition::NEW_POPUP && disposition!=WindowOpenDisposition::NEW_WINDOW) return nullptr;
  GURL url=target.is_empty()?GURL("about:blank"):target;
  if(!url.is_valid() || !(url.SchemeIsHTTPOrHTTPS() || url.SchemeIsFile() || url.SchemeIs("about"))) return nullptr;
  content::OpenURLParams params(url,content::Referrer(),disposition,ui::PAGE_TRANSITION_LINK,true);
  params.initiator_origin=opener->GetLastCommittedOrigin();
  params.initiator_process_id=opener->GetProcess()->GetDeprecatedID();
  params.initiator_frame_token=opener->GetFrameToken();
  params.source_site_instance=source;
  if(url.IsAboutBlank() || url.IsAboutSrcdoc()) params.initiator_base_url=opener_url;
  // Logical tabs expose no live opener. Do not let Content show an uninitialized
  // popup widget, or destroy the opener from inside its CreateNewWindow stack.
  ++pending_popups_;
  base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,base::BindOnce(
      [](base::WeakPtr<Window> window,base::WeakPtr<content::WebContents> source,uint64_t epoch,
          content::OpenURLParams params,SiteMode inherited_mode) {
        if(!window) return;
        --window->pending_popups_;
        if(window->closing_ || window->exiting_ || !source || source.get()!=window->contents_.get() ||
            epoch!=window->navigation_epoch_) return;
        window->OpenURLWithSiteMode(source.get(),params,{},inherited_mode);
      },weak_factory_.GetWeakPtr(),contents_->GetWeakPtr(),navigation_epoch_,std::move(params),EffectiveSiteMode()));
  return nullptr;
}

void Window::RestoreTab(bool load) {
  const auto& tab = state_.tabs[active_tab_];
  std::vector<std::unique_ptr<content::NavigationEntry>> entries;
  auto append = [&](const std::string& address) {
    GURL url(address);
    if (!RestorableNavigation(url)) return false;
    entries.push_back(content::NavigationController::CreateNavigationEntry(url, content::Referrer(),
        std::nullopt, std::nullopt, ui::PAGE_TRANSITION_RELOAD, false, "", context_, nullptr));
    entries.back()->SetIsOverridingUserAgent(true);
    return true;
  };
  bool valid = true;
  for (const auto& entry : tab.back) valid = append(entry) && valid;
  int selected = static_cast<int>(entries.size());
  valid = append(tab.url) && valid;
  for (auto entry = tab.forward.rbegin(); entry != tab.forward.rend(); ++entry) valid = append(*entry) && valid;
  if (!valid) {
    restoration_valid_ = false;
    LOG(ERROR) << "Pen session restoration blocked: invalid navigation profile=" << state_.profile.id;
    address_->SetReadOnly(true);
    return;
  }
  entries[selected]->SetTitle(base::UTF8ToUTF16(tab.title));
  contents_->GetController().Restore(selected, content::RestoreType::kRestored, &entries);
  address_->SetText(base::UTF8ToUTF16(tab.url));
  if (load) contents_->GetController().LoadIfNecessary();
}
void Window::CaptureTab() {
  if (!contents_ || state_.tabs.empty()) return;
  auto& controller = contents_->GetController();
  int current = controller.GetLastCommittedEntryIndex();
  if (current < 0) return;
  auto* entry = controller.GetEntryAtIndex(current);
  // A freshly adopted/created WebContents may still have a synthetic empty
  // initial entry. It must not replace the logical tab's restorable URL.
  if (!entry || entry->IsInitialEntry() || !RestorableNavigation(entry->GetURL())) return;
  auto& tab = state_.tabs[active_tab_];
  tab.url = entry->GetURL().spec();
  if (!contents_->GetTitle().empty()) tab.title = base::UTF16ToUTF8(contents_->GetTitle());
  tab.back.clear();
  tab.forward.clear();
  auto append = [&](std::vector<std::string>& history, int i) {
    auto* candidate = controller.GetEntryAtIndex(i);
    if (candidate && !candidate->IsInitialEntry() && RestorableNavigation(candidate->GetURL()))
      history.push_back(candidate->GetURL().spec());
  };
  for (int i = std::max(0, current - 256); i < current; ++i) append(tab.back, i);
  for (int i = std::min(controller.GetEntryCount() - 1, current + 256); i > current; --i) append(tab.forward, i);
}
}  // namespace pen
