// Copyright 2014 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#include "pen_extensions_content.h"

#include <memory>
#include <utility>
#include <vector>

#include "base/check.h"
#include "base/command_line.h"
#include "base/feature_list.h"
#include "base/functional/bind.h"
#include "base/location.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/weak_ptr.h"
#include "base/scoped_multi_source_observation.h"
#include "base/supports_user_data.h"
#include "base/task/single_thread_task_runner.h"
#include "base/time/time.h"
#include "base/timer/timer.h"
#include "components/keyed_service/core/keyed_service_base_factory.h"
#include "content/public/browser/allow_service_worker_result.h"
#include "content/public/browser/browser_context.h"
#include "content/public/browser/browser_thread.h"
#include "content/public/browser/mojo_binder_policy_map.h"
#include "content/public/browser/navigation_handle.h"
#include "content/public/browser/navigation_throttle.h"
#include "content/public/browser/navigation_throttle_registry.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/render_process_host.h"
#include "content/public/browser/render_process_host_observer.h"
#include "content/public/browser/security_principal.h"
#include "content/public/browser/service_worker_version_base_info.h"
#include "content/public/browser/site_instance.h"
#include "content/public/browser/web_contents.h"
#include "content/public/browser/web_contents_user_data.h"
#include "content/public/common/content_switches.h"
#include "content/public/common/content_features.h"
#include "extensions/browser/api/declarative_net_request/rules_monitor_service.h"
#include "extensions/browser/api/declarative_net_request/web_contents_helper.h"
#include "extensions/browser/api/web_request/web_request_api.h"
#include "extensions/browser/event_router.h"
#include "extensions/browser/extension_navigation_throttle.h"
#include "extensions/browser/extension_protocols.h"
#include "extensions/browser/extension_registry.h"
#include "extensions/browser/extension_system.h"
#include "extensions/browser/extension_system_provider.h"
#include "extensions/browser/extension_util.h"
#include "extensions/browser/extension_web_contents_observer.h"
#include "extensions/browser/extensions_browser_client.h"
#include "extensions/browser/process_map.h"
#include "extensions/browser/renderer_startup_helper.h"
#include "extensions/browser/scripting_utils.h"
#include "extensions/browser/service_worker/service_worker_host.h"
#include "extensions/browser/service_worker/service_worker_task_queue.h"
#include "extensions/browser/url_loader_factory_manager.h"
#include "extensions/browser/user_script_loader.h"
#include "extensions/browser/user_script_manager.h"
#include "extensions/common/constants.h"
#include "extensions/common/extension.h"
#include "extensions/common/manifest_handlers/background_info.h"
#include "extensions/common/manifest_handlers/content_scripts_handler.h"
#include "extensions/common/manifest_handlers/sandboxed_page_info.h"
#include "extensions/common/mojom/event_router.mojom.h"
#include "extensions/common/mojom/frame.mojom.h"
#include "extensions/common/mojom/renderer_host.mojom.h"
#include "extensions/common/switches.h"
#include "mojo/public/cpp/bindings/binder_map.h"
#include "net/http/http_request_headers.h"
#include "services/network/public/mojom/web_transport.mojom.h"
#include "services/network/public/mojom/websocket.mojom.h"
#include "third_party/blink/public/common/associated_interfaces/associated_interface_registry.h"
#include "third_party/blink/public/common/storage_key/storage_key.h"
#include "url/origin.h"
#include "url/url_constants.h"

