// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// PenExtensionTabHelper::SetIdentity, PenExtensionTabHelper::SendIdentity
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_extensions_browser_client.h"

#include <map>
#include <memory>
#include <set>
#include <utility>
#include <vector>

#include "base/check.h"
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/functional/callback.h"
#include "base/i18n/rtl.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/weak_ptr.h"
#include "base/no_destructor.h"
#include "base/version.h"
#include "build/build_config.h"
#include "components/custom_handlers/protocol_handler_registry.h"
#include "components/prefs/pref_service.h"
#include "components/user_prefs/user_prefs.h"
#include "components/version_info/version_info.h"
#include "components/value_store/value_store_factory.h"
#include "content/public/browser/browser_context.h"
#include "content/public/browser/browser_task_traits.h"
#include "content/public/browser/browser_thread.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/render_process_host.h"
#include "content/public/browser/security_principal.h"
#include "content/public/browser/site_instance.h"
#include "content/public/browser/web_contents.h"
#include "content/public/browser/web_contents_delegate.h"
#include "content/public/browser/web_contents_observer.h"
#include "content/public/browser/web_contents_user_data.h"
#include "extensions/browser/api/content_settings/content_settings_service.h"
#include "extensions/browser/api/core_extensions_browser_api_provider.h"
#include "extensions/browser/api/extensions_api_client.h"
#include "extensions/browser/api/messaging/messaging_delegate.h"
#include "extensions/browser/api/runtime/runtime_api_delegate.h"
#include "extensions/browser/api/storage/value_store_cache.h"
#include "extensions/browser/event_router.h"
#include "extensions/browser/extension_host_delegate.h"
#include "extensions/browser/extension_management_client.h"
#include "extensions/browser/extension_prefs.h"
#include "extensions/browser/extension_registrar.h"
#include "extensions/browser/extension_registry.h"
#include "extensions/browser/extension_system.h"
#include "extensions/browser/extension_util.h"
#include "extensions/browser/extension_web_contents_observer.h"
#include "extensions/browser/extensions_browser_client.h"
#include "extensions/browser/extensions_browser_interface_binders.h"
#include "extensions/browser/kiosk/kiosk_delegate.h"
#include "extensions/browser/management_policy.h"
#include "extensions/browser/permissions/active_tab_permission_granter.h"
#include "extensions/browser/pref_names.h"
#include "extensions/browser/safe_browsing_delegate.h"
#include "extensions/browser/script_executor.h"
#include "extensions/browser/updater/null_extension_cache.h"
#include "extensions/browser/url_request_util.h"
#include "extensions/common/constants.h"
#include "extensions/common/extension.h"
#include "extensions/common/manifest_handlers/options_page_info.h"
#include "extensions/common/mojom/frame.mojom.h"
#include "extensions/common/permissions/permissions_data.h"
#include "extensions/common/switches.h"
#include "mojo/public/cpp/bindings/remote.h"
#include "net/base/net_errors.h"
#include "net/http/http_response_headers.h"
#include "pen_extension_sync_store.h"
#include "pen_extension_management_delegate.h"
#include "pen_extensions_api.h"
#include "pen_extensions_content.h"
#include "pen_extensions_system.h"
#include "pen_extensions_tab_api.h"
#include "services/network/public/cpp/url_loader_completion_status.h"
#include "services/network/public/mojom/url_loader.mojom.h"
#include "services/network/public/mojom/url_loader_factory.mojom.h"
#include "third_party/blink/public/mojom/mediastream/media_stream.mojom.h"
#include "url/origin.h"

