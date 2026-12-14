// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// Window::ArmDeferredPopup, Window::CancelDeferredPopup, Window::PresentDeferredPopup
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_window.h"
#include "pen_browser/pen_browser_context.h"
#include "pen_browser/pen_chrome_controls.h"
#include "base/functional/bind.h"
#include "base/logging.h"
#include "base/strings/utf_string_conversions.h"
#include "base/task/single_thread_task_runner.h"
#include "content/public/browser/navigation_controller.h"
#include "content/public/browser/navigation_entry.h"
#include "content/public/browser/navigation_handle.h"
#include "content/public/browser/page_navigator.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/web_contents.h"
#include "services/network/public/cpp/shared_url_loader_factory.h"
#include <algorithm>

namespace pen {
struct TabOpenRequest {
  TabOpenRequest(const content::OpenURLParams& requested,
      base::OnceCallback<void(content::NavigationHandle&)> done, SiteMode inherited_mode)
      :params(requested),callback(std::move(done)),site_mode(inherited_mode) {}
  content::OpenURLParams params;
  base::OnceCallback<void(content::NavigationHandle&)> callback;
  const SiteMode site_mode;
};
bool Window::CanStageDeferredPopup(content::RenderFrameHost* opener, const GURL& target) const {
  return opener && contents_ && content::WebContents::FromRenderFrameHost(opener) == contents_.get() &&
      (target.is_empty() || target.IsAboutBlank()) && !deferred_popup_ && !live_popup_opener_ &&
      !closing_ && !exiting_ && !pending_restart_ && !tab_departure_.busy() &&
      CanCreateLogicalTab(state_.next_tab_id, pending_popups_);
}

bool Window::ArmDeferredPopup(content::RenderFrameHost* opener, const GURL& target, bool eligible) {
  deferred_popup_ticket_.reset();
  if (!eligible || !CanStageDeferredPopup(opener, target)) return false;
  deferred_popup_ticket_ = opener->GetGlobalId();
  return true;
}

Window::DeferredPopupObserver::DeferredPopupObserver(content::WebContents* contents,
    base::WeakPtr<Window> window, uint64_t sequence)
    : content::WebContentsObserver(contents), window_(std::move(window)), sequence_(sequence) {}

Window::DeferredPopupObserver::~DeferredPopupObserver() = default;

void Window::DeferredPopupObserver::CloseContents(content::WebContents* source) {
  if (window_) window_->CloseContents(source);
}

void Window::DeferredPopupObserver::DidFinishNavigation(content::NavigationHandle* navigation) {
  if (!navigation->IsInPrimaryMainFrame() || !navigation->HasCommitted() ||
      navigation->IsErrorPage() || !navigation->GetURL().SchemeIsHTTPOrHTTPS()) return;
  auto* entry = web_contents()->GetController().GetLastCommittedEntry();
  if (!entry) return;
  // Adopting detaches this observer and can reparent the new renderer widget.
  base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,
      base::BindOnce(&Window::PresentDeferredPopup, window_, sequence_,
                     entry->GetUniqueID(), navigation->ShouldUpdateHistory()));
}

content::WebContents* Window::AddNewContents(content::WebContents* source,
    std::unique_ptr<content::WebContents> child, const GURL& target,
    WindowOpenDisposition disposition, const blink::mojom::WindowFeatures&, bool, bool* blocked) {
  if (blocked) *blocked = true;
  if (!deferred_popup_creation_ || source != contents_.get() || !child ||
      child->GetBrowserContext() != context_.get() ||
      !CanStageDeferredPopup(child->GetOpener(), target) ||
      *deferred_popup_creation_ != child->GetOpener()->GetGlobalId() ||
      (disposition != WindowOpenDisposition::NEW_FOREGROUND_TAB &&
       disposition != WindowOpenDisposition::NEW_BACKGROUND_TAB &&
       disposition != WindowOpenDisposition::NEW_POPUP &&
       disposition != WindowOpenDisposition::NEW_WINDOW)) return nullptr;
  deferred_popup_creation_.reset();
  deferred_popup_ = std::move(child);
  deferred_popup_->WasHidden();
  deferred_popup_->SetAudioMuted(true);
  SetWebContentsSiteMode(deferred_popup_.get(), EffectiveSiteMode());
  deferred_popup_->SetUserAgentOverride(contents_->GetUserAgentOverride(), true);
  deferred_popup_->NotifyPreferencesChanged();
  auto sequence = ++deferred_popup_sequence_;
  deferred_popup_observer_ =
      std::make_unique<DeferredPopupObserver>(deferred_popup_.get(), weak_factory_.GetWeakPtr(), sequence);
  deferred_popup_->SetDelegate(deferred_popup_observer_.get());
  deferred_popup_timeout_.Start(FROM_HERE, base::Seconds(8), this, &Window::CancelDeferredPopup);
  if (blocked) *blocked = false;
  return deferred_popup_.get();
}