namespace pen::extensions_content {
namespace {

// Adapted from ChromeContentBrowserClientExtensionsPart and its bindings in
// Chromium 150. Keep the native protocol, dispatcher and permission machinery;
// do not substitute scheme grants or JavaScript shims for these checks.
::extensions::ExtensionRegistry* GetRegistry(content::BrowserContext* context) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  auto* client = ::extensions::ExtensionsBrowserClient::Get();
  if (!context || context->ShutdownStarted() || !client ||
      !client->IsValidContext(context)) {
    return nullptr;
  }
  return ::extensions::ExtensionRegistry::Get(context);
}

::extensions::WebRequestAPI* GetWebRequestAPI(content::BrowserContext* context) {
  return GetRegistry(context)
             ? ::extensions::BrowserContextKeyedAPIFactory<
                   ::extensions::WebRequestAPI>::Get(context)
             : nullptr;
}

const ::extensions::Extension* GetExtension(content::BrowserContext* context,
                                          const GURL& url) {
  // Only canonical extension origins count. Hosted-app web extents, opaque
  // precursor origins and dynamic resource GUIDs do not grant API privileges.
  const url::Origin origin = url::Origin::Create(url);
  if (origin.opaque() || origin.scheme() != ::extensions::kExtensionScheme) {
    return nullptr;
  }
  auto* registry = GetRegistry(context);
  const auto* extension =
      registry ? registry->enabled_extensions().GetByID(origin.host()) : nullptr;
  return extension && origin == extension->origin() &&
                 ::extensions::util::IsExtensionVisibleToContext(*extension,
                                                                context)
             ? extension
             : nullptr;
}

bool IsPrivilegedFrame(content::RenderFrameHost* frame) {
  const auto& principal = frame->GetSiteInstance()->GetSecurityPrincipal();
  return !principal.IsSandboxed() && !principal.IsGuest() &&
         IsAuthorizedExtensionURL(frame->GetProcess(),
                                  principal.GetDeprecatedSiteURL());
}

class PenExtensionWebContentsObserver final
    : public ::extensions::ExtensionWebContentsObserver,
      public content::WebContentsUserData<PenExtensionWebContentsObserver> {
 public:
  ~PenExtensionWebContentsObserver() override = default;

 private:
  friend class content::WebContentsUserData<PenExtensionWebContentsObserver>;

  explicit PenExtensionWebContentsObserver(content::WebContents* web_contents)
      : ::extensions::ExtensionWebContentsObserver(web_contents),
        content::WebContentsUserData<PenExtensionWebContentsObserver>(
            *web_contents),
        declarative_net_request_helper_(web_contents) {}

  void InitializeRenderFrame(content::RenderFrameHost* frame) override {
    if (IsPrivilegedFrame(frame)) {
      ::extensions::ExtensionWebContentsObserver::InitializeRenderFrame(frame);
    }
  }

  void SetUpRenderFrameHost(content::RenderFrameHost* frame) override {
    // The base implementation activates the extension and grants its origin
    // (and policy-approved file access). Never activate sandbox/guest frames.
    if (IsPrivilegedFrame(frame)) {
      ::extensions::ExtensionWebContentsObserver::SetUpRenderFrameHost(frame);
    }
  }

  // The upstream helper maintains allowAllRequests frame ancestry and clears
  // document-specific matcher state at navigation/deletion, including for
  // ordinary website frames. It must not be gated on extension process status.
  ::extensions::declarative_net_request::WebContentsHelper
      declarative_net_request_helper_;

  WEB_CONTENTS_USER_DATA_KEY_DECL();
};

WEB_CONTENTS_USER_DATA_KEY_IMPL(PenExtensionWebContentsObserver);

// ProcessMap entries describe RenderProcessHosts, not OS process lifetimes.
// Keep them across a renderer crash/restart, but remove them on host destruction
// just as ExtensionService does in Chrome. Ownership stays with the host.
const char kProcessMembershipKey = 0;
class ProcessMembership final : public base::SupportsUserData::Data,
                                public content::RenderProcessHostObserver {
 public:
  explicit ProcessMembership(content::RenderProcessHost* host) : host_(host) {
    host_->AddObserver(this);
  }
  ~ProcessMembership() override {
    if (host_) {
      host_->RemoveObserver(this);
    }
  }

  void RenderProcessHostDestroyed(content::RenderProcessHost* host) override {
    if (GetRegistry(host->GetBrowserContext())) {
      ::extensions::ProcessMap::Get(host->GetBrowserContext())
          ->Remove(host->GetID());
    }
    host->RemoveObserver(this);
    host_ = nullptr;
  }

 private:
  raw_ptr<content::RenderProcessHost> host_;
};

// Chrome's UserScriptListener depends on ProfileManager. Observe the native
// loaders directly instead. Wait only for initial manifest/persistent scripts;
// updates retain the last loaded scripts and must not stall normal browsing.
class InitialScriptsThrottle final
    : public content::NavigationThrottle,
      public ::extensions::UserScriptLoader::Observer {
 public:
  explicit InitialScriptsThrottle(content::NavigationThrottleRegistry& registry)
      : content::NavigationThrottle(registry) {}
  ~InitialScriptsThrottle() override = default;

  const char* GetNameForLogging() override { return "PenInitialExtensionScripts"; }
  ThrottleCheckResult WillStartRequest() override { return WaitForScripts(); }
  ThrottleCheckResult WillRedirectRequest() override { return WaitForScripts(); }

 private:
  ThrottleCheckResult WaitForScripts() {
    auto* context = navigation_handle()->GetWebContents()->GetBrowserContext();
    auto* registry = GetRegistry(context);
    auto* system =
        registry ? ::extensions::ExtensionSystem::Get(context) : nullptr;
    auto* manager = system ? system->user_script_manager() : nullptr;
    if (!manager) {
      return PROCEED;
    }
    for (const auto& extension : registry->enabled_extensions()) {
      if (!::extensions::util::IsExtensionVisibleToContext(*extension, context)) {
        continue;
      }
      if (::extensions::ContentScriptsInfo::GetContentScripts(extension.get())
              .empty() &&
          ::extensions::scripting::GetPersistentScriptURLPatterns(context,
                                                                extension->id())
              .is_empty()) {
        continue;
      }
      auto* loader = manager->GetUserScriptLoaderForExtension(extension->id());
      if (!loader->initial_load_complete()) {
        observations_.AddObservation(loader);
      }
    }
    deferred_ = observations_.IsObservingAnySource();
    if (deferred_) {
      // A failed shared-memory allocation does not notify loader observers.
      // Fail the navigation rather than silently skip document_start scripts
      // or leave an unbounded navigation hanging under resource exhaustion.
      timeout_.Start(FROM_HERE, base::Seconds(30), this,
                     &InitialScriptsThrottle::OnTimeout);
    }
    return deferred_ ? DEFER : PROCEED;
  }

  void OnScriptsLoaded(::extensions::UserScriptLoader* loader,
                       content::BrowserContext* context) override {
    StopObserving(loader);
  }
  void OnUserScriptLoaderDestroyed(
      ::extensions::UserScriptLoader* loader) override {
    StopObserving(loader);
  }
  void StopObserving(::extensions::UserScriptLoader* loader) {
    observations_.RemoveObservation(loader);
    if (deferred_ && !observations_.IsObservingAnySource()) {
      deferred_ = false;
      timeout_.Stop();
      // UserScriptLoader updates ScriptInjectionTracker after its observers.
      // Resume only after that update and any unload/destruction have finished.
      base::SingleThreadTaskRunner::GetCurrentDefault()->PostTask(
          FROM_HERE, base::BindOnce(&InitialScriptsThrottle::ResumeAfterLoad,
                                    weak_factory_.GetWeakPtr()));
    }
  }

  void ResumeAfterLoad() { Resume(); }

  void OnTimeout() {
    deferred_ = false;
    observations_.RemoveAllObservations();
    CancelDeferredNavigation(CANCEL);
  }

  bool deferred_ = false;
  base::OneShotTimer timeout_;
  base::ScopedMultiSourceObservation<::extensions::UserScriptLoader,
                                    ::extensions::UserScriptLoader::Observer>
      observations_{this};
  base::WeakPtrFactory<InitialScriptsThrottle> weak_factory_{this};
};

const ::extensions::Extension* GetBackgroundWorkerExtension(
    content::BrowserContext* context,
    const GURL& scope) {
  const auto* extension = GetExtension(context, scope);
  return extension && scope == extension->url() &&
                 ::extensions::BackgroundInfo::IsServiceWorkerBased(extension)
             ? extension
             : nullptr;
}

}  // namespace

