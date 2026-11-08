// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_browser/pen_window.h"

#include <utility>
#include <algorithm>
#include <limits>

#include "base/logging.h"
#include "extensions/browser/extension_action.h"
#include "extensions/browser/extension_action_manager.h"
#include "extensions/browser/extension_registry.h"
#include "pen_browser/pen_browser_context.h"
#include "pen_browser/pen_extensions_browser_client.h"

namespace pen {

bool Window::IsValidTabId(int id) const {
  return !closing_ && !exiting_ && !pending_restart_ && id > 0 &&
      std::ranges::any_of(state_.tabs, [id](const auto& tab) { return tab.id == id; });
}

std::optional<int> Window::GetActiveTabId(std::optional<int> window) const {
  if (closing_ || exiting_ || pending_restart_ || (window && *window != 1 && *window != -2) ||
      active_tab_ >= state_.tabs.size()) return std::nullopt;
  auto id = state_.tabs[active_tab_].id;
  return id > 0 && id <= std::numeric_limits<int>::max() ?
      std::optional<int>(static_cast<int>(id)) : std::nullopt;
}

bool Window::IsActionOnToolbar(const ::extensions::ExtensionId&) const {
  // Actions are available through the Extensions menu; no individual toolbar
  // icon is pinned in this embedder.
  return false;
}

bool Window::CanInvokeExtensionAction(const ::extensions::ExtensionId& id) const {
  const auto tab = GetActiveTabId(std::nullopt);
  if (!tab || !context_ || context_->ShutdownStarted() || !contents_ ||
      GetActiveExtensionTab(context_.get()) != contents_.get()) return false;
  auto* registry = ::extensions::ExtensionRegistry::Get(context_.get());
  const auto* extension = registry ? registry->enabled_extensions().GetByID(id) : nullptr;
  if (!extension) return false;
  auto* manager = ::extensions::ExtensionActionManager::Get(context_.get());
  auto* action = manager ? manager->GetExtensionAction(*extension) : nullptr;
  return action && action->GetIsVisible(*tab);
}

void Window::OnActionChanged(const ::extensions::ExtensionId&, int) {
  if (!closing_ && !exiting_ && !pending_restart_ &&
      (panel_ == Panel::kExtensions || panel_ == Panel::kManageExtension))
    RebuildPanel();
}

void Window::OpenPopup(const ::extensions::ExtensionId&, int tab, const GURL& url,
    PenExtensionActionDelegate::PopupCallback done) {
  if (GetActiveTabId(std::nullopt) != tab) {
    std::move(done).Run(base::unexpected("Only the active tab can display a popup")); return;
  }
  ClosePanel();
  if (OpenExtensionURL(url)) std::move(done).Run(base::ok());
  else std::move(done).Run(base::unexpected("Extension popup unavailable"));
}

void Window::RefreshExtensions() {
  if (closing_ || exiting_ || pending_restart_ || extension_operation_pending_)
    return;
  auto* service = static_cast<BrowserContext*>(context_.get())->extensions();
  if (!service || !service->capabilities().runtime) {
    extension_entries_.clear();
    status_ = Text("extension_unavailable");
    RebuildPanel();
    return;
  }
  extensions::Request request;
  request.request_id = ++extension_request_id_;
  request.context = service->context();
  request.operation = extensions::Operation::kList;
  extension_operation_pending_ = true;
  auto weak = weak_factory_.GetWeakPtr();
  if (panel_ == Panel::kExtensions || panel_ == Panel::kManageExtension) RebuildPanel();
  if (!weak) return;
  if (weak->closing_ || weak->exiting_ || weak->pending_restart_) {
    weak->extension_operation_pending_ = false;
    return;
  }
  service->Execute(std::move(request), [weak](extensions::Result result) {
    if (!weak) return;
    weak->extension_operation_pending_ = false;
    if (weak->closing_ || weak->exiting_ || weak->pending_restart_) return;
    if (result.status == extensions::Status::kOk)
      weak->extension_entries_ = std::move(result.extensions);
    else weak->status_ = weak->Text("failed");
    if (weak->panel_ == Panel::kExtensions || weak->panel_ == Panel::kManageExtension)
      weak->RebuildPanel();
  });
}

void Window::OpenExtensionDetails(std::string id) {
  if (closing_ || exiting_ || pending_restart_ || extension_operation_pending_)
    return;
  selected_extension_ = std::move(id);
  ShowPanel(Panel::kManageExtension);
}

void Window::RunExtensionOperation(extensions::Operation operation) {
  if (closing_ || exiting_ || pending_restart_ || extension_operation_pending_ ||
      selected_extension_.empty()) return;
  auto* service = static_cast<BrowserContext*>(context_.get())->extensions();
  if (!service || !service->capabilities().operations.contains(operation)) return;
  if (operation == extensions::Operation::kInvokeAction &&
      !CanInvokeExtensionAction(selected_extension_)) return;
  const bool surface = operation == extensions::Operation::kInvokeAction ||
      operation == extensions::Operation::kOpenOptions;
  const bool remove = operation == extensions::Operation::kUnload;
  if (remove && (panel_ != Panel::kConfirm || confirmation_ != "extension_remove"))
    return;
  extensions::Request request;
  request.request_id = ++extension_request_id_;
  request.context = service->context();
  request.operation = operation;
  request.extension_id = selected_extension_;
  auto weak = weak_factory_.GetWeakPtr();
  if (surface) ClosePanel();
  if (!weak || weak->closing_ || weak->exiting_ || weak->pending_restart_) return;
  extension_operation_pending_ = true;
  auto epoch = panel_epoch_;
  if (!surface && panel_ != Panel::kNone) RebuildPanel();
  if (!weak) return;
  if (weak->closing_ || weak->exiting_ || weak->pending_restart_) {
    weak->extension_operation_pending_ = false;
    return;
  }
  service->Execute(std::move(request),
      [weak, epoch, remove, surface](extensions::Result result) {
    if (!weak) return;
    weak->extension_operation_pending_ = false;
    if (weak->closing_ || weak->exiting_ || weak->pending_restart_) return;
    const bool ok = result.status == extensions::Status::kOk;
    if (weak->AcceptPanelReply(epoch)) {
      if (surface && !ok) {
        weak->ShowPanel(Panel::kManageExtension);
        weak->status_ = weak->Text("failed");
        weak->RebuildPanel();
        return;
      }
      weak->status_ = weak->Text(ok ? "saved" : "failed");
      if (remove && ok) {
        weak->selected_extension_.clear();
        weak->panel_stack_.clear();
        weak->ShowPanel(Panel::kExtensions);
        return;
      }
      if (!surface) weak->RebuildPanel();
    }
    if (!ok) LOG(WARNING) << "Pen extension operation failed status=" << static_cast<int>(result.status);
    if (weak->panel_ == Panel::kExtensions || weak->panel_ == Panel::kManageExtension)
      weak->RefreshExtensions();
  });
}
}  // namespace pen