namespace pen {
namespace {
namespace ext = ::extensions;

class PenExtensionsBrowserClient;

// Pen does not own the system's external-protocol registration. Never claim OS
// registration succeeded; custom handler manifests are rejected by the loader
// until browser-local protocol navigation has an explicit permission flow.
class PenProtocolHandlerDelegate final
    : public custom_handlers::ProtocolHandlerRegistry::Delegate {
 public:
  void RegisterExternalHandler(const std::string&) override {}
  bool IsExternalHandlerRegistered(const std::string&) override { return false; }
  void RegisterWithOSAsDefaultClient(
      const std::string&, DefaultClientCallback callback) override {
    std::move(callback).Run(false);
  }
  void CheckDefaultClientWithOS(
      const std::string&, DefaultClientCallback callback) override {
    std::move(callback).Run(false);
  }
  bool ShouldRemoveHandlersNotInOS() override { return false; }
};

std::unique_ptr<PenExtensionsBrowserClient>& ClientOwner() {
  static base::NoDestructor<std::unique_ptr<PenExtensionsBrowserClient>> owner;
  return *owner;
}

// Keep the ScriptExecutor on the WebContents lifetime, not on a logical tab.
// The Content adapter owns the one authoritative ExtensionWebContentsObserver.
class PenExtensionTabHelper final
    : public content::WebContentsObserver,
      public content::WebContentsUserData<PenExtensionTabHelper> {
 public:
  ~PenExtensionTabHelper() override = default;
  ext::ScriptExecutor* script_executor() { return &script_executor_; }
  void SetIdentity(int tab_id, int window_id) {
    tab_id_ = tab_id;
    window_id_ = window_id;
    if (!destroying_) web_contents()->ForEachRenderFrameHost(
        [this](content::RenderFrameHost* frame) { SendIdentity(frame); });
  }

 private:
  friend class content::WebContentsUserData<PenExtensionTabHelper>;
  explicit PenExtensionTabHelper(content::WebContents* contents)
      : content::WebContentsObserver(contents),
        content::WebContentsUserData<PenExtensionTabHelper>(*contents),
        script_executor_(contents) {}
  void WebContentsDestroyed() override {
    destroying_ = true;
    UnregisterExtensionsWebContents(web_contents());
  }
  void RenderFrameCreated(content::RenderFrameHost* frame) override {
    SendIdentity(frame);
  }
  void RenderFrameDeleted(content::RenderFrameHost* frame) override {
    published_.erase(frame->GetGlobalId());
  }
  void SendIdentity(content::RenderFrameHost* frame) {
    if (destroying_ || tab_id_ < 0 || window_id_ < 0 || !frame->IsRenderFrameLive()) return;
    auto* observer = extensions_content::GetForWebContents(web_contents());
    auto* local_frame = observer ? observer->GetLocalFrame(frame) : nullptr;
    if (!local_frame) return;
    // The renderer API is single-assignment, not an identity update setter.
    // Unregistration and repeated attachment must not crash a live renderer.
    // A recreated renderer process still needs its first publication.
    const auto pid=frame->GetProcess()->GetProcess().Pid();
    if (!pid) return;
    auto found=published_.find(frame->GetGlobalId());
    if (found==published_.end() || found->second!=pid) {
      local_frame->SetTabId(tab_id_);
      published_[frame->GetGlobalId()]=pid;
    }
    local_frame->UpdateBrowserWindowId(window_id_);
  }
  ext::ScriptExecutor script_executor_;
  int tab_id_ = -1;
  int window_id_ = -1;
  bool destroying_ = false;
  std::map<content::GlobalRenderFrameHostId,base::ProcessId> published_;
  WEB_CONTENTS_USER_DATA_KEY_DECL();
};
WEB_CONTENTS_USER_DATA_KEY_IMPL(PenExtensionTabHelper);

class PenKioskDelegate final : public ext::KioskDelegate {
 public:
  bool IsAutoLaunchedKioskApp(const ext::ExtensionId&) const override {
    return false;
  }
};

class PenMessagingDelegate final : public ext::MessagingDelegate {
 public:
  PolicyPermission IsNativeMessagingHostAllowed(
      content::BrowserContext*, const std::string&) override {
    // Native executable hosts require a separately authorized host registry.
    return PolicyPermission::DISALLOW;
  }
  std::optional<base::DictValue> MaybeGetTabInfo(
      content::WebContents* contents) override;
  content::WebContents* GetWebContentsByTabId(
      content::BrowserContext* context, int tab_id) override;
  std::unique_ptr<ext::MessagePort> CreateReceiverForNativeApp(
      content::BrowserContext*,
      base::WeakPtr<ext::MessagePort::ChannelDelegate>,
      content::RenderFrameHost*, const ext::ExtensionId&, const ext::PortId&,
      const std::string&, bool, std::string* error) override {
    if (error) *error = "Native messaging hosts are not configured";
    return nullptr;
  }
  void QueryIncognitoConnectability(
      content::BrowserContext*, const ext::Extension*, content::WebContents*,
      const GURL&, base::OnceCallback<void(bool)> callback) override {
    // Guest never exposes a persistent context's extensions to web pages.
    std::move(callback).Run(false);
  }
};

class PenExtensionsAPIClient final : public ext::ExtensionsAPIClient {
 public:
  ext::ManagementAPIDelegate* CreateManagementAPIDelegate() const override {
    return CreatePenExtensionManagementDelegate();
  }
  void AddAdditionalValueStoreCaches(content::BrowserContext* context,
      const scoped_refptr<value_store::ValueStoreFactory>& factory,
      ext::SettingsChangedCallback observer,
      std::map<ext::settings_namespace::Namespace,
               raw_ptr<ext::ValueStoreCache, CtnExperimental>>* caches) override;
  void AttachWebContentsHelpers(content::WebContents* contents) const override;
  ext::MessagingDelegate* GetMessagingDelegate() override { return &messaging_; }

 private:
  PenMessagingDelegate messaging_;
};

class PenRuntimeAPIDelegate final : public ext::RuntimeAPIDelegate {
 public:
  explicit PenRuntimeAPIDelegate(content::BrowserContext* context)
      : context_(context) {}
  void AddUpdateObserver(ext::UpdateObserver* observer) override {
    CHECK(observer);
    observers_.insert(observer);
  }
  void RemoveUpdateObserver(ext::UpdateObserver* observer) override {
    observers_.erase(observer);
  }
  void ReloadExtension(const ext::ExtensionId& id) override;
  bool CheckForUpdates(const ext::ExtensionId&, UpdateCheckCallback) override {
    // The independent system loads local packages, not Web Store updates.
    return false;
  }
  void OpenURL(const GURL& url) override;
  bool GetPlatformInfo(ext::api::runtime::PlatformInfo* info) override {
    info->os = ext::api::runtime::PlatformOs::kLinux;
#if defined(ARCH_CPU_ARM64)
    info->arch = ext::api::runtime::PlatformArch::kArm64;
#elif defined(ARCH_CPU_ARMEL)
    info->arch = ext::api::runtime::PlatformArch::kArm;
#elif defined(ARCH_CPU_X86_64)
    info->arch = ext::api::runtime::PlatformArch::kX86_64;
#elif defined(ARCH_CPU_X86)
    info->arch = ext::api::runtime::PlatformArch::kX86_32;
#else
    return false;
#endif
    return true;
  }
  bool RestartDevice(std::string* error) override {
    if (error) *error = "Extensions cannot restart this device";
    return false;
  }
  void OpenOptionsPage(const ext::Extension* extension,
                       content::BrowserContext* context,
                       base::OnceCallback<void(bool)> callback) override;