void Window::CancelDeferredPopup() {
  deferred_popup_timeout_.Stop();
  deferred_popup_ticket_.reset();
  deferred_popup_creation_.reset();
  ++deferred_popup_sequence_;
  if (deferred_popup_) deferred_popup_->SetDelegate(nullptr);
  deferred_popup_observer_.reset();
  deferred_popup_.reset();
}

void Window::PresentDeferredPopup(uint64_t sequence, int entry_id, bool record_visit) {
  if (!deferred_popup_ || sequence != deferred_popup_sequence_) return;
  auto* entry = deferred_popup_->GetController().GetLastCommittedEntry();
  if (!entry || entry->GetUniqueID() != entry_id || entry->GetPageType() != content::PAGE_TYPE_NORMAL ||
      !entry->GetURL().SchemeIsHTTPOrHTTPS() || closing_ || exiting_ || pending_restart_ ||
      tab_departure_.busy() || !CanCreateLogicalTab(state_.next_tab_id, pending_popups_)) return;
  const GURL url = entry->GetURL();
  auto self = weak_factory_.GetWeakPtr();
  CaptureTab();
  StoredTab tab;
  tab.id = state_.next_tab_id++;
  tab.url = url.spec();
  tab.title = base::UTF16ToUTF8(deferred_popup_->GetTitle());
  tab.active = true;
  tab_site_modes_.Set(tab.id, WebContentsSiteMode(deferred_popup_.get()));
  state_.tabs[active_tab_].active = false;
  state_.tabs.push_back(std::move(tab));
  active_tab_ = state_.tabs.size() - 1;
  auto replacement = std::move(deferred_popup_);
  replacement->SetDelegate(nullptr);
  deferred_popup_observer_.reset();
  ClosePanel();
  if (!self) return;
  CreateContents(std::move(replacement));
  if (!self) return;
  contents_->SetAudioMuted(false);
  address_->SetText(base::UTF8ToUTF16(url.spec()));
  if (record_visit && state_.profile.id != 0) QueueVisit(true);
  Persist("deferred_popup_committed");
  if (!self) return;
  UpdateToolbar();
  if (!self) return;
  UpdatePermissionStatus();
  if (!self) return;
  NotifyExtensionTabsChanged();
  if (self) contents_->Focus();
}

void Window::DidStartNavigation(content::NavigationHandle* navigation) {
  if (navigation->IsInPrimaryMainFrame() && !navigation->IsSameDocument())
    CancelDeferredPopup();
}

content::WebContents* Window::OpenURLFromTab(content::WebContents* source,const content::OpenURLParams& params,
    base::OnceCallback<void(content::NavigationHandle&)> callback) {
  return OpenURLWithSiteMode(source, params, std::move(callback), EffectiveSiteMode());
}

