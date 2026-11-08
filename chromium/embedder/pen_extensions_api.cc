// Copyright 2012 The Chromium Authors
// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// Permission partitioning and action semantics follow Chromium's
// permissions_api{,_helpers}.cc and extension_action_api.cc, without Chrome UI.

#include "pen_browser/pen_extensions_api.h"

#include <algorithm>
#include <string_view>
#include <utility>

#include "base/check.h"
#include "base/functional/bind.h"
#include "base/json/json_reader.h"
#include "base/json/json_writer.h"
#include "base/location.h"
#include "base/scoped_observation.h"
#include "base/supports_user_data.h"
#include "base/task/bind_post_task.h"
#include "content/public/browser/browser_context.h"
#include "content/public/browser/browser_task_traits.h"
#include "content/public/browser/browser_thread.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/weak_document_ptr.h"
#include "content/public/common/color_parser.h"
#include "content/public/common/url_constants.h"
#include "extensions/browser/api/declarative_net_request/constants.h"
#include "extensions/browser/api/declarative_net_request/prefs_helper.h"
#include "extensions/browser/extension_action.h"
#include "extensions/browser/extension_action_manager.h"
#include "extensions/browser/extension_function.h"
#include "extensions/browser/extension_function_registry.h"
#include "extensions/browser/extension_management_client.h"
#include "extensions/browser/extension_prefs.h"
#include "extensions/browser/extension_registry.h"
#include "extensions/browser/extension_registry_observer.h"
#include "extensions/browser/extensions_browser_client.h"
#include "extensions/browser/icon_util.h"
#include "extensions/browser/permissions/permissions_updater.h"
#include "extensions/common/manifest_handlers/permissions_parser.h"
#include "extensions/common/permissions/permission_message_provider.h"
#include "extensions/common/permissions/permissions_data.h"
#include "extensions/common/permissions/permissions_info.h"
#include "extensions/common/user_script.h"
#include "mojo/public/cpp/bindings/callback_helpers.h"
#include "third_party/skia/include/core/SkColor.h"
#include "ui/gfx/image/image.h"
#include "ui/gfx/image/image_skia.h"
#include "url/origin.h"
#include "url/url_constants.h"

