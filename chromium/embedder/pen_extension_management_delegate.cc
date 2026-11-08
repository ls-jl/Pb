// Copyright 2014 The Chromium Authors
// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// Implements the core ManagementAPIDelegate contract without Chrome UI.

#include "pen_browser/pen_extension_management_delegate.h"

#include <memory>
#include <string>
#include <utility>

#include "base/functional/bind.h"
#include "base/location.h"
#include "base/logging.h"
#include "base/memory/scoped_refptr.h"
#include "base/task/single_thread_task_runner.h"
#include "content/public/browser/browser_context.h"
#include "content/public/browser/browser_thread.h"
#include "extensions/browser/api/management/management_api.h"
#include "extensions/browser/api/management/management_api_delegate.h"
#include "extensions/browser/extension_management_client.h"
#include "extensions/browser/extension_prefs.h"
#include "extensions/browser/extension_registrar.h"
#include "extensions/browser/extension_registry.h"
#include "extensions/browser/extension_system.h"
#include "extensions/browser/extensions_browser_client.h"
#include "extensions/browser/management_policy.h"
#include "extensions/common/manifest_handlers/icons_handler.h"
#include "mojo/public/cpp/bindings/callback_helpers.h"
#include "url/origin.h"

namespace pen {
namespace {

namespace ext = ::extensions;

bool IsLiveContext(content::BrowserContext* context) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  return context && ext::ExtensionsBrowserClient::Get()->IsValidContext(context) &&
         !context->ShutdownStarted();
}

scoped_refptr<const ext::Extension> FindInstalled(
    content::BrowserContext* context, const ext::ExtensionId& id) {
  if (!IsLiveContext(context)) return nullptr;
  auto* registry = ext::ExtensionRegistry::Get(context);
  // Do not redirect Guest or another profile to a persistent "original" root.
  if (!registry || registry->browser_context() != context) return nullptr;
  return registry->GetInstalledExtension(id);
}

// Both API flows own manual references which their false-completion paths
// release. Invoke even if a queued denial is dropped during UI shutdown.
void PostDenial(base::OnceCallback<void(bool)> callback) {
  auto deny = mojo::WrapCallbackWithDefaultInvokeIfNotRun(
      std::move(callback), false);
  base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(
      FROM_HERE, base::BindOnce(std::move(deny), false));
}

class DeniedInstallPrompt final : public ext::InstallPromptDelegate {};
class DeniedUninstallDialog final : public ext::UninstallDialogDelegate {};

class FailedAppForLink final : public ext::AppForLinkDelegate {
 public:
  ext::api::management::ExtensionInfo CreateExtensionInfoFromWebApp(
      const std::string&, content::BrowserContext*) override {
    // This getter is unreachable: the completion below always reports failure,
    // and the common feature provider blocks app creation before Run().
    return ext::api::management::ExtensionInfo();
  }
};

class PenManagementDelegate final : public ext::ManagementAPIDelegate {
 public:
  bool LaunchAppFunctionDelegate(const ext::Extension*,
                                content::BrowserContext*) const override {
    return false;  // Core management maps false to its launch error.
  }
  GURL GetFullLaunchURL(const ext::Extension*) const override { return GURL(); }
  ext::LaunchType GetLaunchType(const ext::ExtensionPrefs*,
                                const ext::Extension*) const override {
    // Only used for Chrome App metadata; no app launch type is implemented.
    // kInvalid would crash core CreateExtensionInfo's enum conversion.
    return ext::kDefault;
  }

  std::unique_ptr<ext::InstallPromptDelegate> SetEnabledFunctionDelegate(
      content::WebContents*, content::BrowserContext*, const ext::Extension*,
      base::OnceCallback<void(bool)> callback) const override {
    auto prompt = std::make_unique<DeniedInstallPrompt>();
    PostDenial(std::move(callback));
    return prompt;
  }

  void EnableExtension(content::BrowserContext* context,
                       const ext::ExtensionId& extension_id) const override {
    const ext::ExtensionId id(extension_id);
    auto extension = FindInstalled(context, id);
    if (!extension) return;
    auto* prefs = ext::ExtensionPrefs::Get(context);
    auto* policy = ext::ExtensionSystem::Get(context)->management_policy();
    if (!prefs || !policy || prefs->DidExtensionEscalatePermissions(id) ||
        prefs->HasDisableReason(
            id, ext::disable_reason::DISABLE_PERMISSIONS_INCREASE) ||
        prefs->HasDisableReason(
            id, ext::disable_reason::DISABLE_UNSUPPORTED_MANIFEST_VERSION) ||
        policy->MustRemainDisabled(extension.get(), nullptr)) {
      LOG(WARNING) << "Pen management rejected unsafe enable: " << id;
      return;
    }
    // Do NOT use GrantPermissionsAndEnableExtension: denied prompts must not
    // become an implicit privilege escalation through this void interface.
    ext::ExtensionRegistrar::Get(context)->EnableExtension(id);
  }

  void DisableExtension(content::BrowserContext* context,
                        const ext::Extension* source,
                        const ext::ExtensionId& extension_id,
                        ext::disable_reason::DisableReason reason) const override {
    const ext::ExtensionId id(extension_id);
    auto target = FindInstalled(context, id);
    if (!target) return;
    if (source && FindInstalled(context, source->id()).get() != source) return;
    if (reason != ext::disable_reason::DISABLE_USER_ACTION &&
        reason != ext::disable_reason::DISABLE_BLOCKED_BY_POLICY) return;
    if (reason == ext::disable_reason::DISABLE_BLOCKED_BY_POLICY &&
        (!source || (!ext::Manifest::IsPolicyLocation(source->location()) &&
                     !ext::Manifest::IsComponentLocation(source->location())))) {
      return;
    }
    auto* policy = ext::ExtensionSystem::Get(context)->management_policy();
    if (!policy || !policy->ExtensionMayModifySettings(source, target.get(), nullptr) ||
        policy->MustRemainEnabled(target.get(), nullptr)) return;
    ext::ExtensionRegistrar::Get(context)->DisableExtensionWithSource(
        source, id, reason);
  }