content::WebContents* Window::OpenURLWithSiteMode(content::WebContents* source,
    const content::OpenURLParams& params,
    base::OnceCallback<void(content::NavigationHandle&)> callback, SiteMode mode) {
  if(closing_||exiting_||pending_restart_||tab_departure_.busy()||source!=contents_.get()||!source)return nullptr;
  if(!params.url.is_valid() || !(params.url.SchemeIsHTTPOrHTTPS() || params.url.SchemeIsFile() || params.url.SchemeIs("about")))return nullptr;
  if(params.disposition==WindowOpenDisposition::CURRENT_TAB) {
    auto self=weak_factory_.GetWeakPtr();auto target=contents_->GetWeakPtr();
    content::NavigationController::LoadURLParams load(params);load.override_user_agent=content::NavigationController::UA_OVERRIDE_TRUE;
    auto handle=contents_->GetController().LoadURLWithParams(load);
    if(handle&&callback)std::move(callback).Run(*handle);
    return self&&target&&self->contents_.get()==target.get()?target.get():nullptr;
  }
  if(params.disposition!=WindowOpenDisposition::NEW_BACKGROUND_TAB &&
      params.disposition!=WindowOpenDisposition::NEW_FOREGROUND_TAB &&
      params.disposition!=WindowOpenDisposition::NEW_WINDOW && params.disposition!=WindowOpenDisposition::NEW_POPUP)return nullptr;
  if(!CanCreateLogicalTab(state_.next_tab_id,pending_popups_))return nullptr;
  if(params.disposition==WindowOpenDisposition::NEW_BACKGROUND_TAB) {
    auto self=weak_factory_.GetWeakPtr();
    CaptureTab();StoredTab tab;tab.id=state_.next_tab_id++;tab.url=params.url.spec();
    tab_site_modes_.Set(tab.id, mode);
    state_.tabs.push_back(std::move(tab));Persist("background_tab_created");
    if(!self)return nullptr;
    UpdateToolbar();if(self)self->NotifyExtensionTabsChanged();return nullptr;
  }
  auto request=std::make_shared<TabOpenRequest>(params,std::move(callback),mode);
  PostTabChange({TabAction::kOpen,0,std::move(request)});
  return nullptr;
}
void Window::PostTabChange(TabChange change) {
  if(closing_||exiting_||pending_restart_||!tab_departure_.Queue(std::move(change),tab_document_epoch_))return;
  auto self=weak_factory_.GetWeakPtr();auto source=contents_->GetWeakPtr();
  const auto serial=tab_departure_.serial();
  UpdateToolbar();
  if(!self)return;
  // Never replace the opener while Content is still dispatching its OpenURL.
  // The state machine owns the request and drops it on navigation/Home/crash.
  base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,base::BindOnce(
      [](base::WeakPtr<Window> window,base::WeakPtr<content::WebContents> source,uint64_t serial) {
        if(!window||window->closing_||window->exiting_)return;
        auto change=window->tab_departure_.TakeQueued(serial,window->tab_document_epoch_);
        if(!change)return;
        if(window->pending_restart_||!source||source.get()!=window->contents_.get()) {window->UpdateToolbar();return;}
        window->RequestTabChange(std::move(*change));
      },self,source,serial));
}
void Window::SelectTab(int64_t id) {
  if(closing_||exiting_||pending_restart_||tab_departure_.busy())return;
  auto found=std::find_if(state_.tabs.begin(),state_.tabs.end(),[id](const auto& tab){return tab.id==id;});
  if(found==state_.tabs.end())return;
  if(found->active){if(tabs_open_)ToggleTabs();return;}
  RequestTabChange({TabAction::kSelect,id});
}
void Window::NewTab() {
  if(!CanCreateLogicalTab(state_.next_tab_id,pending_popups_))return;
  RequestTabChange({TabAction::kNew,0});
}
void Window::CloseTab(int64_t id) {
  if(closing_||exiting_||pending_restart_||tab_departure_.busy())return;
  auto found=std::find_if(state_.tabs.begin(),state_.tabs.end(),[id](const auto& tab){return tab.id==id;});
  if(found==state_.tabs.end())return;
  if(found->active)RequestTabChange({TabAction::kClose,id});
  else ApplyTabChange({TabAction::kClose,id});
}
void Window::RequestTabChange(TabChange change) {
  if(closing_||exiting_||pending_restart_||tab_departure_.busy())return;
  if(contents_->IsCrashed()||!contents_->NeedToFireBeforeUnloadOrUnloadEvents()){ApplyTabChange(change);return;}
  if(!tab_departure_.Begin(change,tab_document_epoch_))return;
  LOG(INFO)<<"Pen tab departure requested serial="<<tab_departure_.serial()<<" action="<<static_cast<int>(change.action);
  UpdateToolbar();
  contents_->DispatchBeforeUnload(false);
}
void Window::BeforeUnloadFired(content::WebContents* source,bool proceed,bool* fire_unload) {
  *fire_unload=false;
  if(source!=contents_.get()||closing_||exiting_)return;
  *fire_unload=tab_departure_.ResolveBefore(tab_document_epoch_,proceed);
  LOG(INFO)<<"Pen tab departure decision proceed="<<proceed<<" unload="<<*fire_unload;
  UpdateToolbar();
}
void Window::CloseContents(content::WebContents* source) {
  if(closing_||exiting_)return;
  if(source && source == deferred_popup_.get()) {
    base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,base::BindOnce(
        [](base::WeakPtr<Window> window,uint64_t sequence) {
          if(window && window->deferred_popup_sequence_ == sequence) window->CancelDeferredPopup();
        },weak_factory_.GetWeakPtr(),deferred_popup_sequence_));
    return;
  }
  if(source!=contents_.get())return;
  auto serial=tab_departure_.Closed(tab_document_epoch_);
  if(!serial) {
    if(live_popup_opener_ && !tab_departure_.busy() && !pending_restart_) {
      base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,base::BindOnce(
          [](base::WeakPtr<Window> window,uint64_t epoch,int64_t tab) {
            if(window && window->live_popup_opener_ && window->tab_document_epoch_ == epoch)
              window->ApplyTabChange({TabAction::kClose,tab});
          },weak_factory_.GetWeakPtr(),tab_document_epoch_,state_.tabs[active_tab_].id));
    }
    return;
  }
  // CloseContents is called from RFH unload completion. Do not destroy that
  // WebContents while its renderer-manager callback is still on the stack.
  base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(FROM_HERE,base::BindOnce(
      [](base::WeakPtr<Window> window,uint64_t serial,uint64_t epoch){
        if(!window||window->closing_||window->exiting_||window->pending_restart_)return;
        auto change=window->tab_departure_.Take(serial,window->tab_document_epoch_);
        if(!change||window->tab_document_epoch_!=epoch)return;
        LOG(INFO)<<"Pen tab departure applied serial="<<serial;
        window->ApplyTabChange(*change);
      },weak_factory_.GetWeakPtr(),*serial,tab_document_epoch_));
}
void Window::ApplyTabChange(TabChange change) {
  if(closing_||exiting_||pending_restart_||tab_departure_.busy())return;
  if(change.completion && !change.completion->CanApply())return;
  auto self=weak_factory_.GetWeakPtr();
  auto found=std::find_if(state_.tabs.begin(),state_.tabs.end(),[change](const auto& tab){return tab.id==change.target;});
  auto open=change.open;
  bool creating=change.action==TabAction::kNew||change.action==TabAction::kOpen;
  if(!creating&&found==state_.tabs.end())return;
  if((creating||(change.action==TabAction::kClose&&state_.tabs.size()==1))&&
      !CanCreateLogicalTab(state_.next_tab_id,pending_popups_))return;
  if(change.action==TabAction::kOpen&&!open)return;
  GURL destination;
  if(creating || (change.action==TabAction::kClose && state_.tabs.size()==1)) {
    destination=open?open->params.url:GURL(change.destination.value_or(Home()));
    if(!destination.is_valid() || !(destination.SchemeIsHTTPOrHTTPS() ||
        destination.SchemeIsFile() || destination.SchemeIs("about")))return;
  }
  CaptureTab();
  bool replace=true;const char* reason=nullptr;
  switch(change.action){
    case TabAction::kSelect:
      active_tab_=static_cast<size_t>(found-state_.tabs.begin());reason="tab_switched";break;
    case TabAction::kNew:
    case TabAction::kOpen:{
      StoredTab tab;tab.id=state_.next_tab_id++;tab.url=destination.spec();tab.active=true;
      if (open) tab_site_modes_.Set(tab.id,open->site_mode);
      state_.tabs.push_back(std::move(tab));active_tab_=state_.tabs.size()-1;reason=open?"popup_created":"tab_created";break;
    }
    case TabAction::kClose:{
      replace=found->active;
      auto current=state_.tabs[active_tab_].id;
      auto closed=static_cast<size_t>(found-state_.tabs.begin());
      tab_site_modes_.Remove(found->id);
      state_.tabs.erase(found);++close_epoch_;
      if(state_.tabs.empty()){
        StoredTab tab;tab.id=state_.next_tab_id++;tab.url=destination.spec();tab.active=true;
        state_.tabs.push_back(std::move(tab));
      }
      active_tab_=replace?std::min(closed,state_.tabs.size()-1):static_cast<size_t>(
          std::find_if(state_.tabs.begin(),state_.tabs.end(),[current](const auto& tab){return tab.id==current;})-state_.tabs.begin());
      reason="tab_closed";break;
    }
  }
  for(size_t i=0;i<state_.tabs.size();++i)state_.tabs[i].active=i==active_tab_;
  if (replace && !internal_history_.empty()) {
    ClosePanel();
    internal_history_.Clear();
  } else if(open)ClosePanel();
  else if(change.action!=TabAction::kClose&&tabs_open_)ToggleTabs();
  if(replace){CreateContents();if(!open && !change.defer_load)RestoreTab();}
  base::WeakPtr<content::NavigationHandle> handle;
  if(open) {
    content::NavigationController::LoadURLParams load(open->params);
    load.frame_tree_node_id=content::FrameTreeNodeId();
    load.override_user_agent=content::NavigationController::UA_OVERRIDE_TRUE;
    handle=contents_->GetController().LoadURLWithParams(load);
  }
  Persist(reason);
  if(!self)return;
  if(change.action==TabAction::kClose)RebuildTabs();
  if(!self)return;
  UpdateToolbar();
  if(!self)return;
  NotifyExtensionTabsChanged();
  if(!self)return;
  if(change.completion)change.completion->Succeeded(
      change.action==TabAction::kClose?change.target:state_.tabs[active_tab_].id);
  if(!self)return;
  if(open&&handle&&open->callback)std::move(open->callback).Run(*handle);
}
}  // namespace pen