void AttachToWebContents(content::WebContents* web_contents) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  CHECK(web_contents);
  CHECK(GetRegistry(web_contents->GetBrowserContext()));
  PenExtensionWebContentsObserver::CreateForWebContents(web_contents);
  PenExtensionWebContentsObserver::FromWebContents(web_contents)->Initialize();
}

::extensions::ExtensionWebContentsObserver* GetForWebContents(
    content::WebContents* web_contents) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  return web_contents
             ? PenExtensionWebContentsObserver::FromWebContents(web_contents)
             : nullptr;
}

bool IsEnabledExtensionURL(content::BrowserContext* context, const GURL& url) {
  return GetExtension(context, url) != nullptr;
}

bool IsAuthorizedExtensionURL(content::RenderProcessHost* host, const GURL& url) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  if (!host) {
    return false;
  }
  const auto* extension = GetExtension(host->GetBrowserContext(), url);
  return extension &&
         ::extensions::ProcessMap::Get(host->GetBrowserContext())
             ->Contains(extension->id(), host->GetID()) &&
         ::extensions::util::CanRendererHostExtensionOrigin(
             host->GetDeprecatedID(), extension->id(), /*is_sandboxed=*/false);
}

void SiteInstanceGotProcessAndSite(content::SiteInstance* site_instance) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  const auto& principal = site_instance->GetSecurityPrincipal();
  if (principal.IsSandboxed() || principal.IsGuest()) {
    return;
  }
  auto* host = site_instance->GetProcess();
  const auto* extension =
      GetExtension(host->GetBrowserContext(), principal.GetDeprecatedSiteURL());
  if (!extension) {
    return;
  }
  auto* map = ::extensions::ProcessMap::Get(host->GetBrowserContext());
  const auto existing_id = map->GetExtensionIdForProcess(host->GetID());
  CHECK(!existing_id || *existing_id == extension->id());
  map->Insert(extension->id(), host->GetID());
  if (!host->GetUserData(&kProcessMembershipKey)) {
    host->SetUserData(&kProcessMembershipKey,
                      std::make_unique<ProcessMembership>(host));
  }
}