 private:
  const raw_ptr<content::BrowserContext> context_;
  std::set<ext::UpdateObserver*> observers_;
};

class PenExtensionHostDelegate final : public ext::ExtensionHostDelegate {
 public:
  void OnExtensionHostCreated(content::WebContents* contents) override;
  void CreateTab(std::unique_ptr<content::WebContents> contents,
                 const GURL& target_url, const ext::ExtensionId& extension_id,
                 WindowOpenDisposition disposition,
                 const blink::mojom::WindowFeatures& features,
                 bool user_gesture) override;
  void ProcessMediaAccessRequest(content::WebContents* contents,
                                 const content::MediaStreamRequest& request,
                                 content::MediaResponseCallback callback,
                                 const ext::Extension* extension) override;
  bool CheckMediaAccessPermission(content::RenderFrameHost* frame,
                                  const url::Origin& origin,
                                  blink::mojom::MediaStreamType type,
                                  const ext::Extension* extension) override;
  content::PictureInPictureResult EnterPictureInPicture(
      content::WebContents*) override {
    return content::PictureInPictureResult::kNotSupported;
  }
  void ExitPictureInPicture() override {}
};

// This embedder has no enterprise policy service. Policy gates still consult
// its real per-context ManagementPolicy; this does not grant API/host access.
// Chromium's PermissionsData and PermissionsUpdater enforce actual grants.
class PenExtensionManagementClient final : public ext::ExtensionManagementClient {
 public:
  explicit PenExtensionManagementClient(content::BrowserContext* context)
      : context_(context) {}
  bool UpdatesFromWebstore(const ext::Extension&) override { return false; }
  bool IsInstallationExplicitlyAllowed(const ext::ExtensionId&) override {
    return false;
  }
  bool IsForceInstalledInLowTrustEnvironment(const ext::Extension&) override {
    return false;
  }
  const ext::URLPatternSet& GetPolicyBlockedHosts(
      const ext::Extension*) override { return no_enterprise_hosts_; }
  const ext::URLPatternSet& GetPolicyAllowedHosts(
      const ext::Extension*) override { return no_enterprise_hosts_; }
  bool UsesDefaultPolicyHostRestrictions(const ext::Extension*) override {
    return true;
  }
  bool BlocklistedByDefault() const override { return false; }
  GURL GetEffectiveUpdateURL(const ext::Extension&) override { return GURL(); }
  bool IsExemptFromMV2DeprecationByPolicy(
      int, const std::string&, ext::Manifest::Type) override { return false; }
  bool IsAllowedManifestVersion(int version, const std::string&,
                                ext::Manifest::Type type) override {
    return version == 3 && type == ext::Manifest::Type::kExtension;
  }
  bool IsAllowedManifestVersion(const ext::Extension* extension) override {
    return extension && IsAllowedManifestVersion(
        extension->manifest_version(), extension->id(), extension->GetType());
  }
  bool IsAllowedManifestType(ext::Manifest::Type type,
                             const std::string&) const override {
    return type == ext::Manifest::Type::kExtension;
  }
  ext::ManagedInstallationMode GetInstallationMode(
      const ext::Extension* extension) override;
  ext::ManagedInstallationMode GetInstallationMode(
      const ext::ExtensionId& id, const std::string&) override;
  bool IsInstallationExplicitlyBlocked(const ext::ExtensionId& id) override;
  const std::string BlockedInstallMessage(const ext::ExtensionId& id) override {
    return IsInstallationExplicitlyBlocked(id) ? "Blocked by native policy" : "";
  }
  bool IsPermissionSetAllowed(const ext::Extension* extension,
                              const ext::PermissionSet&) override;
  bool IsPermissionSetAllowed(const ext::ExtensionId& id, const std::string&,
                              const ext::PermissionSet& permissions) override;

 private:
  const raw_ptr<content::BrowserContext> context_;
  ext::URLPatternSet no_enterprise_hosts_;
};

class PenTabExtensionsBrowserAPIProvider final
    : public ext::ExtensionsBrowserAPIProvider {
 public:
  void RegisterExtensionFunctions(ExtensionFunctionRegistry* registry) override {
    RegisterPenExtensionsTabApiFunctions(registry);
  }
};

class PenExtensionsBrowserClient final : public ext::ExtensionsBrowserClient {
 public:
  struct Tab {
    base::WeakPtr<content::WebContents> contents;
    int tab_id;
    int window_id;
  };
  struct Context {
    bool guest;
    std::unique_ptr<PenExtensionManagementClient> management;
    std::unique_ptr<custom_handlers::ProtocolHandlerRegistry> protocols;
  };