namespace {

namespace ext = ::extensions;
namespace permissions_api = ::extensions::api::permissions;
using ActionDelegate = pen::PenExtensionActionDelegate;

constexpr char kUIKey = 0;
struct PromptConfig {
  pen::PenExtensionPermissionPromptCallback callback;
};
class UIData final : public base::SupportsUserData::Data {
 public:
  base::WeakPtr<ActionDelegate> action;
  std::shared_ptr<PromptConfig> prompt;
};

UIData* GetUI(content::BrowserContext* context, bool create = false) {
  auto* data = static_cast<UIData*>(context->GetUserData(&kUIKey));
  if (!data && create) {
    auto owner = std::make_unique<UIData>();
    data = owner.get();
    context->SetUserData(&kUIKey, std::move(owner));
  }
  return data;
}

permissions_api::Permissions PackPermissions(const ext::PermissionSet& set) {
  permissions_api::Permissions output;
  output.permissions.emplace();
  for (const auto* permission : set.apis()) {
    auto value = permission->ToValue();
    if (!value) {
      output.permissions->push_back(permission->name());
    } else {
      output.permissions->push_back(
          std::string(permission->name()) + "|" +
          base::WriteJson(*value).value_or(""));
    }
  }
  output.origins.emplace();
  for (const auto& host : set.effective_hosts()) {
    output.origins->push_back(host.GetAsString());
  }
  return output;
}

struct ParsedPermissions {
  ext::APIPermissionSet optional_apis;
  ext::APIPermissionSet required_apis;
  ext::URLPatternSet optional_hosts;
  ext::URLPatternSet required_hosts;
  ext::URLPatternSet scriptable_hosts;
  bool unlisted = false;
  bool restricted_file = false;
};

bool ParsePermissions(const permissions_api::Permissions& input,
                      const ext::Extension& extension,
                      bool file_access,
                      ParsedPermissions* result,
                      std::string* error) {
  const auto& required = ext::PermissionsParser::GetRequiredPermissions(&extension);
  const auto& optional = ext::PermissionsParser::GetOptionalPermissions(&extension);
  if (input.permissions) {
    for (const auto& name : *input.permissions) {
      const size_t delimiter = name.find('|');
      const auto* info = ext::PermissionsInfo::GetInstance()->GetByName(
          name.substr(0, delimiter));
      if (!info || info->is_internal()) {
        *error = "Unrecognized permission: " + name;
        return false;
      }
      auto permission = info->CreateAPIPermission();
      if (delimiter != std::string::npos) {
        // Like upstream, only usbDevices accepts the legacy name|JSON form.
        if (info->id() != ext::mojom::APIPermissionID::kUsbDevice) {
          *error = "Only usbDevices supports permission arguments";
          return false;
        }
        auto value = base::JSONReader::Read(name.substr(delimiter + 1),
                                            base::JSON_PARSE_CHROMIUM_EXTENSIONS);
        if (!value || !permission->FromValue(&*value, nullptr, nullptr)) {
          *error = "Invalid permission arguments";
          return false;
        }
      }
      if (required.apis().count(info->id())) {
        result->required_apis.insert(std::move(permission));
      } else if (optional.apis().count(info->id()) && info->supports_optional()) {
        result->optional_apis.insert(std::move(permission));
      } else {
        result->unlisted = true;
      }
    }
  }
  // Parameterized permissions must fit the manifest's values, not just its
  // permission ID. Reject before PermissionsUpdater's manifest-subset CHECK.
  result->unlisted |= !required.apis().Contains(result->required_apis) ||
                      !optional.apis().Contains(result->optional_apis);
  if (!input.origins) {
    return true;
  }
  auto filter = [file_access](URLPattern* pattern) {
    int schemes = pattern->valid_schemes() & ~URLPattern::SCHEME_CHROMEUI;
    if (!file_access && pattern->scheme() != url::kFileScheme) {
      schemes &= ~URLPattern::SCHEME_FILE;
    }
    pattern->SetValidSchemes(schemes);
  };
  for (const auto& origin : *input.origins) {
    URLPattern host(ext::Extension::kValidHostPermissionSchemes);
    if (host.Parse(origin) != URLPattern::ParseResult::kSuccess) {
      *error = "Invalid origin pattern: " + origin;
      return false;
    }
    if (host.scheme() == content::kChromeUIScheme) {
      result->unlisted = true;
      continue;
    }
    filter(&host);
    if (!file_access && (host.valid_schemes() & URLPattern::SCHEME_FILE)) {
      result->restricted_file = true;
      continue;
    }
    bool listed = false;
    if (required.explicit_hosts().ContainsPattern(host)) {
      result->required_hosts.AddPattern(host);
      listed = true;
    } else if (optional.explicit_hosts().ContainsPattern(host)) {
      result->optional_hosts.AddPattern(host);
      listed = true;
    }
    URLPattern scriptable(ext::UserScript::ValidUserScriptSchemes());
    if (scriptable.Parse(origin) == URLPattern::ParseResult::kSuccess) {
      filter(&scriptable);
      if (required.scriptable_hosts().ContainsPattern(scriptable)) {
        result->scriptable_hosts.AddPattern(scriptable);
        listed = true;
      }
    }
    result->unlisted |= !listed;
  }
  return true;
}

bool ContainsPermissions(const ParsedPermissions& requested,
                         const ext::PermissionSet& active) {
  return !requested.unlisted && !requested.restricted_file &&
         active.apis().Contains(requested.optional_apis) &&
         active.apis().Contains(requested.required_apis) &&
         active.explicit_hosts().Contains(requested.optional_hosts) &&
         active.explicit_hosts().Contains(requested.required_hosts) &&
         active.scriptable_hosts().Contains(requested.scriptable_hosts);
}

// Function classes live outside namespace pen: Chromium's declaration and
// validation macros contain unqualified extensions:: names.
class PenFunction : public ::ExtensionFunction,
                    public ext::ExtensionRegistryObserver {
 protected:
  ~PenFunction() override = default;
  virtual bool Parse(std::string* error) = 0;
  virtual void Execute() = 0;

  ResponseAction Run() final {
    DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
    std::string error;
    if (!Parse(&error)) {
      return RespondNow(Error(error.empty() ? "Invalid API arguments" : error));
    }
    if (!browser_context() || !extension() || browser_context()->ShutdownStarted()) {
      return RespondNow(Error("Pen extension context is unavailable"));
    }
    if (render_frame_host()) {
      document_ = render_frame_host()->GetWeakDocumentPtr();
    } else if (!is_from_service_worker()) {
      return RespondNow(Error("Pen extension caller is unavailable"));
    }
    observation_.Observe(ext::ExtensionRegistry::Get(browser_context()));
    pending_ = true;
    if (!content::GetUIThreadTaskRunner({})->PostTask(
            FROM_HERE, base::BindOnce(&PenFunction::PostedExecute,
                                      base::RetainedRef(this)))) {
      observation_.Reset();
      pending_ = false;
      return RespondNow(Error("Pen UI task runner is shutting down"));
    }
    return RespondLater();
  }

  bool CanContinue() {
    if (did_respond()) {
      return false;
    }
    auto* context = browser_context();
    if (!context || context->ShutdownStarted() || !extension() ||
        (document_ && !document_->AsRenderFrameHostIfValid()) ||
        ext::ExtensionRegistry::Get(context)->enabled_extensions()
                .GetByID(extension_id()) != extension() || !HasPermission()) {
      Reply(Error("Pen extension request was cancelled"));
      return false;
    }
    return true;
  }

  void Reply(ResponseValue response) {
    pending_ = false;
    observation_.Reset();
    Respond(std::move(response));
  }

 private:
  void PostedExecute() {
    if (CanContinue()) {
      Execute();
    }
  }
  void OnBrowserContextShutdown() override {
    if (pending_ && !did_respond()) {
      Reply(Error("Pen browser context shut down"));
    }
  }
  void OnExtensionUnloaded(content::BrowserContext*, const ext::Extension* unloaded,
                            ext::UnloadedExtensionReason) override {
    if (pending_ && unloaded->id() == extension_id() && !did_respond()) {
      Reply(Error("Extension unloaded during API request"));
    }
  }
  void OnShutdown(ext::ExtensionRegistry*) override { observation_.Reset(); }

  bool pending_ = false;
  std::optional<content::WeakDocumentPtr> document_;
  base::ScopedObservation<ext::ExtensionRegistry, ext::ExtensionRegistryObserver>
      observation_{this};
};

class PenPermissionsFunction final : public PenFunction {
 public:
  PenPermissionsFunction() = default;