bool ShouldUseProcessPerSite(content::BrowserContext* context,
                             const GURL& site_url) {
  return IsEnabledExtensionURL(context, site_url);
}

bool ShouldUseSpareRenderProcessHost(
    content::BrowserContext* context,
    const GURL& site_url,
    std::optional<content::ContentBrowserClient::
                      SpareProcessRefusedByEmbedderReason>& refused_reason) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  if (site_url.SchemeIs(::extensions::kExtensionScheme)) {
    refused_reason = content::ContentBrowserClient::
        SpareProcessRefusedByEmbedderReason::ExtensionProcess;
    return false;
  }
  return true;
}

bool DoesSiteRequireDedicatedProcess(content::BrowserContext* context,
                                     const GURL& effective_site_url) {
  return IsEnabledExtensionURL(context, effective_site_url);
}

bool ShouldAllowCrossProcessSandboxedFrameForPrecursor(
    content::BrowserContext* context,
    const GURL& precursor,
    const GURL& url) {
  const auto* extension = GetExtension(context, precursor);
  return !extension || url.IsAboutSrcdoc() || url.SchemeIs(url::kDataScheme) ||
         ::extensions::SandboxedPageInfo::IsSandboxedPage(extension, url.GetPath());
}

bool IsSuitableHost(content::RenderProcessHost* host, const GURL& site_url) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  auto* context = host->GetBrowserContext();
  const auto* extension = GetExtension(context, site_url);
  if (!GetRegistry(context)) {
    return !site_url.SchemeIs(::extensions::kExtensionScheme);
  }
  auto* map = ::extensions::ProcessMap::Get(context);
  return extension ? map->Contains(extension->id(), host->GetID())
                   : !map->Contains(host->GetID());
}

bool CanCommitURL(content::RenderProcessHost* host, const GURL& url) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  const auto origin = url::Origin::Create(url);
  if (origin.scheme() != ::extensions::kExtensionScheme) {
    return true;
  }
  const auto* extension = GetExtension(host->GetBrowserContext(), url);
  if (!extension) {
    return false;
  }
  if (IsAuthorizedExtensionURL(host, url)) {
    return true;
  }
  // Manifest-sandboxed documents have no ProcessMap membership. Content still
  // validates its sandbox-specific ProcessLock before accepting the commit.
  return url.SchemeIs(::extensions::kExtensionScheme) &&
         ::extensions::SandboxedPageInfo::IsSandboxedPage(extension, url.GetPath()) &&
         ::extensions::util::CanRendererHostExtensionOrigin(
             host->GetDeprecatedID(), extension->id(), /*is_sandboxed=*/true);
}