  PenExtensionsBrowserClient() {
    CHECK(!ext::ExtensionsAPIClient::Get());
    api_client_ = std::make_unique<PenExtensionsAPIClient>();
    AddAPIProvider(std::make_unique<ext::CoreExtensionsBrowserAPIProvider>());
    AddAPIProvider(CreatePenExtensionsActionPermissionsAPIProvider());
    AddAPIProvider(std::make_unique<PenTabExtensionsBrowserAPIProvider>());
  }
  void Init() override {}
  void StartTearDown() override { shutting_down_ = true; }
  bool IsShuttingDown() override { return shutting_down_; }
  bool AreExtensionsDisabled(const base::CommandLine& command,
                              content::BrowserContext* context) override {
    return AreExtensionsDisabledForContext(context) ||
           command.HasSwitch(ext::switches::kDisableExtensions);
  }
  bool IsValidContext(void* context) override {
    DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
    return contexts_.contains(static_cast<content::BrowserContext*>(context));
  }
  bool IsSameContext(content::BrowserContext* first,
                     content::BrowserContext* second) override {
    return first == second && IsValidContext(first);
  }
  bool HasOffTheRecordContext(content::BrowserContext* context) override {
    return IsValidContext(context) && contexts_.at(context).guest;
  }
  content::BrowserContext* GetOffTheRecordContext(
      content::BrowserContext* context) override {
    return HasOffTheRecordContext(context) ? context : nullptr;
  }
  content::BrowserContext* GetOriginalContext(
      content::BrowserContext* context) override {
    return IsValidContext(context) ? context : nullptr;
  }
  content::BrowserContext* GetContextRedirectedToOriginal(
      content::BrowserContext* context) override { return GetOriginalContext(context); }
  content::BrowserContext* GetContextRedirectedToOriginalWithoutAshInternals(
      content::BrowserContext* context) override { return GetOriginalContext(context); }
  content::BrowserContext* GetContextOwnInstance(
      content::BrowserContext* context) override { return GetOriginalContext(context); }
  content::BrowserContext* GetContextForOriginalOnly(
      content::BrowserContext* context) override {
    // Guest is an independent root with memory-only prefs/stores, not an OTR
    // child of a persistent Profile. It must never redirect into that Profile.
    return GetOriginalContext(context);
  }
  bool AreExtensionsDisabledForContext(content::BrowserContext* context) override {
    return shutting_down_ || !IsValidContext(context) || context->ShutdownStarted();
  }
  bool IsGuestSession(content::BrowserContext* context) const override {
    auto found = contexts_.find(context);
    return found != contexts_.end() && found->second.guest;
  }
  bool IsExtensionIncognitoEnabled(const ext::ExtensionId& id,
                                   content::BrowserContext* context) const override {
    if (!contexts_.contains(context)) return false;
    auto* registry = ext::ExtensionRegistry::Get(context);
    const auto* extension = registry ? registry->GetInstalledExtension(id) : nullptr;
    return extension && IsExtensionIncognitoEnabled(extension, context);
  }
  bool IsExtensionIncognitoEnabled(const ext::Extension* extension,
                                   content::BrowserContext* context) const override {
    if (!extension || !contexts_.contains(context)) return false;
    auto* registry = ext::ExtensionRegistry::Get(context);
    if (!registry || registry->GetInstalledExtension(extension->id()) != extension) return false;
    return ext::util::IsIncognitoEnabled(extension, context);
  }
  bool CanExtensionCrossIncognito(const ext::Extension*,
                                  content::BrowserContext*) const override {
    return false;
  }
  base::FilePath GetBundleResourcePath(const network::ResourceRequest&,
                                       const base::FilePath&, int* id) const override {
    *id = 0;
    return base::FilePath();
  }
  void LoadResourceFromResourceBundle(
      const network::ResourceRequest&,
      mojo::PendingReceiver<network::mojom::URLLoader>, const base::FilePath&,
      int, scoped_refptr<net::HttpResponseHeaders>,
      mojo::PendingRemote<network::mojom::URLLoaderClient> client) override {
    // No component-extension resources are installed in pen_browser.pak.
    mojo::Remote<network::mojom::URLLoaderClient> remote(std::move(client));
    remote->OnComplete(network::URLLoaderCompletionStatus(net::ERR_FILE_NOT_FOUND));
  }
  bool AllowCrossRendererResourceLoad(
      const network::ResourceRequest& request,
      network::mojom::RequestDestination destination,
      ui::PageTransition transition, content::ChildProcessId child_id,
      bool incognito, const ext::Extension* extension,
      const ext::ExtensionSet& extensions, const ext::ProcessMap& process_map,
      const GURL& upstream_url) override {
    bool allowed = false;
    return ext::url_request_util::AllowCrossRendererResourceLoad(
               request, destination, transition, child_id, incognito, extension,
               extensions, process_map, upstream_url, &allowed) && allowed;
  }
  void GetEarlyExtensionPrefsObservers(content::BrowserContext* context,
      std::vector<ext::EarlyExtensionPrefsObserver*>* observers) const override {
    CHECK(contexts_.contains(context));
    auto* observer = ext::ContentSettingsService::Get(context);
    CHECK(observer);
    observers->push_back(observer);
  }
  ext::ProcessManagerDelegate* GetProcessManagerDelegate() const override {
    return nullptr;
  }
  mojo::PendingRemote<network::mojom::URLLoaderFactory>
  GetControlledFrameEmbedderURLLoader(const url::Origin&,
      content::FrameTreeNodeId, content::BrowserContext*) override { return {}; }
  std::unique_ptr<ext::ExtensionHostDelegate> CreateExtensionHostDelegate() override {
    return std::make_unique<PenExtensionHostDelegate>();
  }
  bool DidVersionUpdate(content::BrowserContext* context) override {
    CHECK(IsValidContext(context));
    auto* prefs = user_prefs::UserPrefs::Get(context);
    CHECK(prefs);
    const base::Version previous(prefs->GetString(ext::pref_names::kLastChromeVersion));
    const auto& current = version_info::GetVersion();
    CHECK(current.IsValid());
    prefs->SetString(ext::pref_names::kLastChromeVersion, current.GetString());
    return !previous.IsValid() || previous < current;
  }
  void PermitExternalProtocolHandler() override {}
  bool IsInDemoMode() override { return false; }
  bool IsScreensaverInDemoMode(const std::string&) override { return false; }
  bool IsRunningInForcedAppMode() override { return false; }
  bool IsAppModeForcedForApp(const ext::ExtensionId&) override { return false; }
  bool IsLoggedInAsPublicAccount() override { return false; }
  ext::ExtensionSystemProvider* GetExtensionSystemFactory() override {
    return pen::GetExtensionSystemFactory();
  }
  void RegisterBrowserInterfaceBindersForFrame(
      mojo::BinderMapWithContext<content::RenderFrameHost*>* map,
      content::RenderFrameHost* frame, const ext::Extension* extension) const override {
    if (!extension || AreFrameExtensionsDisabled(frame)) return;
    const auto& principal = frame->GetSiteInstance()->GetSecurityPrincipal();
    auto* registry = ext::ExtensionRegistry::Get(frame->GetBrowserContext());
    if (!principal.IsSandboxed() && !principal.IsGuest() && registry &&
        registry->enabled_extensions().GetByID(extension->id()) == extension &&
        ext::util::GetExtensionIdFromFrame(frame) == extension->id())
      ext::PopulateExtensionFrameBinders(map, frame, extension);
  }
  std::unique_ptr<ext::RuntimeAPIDelegate> CreateRuntimeAPIDelegate(
      content::BrowserContext* context) const override {
    CHECK(contexts_.contains(context));
    return std::make_unique<PenRuntimeAPIDelegate>(context);
  }
  const ext::ComponentExtensionResourceManager*
  GetComponentExtensionResourceManager() override { return nullptr; }
  void BroadcastEventToRenderers(ext::events::HistogramValue histogram,
      const std::string& name, base::ListValue args, bool include_guest) override;
  ext::ExtensionCache* GetExtensionCache() override { return &cache_; }
  bool IsBackgroundUpdateAllowed() override { return false; }
  bool IsMinBrowserVersionSupported(const std::string& minimum) override {
    const base::Version version(minimum);
    return version.IsValid() && version <= version_info::GetVersion();
  }
  void CreateExtensionWebContentsObserver(content::WebContents* contents) override {
    CHECK(IsValidContext(contents->GetBrowserContext()));
    extensions_content::AttachToWebContents(contents);
  }
  ext::ExtensionWebContentsObserver* GetExtensionWebContentsObserver(
      content::WebContents* contents) override {
    return extensions_content::GetForWebContents(contents);
  }
  void GetTabAndWindowIdForWebContents(content::WebContents* contents,
                                       int* tab_id, int* window_id) override {
    const auto found = tabs_.find(contents);
    *tab_id = found == tabs_.end() ? -1 : found->second.tab_id;
    *window_id = found == tabs_.end() ? -1 : found->second.window_id;
  }
  ext::KioskDelegate* GetKioskDelegate() override { return &kiosk_; }
  ext::SafeBrowsingDelegate* GetSafeBrowsingDelegate() override { return &safe_browsing_; }
  std::string GetApplicationLocale() override { return base::i18n::GetConfiguredLocale(); }
  bool IsExtensionEnabled(const ext::ExtensionId& id,
                           content::BrowserContext* context) const override {
    if (!contexts_.contains(context)) return false;
    auto* registrar = ext::ExtensionRegistrar::Get(context);
    return registrar && registrar->IsExtensionEnabled(id);
  }
  bool IsValidTabId(content::BrowserContext* context, int id,
                    bool, content::WebContents** contents) const override {
    if (contents) *contents = nullptr;
    if (shutting_down_ || !contexts_.contains(context)) return false;
    for (const auto& [key, tab] : tabs_) {
      if (tab.contents && tab.tab_id == id &&
          tab.contents->GetBrowserContext() == context) {
        if (contents) *contents = tab.contents.get();
        return true;
      }
    }
    return false;
  }
  ext::ScriptExecutor* GetScriptExecutorForTab(content::WebContents& contents) override {
    if (!tabs_.contains(&contents)) return nullptr;
    auto* observer = PenExtensionTabHelper::FromWebContents(&contents);
    return observer ? observer->script_executor() : nullptr;
  }
  std::vector<content::BrowserContext*> GetRelatedContextsForExtension(
      content::BrowserContext* context, const ext::Extension&) const override {
    return contexts_.contains(context) ? std::vector<content::BrowserContext*>{context}
                                       : std::vector<content::BrowserContext*>{};
  }
  ext::ExtensionManagementClient* GetExtensionManagementClient(
      content::BrowserContext* context) override {
    auto found = contexts_.find(context);
    return found == contexts_.end() ? nullptr : found->second.management.get();
  }
  custom_handlers::ProtocolHandlerRegistry* GetProtocolHandlerRegistry(
      content::BrowserContext* context) override {
    auto found = contexts_.find(context);
    return found == contexts_.end() ? nullptr : found->second.protocols.get();
  }
  void GetFavicon(content::BrowserContext*, const ext::Extension*, const GURL&,
      base::CancelableTaskTracker*,
      base::OnceCallback<void(scoped_refptr<base::RefCountedMemory>)> callback) const override {
    std::move(callback).Run(nullptr);
  }