 private:
  ~PenPermissionsFunction() override = default;
  bool Parse(std::string* error) override {
    const std::string_view method(name());
    if (method == "permissions.getAll") {
      return args().empty();
    }
    if (method == "permissions.contains") {
      auto params = permissions_api::Contains::Params::Create(args());
      if (!params) return false;
      input_ = std::move(params->permissions);
    } else if (method == "permissions.remove") {
      auto params = permissions_api::Remove::Params::Create(args());
      if (!params) return false;
      input_ = std::move(params->permissions);
    } else if (method == "permissions.request") {
      if (!user_gesture()) {
        *error = "permissions.request requires a user gesture";
        return false;
      }
      auto params = permissions_api::Request::Params::Create(args());
      if (!params) return false;
      input_ = std::move(params->permissions);
    } else {
      return false;
    }
    return true;
  }

  bool ParseInput(ParsedPermissions* parsed, std::string* error) {
    return ParsePermissions(input_, *extension(),
                            ext::ExtensionPrefs::Get(browser_context())
                                ->AllowFileAccess(extension_id()),
                            parsed, error);
  }

  bool PrepareGrant(std::string* error) {
    ParsedPermissions parsed;
    if (!ParseInput(&parsed, error)) return false;
    if (parsed.unlisted || parsed.restricted_file) {
      *error = "Only manifest permissions with enabled file access may be requested";
      return false;
    }
    const auto& active = extension()->permissions_data()->active_permissions();
    ext::PermissionSet optional(std::move(parsed.optional_apis),
        ext::ManifestPermissionSet(), std::move(parsed.optional_hosts),
        ext::URLPatternSet());
    optional_ = ext::PermissionSet::CreateDifference(optional, active);
    if (!ext::PermissionsParser::GetOptionalPermissions(extension())
             .Contains(*optional_)) {
      *error = "Requested optional permission exceeds the manifest scope";
      return false;
    }
    ext::URLPatternSet hosts, scripts;
    for (const auto& host : parsed.required_hosts) {
      if (!active.explicit_hosts().ContainsPattern(host)) hosts.AddPattern(host);
    }
    for (const auto& host : parsed.scriptable_hosts) {
      if (!active.scriptable_hosts().ContainsPattern(host)) scripts.AddPattern(host);
    }
    withheld_ = std::make_unique<ext::PermissionSet>(ext::APIPermissionSet(),
        ext::ManifestPermissionSet(), std::move(hosts), std::move(scripts));
    if (!active.apis().Contains(parsed.required_apis) ||
        !extension()->permissions_data()->withheld_permissions().Contains(*withheld_)) {
      *error = "Required permissions are not grantable by this request";
      return false;
    }
    total_ = ext::PermissionSet::CreateUnion(*optional_, *withheld_);
    auto* policy = ext::ExtensionsBrowserClient::Get()
                       ->GetExtensionManagementClient(browser_context());
    if (!policy || !policy->IsPermissionSetAllowed(extension(), *total_)) {
      *error = "Permissions are blocked by policy";
      return false;
    }
    return true;
  }

