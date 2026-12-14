// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// Window::CanApplyExtensionTabCommand, Window::FinishExtensionTabChange
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_window.h"

#include <algorithm>
#include <limits>
#include <set>
#include <utility>

#include "base/strings/utf_string_conversions.h"
#include "content/public/browser/browser_context.h"
#include "content/public/browser/favicon_status.h"
#include "content/public/browser/navigation_controller.h"
#include "content/public/browser/navigation_entry.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/web_contents.h"
#include "extensions/browser/extension_registry.h"
#include "ui/base/ui_base_types.h"
#include "ui/views/widget/widget.h"
#include "url/gurl.h"

namespace pen {
namespace {
namespace api = ::extensions::api;
ExtensionTabResult Failure(const char* message) { return base::unexpected(std::string(message)); }
bool NativeURL(const std::string& address) {
  GURL url(address);
  return url.is_valid() && (url.SchemeIsHTTPOrHTTPS() || url == GURL("about:blank"));
}
}  // namespace

// The TabDeparture owns this object until an actual mutation or cancellation.
// The API bridge posts completion replies, so dropping it never runs extension
// JS on a Window/navigation teardown stack.
class ExtensionTabChangeCompletion final : public TabChangeCompletion {
 public:
  ExtensionTabChangeCompletion(base::WeakPtr<Window> window,
      ExtensionTabCommand command, ExtensionTabCallback done);
  ~ExtensionTabChangeCompletion() override;
  bool CanApply() const override;
  void Succeeded(int64_t id) override;
 private:
  base::WeakPtr<Window> window_;
  ExtensionTabCommand command_;
  ExtensionTabCallback done_;
};
ExtensionTabChangeCompletion::ExtensionTabChangeCompletion(base::WeakPtr<Window> window,
    ExtensionTabCommand command, ExtensionTabCallback done)
    : window_(std::move(window)), command_(std::move(command)), done_(std::move(done)) {}
ExtensionTabChangeCompletion::~ExtensionTabChangeCompletion() {
  if (done_) std::move(done_).Run(Failure("Native tab departure cancelled or target destroyed"));
}
bool ExtensionTabChangeCompletion::CanApply() const {
  if (!window_ || !window_->CanApplyExtensionTabCommand(command_)) return false;
  if (command_.operation == ExtensionTabOperation::kCreate)
    return CanCreateLogicalTab(window_->state_.next_tab_id, window_->pending_popups_);
  return command_.tab_id && std::any_of(window_->state_.tabs.begin(), window_->state_.tabs.end(),
      [&](const auto& tab) { return tab.id == *command_.tab_id; });
}
void ExtensionTabChangeCompletion::Succeeded(int64_t id) {
  if (!done_) return;
  auto done = std::move(done_);
  if (!window_) { std::move(done).Run(Failure("Native tab owner destroyed")); return; }
  window_->FinishExtensionTabChange(std::move(command_), std::move(done), id);
}

bool Window::CanApplyExtensionTabCommand(const ExtensionTabCommand& command) const {
  if (closing_ || exiting_ || pending_restart_ || !contents_ || !widget_ ||
      context_->ShutdownStarted() || command.caller.extension_id.empty() ||
      command.caller.still_valid.is_null() || command.caller.still_valid.IsCancelled() ||
      !command.caller.still_valid.Run()) return false;
  if (command.caller.document) {
    auto* frame = command.caller.document->AsRenderFrameHostIfValid();
    if (!frame || frame->GetBrowserContext() != context_) return false;
  }
  auto* registry = ::extensions::ExtensionRegistry::Get(context_);
  return registry && registry->enabled_extensions().Contains(command.caller.extension_id);
}
ExtensionTabResult Window::ExtensionTabsSnapshot(const ExtensionTabCaller& caller,
    std::optional<int> result_tab_id) {
  if (closing_ || exiting_ || pending_restart_ || tab_departure_.busy() ||
      !contents_ || !widget_ || state_.tabs.empty() ||
      state_.tabs.size() - 1 > static_cast<size_t>(std::numeric_limits<int>::max()))
    return Failure("Native logical-tab snapshot unavailable or busy");
  if (!caller.extension_id.empty()) {
    ExtensionTabCommand command;
    command.caller = caller;
    if (!CanApplyExtensionTabCommand(command)) return Failure("Native tab caller no longer valid");
  }
  ExtensionTabSnapshot snapshot;
  snapshot.result_tab_id = result_tab_id;
  const auto bounds = widget_->GetWindowBoundsInScreen();
  snapshot.window.id = 1;
  snapshot.window.focused = widget_->IsActive();
  snapshot.window.left = bounds.x(); snapshot.window.top = bounds.y();
  snapshot.window.width = bounds.width(); snapshot.window.height = bounds.height();
  snapshot.window.incognito = context_->IsOffTheRecord();
  snapshot.window.type = api::windows::WindowType::kNormal;
  snapshot.window.state = widget_->IsFullscreen() ? api::windows::WindowState::kFullscreen :
      widget_->IsMinimized() ? api::windows::WindowState::kMinimized :
      widget_->IsMaximized() ? api::windows::WindowState::kMaximized : api::windows::WindowState::kNormal;
  snapshot.window.always_on_top = widget_->GetZOrderLevel() != ui::ZOrderLevel::kNormal;
  snapshot.tabs.reserve(state_.tabs.size());
  for (size_t i = 0; i < state_.tabs.size(); ++i) {
    const auto& stored = state_.tabs[i];
    if (stored.id <= 0 || stored.id > std::numeric_limits<int>::max())
      return Failure("Native logical tab ID exceeds the extension integer range");
    api::tabs::Tab tab;
    tab.id = static_cast<int>(stored.id); tab.index = static_cast<int>(i); tab.window_id = 1;
    tab.group_id = -1;
    tab.active = tab.selected = tab.highlighted = stored.active;
    tab.pinned = tab.frozen = tab.auto_discardable = false;
    tab.discarded = !stored.active;
    tab.incognito = snapshot.window.incognito;
    tab.audible = false;
    tab.status = api::tabs::TabStatus::kUnloaded;
    tab.last_accessed = 0;  // Removed from the wire unless an actual time is known.
    if (stored.active) {
      const auto& committed_url = contents_->GetLastCommittedURL();
      tab.status = contents_->IsLoading() ? api::tabs::TabStatus::kLoading :
          committed_url.is_empty() ? api::tabs::TabStatus::kUnloaded : api::tabs::TabStatus::kComplete;
      tab.url = committed_url.is_empty() ? stored.url : committed_url.spec();
      tab.title = base::UTF16ToUTF8(contents_->GetTitle());
      tab.audible = contents_->IsCurrentlyAudible();
      api::tabs::MutedInfo muted;
      muted.muted = contents_->IsAudioMuted();
      muted.reason = api::tabs::MutedInfoReason::kNone;
      tab.muted_info = std::move(muted);
      const auto content_bounds = contents_->GetContainerBounds();
      tab.width = content_bounds.width(); tab.height = content_bounds.height();
      auto* pending = contents_->GetController().GetPendingEntry();
      if (pending) tab.pending_url = pending->GetURL().spec();
      auto* committed = contents_->GetController().GetLastCommittedEntry();
      if (committed && !committed->GetFavicon().url.is_empty())
        tab.fav_icon_url = committed->GetFavicon().url.spec();
      extension_tab_last_accessed_[stored.id] = contents_->GetLastActiveTime();
    } else {
      tab.url = stored.url;
      tab.title = stored.title;
    }
    snapshot.by_id.emplace_hint(snapshot.by_id.end(), *tab.id, ExtensionTabSnapshot::TabInfo{i, false});
    snapshot.tabs.push_back(std::move(tab));
  }
  // Visit only recorded times. The transparent lookup preserves 64-bit IDs.
  for (auto it = extension_tab_last_accessed_.begin(); it != extension_tab_last_accessed_.end();) {
    const auto live = snapshot.by_id.find(it->first);
    if (live == snapshot.by_id.end()) {
      it = extension_tab_last_accessed_.erase(it);
      continue;
    }
    if (!it->second.is_null()) {
      live->second.known_last_accessed = true;
      snapshot.tabs[live->second.index].last_accessed = it->second.InMillisecondsFSinceUnixEpoch();
    }
    ++it;
  }
  if (caller.document) {
    auto* frame = caller.document->AsRenderFrameHostIfValid();
    if (frame && content::WebContents::FromRenderFrameHost(frame) == contents_.get())
      snapshot.sender_tab_id = static_cast<int>(state_.tabs[active_tab_].id);
  }
  return snapshot;
}

void Window::RunExtensionTabCommand(ExtensionTabCommand command, ExtensionTabCallback done) {
  if (!CanApplyExtensionTabCommand(command) || tab_departure_.busy()) {
    std::move(done).Run(Failure("Native tab owner busy, cancelled or unavailable")); return;
  }
  if (command.window_id && *command.window_id != 1 &&
      *command.window_id != api::windows::WINDOW_ID_CURRENT) {
    std::move(done).Run(Failure("No requested native window in this context")); return;
  }
  if (command.operation == ExtensionTabOperation::kSnapshot) {
    std::move(done).Run(ExtensionTabsSnapshot(command.caller)); return;
  }
  if (command.url && !NativeURL(*command.url)) {
    std::move(done).Run(Failure("Unsupported native logical-tab navigation URL")); return;
  }
  if (command.operation == ExtensionTabOperation::kCreate) {
    if (!CanCreateLogicalTab(state_.next_tab_id, pending_popups_)) {
      std::move(done).Run(Failure("Native tab ID range reached")); return;
    }
    if (!command.active.value_or(true)) {
      CaptureTab();
      StoredTab tab;
      const int id = static_cast<int>(state_.next_tab_id++);
      tab.id = id; tab.url = command.url.value_or("about:blank");
      state_.tabs.push_back(std::move(tab));
      auto self = weak_factory_.GetWeakPtr();
      Persist("extension_background_tab_created");
      if (!self) { std::move(done).Run(Failure("Native tab owner destroyed")); return; }
      self->UpdateToolbar();
      if (!self) { std::move(done).Run(Failure("Native tab owner destroyed")); return; }
      self->NotifyExtensionTabsChanged();
      if (!self) { std::move(done).Run(Failure("Native tab owner destroyed")); return; }
      std::move(done).Run(self->ExtensionTabsSnapshot(command.caller, id)); return;
    }
    TabChange change{TabAction::kNew, 0};
    change.destination = command.url.value_or("about:blank");
    change.defer_load = true;
    change.completion = std::make_shared<ExtensionTabChangeCompletion>(
        weak_factory_.GetWeakPtr(), std::move(command), std::move(done));
    RequestTabChange(std::move(change)); return;
  }
  if (command.operation == ExtensionTabOperation::kRemove) {
    std::set<int64_t> targets(command.tab_ids.begin(), command.tab_ids.end());
    if (targets.empty() || targets.size() != command.tab_ids.size()) {
      std::move(done).Run(Failure("Invalid native tab removal set")); return;
    }
    for (const auto& tab : state_.tabs) {
      targets.erase(tab.id);
      if (targets.empty()) break;
    }
    if (!targets.empty()) {
      std::move(done).Run(Failure("No requested native tab in this context")); return;
    }
    command.next_removal = 0;
    RemoveExtensionTabs(std::move(command), std::move(done)); return;
  }
  const auto id = command.tab_id.value_or(static_cast<int>(state_.tabs[active_tab_].id));
  auto found = std::find_if(state_.tabs.begin(), state_.tabs.end(),
      [id](const auto& tab) { return tab.id == id; });
  if (found == state_.tabs.end()) { std::move(done).Run(Failure("No matching native tab")); return; }
  command.tab_id = id;
  if (command.operation == ExtensionTabOperation::kReload && !found->active) {
    std::move(done).Run(Failure("Activate an unloaded logical tab before reloading it")); return;
  }
  if (command.operation == ExtensionTabOperation::kUpdate) {
    if ((found->active && command.active == false) ||
        (!found->active && command.url && command.active != true)) {
      std::move(done).Run(Failure("Cannot leave no active tab or navigate an unloaded tab without activation")); return;
    }
    if (!command.url && (!command.active.value_or(false) || found->active)) {
      std::move(done).Run(ExtensionTabsSnapshot(command.caller, id)); return;
    }
  }
  TabChange change{TabAction::kSelect, id};
  change.defer_load = command.url.has_value() || command.operation == ExtensionTabOperation::kReload;
  change.completion = std::make_shared<ExtensionTabChangeCompletion>(
      weak_factory_.GetWeakPtr(), std::move(command), std::move(done));
  RequestTabChange(std::move(change));
}
void Window::RemoveExtensionTabs(ExtensionTabCommand command, ExtensionTabCallback done) {
  if (!CanApplyExtensionTabCommand(command) || tab_departure_.busy()) {
    std::move(done).Run(Failure("Native removal cancelled or owner busy")); return;
  }
  if (command.next_removal == command.tab_ids.size()) {
    std::move(done).Run(ExtensionTabsSnapshot(command.caller)); return;
  }
  const int id = command.tab_ids[command.next_removal++];
  command.tab_id = id;
  const auto found = std::find_if(state_.tabs.begin(), state_.tabs.end(),
      [id](const auto& tab) { return tab.id == id; });
  if (found == state_.tabs.end()) { std::move(done).Run(Failure("Native removal target disappeared")); return; }
  const bool active = found->active;
  TabChange change{TabAction::kClose, id};
  change.completion = std::make_shared<ExtensionTabChangeCompletion>(
      weak_factory_.GetWeakPtr(), std::move(command), std::move(done));
  if (active) RequestTabChange(std::move(change)); else ApplyTabChange(std::move(change));
}
void Window::FinishExtensionTabChange(ExtensionTabCommand command, ExtensionTabCallback done, int64_t id) {
  if (!CanApplyExtensionTabCommand(command)) {
    std::move(done).Run(Failure("Native tab mutation caller cancelled")); return;
  }
  if (command.operation == ExtensionTabOperation::kRemove) {
    RemoveExtensionTabs(std::move(command), std::move(done)); return;
  }
  auto self = weak_factory_.GetWeakPtr();
  if (command.operation == ExtensionTabOperation::kCreate) RestoreTab();
  else if (command.url || command.operation == ExtensionTabOperation::kReload) {
    RestoreTab(false);
    if (!self) { std::move(done).Run(Failure("Native tab owner destroyed")); return; }
    if (!self->restoration_valid_) { std::move(done).Run(Failure("Native navigation restoration invalid")); return; }
    if (command.url) self->Load(GURL(*command.url));
    else self->contents_->GetController().Reload(
        command.bypass_cache ? content::ReloadType::BYPASSING_CACHE : content::ReloadType::NORMAL, false);
  }
  if (!self) { std::move(done).Run(Failure("Native tab owner destroyed")); return; }
  self->NotifyExtensionTabsChanged();
  if (!self) { std::move(done).Run(Failure("Native tab owner destroyed")); return; }
  std::move(done).Run(self->ExtensionTabsSnapshot(command.caller, static_cast<int>(id)));
}
void Window::NotifyExtensionTabsChanged() {
  if (!extension_tab_events_ready_) return;
  auto current = ExtensionTabsSnapshot(ExtensionTabCaller{});
  if (!current.has_value()) return;
  auto previous = std::move(extension_tab_event_snapshot_);
  // Advance even without listeners. Dispatch may reenter or destroy this Window.
  extension_tab_event_snapshot_ = std::move(*current);
  DispatchExtensionTabEvents(context_, previous ? &*previous : nullptr, *extension_tab_event_snapshot_);
}
}  // namespace pen