  void RegisterContext(content::BrowserContext* context) {
    CHECK(context && !shutting_down_);
    CHECK(!contexts_.contains(context));
    contexts_.emplace(context, Context{context->IsOffTheRecord(),
        std::make_unique<PenExtensionManagementClient>(context), nullptr});
  }
  void InitializeProtocolRegistry(content::BrowserContext* context,
                                  PrefService* prefs) {
    auto found = contexts_.find(context);
    CHECK(found != contexts_.end() && prefs && !found->second.protocols);
    auto registry = custom_handlers::ProtocolHandlerRegistry::Create(
        prefs, std::make_unique<PenProtocolHandlerDelegate>());
    registry->Disable();
    found->second.protocols = std::move(registry);
  }
  void UnregisterContext(content::BrowserContext* context) {
    std::erase_if(tabs_, [context](const auto& item) {
      return !item.second.contents || item.second.contents->GetBrowserContext() == context;
    });
    auto found = contexts_.find(context);
    CHECK(found != contexts_.end());
    // Keyed extension observers have already shut down. Prefs still outlive
    // the registry, including the independent in-memory Guest preference store.
    if (found->second.protocols) found->second.protocols->Shutdown();
    contexts_.erase(found);
  }
  bool HasContexts() const { return !contexts_.empty(); }
  void SetOpenURLCallback(ExtensionBrowserOpenURLCallback callback) {
    open_url_callback_ = std::move(callback);
  }
  void SetAddContentsCallback(ExtensionBrowserAddContentsCallback callback) {
    add_contents_callback_ = std::move(callback);
  }
  ExtensionBrowserOpenURLCallback open_url_callback() const {
    return open_url_callback_;
  }
  ExtensionBrowserAddContentsCallback add_contents_callback() const {
    return add_contents_callback_;
  }
  void RegisterTab(content::WebContents* contents, int tab_id, int window_id) {
    CHECK(IsValidContext(contents->GetBrowserContext()));
    CHECK(!shutting_down_ && tab_id >= 0 && window_id >= 0);
    content::WebContents* previous = nullptr;
    CHECK(!IsValidTabId(contents->GetBrowserContext(), tab_id, false, &previous) ||
          previous == contents);
    CreateExtensionWebContentsObserver(contents);
    PenExtensionTabHelper::CreateForWebContents(contents);
    // Attachment only. GrantIfRequested belongs exclusively to an explicitly
    // authorized native action, never registration or page/extension startup.
    if (!ext::ActiveTabPermissionGranter::FromWebContents(contents))
      ext::ActiveTabPermissionGranter::CreateForWebContents(
          contents, tab_id, contents->GetBrowserContext());
    tabs_.insert_or_assign(contents, Tab{contents->GetWeakPtr(), tab_id, window_id});
    PenExtensionTabHelper::FromWebContents(contents)->SetIdentity(tab_id, window_id);
  }
  void UnregisterTab(content::WebContents* contents) {
    tabs_.erase(contents);
    if (auto* helper = PenExtensionTabHelper::FromWebContents(contents))
      helper->SetIdentity(-1, -1);
  }
  content::WebContents* FindHost(content::BrowserContext* context) {
    if (AreExtensionsDisabledForContext(context)) return nullptr;
    for (const auto& [key, tab] : tabs_)
      if (tab.contents && tab.contents->GetBrowserContext() == context &&
          !tab.contents->GetOuterWebContents() &&
          tab.contents->GetDelegate()) return tab.contents.get();
    return nullptr;
  }
  static void BroadcastOnUI(ext::events::HistogramValue histogram,
      std::string name, base::ListValue args, bool include_guest) {
    auto* self = ClientOwner().get();
    if (!self || self->shutting_down_) return;
    std::vector<content::BrowserContext*> contexts;
    for (const auto& [context, data] : self->contexts_)
      if (include_guest || !data.guest) contexts.push_back(context);
    for (auto* context : contexts) {
      if (!ClientOwner() || ClientOwner()->AreExtensionsDisabledForContext(context))
        continue;
      auto* router = ext::EventRouter::Get(context);
      if (router) router->BroadcastEvent(
          std::make_unique<ext::Event>(histogram, name, args.Clone(), context));
    }
  }