  void Execute() override {
    const std::string_view method(name());
    if (method == "permissions.getAll") {
      Reply(ArgumentList(permissions_api::GetAll::Results::Create(
          PackPermissions(extension()->permissions_data()->active_permissions()))));
      return;
    }
    ParsedPermissions parsed;
    std::string error;
    if (!ParseInput(&parsed, &error)) {
      Reply(Error(std::move(error))); return;
    }
    if (method == "permissions.contains") {
      Reply(WithArguments(ContainsPermissions(
          parsed, extension()->permissions_data()->active_permissions())));
      return;
    }
    if (method == "permissions.remove") {
      if (parsed.unlisted || !parsed.required_apis.empty() ||
          !parsed.required_hosts.is_empty() || !parsed.scriptable_hosts.is_empty()) {
        Reply(Error("Cannot remove required or unlisted permissions")); return;
      }
      ext::PermissionSet requested(std::move(parsed.optional_apis),
          ext::ManifestPermissionSet(), std::move(parsed.optional_hosts),
          ext::URLPatternSet());
      auto revoke = ext::PermissionSet::CreateIntersection(
          requested, extension()->permissions_data()->active_permissions());
      ext::PermissionsUpdater(browser_context()).RevokeOptionalPermissions(
          *extension(), *revoke, ext::PermissionsUpdater::RemoveType::kSoft,
          base::BindPostTask(content::GetUIThreadTaskRunner({}),
              base::BindOnce(&PenPermissionsFunction::OnRemoved,
                             base::RetainedRef(this))));
      return;
    }
    if (!PrepareGrant(&error)) {
      Reply(Error(std::move(error))); return;
    }
    if (total_->IsEmpty()) {
      // Nothing is granted: all requested permissions are already active.
      Reply(WithArguments(true)); return;
    }
    approved_ = total_->Clone();
    pen::PenExtensionPermissionPrompt prompt;
    prompt.extension_id = extension_id();
    prompt.extension_name = extension()->name();
    prompt.requested = PackPermissions(*total_);
    const auto* messages = ext::PermissionMessageProvider::Get();
    for (const auto& message : messages->GetPermissionMessages(
             messages->GetAllPermissionIDs(*total_, extension()->GetType()))) {
      prompt.warnings.push_back(message.message());
      for (const auto& detail : message.submessages()) {
        prompt.warnings.push_back(detail);
      }
    }
    if (prompt.warnings.empty()) {
      // Match Chromium's optional-permission semantics: a validated request
      // requiring no new warning needs no empty dialog. User-gesture, declared
      // scope, current document and policy checks still apply on every stage.
      confirmation_required_ = false;
      OnConfirmed(true);
      return;
    }
    auto* ui = GetUI(browser_context());
    prompt_ = ui ? ui->prompt : nullptr;
    if (!prompt_ || prompt_->callback.is_null()) {
      Reply(Error("No native permission confirmation is available")); return;
    }
    auto done = base::BindPostTask(content::GetUIThreadTaskRunner({}),
        base::BindOnce(&PenPermissionsFunction::OnConfirmed,
                       base::RetainedRef(this)));
    prompt_->callback.Run(browser_context(), std::move(prompt),
        mojo::WrapCallbackWithDefaultInvokeIfNotRun(std::move(done), false));
  }