bool ShouldSwapBrowsingInstancesForNavigation(
    content::SiteInstance* site_instance,
    const GURL& current_effective_url,
    const GURL& destination_effective_url) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  const auto current = url::Origin::Create(current_effective_url);
  const auto destination = url::Origin::Create(destination_effective_url);
  return current != destination &&
         (current.scheme() == ::extensions::kExtensionScheme ||
          destination.scheme() == ::extensions::kExtensionScheme);
}

void AppendExtraCommandLineSwitches(base::CommandLine* command_line,
                                    int child_process_id) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  if (command_line->GetSwitchValueASCII(switches::kProcessType) !=
      switches::kRendererProcess) {
    return;
  }
  auto* host = content::RenderProcessHost::FromID(child_process_id);
  if (!host) {
    return;
  }
  auto* context = host->GetBrowserContext();
  // Ordinary web/content-script and worker renderers must report the same
  // incognito state as extension renderers. ProcessMap is not a guest signal.
  if (context->IsOffTheRecord()) {
    command_line->AppendSwitch("pen-extension-guest-process");
  }
  if (GetRegistry(context) &&
      ::extensions::ProcessMap::Get(context)
          ->GetEnabledExtensionByProcessID(host->GetID())) {
    command_line->AppendSwitch(::extensions::switches::kExtensionProcess);
  }
}

void CreateThrottlesForNavigation(content::NavigationThrottleRegistry& registry) {
  if (!GetRegistry(registry.GetNavigationHandle()
                       .GetWebContents()
                       ->GetBrowserContext())) {
    return;
  }
  registry.AddThrottle(
      std::make_unique<::extensions::ExtensionNavigationThrottle>(registry));
  registry.AddThrottle(std::make_unique<InitialScriptsThrottle>(registry));
}

mojo::PendingRemote<network::mojom::URLLoaderFactory>
CreateNonNetworkNavigationURLLoaderFactory(
    const std::string& scheme,
    content::FrameTreeNodeId frame_tree_node_id) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  if (scheme != ::extensions::kExtensionScheme) {
    return {};
  }
  auto* contents = content::WebContents::FromFrameTreeNodeId(frame_tree_node_id);
  if (!contents || !GetRegistry(contents->GetBrowserContext())) {
    return {};
  }
  return ::extensions::CreateExtensionNavigationURLLoaderFactory(
      contents->GetBrowserContext(), /*is_web_view_request=*/false);
}

void RegisterNonNetworkWorkerMainResourceURLLoaderFactories(
    content::BrowserContext* context,
    const std::optional<url::Origin>& request_initiator,
    network::mojom::RequestDestination request_destination,
    content::ContentBrowserClient::NonNetworkURLLoaderFactoryMap* factories) {
  if (!request_initiator || request_initiator->opaque() ||
      !IsEnabledExtensionURL(context, request_initiator->GetURL())) {
    return;
  }
  factories->emplace(
      ::extensions::kExtensionScheme,
      ::extensions::CreateExtensionWorkerMainResourceURLLoaderFactory(
          context, request_initiator));
}

void RegisterNonNetworkServiceWorkerUpdateURLLoaderFactories(
    content::BrowserContext* context,
    content::ContentBrowserClient::NonNetworkURLLoaderFactoryMap* factories) {
  if (GetRegistry(context)) {
    factories->emplace(
        ::extensions::kExtensionScheme,
        ::extensions::CreateExtensionServiceWorkerScriptURLLoaderFactory(context));
  }
}