 private:
  bool AreFrameExtensionsDisabled(content::RenderFrameHost* frame) const {
    auto* context = frame->GetBrowserContext();
    return shutting_down_ || !contexts_.contains(context) || context->ShutdownStarted();
  }
  bool shutting_down_ = false;
  std::map<content::BrowserContext*, Context> contexts_;
  std::map<content::WebContents*, Tab> tabs_;
  std::unique_ptr<PenExtensionsAPIClient> api_client_;
  ext::NullExtensionCache cache_;
  PenKioskDelegate kiosk_;
  ext::SafeBrowsingDelegate safe_browsing_;
  ExtensionBrowserOpenURLCallback open_url_callback_;
  ExtensionBrowserAddContentsCallback add_contents_callback_;
};

void PenExtensionsBrowserClient::BroadcastEventToRenderers(
    ext::events::HistogramValue histogram, const std::string& name,
    base::ListValue args, bool include_guest) {
  if (content::BrowserThread::CurrentlyOn(content::BrowserThread::UI)) {
    BroadcastOnUI(histogram, name, std::move(args), include_guest);
  } else {
    content::GetUIThreadTaskRunner({})->PostTask(FROM_HERE, base::BindOnce(
        &PenExtensionsBrowserClient::BroadcastOnUI, histogram, name,
        std::move(args), include_guest));
  }
}

bool MayLoad(content::BrowserContext* context, const ext::Extension* extension) {
  auto* client = ClientOwner().get();
  if (!client || client->AreExtensionsDisabledForContext(context) || !extension)
    return false;
  auto* system = ext::ExtensionSystem::Get(context);
  auto* policy = system ? system->management_policy() : nullptr;
  return policy && policy->UserMayLoad(extension);
}

bool IsEnabledExtension(content::BrowserContext* context,
                        const ext::Extension* extension) {
  return MayLoad(context, extension) &&
      ext::ExtensionRegistry::Get(context)->enabled_extensions().GetByID(
          extension->id()) == extension;
}

ext::ManagedInstallationMode PenExtensionManagementClient::GetInstallationMode(
    const ext::Extension* extension) {
  return MayLoad(context_, extension) ? ext::ManagedInstallationMode::kAllowed
                                       : ext::ManagedInstallationMode::kBlocked;
}
ext::ManagedInstallationMode PenExtensionManagementClient::GetInstallationMode(
    const ext::ExtensionId& id, const std::string&) {
  const auto* extension = ext::ExtensionRegistry::Get(context_)->GetInstalledExtension(id);
  return extension ? GetInstallationMode(extension) : ext::ManagedInstallationMode::kAllowed;
}
bool PenExtensionManagementClient::IsInstallationExplicitlyBlocked(
    const ext::ExtensionId& id) {
  return GetInstallationMode(id, {}) == ext::ManagedInstallationMode::kBlocked;
}
bool PenExtensionManagementClient::IsPermissionSetAllowed(
    const ext::Extension* extension, const ext::PermissionSet&) {
  return MayLoad(context_, extension);
}
bool PenExtensionManagementClient::IsPermissionSetAllowed(
    const ext::ExtensionId& id, const std::string&,
    const ext::PermissionSet& permissions) {
  const auto* extension = ext::ExtensionRegistry::Get(context_)->GetInstalledExtension(id);
  return extension && IsPermissionSetAllowed(extension, permissions);
}

std::optional<base::DictValue> PenMessagingDelegate::MaybeGetTabInfo(
    content::WebContents* contents) {
  auto* client = ClientOwner().get();
  if (!client || !contents ||
      client->AreExtensionsDisabledForContext(contents->GetBrowserContext())) return std::nullopt;
  int tab_id = -1;
  int window_id = -1;
  client->GetTabAndWindowIdForWebContents(contents, &tab_id, &window_id);
  if (tab_id < 0) return std::nullopt;
  base::DictValue tab;
  tab.Set("id", tab_id);
  tab.Set("windowId", window_id);
  tab.Set("incognito", contents->GetBrowserContext()->IsOffTheRecord());
  // Do not leak URL/title here: MessageService has no receiving extension's
  // host/tabs permissions at this embedder callback boundary.
  return tab;
}
content::WebContents* PenMessagingDelegate::GetWebContentsByTabId(
    content::BrowserContext* context, int tab_id) {
  auto* client = ClientOwner().get();
  content::WebContents* contents = nullptr;
  if (client) client->IsValidTabId(context, tab_id, false, &contents);
  return contents;
}
void PenExtensionsAPIClient::AddAdditionalValueStoreCaches(
    content::BrowserContext* context,
    const scoped_refptr<value_store::ValueStoreFactory>& factory,
    ext::SettingsChangedCallback,
    std::map<ext::settings_namespace::Namespace,
             raw_ptr<ext::ValueStoreCache, CtnExperimental>>* caches) {
  auto* client = ClientOwner().get();
  CHECK(client && client->IsValidContext(context));
  CHECK(factory);
  auto cache = CreateLocalSyncValueStoreCache(factory);
  CHECK(caches->emplace(ext::settings_namespace::SYNC, cache.get()).second);
  // StorageFrontend owns the cache and emits onChanged from write results.
  cache.release();
  // MANAGED remains unsupported: this embedder has no enterprise policy source.
}
void PenExtensionsAPIClient::AttachWebContentsHelpers(
    content::WebContents* contents) const {
  auto* client = ClientOwner().get();
  if (client && client->IsValidContext(contents->GetBrowserContext()))
    client->CreateExtensionWebContentsObserver(contents);
}

bool OpenInHost(content::BrowserContext* context, const GURL& url,
                bool allow_extension_url) {
  auto* client = ClientOwner().get();
  if (!client || !url.is_valid() ||
      client->AreExtensionsDisabledForContext(context) ||
      !(url.SchemeIsHTTPOrHTTPS() ||
        (allow_extension_url && url.SchemeIs(ext::kExtensionScheme)))) return false;
  if (auto open = client->open_url_callback()) return open.Run(context, url);
  auto* host = client->FindHost(context);
  if (!host) return false;
  content::OpenURLParams params(url, content::Referrer(),
      WindowOpenDisposition::NEW_FOREGROUND_TAB, ui::PAGE_TRANSITION_LINK, false);
  return host->GetDelegate()->OpenURLFromTab(host, params, {}) != nullptr;
}
void PenRuntimeAPIDelegate::ReloadExtension(const ext::ExtensionId& id) {
  auto* client = ClientOwner().get();
  if (client && !client->AreExtensionsDisabledForContext(context_))
    ext::ExtensionRegistrar::Get(context_)->ReloadExtension(id);
}
void PenRuntimeAPIDelegate::OpenURL(const GURL& url) {
  OpenInHost(context_, url, false);
}
void PenRuntimeAPIDelegate::OpenOptionsPage(const ext::Extension* extension,
    content::BrowserContext* context, base::OnceCallback<void(bool)> callback) {
  auto* client = ClientOwner().get();
  const bool valid = context == context_ && client &&
      !client->AreExtensionsDisabledForContext(context) && extension &&
      ext::ExtensionRegistry::Get(context)->enabled_extensions().GetByID(extension->id()) == extension;
  const bool opened = valid && ext::OptionsPageInfo::HasOptionsPage(extension) &&
      OpenInHost(context, ext::OptionsPageInfo::GetOptionsPage(extension), true);
  std::move(callback).Run(opened);
}

void PenExtensionHostDelegate::OnExtensionHostCreated(content::WebContents* contents) {
  if (auto* client = ClientOwner().get()) client->CreateExtensionWebContentsObserver(contents);
}
void PenExtensionHostDelegate::CreateTab(
    std::unique_ptr<content::WebContents> contents, const GURL& url,
    const ext::ExtensionId& extension_id, WindowOpenDisposition disposition,
    const blink::mojom::WindowFeatures& features, bool user_gesture) {
  auto* client = ClientOwner().get();
  if (!client || !contents) return;
  auto* context = contents->GetBrowserContext();
  if (client->AreExtensionsDisabledForContext(context) ||
      !ext::ExtensionRegistry::Get(context)->enabled_extensions().Contains(extension_id)) return;
  client->CreateExtensionWebContentsObserver(contents.get());
  if (auto add = client->add_contents_callback()) {
    add.Run(context, std::move(contents), url, disposition, features, user_gesture);
    return;
  }
  auto* host = client->FindHost(context);
  if (!host) return;
  bool blocked = false;
  host->GetDelegate()->AddNewContents(host, std::move(contents), url,
      disposition, features, user_gesture, &blocked);
}

bool HasCapturePermission(const ext::Extension* extension,
                          const url::Origin& origin,
                          blink::mojom::MediaStreamType type) {
  if (!extension || origin != extension->origin()) return false;
  if (type == blink::mojom::MediaStreamType::DEVICE_AUDIO_CAPTURE)
    return extension->permissions_data()->HasAPIPermission(ext::mojom::APIPermissionID::kAudioCapture);
  if (type == blink::mojom::MediaStreamType::DEVICE_VIDEO_CAPTURE)
    return extension->permissions_data()->HasAPIPermission(ext::mojom::APIPermissionID::kVideoCapture);
  return type == blink::mojom::MediaStreamType::NO_SERVICE;
}
void PenExtensionHostDelegate::ProcessMediaAccessRequest(
    content::WebContents* contents, const content::MediaStreamRequest& request,
    content::MediaResponseCallback callback, const ext::Extension* extension) {
  auto* client = ClientOwner().get();
  auto* context = contents->GetBrowserContext();
  auto* host = client ? client->FindHost(context) : nullptr;
  auto* frame = content::RenderFrameHost::FromID(
      request.render_process_id, request.render_frame_id);
  if (!host || !IsEnabledExtension(context, extension) || !frame ||
      frame->GetBrowserContext() != context ||
      frame->GetLastCommittedOrigin() != request.url_origin ||
      !HasCapturePermission(extension, request.url_origin, request.audio_type) ||
      !HasCapturePermission(extension, request.url_origin, request.video_type)) {
    std::move(callback).Run(blink::mojom::StreamDevicesSet(),
        blink::mojom::MediaStreamRequestResult::PERMISSION_DENIED, nullptr);
    return;
  }
  // Preserve the native host's consent/device policy; manifest permission alone
  // must never grant access to a camera or microphone.
  host->GetDelegate()->RequestMediaAccessPermission(contents, request, std::move(callback));
}
bool PenExtensionHostDelegate::CheckMediaAccessPermission(
    content::RenderFrameHost* frame, const url::Origin& origin,
    blink::mojom::MediaStreamType type, const ext::Extension* extension) {
  if (!frame || frame->GetLastCommittedOrigin() != origin ||
      !HasCapturePermission(extension, origin, type)) return false;
  auto* client = ClientOwner().get();
  auto* context = frame->GetBrowserContext();
  auto* host = client ? client->FindHost(context) : nullptr;
  return host && IsEnabledExtension(context, extension) &&
      host->GetDelegate()->CheckMediaAccessPermission(frame, origin, type);
}
}  // namespace

void InitializeExtensionsBrowserClient() {
  CHECK(!content::BrowserThread::IsThreadInitialized(content::BrowserThread::UI) ||
        content::BrowserThread::CurrentlyOn(content::BrowserThread::UI));
  if (ClientOwner()) return;
  CHECK(!ext::ExtensionsBrowserClient::Get());
  ClientOwner() = std::make_unique<PenExtensionsBrowserClient>();
  ext::ExtensionsBrowserClient::Set(ClientOwner().get());
  ClientOwner()->Init();
}
void StartExtensionsBrowserClientTearDown() {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  if (ClientOwner()) ClientOwner()->StartTearDown();
}
void ShutdownExtensionsBrowserClient() {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  if (!ClientOwner()) return;
  CHECK(!ClientOwner()->HasContexts());
  ClientOwner()->StartTearDown();
  ext::ExtensionsBrowserClient::Set(nullptr);
  ClientOwner().reset();
}
void RegisterExtensionBrowserContext(content::BrowserContext* context) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  CHECK(ClientOwner());
  ClientOwner()->RegisterContext(context);
}
void UnregisterExtensionBrowserContext(content::BrowserContext* context) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  CHECK(ClientOwner());
  ClientOwner()->UnregisterContext(context);
}
void InitializeExtensionProtocolRegistry(content::BrowserContext* context,
                                         PrefService* prefs) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  CHECK(ClientOwner());
  ClientOwner()->InitializeProtocolRegistry(context, prefs);
}
void SetExtensionBrowserOpenURLCallback(ExtensionBrowserOpenURLCallback callback) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  CHECK(ClientOwner());
  ClientOwner()->SetOpenURLCallback(std::move(callback));
}
void SetExtensionBrowserAddContentsCallback(
    ExtensionBrowserAddContentsCallback callback) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  CHECK(ClientOwner());
  ClientOwner()->SetAddContentsCallback(std::move(callback));
}
bool OpenExtensionBrowserURL(content::BrowserContext* context, const GURL& url) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  auto* client = ClientOwner().get();
  if (!client || !url.is_valid() ||
      client->AreExtensionsDisabledForContext(context)) return false;
  // Copy before calling the host: it can synchronously replace its callback or
  // tear down its Window/client. Do not touch the client after this call.
  auto open = client->open_url_callback();
  return open && open.Run(context, url);
}
content::WebContents* GetActiveExtensionTab(content::BrowserContext* context) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  auto* client = ClientOwner().get();
  return client ? client->FindHost(context) : nullptr;
}
void RegisterExtensionsWebContents(content::WebContents* contents,
                                   int tab_id, int window_id) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  CHECK(ClientOwner() && contents);
  ClientOwner()->RegisterTab(contents, tab_id, window_id);
}
void UnregisterExtensionsWebContents(content::WebContents* contents) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  if (ClientOwner()) ClientOwner()->UnregisterTab(contents);
}

}  // namespace pen