  bool PromptStillCurrent() {
    if (!confirmation_required_) return true;
    auto* ui = GetUI(browser_context());
    return ui && ui->prompt == prompt_;
  }
  void OnConfirmed(bool accepted) {
    if (!CanContinue()) return;
    if (!accepted || !PromptStillCurrent()) {
      Reply(WithArguments(false)); return;
    }
    std::string error;
    if (!PrepareGrant(&error) || !approved_->Contains(*total_)) {
      Reply(Error(error.empty() ? "Permissions changed; request confirmation again"
                                : error));
      return;
    }
    if (optional_->IsEmpty()) {
      GrantWithheld(); return;
    }
    ext::PermissionsUpdater(browser_context()).GrantOptionalPermissions(
        *extension(), *optional_,
        base::BindPostTask(content::GetUIThreadTaskRunner({}),
            base::BindOnce(&PenPermissionsFunction::GrantWithheld,
                           base::RetainedRef(this))));
  }
  void GrantWithheld() {
    if (!CanContinue()) return;
    if (!PromptStillCurrent()) {
      Reply(Error("Permission confirmation owner changed")); return;
    }
    // The optional grant's network update may have yielded to profile/file-
    // access or permission changes. Repartition before granting withheld hosts.
    std::string error;
    if (!PrepareGrant(&error) || !approved_->Contains(*total_)) {
      Reply(Error(error.empty() ? "Permissions changed during request" : error));
      return;
    }
    if (withheld_->IsEmpty()) {
      OnGranted(); return;
    }
    ext::PermissionsUpdater(browser_context()).GrantRuntimePermissions(
        *extension(), *withheld_,
        base::BindPostTask(content::GetUIThreadTaskRunner({}),
            base::BindOnce(&PenPermissionsFunction::OnGranted,
                           base::RetainedRef(this))));
  }
  void OnGranted() {
    if (!CanContinue()) return;
    if (!PromptStillCurrent()) {
      Reply(Error("Permission confirmation owner changed")); return;
    }
    auto* policy = ext::ExtensionsBrowserClient::Get()
                       ->GetExtensionManagementClient(browser_context());
    // The updater's final network callback can yield after the last grant.
    // Recheck the full authorized request, not its now-empty remaining delta.
    if (!policy || !policy->IsPermissionSetAllowed(extension(), *approved_)) {
      Reply(Error("Permissions are blocked by policy")); return;
    }
    ParsedPermissions parsed;
    std::string error;
    if (!ParseInput(&parsed, &error) ||
        !ContainsPermissions(parsed, extension()->permissions_data()->active_permissions())) {
      Reply(Error("Requested permissions did not become active")); return;
    }
    Reply(WithArguments(true));
  }
  void OnRemoved() {
    if (CanContinue()) Reply(WithArguments(true));
  }
  bool ShouldKeepWorkerAliveIndefinitely() override {
    return std::string_view(name()) == "permissions.request";
  }