void RegisterNonNetworkSubresourceURLLoaderFactories(
    int render_process_id,
    int render_frame_id,
    const std::optional<url::Origin>& request_initiator_origin,
    content::ContentBrowserClient::NonNetworkURLLoaderFactoryMap* factories) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  auto* host = content::RenderProcessHost::FromID(render_process_id);
  if (host && GetRegistry(host->GetBrowserContext())) {
    // This factory also serves web-accessible resources to ordinary frames.
    // The native factory, not the renderer-supplied initiator, authorizes loads.
    factories->emplace(::extensions::kExtensionScheme,
                       ::extensions::CreateExtensionURLLoaderFactory(
                           host->GetID(), render_frame_id));
  }
}

void OverrideURLLoaderFactoryParams(
    content::BrowserContext* context,
    const url::Origin& origin,
    bool is_for_isolated_world,
    bool is_for_service_worker,
    network::mojom::URLLoaderFactoryParams* factory_params) {
  if (GetRegistry(context)) {
    ::extensions::URLLoaderFactoryManager::OverrideURLLoaderFactoryParams(
        context, origin, is_for_isolated_world, is_for_service_worker,
        factory_params);
  }
}

void WillCreateURLLoaderFactory(
    content::BrowserContext* browser_context,
    content::RenderFrameHost* frame,
    int render_process_id,
    content::ContentBrowserClient::URLLoaderFactoryType type,
    const url::Origin& request_initiator,
    const net::IsolationInfo& isolation_info,
    std::optional<int64_t> navigation_id,
    ukm::SourceIdObj ukm_source_id,
    network::URLLoaderFactoryBuilder& factory_builder,
    mojo::PendingRemote<network::mojom::TrustedURLLoaderHeaderClient>*
        header_client,
    bool* bypass_redirect_checks,
    bool* disable_secure_dns,
    network::mojom::URLLoaderFactoryOverridePtr* factory_override,
    scoped_refptr<base::SequencedTaskRunner> navigation_response_task_runner) {
  auto* api = GetWebRequestAPI(browser_context);
  if (!api) {
    return;
  }

  // Match ChromeContentBrowserClient: WebRequestAPI owns the proxy chain,
  // request IDs, trusted-header pipe and cancellation on context shutdown.
  // Its WebRequestEventRouter evaluates DNR through RulesMonitorService's
  // RulesetManager (before request and after response headers). Do not filter
  // by extension initiator: ad blockers must see ordinary website traffic.
  const bool proxied = api->MaybeProxyURLLoaderFactory(
      browser_context, frame, render_process_id, type, navigation_id,
      ukm_source_id, factory_builder, header_client,
      std::move(navigation_response_task_runner), request_initiator);
  if (proxied && bypass_redirect_checks) {
    // Only the native proxy may authorize extension redirects. Keep an earlier
    // interceptor's decision when we did not install a WebRequest proxy.
    *bypass_redirect_checks = true;
  }
  // Secure DNS, isolation info, and the factory's origin/security override
  // belong to Content/other interceptors and are intentionally left untouched.
}

bool HasWebRequestAPIProxy(content::BrowserContext* browser_context) {
  const auto* api = GetWebRequestAPI(browser_context);
  if (!api) {
    return false;
  }
  if (base::FeatureList::IsEnabled(
          features::kOptimizeWebRequestProxyForServiceWorkerAutoPreload)) {
    return api->HasWebRequestOrDeclarativeWebRequestExtension();
  }
  return api->MayHaveProxies();
}

bool IsDeclarativeNetRequestReady(content::BrowserContext* context) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  auto* client = ::extensions::ExtensionsBrowserClient::Get();
  if (!context || context->ShutdownStarted() || !client ||
      !client->IsValidContext(context)) {
    return false;
  }
  auto* factory = client->GetExtensionSystemFactory();
  // The generic GetServiceForBrowserContext API is protected. Check the
  // public factory state first; on the UI thread GetForBrowserContext then
  // retrieves the already-created service without racing service creation.
  auto* system = factory &&
                         static_cast<const KeyedServiceBaseFactory*>(factory)
                             ->IsServiceCreated(context)
                     ? factory->GetForBrowserContext(context)
                     : nullptr;
  if (!system || !system->is_ready() ||
      !::extensions::BrowserContextKeyedAPIFactory<
          ::extensions::WebRequestAPI>::GetIfExists(context)) {
    return false;
  }
  auto* monitor = ::extensions::BrowserContextKeyedAPIFactory<
      ::extensions::declarative_net_request::RulesMonitorService>::GetIfExists(
      context);
  return monitor && monitor->ruleset_manager();
}

