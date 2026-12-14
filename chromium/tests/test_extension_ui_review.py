# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Source-only regressions for extension action availability and actual busy controls.

Executes extracted production menu/action methods with the real native facade.
Views rendering, WeakPtr, strings, root-tab registration, registry/action manager
and the runtime adapter are explicit boundaries, not Chromium implementations.
Tests do not certify rendering, rebuilt binaries, browser startup or devices.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
EMBEDDER = ROOT / 'chromium/embedder'


def extract(source, signature):
    start = source.index(signature)
    end = source.index('{', start) + 1
    depth = 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[start:end]


CPP = r'''
#include "pen_extensions.h"
#include "pen_ui_model.h"
#include "pen_internal_scheme.h"
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <functional>
#include <filesystem>
#include <iostream>
#include <limits>
#include <map>
#include <memory>
#include <optional>
#include <ranges>
#include <string>
#include <utility>
#include <vector>
#define LOG(level) std::cerr
namespace extensions {
using ExtensionId = std::string;
struct Extension {ExtensionId id=std::string(32,'a');};
struct ExtensionRegistry {
  bool enabled=true;
  Extension extension;
  const ExtensionRegistry& enabled_extensions() const {return *this;}
  const Extension* GetByID(const ExtensionId& id) const {return enabled && id==extension.id?&extension:nullptr;}
  template<class C> static ExtensionRegistry* Get(C* context) {
    return context->registry_available?&context->registry:nullptr;
  }
};
struct ExtensionAction {
  bool visible=true;
  std::map<int,bool> per_tab;
  mutable int last_tab=-1;
  bool GetIsVisible(int tab) const {
    last_tab=tab;
    const auto found=per_tab.find(tab);return found==per_tab.end()?visible:found->second;
  }
};
struct ExtensionActionManager {
  bool has_action=true;
  ExtensionAction action;
  ExtensionAction* GetExtensionAction(const Extension&) {return has_action?&action:nullptr;}
  template<class C> static ExtensionActionManager* Get(C* context) {
    return context->manager_available?&context->actions:nullptr;
  }
};
}
namespace base {
std::u16string UTF8ToUTF16(const std::string& s) { return {s.begin(), s.end()}; }
struct FilePath {
  std::filesystem::path path;
  explicit FilePath(const std::string& value):path(value){}
  FilePath BaseName() const {return FilePath(path.filename().string());}
  FilePath DirName() const {return FilePath(path.parent_path().string());}
  std::string value() const {return path.string();}
};
template<class T> struct WeakPtr {
  T* pointer;
  std::weak_ptr<int> alive;
  explicit operator bool() const { return !alive.expired(); }
  T* operator->() const { assert(!alive.expired()); return pointer; }
};
template<class T> struct WeakFactory {
  explicit WeakFactory(T* pointer): pointer(pointer) {}
  T* pointer;
  std::shared_ptr<int> alive = std::make_shared<int>(0);
  WeakPtr<T> GetWeakPtr() { return {pointer, alive}; }
};
template<class T> T* Unretained(T* value) { return value; }
template<class M,class T,class... A> auto BindRepeating(M method,T* owner,A... args) {
  return [method,owner,args...] { std::invoke(method,owner,args...); };
}
template<class F,class T,class... A> std::function<void()> BindRepeating(F method,WeakPtr<T> owner,A... args) {
  return [method,owner,args...] {
    if(!owner)return;
    if constexpr(std::is_member_function_pointer_v<F>)std::invoke(method,owner.pointer,args...);
    else std::invoke(method,owner,args...);
  };
}
}
namespace gfx {
struct Rect {
  Rect() = default;
  Rect(int x,int y,int width,int height): x_(x),y_(y),width_(width),height_(height) {}
  int x_=0,y_=0,width_=0,height_=0;
  int x() const {return x_;} int y() const {return y_;}
  int width() const {return width_;} int height() const {return height_;}
  bool IsEmpty() const {return width_<=0 || height_<=0;}
  void Inset(int value) {x_+=value;y_+=value;width_-=2*value;height_-=2*value;}
};
}
namespace views {
struct Widget {
  gfx::Rect bounds;
  gfx::Rect GetClientAreaBoundsInScreen() const {return bounds;}
};
}
namespace pen {
PRODUCTION_WARNINGS
PRODUCTION_BOUNDS
struct GURL {
  std::string value;
  GURL()=default;
  explicit GURL(std::string input):value(std::move(input)){}
};
PRODUCTION_ROUTES
const std::string kId(32,'a');
extensions::ExtensionInfo Info() {
  extensions::ExtensionInfo info;
  info.id=kId;info.name="Review fixture";info.version="1.0";
  info.loaded=info.enabled=info.has_action=info.has_options=true;
  return info;
}
class Runtime final : public extensions::ExtensionsRuntime {
 public:
  unsigned executions=0;
  bool visible=true,defer_list=false;
  extensions::Status reload_status=extensions::Status::kOk;
  std::optional<extensions::Operation> pending_operation;
  std::function<void(const extensions::Request&)> on_execute;
  extensions::Callback pending;
  extensions::Capabilities capabilities() const override {
    extensions::Capabilities caps;
    caps.runtime=caps.action=caps.options=true;
    using Op=extensions::Operation;
    caps.operations={Op::kList,Op::kReload,Op::kEnable,Op::kDisable,Op::kUnload,Op::kUninstall,
        Op::kInvokeAction,Op::kOpenOptions,Op::kPrepareInstall};
    return caps;
  }
  void Execute(const extensions::Context&,const extensions::Request& request,
               extensions::Callback callback) override {
    ++executions;
    if(on_execute)on_execute(request);
    using Op=extensions::Operation;
    if(request.operation==Op::kReload || request.operation==Op::kUnload || request.operation==Op::kUninstall ||
        (request.operation==Op::kList && defer_list)) {
      pending_operation=request.operation;pending=std::move(callback);return;
    }
    extensions::Result result;
    result.status=extensions::Status::kOk;
    if(request.operation==Op::kList)result.extensions.push_back(Info());
    else if(request.operation==Op::kPrepareInstall) {
      result.info=Info();result.info->loaded=result.info->enabled=false;
      result.permissions=extensions::Permissions{};result.install_token=std::string(32,'c');
    }
    else if(request.operation==Op::kInvokeAction && !visible)
      result.status=extensions::Status::kPermissionDenied;
    callback(std::move(result));
  }
  void Cancel(uint64_t) override {pending={};pending_operation.reset();}
  void CompletePending() {
    assert(pending);
    extensions::Result result;result.status=reload_status;
    if(*pending_operation==extensions::Operation::kList)result.extensions.push_back(Info());
    else {
      result.info=Info();
      if(*pending_operation==extensions::Operation::kUnload || *pending_operation==extensions::Operation::kUninstall)
        result.info->loaded=result.info->enabled=false;
    }
    pending_operation.reset();
    auto callback=std::move(pending);callback(std::move(result));
  }
};
struct BrowserContext {
  explicit BrowserContext(std::unique_ptr<Runtime> runtime)
      :service({std::string(32,'1'),1,std::string(32,'2'),false},std::move(runtime)) {}
  extensions::ExtensionService service;
  bool shutdown=false,registry_available=true,manager_available=true;
  ::extensions::ExtensionRegistry registry;
  ::extensions::ExtensionActionManager actions;
  void* registered_contents=nullptr;
  bool ShutdownStarted() const {return shutdown;}
  extensions::ExtensionService* extensions() {return &service;}
};
void* GetActiveExtensionTab(BrowserContext* context) {return context->registered_contents;}
struct Control {std::u16string label;std::function<void()> callback;bool enabled;std::string route;};
class Window {
 public:
  explicit Window(std::unique_ptr<Runtime> runtime)
      :context_(std::make_unique<BrowserContext>(std::move(runtime))),weak_factory_(this) {
    context_->registered_contents=contents_.get();
  }
  std::unique_ptr<BrowserContext> context_;
  std::unique_ptr<int> contents_=std::make_unique<int>(0);
  struct Tab {int64_t id;};
  struct State {std::vector<Tab> tabs{{1}};} state_;
  size_t active_tab_=0;
  bool closing_=false,exiting_=false,extension_operation_pending_=false;
  int pending_restart_=0;
  unsigned rebuilds=0;
  uint64_t extension_request_id_=0,panel_epoch_=0;
  uint64_t extension_install_epoch_=0,extension_install_request_=0;
  std::string extension_install_token_;
  Panel panel_=Panel::kManageExtension;
  std::vector<Panel> panel_stack_;
  std::string selected_extension_=kId,confirmation_;
  std::u16string status_;
  std::vector<extensions::ExtensionInfo> extension_entries_{Info()};
  enum class LocalInstallStage {Selecting,Reading,Preparing,Confirming,Committing};
  LocalInstallStage extension_install_stage_=LocalInstallStage::Selecting;
  std::optional<extensions::ExtensionInfo> extension_install_info_;
  extensions::Permissions extension_install_permissions_;
  std::string extension_directory_=extensions::kInstallPickerRoot,extension_update_target_;
  bool extension_directory_installable_=false;
  std::vector<std::pair<std::string,bool>> extension_local_entries_;
  unsigned install_begins=0,install_commits=0,install_cancels=0;
  void BeginLocalExtensionInstall(std::string id) {++install_begins;extension_update_target_=std::move(id);}
  void BrowseLocalExtensionDirectory(std::string path) {extension_directory_=std::move(path);}
  void PrepareLocalExtensionInstall(std::string,std::optional<extensions::StorePackageIdentity> = {});
  void CommitLocalExtensionInstall() {++install_commits;}
  void CancelLocalExtensionInstall() {
    ++install_cancels;++extension_install_epoch_;
    extension_install_info_.reset();extension_install_token_.clear();
    extension_install_stage_=LocalInstallStage::Selecting;
  }
  std::vector<Control> controls;
  std::function<void()> on_rebuild;
  base::WeakFactory<Window> weak_factory_;
  std::u16string Text(const char* value) const {return base::UTF8ToUTF16(value);}
  std::u16string ConfirmationSubject() const {return {};}
  void ClosePanel() {panel_=Panel::kNone;++panel_epoch_;status_.clear();panel_stack_.clear();}
  void ShowPanel(Panel panel) {panel_=panel;++panel_epoch_;status_.clear();RebuildPanel();}
  void ConfirmAction(std::string kind,int64_t) {confirmation_=std::move(kind);panel_=Panel::kConfirm;}
  void PerformConfirmedAction() {RunExtensionOperation(extensions::Operation::kUninstall);}
  void BackPanel() {ClosePanel();}
  std::optional<int> GetActiveTabId(std::optional<int>) const;
  bool CanInvokeExtensionAction(const ::extensions::ExtensionId&) const;
  bool AcceptPanelReply(uint64_t epoch) const;
  void RefreshExtensions();
  void OpenExtensionDetails(std::string id);
  void RunExtensionOperation(extensions::Operation);
  void OnActionChanged(const ::extensions::ExtensionId&,int);
  // Store rendering has its own tests; this fixture exercises local install.
  std::vector<int> BuildStoreRows(){return {};}
  void RebuildPanel() {
    ++rebuilds;controls.clear();
    std::vector<int> internal_rows;
    [[maybe_unused]] auto info=[](const char*,std::u16string) {};
    auto style=[](const char*,std::u16string={},std::u16string={},bool=false) {};
    auto section=[](const char*) {};
    auto row=[this](std::u16string text,std::function<void()> callback,
        bool=false,bool enabled=true) {controls.push_back({std::move(text),std::move(callback),enabled,{}});};
    auto link=[this](std::u16string text,GURL target,bool enabled=true){
      controls.push_back({std::move(text),{},enabled,std::move(target.value)});
    };
    switch(panel_) {
      PRODUCTION_LIST
      PRODUCTION_MANAGE
      PRODUCTION_CONFIRM
      default:break;
    }
    auto callback=on_rebuild;if(callback)callback();
  }
  bool Enabled(const char* label) const {
    auto found=std::find_if(controls.begin(),controls.end(),[this,label](const auto& control){return control.label==Text(label);});
    assert(found!=controls.end());return found->enabled;
  }
  bool Has(const char* label) const {
    return std::ranges::any_of(controls,[&](const auto& control){return control.label==Text(label);});
  }
};
PRODUCTION_ACCEPT
PRODUCTION_ACTIVE_TAB
PRODUCTION_CAN_INVOKE
PRODUCTION_REFRESH
PRODUCTION_DETAILS
PRODUCTION_RUN
PRODUCTION_ACTION_CHANGED
PRODUCTION_PREPARE
}
int main(int argc,char** argv) {
  using namespace pen;
  assert(argc==2);
  const std::string scenario=argv[1];
  std::cout<<std::boolalpha;
  if(scenario=="busy" || scenario=="busy_failure") {
    auto adapter=std::make_unique<Runtime>();auto* runtime=adapter.get();
    Window window(std::move(adapter));window.RebuildPanel();window.rebuilds=0;
    assert(window.Enabled("reload"));
    runtime->on_execute=[&](const auto&) {
      assert(window.extension_operation_pending_ && !window.Enabled("reload"));
    };
    window.RunExtensionOperation(pen::extensions::Operation::kReload);
    assert(window.extension_operation_pending_ && runtime->executions==1);
    const bool enabled=window.Enabled("reload");const auto pending_rebuilds=window.rebuilds;
    window.RunExtensionOperation(pen::extensions::Operation::kReload);
    assert(runtime->executions==1);
    if(scenario=="busy_failure")runtime->reload_status=pen::extensions::Status::kBackendFailure;
    runtime->CompletePending();
    assert(!window.extension_operation_pending_ && window.rebuilds>0);
    assert(window.Enabled("reload"));
    if(scenario=="busy_failure")assert(window.status_==u"failed");
    std::cout<<"{\"pending_reload_enabled\":"<<enabled<<",\"pending_rebuilds\":"<<pending_rebuilds<<"}\n";
  } else if(scenario=="action") {
    auto adapter=std::make_unique<Runtime>();auto* runtime=adapter.get();
    Window window(std::move(adapter));window.RebuildPanel();
    runtime->visible=false;window.context_->actions.action.visible=false;window.OnActionChanged(kId,1);
    const bool enabled=window.Enabled("extension_action");
    window.RunExtensionOperation(pen::extensions::Operation::kInvokeAction);
    assert(runtime->executions==0 && window.panel_==Panel::kManageExtension);
    runtime->visible=true;window.context_->actions.action.visible=true;window.OnActionChanged(kId,1);
    const bool restored=window.Enabled("extension_action");
    assert(restored && runtime->executions==0);
    window.RunExtensionOperation(pen::extensions::Operation::kInvokeAction);
    assert(runtime->executions==1 && window.panel_==Panel::kNone && window.status_==u"saved");
    std::cout<<"{\"disabled_action_button_enabled\":"<<enabled<<",\"reenabled_action_button_enabled\":"<<restored<<"}\n";
  } else if(scenario=="scope") {
    Window window(std::make_unique<Runtime>()),other(std::make_unique<Runtime>());
    assert(window.CanInvokeExtensionAction(kId) && other.CanInvokeExtensionAction(kId));
    window.context_->actions.action.visible=false;
    assert(!window.CanInvokeExtensionAction(kId) && other.CanInvokeExtensionAction(kId));
    window.context_->actions.action.visible=true;
    window.state_.tabs.push_back({2});window.context_->actions.action.per_tab[2]=false;
    window.active_tab_=1;assert(!window.CanInvokeExtensionAction(kId));
    assert(window.context_->actions.action.last_tab==2);
    window.active_tab_=0;assert(window.CanInvokeExtensionAction(kId));
    assert(!window.CanInvokeExtensionAction(std::string(32,'b')));
    window.context_->registry.enabled=false;assert(!window.CanInvokeExtensionAction(kId));
    window.context_->registry.enabled=true;
    window.context_->registry_available=false;assert(!window.CanInvokeExtensionAction(kId));
    window.context_->registry_available=true;
    window.context_->manager_available=false;assert(!window.CanInvokeExtensionAction(kId));
    window.context_->manager_available=true;
    window.context_->actions.has_action=false;assert(!window.CanInvokeExtensionAction(kId));
    window.context_->actions.has_action=true;
    window.context_->registered_contents=nullptr;assert(!window.CanInvokeExtensionAction(kId));
    window.context_->registered_contents=window.contents_.get();
    window.context_->shutdown=true;assert(!window.CanInvokeExtensionAction(kId));
    window.context_->shutdown=false;
    window.closing_=true;assert(!window.CanInvokeExtensionAction(kId));window.closing_=false;
    window.exiting_=true;assert(!window.CanInvokeExtensionAction(kId));window.exiting_=false;
    window.pending_restart_=72;assert(!window.CanInvokeExtensionAction(kId));window.pending_restart_=0;
    window.active_tab_=99;assert(!window.CanInvokeExtensionAction(kId));window.active_tab_=0;
    window.contents_.reset();assert(!window.CanInvokeExtensionAction(kId));
    std::cout<<"{\"scope_guards\":true}\n";
  } else if(scenario=="list") {
    auto adapter=std::make_unique<Runtime>();auto* runtime=adapter.get();runtime->defer_list=true;
    Window window(std::move(adapter));window.panel_=Panel::kExtensions;window.RebuildPanel();
    // Store, local install, then the installed extension (sources moved into the store).
    assert(window.controls.size()==3 && window.controls.back().enabled);
    assert(window.controls.back().route=="pb://extensions/"+kId);
    runtime->on_execute=[&](const auto&) {
      assert(window.controls.size()==3 && !window.controls[0].enabled && !window.controls.back().enabled && window.extension_operation_pending_);
    };
    window.RefreshExtensions();
    assert(window.extension_operation_pending_ && window.controls.size()==3 && !window.controls.back().enabled);
    runtime->CompletePending();
    assert(!window.extension_operation_pending_ && window.controls.size()==3 && window.controls.back().enabled);
    std::cout<<"{\"list_busy_restored\":true}\n";
  } else if(scenario=="confirm") {
    auto adapter=std::make_unique<Runtime>();auto* runtime=adapter.get();
    Window window(std::move(adapter));window.panel_=Panel::kConfirm;window.confirmation_="extension_remove";
    window.RebuildPanel();assert(window.Enabled("confirm") && window.Enabled("cancel"));
    runtime->on_execute=[&](const auto&) {
      assert(window.extension_operation_pending_ && !window.Enabled("confirm") && !window.Enabled("cancel"));
    };
    window.RunExtensionOperation(pen::extensions::Operation::kUninstall);
    assert(!window.Enabled("confirm") && !window.Enabled("cancel"));
    runtime->CompletePending();
    assert(!window.extension_operation_pending_ && window.selected_extension_.empty() && window.panel_==Panel::kExtensions);
    window.panel_=Panel::kConfirm;window.confirmation_="delete_history";window.extension_operation_pending_=true;
    window.RebuildPanel();assert(window.Enabled("confirm") && window.Enabled("cancel"));
    std::cout<<"{\"remove_busy_scoped\":true}\n";
  } else if(scenario=="install") {
    Window window(std::make_unique<Runtime>());window.panel_=Panel::kExtensions;window.RebuildPanel();
    auto local=std::find_if(window.controls.begin(),window.controls.end(),[&](const auto& item){return item.label==window.Text("extension_install_local");});
    assert(local!=window.controls.end() && local->enabled);local->callback();assert(window.install_begins==1 && window.extension_update_target_.empty());
    window.panel_=Panel::kManageExtension;window.RebuildPanel();
    auto update=std::find_if(window.controls.begin(),window.controls.end(),[&](const auto& c){
      return c.label==window.Text("extension_update_local");});
    assert(update!=window.controls.end());
    update->callback();assert(window.install_begins==2 && window.extension_update_target_==kId);
    window.panel_=Panel::kExtensionInstall;window.extension_install_info_=Info();
    window.RebuildPanel();
    assert(!window.Has("extension_parent_folder"));
    window.extension_directory_="/userdisk/Favorite/nested";window.RebuildPanel();
    auto parent=std::find_if(window.controls.begin(),window.controls.end(),[&](const auto& c){
      return c.label==window.Text("extension_parent_folder");});
    assert(parent!=window.controls.end() && parent->enabled);parent->callback();
    assert(window.extension_directory_==pen::extensions::kInstallPickerRoot);
    window.RebuildPanel();assert(!window.Has("extension_parent_folder"));
    window.extension_install_stage_=Window::LocalInstallStage::Confirming;
    window.extension_install_permissions_.api_permissions={"storage"};
    window.extension_install_permissions_.host_permissions={"https://example.test/*"};
    window.RebuildPanel();assert(window.install_commits==0 && window.Enabled("extension_update_local"));
    auto confirm=std::find_if(window.controls.begin(),window.controls.end(),[&](const auto& c){return c.label==window.Text("extension_update_local");});
    assert(confirm!=window.controls.end());confirm->callback();assert(window.install_commits==1);
    window.extension_install_stage_=Window::LocalInstallStage::Committing;window.RebuildPanel();
    assert(window.controls.size()==2 && !window.controls.front().enabled && window.controls.back().enabled);
    window.controls.back().callback();assert(window.install_cancels==1 && window.panel_==Panel::kNone);
    std::cout<<"{\"explicit_install_confirmation\":true}\n";
  } else if(scenario=="picker") {
    auto adapter=std::make_unique<Runtime>();auto* runtime=adapter.get();
    Window window(std::move(adapter));window.panel_=Panel::kExtensionInstall;
    for(const auto* path:{"/userdisk","/tmp/addon.zip","/userdisk/Favorite-other/a.zip",
                         "/userdisk/Favorite/../secondary/a.zip"}) {
      window.PrepareLocalExtensionInstall(path);
      assert(!runtime->executions && !window.extension_operation_pending_ &&
             !window.extension_install_info_ && window.extension_install_token_.empty());
    }
    window.PrepareLocalExtensionInstall("/userdisk/Favorite/nested/addon.zip");
    assert(runtime->executions==1 && window.extension_install_stage_==Window::LocalInstallStage::Confirming);
    window.PrepareLocalExtensionInstall("/userdisk/secondary/addon.zip");
    assert(runtime->executions==1 && !window.extension_install_info_ && window.extension_install_token_.empty());
    std::cout<<"{\"picker_root_enforced\":true}\n";
  } else if(scenario=="reentrant") {
    for(bool refresh:{false,true}) {
      auto window=std::make_unique<Window>(std::make_unique<Runtime>());
      window->on_rebuild=[&] {window.reset();};
      if(refresh)window->RefreshExtensions();
      else window->RunExtensionOperation(pen::extensions::Operation::kReload);
      assert(!window);
    }
    std::cout<<"{\"reentrant_teardown\":true}\n";
  } else if(scenario=="prompt") {
    assert(!ValidWarnings({}) && !ValidWarnings({u""}) && !ValidWarnings({std::u16string(1,u'\0')}));
    assert(ValidWarnings({u"Read the declared diagnostic host"}));
    assert(!ValidWarnings({std::u16string(4097,u'a')}));
    assert(!ValidWarnings(std::vector<std::u16string>(129,u"warning")));
    assert(ValidWarnings(std::vector<std::u16string>(8,std::u16string(4096,u'a'))));
    assert(!ValidWarnings(std::vector<std::u16string>(9,std::u16string(4096,u'a'))));
    for(const auto& bounds:{gfx::Rect(0,0,936,280),gfx::Rect(0,0,280,936),gfx::Rect(0,0,240,200)}) {
      views::Widget parent{bounds};auto result=PromptBounds(&parent);
      assert(!result.IsEmpty() && result.width()>=240 && result.height()>=200);
      assert(result.x()>=0 && result.y()>=0 && result.x()+result.width()<=bounds.width() && result.y()+result.height()<=bounds.height());
    }
    views::Widget small{{0,0,239,200}};assert(PromptBounds(&small).IsEmpty());
    std::cout<<"{\"prompt_guards\":true,\"empty_warnings_rejected\":true}\n";
  } else return 2;
}
'''


class ExtensionUIReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        menus = (EMBEDDER / 'pen_window_menus.cc').read_text()
        window = (EMBEDDER / 'pen_window_extensions.cc').read_text()
        prompt = (EMBEDDER / 'pen_extension_permission_prompt.cc').read_text()
        code = CPP
        internal = (EMBEDDER / 'pen_window_internal.cc').read_text()
        route_start = internal.index('constexpr std::pair<Panel,std::string_view> kInternalRoutes[]')
        routes = internal[route_start:internal.index('}  // namespace',route_start)]
        route = extract(internal, 'GURL Window::InternalRoute(')
        signature = (EMBEDDER / 'pen_window.h').read_text().split('static GURL InternalRoute(',1)[1].split(';',1)[0]
        code = code.replace('PRODUCTION_ROUTES', routes + 'GURL InternalRoute(' + signature + ';\n' +
                            route.replace('Window::InternalRoute', 'InternalRoute'))
        rebuild = extract(menus, 'void Window::RebuildPanel(')
        code = code.replace('PRODUCTION_LIST', rebuild[
            rebuild.index('case Panel::kExtensions:'):rebuild.index('case Panel::kManageExtension:')])
        for name, source, signature in [
            ('WARNINGS', prompt, 'bool ValidWarnings('),
            ('BOUNDS', prompt, 'gfx::Rect PromptBounds('),
            ('MANAGE', menus, 'case Panel::kManageExtension: {'),
            ('CONFIRM', menus, 'case Panel::kConfirm: {'),
            ('ACCEPT', menus, 'bool Window::AcceptPanelReply('),
            ('ACTIVE_TAB', window, 'std::optional<int> Window::GetActiveTabId('),
            ('CAN_INVOKE', window, 'bool Window::CanInvokeExtensionAction('),
            ('REFRESH', window, 'void Window::RefreshExtensions('),
            ('DETAILS', window, 'void Window::OpenExtensionDetails('),
            ('RUN', window, 'void Window::RunExtensionOperation('),
            ('ACTION_CHANGED', window, 'void Window::OnActionChanged('),
            ('PREPARE', window, 'void Window::PrepareLocalExtensionInstall('),
        ]:
            code = code.replace('PRODUCTION_' + name, extract(source, signature))
        cls.temporary = tempfile.TemporaryDirectory(prefix='pen-extension-ui-review-')
        cls.addClassCleanup(cls.temporary.cleanup)
        path = Path(cls.temporary.name) / 'review.cc'
        cls.binary = path.with_suffix('')
        path.write_text(code)
        subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                        '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I' + str(EMBEDDER),
                        str(path), str(EMBEDDER / 'pen_extensions.cc'), '-o', str(cls.binary)],
                       check=True, timeout=60)

    def observe(self, scenario):
        result = subprocess.run([str(self.binary), scenario], timeout=10,
            text=True, capture_output=True, env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_busy_reload_control_must_be_disabled_immediately(self):
        result = self.observe('busy')
        self.assertFalse(result['pending_reload_enabled'], result)
        self.assertGreater(result['pending_rebuilds'], 0, result)

    def test_per_tab_disabled_action_must_not_remain_clickable(self):
        result = self.observe('action')
        self.assertFalse(result['disabled_action_button_enabled'], result)
        self.assertTrue(result['reenabled_action_button_enabled'], result)

    def test_failed_reload_restores_controls(self):
        self.assertFalse(self.observe('busy_failure')['pending_reload_enabled'])

    def test_live_action_scope_and_lifecycle_guards(self):
        self.assertEqual(self.observe('scope'), dict(scope_guards=True))

    def test_list_disables_actual_existing_rows_until_reply(self):
        self.assertEqual(self.observe('list'), dict(list_busy_restored=True))

    def test_remove_confirmation_busy_does_not_disable_other_confirmations(self):
        self.assertEqual(self.observe('confirm'), dict(remove_busy_scoped=True))

    def test_picker_root_and_invalid_source_never_dispatch_install(self):
        self.assertEqual(self.observe('picker'), dict(picker_root_enforced=True))

    def test_pending_rebuild_can_destroy_window(self):
        self.assertEqual(self.observe('reentrant'), dict(reentrant_teardown=True))

    def test_local_install_requires_explicit_confirmation_and_keeps_cancel(self):
        self.assertEqual(self.observe('install'), dict(explicit_install_confirmation=True))

    def test_actual_prompt_warning_and_viewport_fail_closed_guards(self):
        self.assertEqual(self.observe('prompt'), dict(prompt_guards=True, empty_warnings_rejected=True))

    def test_actual_tabs_reply_and_event_redaction(self):
        subprocess.run([sys.executable, str(ROOT / 'chromium/tests/fixtures/extensions/test_tab_query.py')],
                       check=True, timeout=60, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))


if __name__ == '__main__':
    unittest.main()
