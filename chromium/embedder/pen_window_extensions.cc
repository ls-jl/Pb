// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// Window::BrowseLocalExtensionDirectory, Window::PrepareLocalExtensionInstall, Window::CommitLocalExtensionInstall
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_window.h"

#include <utility>
#include <algorithm>
#include <limits>

#include "base/logging.h"
#include "base/files/file_enumerator.h"
#include "base/files/file_util.h"
#include "base/strings/utf_string_conversions.h"
#include "extensions/browser/extension_file_task_runner.h"
#include "extensions/browser/extension_action.h"
#include "extensions/browser/extension_action_manager.h"
#include "extensions/browser/extension_registry.h"
#include "pen_browser/pen_browser_context.h"
#include "pen_browser/pen_extensions_browser_client.h"

namespace pen {
namespace {
struct LocalExtensionListing {
  std::vector<std::pair<std::string,bool>> entries;
  bool valid=false,installable=false;
};
LocalExtensionListing ListLocalExtensions(const std::string& name) {
  const base::FilePath path(name);
  base::FilePath canonical;
  if(!extensions::InstallPickerPathAllowed(name) || !base::NormalizeFilePath(path,&canonical) ||
      canonical!=path || base::IsLink(path))return {};
  LocalExtensionListing result;
  const auto manifest=path.AppendASCII("manifest.json");
  result.installable=base::PathIsReadable(manifest) && !base::IsLink(manifest);
  base::FileEnumerator files(path,false,base::FileEnumerator::FILES |
      base::FileEnumerator::DIRECTORIES | base::FileEnumerator::SHOW_SYM_LINKS);
  size_t count=0;
  for(auto item=files.Next();!item.empty();item=files.Next()) {
    if(++count>4096)return {};
    if(base::IsLink(item) || item.BaseName().value().starts_with('.'))continue;
    const bool directory=files.GetInfo().IsDirectory();
    if(directory || item.MatchesExtension(FILE_PATH_LITERAL(".crx")) || item.MatchesExtension(FILE_PATH_LITERAL(".zip")))
      result.entries.emplace_back(item.value(),directory);
  }
  result.valid=files.GetError()==base::File::FILE_OK;
  std::ranges::sort(result.entries,[](const auto& a,const auto& b) {
    return a.second!=b.second?a.second>b.second:a.first<b.first;
  });
  return result;
}
} // namespace

void Window::CancelLocalExtensionInstall() {
  ++extension_install_epoch_;
  const auto request=std::exchange(extension_install_request_,0);
  const auto token=std::exchange(extension_install_token_,{});
  const auto info=std::move(extension_install_info_);extension_install_info_.reset();
  extension_install_permissions_={};extension_local_entries_.clear();extension_directory_installable_=false;
  if(request)extension_operation_pending_=false;
  extension_install_stage_=LocalInstallStage::Selecting;
  if(!context_)return;
  auto* service=static_cast<BrowserContext*>(context_.get())->extensions();
  if(!service)return;
  const auto weak=weak_factory_.GetWeakPtr();
  if(request)service->Cancel(request);
  if(!weak || token.empty() || !info)return;
  extensions::Request cancel;cancel.request_id=++extension_request_id_;cancel.context=service->context();
  cancel.operation=extensions::Operation::kCancelInstall;cancel.install_token=token;cancel.extension_id=info->id;
  service->Execute(std::move(cancel),[](extensions::Result){});
}

void Window::BeginLocalExtensionInstall(std::string update_id) {
  if(closing_ || exiting_ || pending_restart_ || extension_operation_pending_)return;
  CancelLocalExtensionInstall();extension_update_target_=std::move(update_id);
  ShowPanel(Panel::kExtensionInstall);
  BrowseLocalExtensionDirectory(extensions::kInstallPickerRoot);
}

void Window::BrowseLocalExtensionDirectory(std::string path) {
  if(panel_!=Panel::kExtensionInstall || closing_ || exiting_ || pending_restart_ || extension_operation_pending_)return;
  if(!extensions::InstallPickerPathAllowed(path)) {
    CancelLocalExtensionInstall();status_=Text("extension_folder_unavailable");RebuildPanel();return;
  }
  CancelLocalExtensionInstall();extension_directory_=std::move(path);
  extension_install_stage_=LocalInstallStage::Reading;status_.clear();
  const auto epoch=extension_install_epoch_;
  RebuildPanel();
  ::extensions::GetExtensionFileTaskRunner()->PostTaskAndReplyWithResult(FROM_HERE,
      base::BindOnce(&ListLocalExtensions,extension_directory_),
      base::BindOnce([](base::WeakPtr<Window> window,uint64_t epoch,LocalExtensionListing listing) {
        if(!window || window->closing_ || window->exiting_ || window->pending_restart_ ||
            window->panel_!=Panel::kExtensionInstall || window->extension_install_epoch_!=epoch)return;
        window->extension_install_stage_=LocalInstallStage::Selecting;
        window->extension_local_entries_=std::move(listing.entries);
        window->extension_directory_installable_=listing.installable && listing.valid;
        if(!listing.valid)window->status_=window->Text("extension_folder_unavailable");
        window->RebuildPanel();
      },weak_factory_.GetWeakPtr(),epoch));
}

void Window::PrepareLocalExtensionInstall(std::string path,std::optional<extensions::StorePackageIdentity> store) {
  if(panel_!=Panel::kExtensionInstall || closing_ || exiting_ || pending_restart_ || extension_operation_pending_)return;
  if(!extensions::InstallPickerPathAllowed(path)) {
    CancelLocalExtensionInstall();status_=Text("extension_folder_unavailable");RebuildPanel();return;
  }
  auto* service=static_cast<BrowserContext*>(context_.get())->extensions();
  if(!service || !service->capabilities().operations.contains(extensions::Operation::kPrepareInstall))return;
  CancelLocalExtensionInstall();
  const auto epoch=extension_install_epoch_;
  extensions::Request request;request.request_id=++extension_request_id_;request.context=service->context();
  request.operation=extensions::Operation::kPrepareInstall;request.unpacked_path=std::move(path);
  request.store_package=std::move(store);
  request.extension_id=extension_update_target_;extension_install_request_=request.request_id;
  extension_install_stage_=LocalInstallStage::Preparing;extension_operation_pending_=true;status_.clear();RebuildPanel();
  service->Execute(std::move(request),[weak=weak_factory_.GetWeakPtr(),epoch](extensions::Result result) {
    if(!weak || weak->extension_install_epoch_!=epoch)return;
    weak->extension_install_request_=0;weak->extension_operation_pending_=false;
    if(weak->closing_ || weak->exiting_ || weak->pending_restart_ || weak->panel_!=Panel::kExtensionInstall)return;
    if(result.status==extensions::Status::kOk && result.info && result.permissions) {
      weak->extension_install_info_=std::move(result.info);
      weak->extension_install_token_=std::move(result.install_token);
      weak->extension_install_permissions_=std::move(*result.permissions);
      weak->extension_install_stage_=LocalInstallStage::Confirming;
    } else {
      weak->extension_install_stage_=LocalInstallStage::Selecting;
      weak->status_=result.message.empty()?weak->Text("failed"):base::UTF8ToUTF16(result.message);
    }
    weak->RebuildPanel();
  });
}

void Window::CommitLocalExtensionInstall() {
  if(panel_!=Panel::kExtensionInstall || closing_ || exiting_ || pending_restart_ || extension_operation_pending_ ||
      extension_install_stage_!=LocalInstallStage::Confirming || extension_install_token_.empty() || !extension_install_info_)return;
  auto* service=static_cast<BrowserContext*>(context_.get())->extensions();if(!service)return;
  extensions::Request request;request.request_id=++extension_request_id_;request.context=service->context();
  request.operation=extensions::Operation::kCommitInstall;request.extension_id=extension_install_info_->id;
  request.install_token=std::exchange(extension_install_token_,{});extension_install_request_=request.request_id;
  extension_operation_pending_=true;extension_install_stage_=LocalInstallStage::Committing;
  const auto epoch=extension_install_epoch_;RebuildPanel();
  service->Execute(std::move(request),[weak=weak_factory_.GetWeakPtr(),epoch](extensions::Result result) {
    if(!weak || weak->extension_install_epoch_!=epoch)return;
    weak->extension_install_request_=0;weak->extension_operation_pending_=false;
    if(weak->closing_ || weak->exiting_ || weak->pending_restart_)return;
    if(result.status==extensions::Status::kOk) {
      weak->CancelLocalExtensionInstall();weak->ShowPanel(Panel::kExtensions);weak->status_=weak->Text("saved");
    } else {
      weak->extension_install_stage_=LocalInstallStage::Selecting;
      weak->extension_install_info_.reset();
      weak->status_=result.message.empty()?weak->Text("failed"):base::UTF8ToUTF16(result.message);
      weak->RebuildPanel();
    }
  });
}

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
    if (weak->panel_ == Panel::kExtensions || weak->panel_ == Panel::kManageExtension ||
        weak->panel_==Panel::kExtensionStore || weak->panel_==Panel::kStoreDetail)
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
  const bool remove = operation == extensions::Operation::kUnload || operation == extensions::Operation::kUninstall;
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