bool WillInterceptWebSocket(content::RenderFrameHost* frame) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  const auto* api = frame ? GetWebRequestAPI(frame->GetBrowserContext()) : nullptr;
  return api && api->MayHaveProxiesForFrame(frame);
}

void CreateWebSocket(
    content::RenderFrameHost* frame,
    content::ContentBrowserClient::WebSocketFactory factory,
    const GURL& url,
    const net::SiteForCookies& site_for_cookies,
    const std::optional<std::string>& user_agent,
    mojo::PendingRemote<network::mojom::WebSocketHandshakeClient>
        handshake_client) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  auto* api = frame ? GetWebRequestAPI(frame->GetBrowserContext()) : nullptr;
  if (api && api->MayHaveProxiesForFrame(frame)) {
    api->ProxyWebSocket(frame, std::move(factory), url, site_for_cookies,
                        user_agent, std::move(handshake_client));
    return;
  }
  // An extension may have unloaded since WillInterceptWebSocket. Complete the
  // normal handshake rather than leave it waiting on an absent proxy.
  std::vector<network::mojom::HttpHeaderPtr> headers;
  if (user_agent) {
    headers.push_back(network::mojom::HttpHeader::New(
        net::HttpRequestHeaders::kUserAgent, *user_agent));
  }
  std::move(factory).Run(url, std::move(headers), std::move(handshake_client), {},
                         {});
}

void WillCreateWebTransport(
    int process_id,
    int frame_routing_id,
    const GURL& url,
    const url::Origin& initiator_origin,
    mojo::PendingRemote<network::mojom::WebTransportHandshakeClient>
        handshake_client,
    content::ContentBrowserClient::WillCreateWebTransportCallback callback) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  auto* host = content::RenderProcessHost::FromID(process_id);
  auto* api = host ? GetWebRequestAPI(host->GetBrowserContext()) : nullptr;
  if (!api) {
    std::move(callback).Run(std::move(handshake_client), std::nullopt);
    return;
  }
  // Native code decides whether to proxy and retains request IDs, permission
  // checks, cancellation, and ProxySet ownership, including for worker traffic.
  api->ProxyWebTransport(*host, frame_routing_id, url, initiator_origin,
                         std::move(handshake_client), std::move(callback));
}

content::AllowServiceWorkerResult AllowServiceWorker(
    const GURL& scope,
    const net::SiteForCookies& site_for_cookies,
    const std::optional<url::Origin>& top_frame_origin,
    const blink::StorageKey& storage_key,
    const GURL& script_url,
    content::BrowserContext* context) {
  if (!scope.SchemeIs(::extensions::kExtensionScheme)) {
    return content::AllowServiceWorkerResult::Yes();
  }
  const auto* extension = GetExtension(context, scope);
  if (!extension || storage_key.origin() != extension->origin() ||
      (!script_url.is_empty() &&
       url::Origin::Create(script_url) != extension->origin())) {
    return content::AllowServiceWorkerResult::No();
  }
  // Only the manifest's background script may own the root MV3 registration.
  const bool allowed = script_url.is_empty() || scope != extension->url() ||
      !::extensions::BackgroundInfo::IsServiceWorkerBased(extension) ||
      script_url == ::extensions::BackgroundInfo::GetBackgroundServiceWorkerScriptURL(
                        extension);
  return allowed ? content::AllowServiceWorkerResult::Yes()
                 : content::AllowServiceWorkerResult::No();
}

bool MayDeleteServiceWorkerRegistration(const GURL& scope,
                                        content::BrowserContext* context) {
  const auto* extension = GetBackgroundWorkerExtension(context, scope);
  return !extension ||
         ::extensions::ServiceWorkerTaskQueue::Get(context)
                 ->RetrieveRegisteredServiceWorkerVersion(extension->id()) !=
             extension->version();
}

bool ShouldTryToUpdateServiceWorkerRegistration(
    const GURL& scope,
    content::BrowserContext* context) {
  return GetBackgroundWorkerExtension(context, scope) == nullptr;
}