  permissions_api::Permissions input_;
  bool confirmation_required_ = true;
  std::shared_ptr<PromptConfig> prompt_;
  std::unique_ptr<ext::PermissionSet> optional_, withheld_, total_, approved_;
};

bool ParseColor(const base::Value& value, SkColor* output) {
  if (value.is_string()) return content::ParseCssColorString(value.GetString(), output);
  if (!value.is_list() || value.GetList().size() != 4) return false;
  const auto& rgba = value.GetList();
  for (const auto& channel : rgba) {
    if (!channel.is_int() || channel.GetInt() < 0 || channel.GetInt() > 255) return false;
  }
  *output = SkColorSetARGB(rgba[3].GetInt(), rgba[0].GetInt(),
                          rgba[1].GetInt(), rgba[2].GetInt());
  return true;
}

base::ListValue ColorValue(SkColor color) {
  base::ListValue rgba;
  rgba.Append(static_cast<int>(SkColorGetR(color)));
  rgba.Append(static_cast<int>(SkColorGetG(color)));
  rgba.Append(static_cast<int>(SkColorGetB(color)));
  rgba.Append(static_cast<int>(SkColorGetA(color)));
  return rgba;
}

class PenActionFunction final : public PenFunction {
 public:
  PenActionFunction() = default;

 private:
  ~PenActionFunction() override = default;
  bool Parse(std::string*) override {
    if (args().size() > 1) return false;
    if (!args().empty() && !args()[0].is_none()) {
      if (args()[0].is_dict()) {
        details_ = args()[0].GetDict().Clone();
        const auto* value = details_.Find("tabId");
        if (value && !value->is_none()) {
          if (!value->is_int() || value->GetInt() < 0) return false;
          tab_id_ = value->GetInt();
        }
      } else if (args()[0].is_int() &&
                 (std::string_view(name()) == "action.enable" ||
                  std::string_view(name()) == "action.disable" ||
                  std::string_view(name()) == "action.isEnabled")) {
        if (args()[0].GetInt() < 0) return false;
        tab_id_ = args()[0].GetInt();
      } else {
        return false;
      }
    }
    return true;
  }