  std::unique_ptr<ext::UninstallDialogDelegate> UninstallFunctionDelegate(
      ext::ManagementUninstallFunctionBase* function, const ext::Extension*,
      bool) const override {
    auto dialog = std::make_unique<DeniedUninstallDialog>();
    // The caller acquired a manual reference BEFORE entering this method.
    // OnExtensionUninstallDialogClosed(false) responds and balances it.
    PostDenial(base::BindOnce(
        [](scoped_refptr<ext::ManagementUninstallFunctionBase> function, bool) {
          function->OnExtensionUninstallDialogClosed(
              false, u"Native uninstall confirmation is unavailable");
        }, scoped_refptr<ext::ManagementUninstallFunctionBase>(function)));
    return dialog;
  }

  bool UninstallExtension(content::BrowserContext* context,
                          const std::string& transient_id,
                          ext::UninstallReason reason,
                          std::u16string* error) const override {
    // Registrar may remove the object which owns transient_id.
    const std::string id(transient_id);
    auto target = FindInstalled(context, id);
    if (!target || reason != ext::UNINSTALL_REASON_MANAGEMENT_API) {
      if (error) *error = u"Extension is unavailable in this browser context";
      return false;
    }
    auto* policy = ext::ExtensionSystem::Get(context)->management_policy();
    if (!policy || !policy->UserMayModifySettings(target.get(), error) ||
        policy->MustRemainInstalled(target.get(), error)) {
      if (error && error->empty()) *error = u"Extension uninstall is blocked by policy";
      return false;
    }
    // Core calls this only for its already-authorized, no-dialog path. Requests
    // requiring confirmation use the denying UninstallFunctionDelegate above.
    return ext::ExtensionRegistrar::Get(context)->UninstallExtension(id, reason, error);
  }

  bool CreateAppShortcutFunctionDelegate(
      ext::ManagementCreateAppShortcutFunction*, const ext::Extension*,
      std::string* error) const override {
    if (error) *error = "Chrome App shortcuts are unsupported in Pen Browser";
    return false;  // Do not begin the caller's asynchronous shortcut flow.
  }

  void SetLaunchType(content::BrowserContext*, const ext::ExtensionId&,
                     ext::LaunchType) const override {
    // Core's setter has no error channel, so its feature is explicitly
    // unavailable. This must never be represented as a successful API update.
    LOG(ERROR) << "Unsupported management.setLaunchType reached the Pen delegate";
  }

  std::unique_ptr<ext::AppForLinkDelegate> GenerateAppForLinkFunctionDelegate(
      ext::ManagementGenerateAppForLinkFunction* function,
      content::BrowserContext*, const std::string&, const GURL&) const override {
    auto failed = std::make_unique<FailedAppForLink>();
    // This API is gated unavailable. Defensive failure must nevertheless be
    // deferred: core AddRef()s AFTER this method returns; FinishCreateWebApp
    // balances that reference, and its failure branch never reads this token.
    base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(
        FROM_HERE, base::BindOnce(
            &ext::ManagementGenerateAppForLinkFunction::FinishCreateWebApp,
            scoped_refptr<ext::ManagementGenerateAppForLinkFunction>(function),
            std::string(), false));
    return failed;
  }

  bool CanContextInstallWebApps(content::BrowserContext*) const override {
    return false;  // Core responds with its unsupported-context error.
  }

  void InstallOrLaunchReplacementWebApp(
      content::BrowserContext*, const GURL&,
      InstallOrLaunchWebAppCallback callback) const override {
    constexpr auto result = InstallOrLaunchWebAppResult::kUnknownError;
    auto fail = mojo::WrapCallbackWithDefaultInvokeIfNotRun(
        std::move(callback), result);
    base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(
        FROM_HERE, base::BindOnce(std::move(fail), result));
  }

  GURL GetIconURL(const ext::Extension* extension, int size,
                  ExtensionIconSet::Match match, bool grayscale) const override {
    // CreateExtensionInfo requests actual manifest icon sizes, not grayscale.
    if (!extension || size <= 0 || grayscale) return GURL();
    const auto& path = ext::IconsInfo::GetIcons(extension).Get(size, match);
    if (path.empty()) return GURL();
    const GURL resource = extension->GetResourceURL(path);
    return resource.is_valid() && url::Origin::Create(resource) == extension->origin()
               ? resource : GURL();
  }

  GURL GetEffectiveUpdateURL(const ext::Extension& extension,
                             content::BrowserContext* context) const override {
    if (!IsLiveContext(context)) return GURL();
    auto* management = ext::ExtensionsBrowserClient::Get()
                           ->GetExtensionManagementClient(context);
    return management ? management->GetEffectiveUpdateURL(extension) : GURL();
  }

  void ShowMv2DeprecationReEnableDialog(
      content::BrowserContext*, content::WebContents*, const ext::Extension&,
      base::OnceCallback<void(bool)> callback) const override {
    PostDenial(std::move(callback));
  }
};

}  // namespace

::extensions::ManagementAPIDelegate* CreatePenExtensionManagementDelegate() {
  return new PenManagementDelegate();
}

}  // namespace pen