void ExposeInterfacesToRenderer(
    service_manager::BinderRegistry* registry,
    blink::AssociatedInterfaceRegistry* associated_registry,
    content::RenderProcessHost* host) {
  if (GetRegistry(host->GetBrowserContext())) {
    associated_registry->AddInterface<::extensions::mojom::RendererHost>(
        base::BindRepeating(&::extensions::RendererStartupHelper::BindForRenderer,
                            host->GetID()));
  }
}

void RegisterBrowserInterfaceBindersForFrame(
    content::RenderFrameHost* frame,
    mojo::BinderMapWithContext<content::RenderFrameHost*>* map) {
  if (!IsPrivilegedFrame(frame)) {
    return;
  }
  const auto* extension =
      GetExtension(frame->GetBrowserContext(),
                   frame->GetSiteInstance()->GetSecurityPrincipal()
                       .GetDeprecatedSiteURL());
  ::extensions::ExtensionsBrowserClient::Get()
      ->RegisterBrowserInterfaceBindersForFrame(map, frame, extension);
}

void RegisterBrowserInterfaceBindersForServiceWorker(
    content::BrowserContext* browser_context,
    const content::ServiceWorkerVersionBaseInfo& service_worker_version_info,
    mojo::BinderMapWithContext<const content::ServiceWorkerVersionBaseInfo&>* map) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  // See header: upstream's ordinary worker binders are ChromeOS-only services.
}

void RegisterAssociatedInterfaceBindersForRenderFrameHost(
    content::RenderFrameHost& frame,
    blink::AssociatedInterfaceRegistry& associated_registry) {
  if (!GetRegistry(frame.GetBrowserContext())) {
    return;
  }
  const auto process_id = frame.GetProcess()->GetID();
  associated_registry.AddInterface<::extensions::mojom::LocalFrameHost>(
      base::BindRepeating(
          [](content::RenderFrameHost* frame,
             mojo::PendingAssociatedReceiver<::extensions::mojom::LocalFrameHost>
                 receiver) {
            ::extensions::ExtensionWebContentsObserver::BindLocalFrameHost(
                std::move(receiver), frame);
          },
          &frame));
  associated_registry.AddInterface<::extensions::mojom::RendererHost>(
      base::BindRepeating(&::extensions::RendererStartupHelper::BindForRenderer,
                          process_id));
  associated_registry.AddInterface<::extensions::mojom::EventRouter>(
      base::BindRepeating(&::extensions::EventRouter::BindForRenderer, process_id));
}

void RegisterAssociatedInterfaceBindersForServiceWorker(
    const content::ServiceWorkerVersionBaseInfo& info,
    blink::AssociatedInterfaceRegistry& associated_registry) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  auto* host = content::RenderProcessHost::FromID(info.process_id);
  if (!host || !IsAuthorizedExtensionURL(host, info.scope)) {
    return;
  }
  associated_registry.AddInterface<::extensions::mojom::RendererHost>(
      base::BindRepeating(&::extensions::RendererStartupHelper::BindForRenderer,
                          info.process_id));
  associated_registry.AddInterface<::extensions::mojom::ServiceWorkerHost>(
      base::BindRepeating(&::extensions::ServiceWorkerHost::BindReceiver,
                          info.process_id));
  associated_registry.AddInterface<::extensions::mojom::EventRouter>(
      base::BindRepeating(&::extensions::EventRouter::BindForRenderer,
                          info.process_id));
}

void RegisterMojoBinderPoliciesForSameOriginPrerendering(
    content::MojoBinderPolicyMap& policy_map) {
  policy_map.SetAssociatedPolicy<::extensions::mojom::LocalFrameHost>(
      content::MojoBinderAssociatedPolicy::kGrant);
  policy_map.SetAssociatedPolicy<::extensions::mojom::RendererHost>(
      content::MojoBinderAssociatedPolicy::kGrant);
  policy_map.SetAssociatedPolicy<::extensions::mojom::EventRouter>(
      content::MojoBinderAssociatedPolicy::kGrant);
}

}  // namespace pen::extensions_content