  void Execute() override {
    const auto* ui = GetUI(browser_context());
    delegate_ = ui ? ui->action : base::WeakPtr<ActionDelegate>();
    auto* action = ext::ExtensionActionManager::Get(browser_context())
                       ->GetExtensionAction(*extension());
    if (!action || action->action_type() != ext::ActionInfo::Type::kAction) {
      Reply(Error("Extension has no action")); return;
    }
    if (tab_id_ != ext::ExtensionAction::kDefaultTabId &&
        (!delegate_ || !delegate_->IsValidTabId(tab_id_))) {
      Reply(Error("No matching action tab in this browser context")); return;
    }
    const std::string_view method(name());
    if (method == "action.getUserSettings") {
      if (!delegate_) { Reply(Error("Native action UI is unavailable")); return; }
      base::DictValue settings;
      settings.Set("isOnToolbar", delegate_->IsActionOnToolbar(extension_id()));
      Reply(WithArguments(std::move(settings))); return;
    }
    if (method == "action.openPopup") {
      if (!delegate_) { Reply(Error("Native action popup UI is unavailable")); return; }
      std::optional<int> window;
      if (const auto* value = details_.Find("windowId")) {
        if (!value->is_int()) { Reply(Error("Invalid windowId")); return; }
        window = value->GetInt();
      }
      auto tab = delegate_->GetActiveTabId(window);
      if (!tab || !delegate_->IsValidTabId(*tab) ||
          !action->GetIsVisibleIgnoringDeclarative(*tab)) {
        Reply(Error("No enabled action in the requested active window")); return;
      }
      const GURL popup = action->GetPopupUrl(*tab);
      if (!popup.is_valid() || url::Origin::Create(popup) != extension()->origin()) {
        Reply(Error("Action has no valid same-extension popup")); return;
      }
      auto done = base::BindPostTask(content::GetUIThreadTaskRunner({}),
          base::BindOnce(&PenActionFunction::OnPopup, base::RetainedRef(this)));
      delegate_->OpenPopup(extension_id(), *tab, popup,
          mojo::WrapCallbackWithDefaultInvokeIfNotRun(std::move(done),
              ActionDelegate::PopupResult(base::unexpected(
                  std::string("Native action popup cancelled")))));
      return;
    }
    if (method == "action.getTitle") {
      Reply(WithArguments(action->GetTitle(tab_id_))); return;
    }
    if (method == "action.getPopup") {
      Reply(WithArguments(action->GetPopupUrl(tab_id_).spec())); return;
    }
    if (method == "action.isEnabled") {
      Reply(WithArguments(action->GetIsVisibleIgnoringDeclarative(tab_id_))); return;
    }
    if (method == "action.getBadgeText") {
      ext::declarative_net_request::PrefsHelper prefs(
          *ext::ExtensionPrefs::Get(browser_context()));
      if (prefs.GetUseActionCountAsBadgeText(extension_id()) &&
          !action->HasBadgeText(tab_id_) &&
          !extension()->permissions_data()->HasAPIPermissionForTab(
              tab_id_, ext::mojom::APIPermissionID::kDeclarativeNetRequestFeedback)) {
        Reply(WithArguments(
            ext::declarative_net_request::kActionCountPlaceholderBadgeText));
      } else {
        Reply(WithArguments(action->GetDisplayBadgeText(tab_id_)));
      }
      return;
    }
    if (method == "action.getBadgeBackgroundColor" || method == "action.getBadgeTextColor") {
      Reply(WithArguments(ColorValue(method == "action.getBadgeTextColor"
          ? action->GetBadgeTextColor(tab_id_)
          : action->GetBadgeBackgroundColor(tab_id_))));
      return;
    }
    if (!delegate_) { Reply(Error("Native action UI is unavailable")); return; }
    if (method == "action.setTitle" || method == "action.setPopup") {
      const auto* text = details_.FindString(method == "action.setTitle" ? "title" : "popup");
      if (!text) { Reply(Error("Missing action text")); return; }
      if (method == "action.setTitle") {
        action->SetTitle(tab_id_, *text);
      } else {
        GURL popup;
        if (!text->empty()) {
          popup = extension()->ResolveExtensionURL(*text);
          if (!popup.is_valid() || url::Origin::Create(popup) != extension()->origin()) {
            Reply(Error("Invalid same-extension popup path")); return;
          }
        }
        action->SetPopupUrl(tab_id_, popup);
      }
    } else if (method == "action.setBadgeText") {
      if (const auto* text = details_.FindString("text")) {
        action->SetBadgeText(tab_id_, *text);
      } else if (const auto* value = details_.Find("text"); !value || value->is_none()) {
        action->ClearBadgeText(tab_id_);
      } else {
        Reply(Error("Missing badge text")); return;
      }
    } else if (method == "action.setBadgeBackgroundColor" || method == "action.setBadgeTextColor") {
      const auto* value = details_.Find("color");
      SkColor color;
      if (!value || !ParseColor(*value, &color) ||
          (method == "action.setBadgeTextColor" && SkColorGetA(color) == 0)) {
        Reply(Error("Invalid badge color")); return;
      }
      if (method == "action.setBadgeTextColor") action->SetBadgeTextColor(tab_id_, color);
      else action->SetBadgeBackgroundColor(tab_id_, color);
    } else if (method == "action.setIcon") {
      const auto* images = details_.FindDict("imageData");
      gfx::ImageSkia image;
      if (!images || ext::ParseIconFromCanvasDictionary(*images, &image) !=
                         ext::IconParseResult::kSuccess || image.isNull()) {
        Reply(Error("Invalid action icon imageData")); return;
      }
      action->SetIcon(tab_id_, gfx::Image(image));
    } else if (method == "action.enable" || method == "action.disable") {
      action->SetIsVisible(tab_id_, method == "action.enable");
    } else {
      Reply(Error("Unknown action operation")); return;
    }
    // Both model mutation and native UI notification happen outside the IPC stack.
    delegate_->OnActionChanged(extension_id(), tab_id_);
    if (CanContinue()) Reply(NoArguments());
  }

  void OnPopup(ActionDelegate::PopupResult result) {
    if (!CanContinue()) return;
    const auto* ui = GetUI(browser_context());
    if (!delegate_ || !ui || ui->action.get() != delegate_.get()) {
      Reply(Error("Native action popup owner changed")); return;
    }
    if (!result.has_value()) Reply(Error(std::move(result).error()));
    else Reply(NoArguments());
  }

  int tab_id_ = ext::ExtensionAction::kDefaultTabId;
  base::DictValue details_;
  base::WeakPtr<ActionDelegate> delegate_;
};

class PenActionPermissionsProvider final : public ext::ExtensionsBrowserAPIProvider {
 public:
  void RegisterExtensionFunctions(::ExtensionFunctionRegistry* registry) override {
    CHECK(registry);
    using Entry = ::ExtensionFunctionRegistry::FactoryEntry;
    constexpr Entry entries[] = {
        {&NewExtensionFunction<PenPermissionsFunction>, "permissions.getAll", ext::functions::PERMISSIONS_GETALL},
        {&NewExtensionFunction<PenPermissionsFunction>, "permissions.contains", ext::functions::PERMISSIONS_CONTAINS},
        {&NewExtensionFunction<PenPermissionsFunction>, "permissions.request", ext::functions::PERMISSIONS_REQUEST},
        {&NewExtensionFunction<PenPermissionsFunction>, "permissions.remove", ext::functions::PERMISSIONS_REMOVE},
        {&NewExtensionFunction<PenActionFunction>, "action.setTitle", ext::functions::ACTION_SETTITLE},
        {&NewExtensionFunction<PenActionFunction>, "action.getTitle", ext::functions::ACTION_GETTITLE},
        {&NewExtensionFunction<PenActionFunction>, "action.setIcon", ext::functions::ACTION_SETICON},
        {&NewExtensionFunction<PenActionFunction>, "action.setPopup", ext::functions::ACTION_SETPOPUP},
        {&NewExtensionFunction<PenActionFunction>, "action.getPopup", ext::functions::ACTION_GETPOPUP},
        {&NewExtensionFunction<PenActionFunction>, "action.setBadgeText", ext::functions::ACTION_SETBADGETEXT},
        {&NewExtensionFunction<PenActionFunction>, "action.getBadgeText", ext::functions::ACTION_GETBADGETEXT},
        {&NewExtensionFunction<PenActionFunction>, "action.setBadgeBackgroundColor", ext::functions::ACTION_SETBADGEBACKGROUNDCOLOR},
        {&NewExtensionFunction<PenActionFunction>, "action.getBadgeBackgroundColor", ext::functions::ACTION_GETBADGEBACKGROUNDCOLOR},
        {&NewExtensionFunction<PenActionFunction>, "action.setBadgeTextColor", ext::functions::ACTION_SETBADGETEXTCOLOR},
        {&NewExtensionFunction<PenActionFunction>, "action.getBadgeTextColor", ext::functions::ACTION_GETBADGETEXTCOLOR},
        {&NewExtensionFunction<PenActionFunction>, "action.enable", ext::functions::ACTION_ENABLE},
        {&NewExtensionFunction<PenActionFunction>, "action.disable", ext::functions::ACTION_DISABLE},
        {&NewExtensionFunction<PenActionFunction>, "action.isEnabled", ext::functions::ACTION_ISENABLED},
        {&NewExtensionFunction<PenActionFunction>, "action.getUserSettings", ext::functions::ACTION_GETUSERSETTINGS},
        {&NewExtensionFunction<PenActionFunction>, "action.openPopup", ext::functions::ACTION_OPENPOPUP},
    };
    for (const auto& entry : entries) registry->Register(entry);
  }
};

}  // namespace

namespace pen {

void SetPenExtensionPermissionPromptCallback(
    content::BrowserContext* context,
    PenExtensionPermissionPromptCallback callback) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  CHECK(context);
  auto* data = GetUI(context, true);
  data->prompt.reset();
  if (!callback.is_null()) {
    CHECK(!context->ShutdownStarted());
    data->prompt = std::make_shared<PromptConfig>();
    data->prompt->callback = std::move(callback);
  }
}

void SetPenExtensionActionDelegate(
    content::BrowserContext* context,
    base::WeakPtr<PenExtensionActionDelegate> delegate) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  CHECK(context);
  CHECK(!delegate || !context->ShutdownStarted());
  GetUI(context, true)->action = std::move(delegate);
}

std::unique_ptr<::extensions::ExtensionsBrowserAPIProvider>
CreatePenExtensionsActionPermissionsAPIProvider() {
  return std::make_unique<PenActionPermissionsProvider>();
}

}  // namespace pen
