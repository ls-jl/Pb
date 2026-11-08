// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.

#ifndef PEN_BROWSER_PEN_EXTENSIONS_CONTENT_H_
#define PEN_BROWSER_PEN_EXTENSIONS_CONTENT_H_

#include <optional>
#include <string>

#include "content/public/browser/content_browser_client.h"

namespace extensions {
class ExtensionWebContentsObserver;
}

namespace pen::extensions_content {

// All helpers run on the UI thread. The parent must initialize keyed extension
// services before creating WebContents. Attach immediately after creation,
// before loading a URL, creating child frames, or installing SessionTabHelper.
void AttachToWebContents(content::WebContents* web_contents);

// Forward ExtensionsBrowserClient::GetExtensionWebContentsObserver here.
::extensions::ExtensionWebContentsObserver* GetForWebContents(
    content::WebContents* web_contents);

// These are authorization checks, not scheme registration. The context-only
// check is for browser-owned UI; renderer requests also need the process check.
// Do not call either from ContentBrowserClient::IsHandledURL (also called on IO).
bool IsEnabledExtensionURL(content::BrowserContext* browser_context,
                           const GURL& url);
bool IsAuthorizedExtensionURL(content::RenderProcessHost* process_host,
                              const GURL& url);

// ContentBrowserClient forwards, with the exact Chromium 150 public signatures.
// Compose restrictions with existing browser policy; do not replace its denies.
void SiteInstanceGotProcessAndSite(content::SiteInstance* site_instance);
bool ShouldUseProcessPerSite(content::BrowserContext* browser_context,
                             const GURL& site_url);
bool ShouldUseSpareRenderProcessHost(
    content::BrowserContext* browser_context,
    const GURL& site_url,
    std::optional<content::ContentBrowserClient::
                      SpareProcessRefusedByEmbedderReason>& refused_reason);
bool DoesSiteRequireDedicatedProcess(content::BrowserContext* browser_context,
                                     const GURL& effective_site_url);
bool ShouldAllowCrossProcessSandboxedFrameForPrecursor(
    content::BrowserContext* browser_context,
    const GURL& precursor,
    const GURL& url);
bool IsSuitableHost(content::RenderProcessHost* process_host,
                    const GURL& site_url);
bool CanCommitURL(content::RenderProcessHost* process_host, const GURL& url);
bool ShouldSwapBrowsingInstancesForNavigation(
    content::SiteInstance* site_instance,
    const GURL& current_effective_url,
    const GURL& destination_effective_url);
void AppendExtraCommandLineSwitches(base::CommandLine* command_line,
                                    int child_process_id);
void CreateThrottlesForNavigation(content::NavigationThrottleRegistry& registry);

mojo::PendingRemote<network::mojom::URLLoaderFactory>
CreateNonNetworkNavigationURLLoaderFactory(
    const std::string& scheme,
    content::FrameTreeNodeId frame_tree_node_id);
void RegisterNonNetworkWorkerMainResourceURLLoaderFactories(
    content::BrowserContext* browser_context,
    const std::optional<url::Origin>& request_initiator,
    network::mojom::RequestDestination request_destination,
    content::ContentBrowserClient::NonNetworkURLLoaderFactoryMap* factories);
void RegisterNonNetworkServiceWorkerUpdateURLLoaderFactories(
    content::BrowserContext* browser_context,
    content::ContentBrowserClient::NonNetworkURLLoaderFactoryMap* factories);
void RegisterNonNetworkSubresourceURLLoaderFactories(
    int render_process_id,
    int render_frame_id,
    const std::optional<url::Origin>& request_initiator_origin,
    content::ContentBrowserClient::NonNetworkURLLoaderFactoryMap* factories);
void OverrideURLLoaderFactoryParams(
    content::BrowserContext* browser_context,
    const url::Origin& origin,
    bool is_for_isolated_world,
    bool is_for_service_worker,
    network::mojom::URLLoaderFactoryParams* factory_params);

// Register the native WebRequest/DNR proxy for all factory types, including
// ordinary website frames and frame-less worker requests. Preserve other
// interceptors in factory_builder; never replace request security parameters.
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
    scoped_refptr<base::SequencedTaskRunner> navigation_response_task_runner);
bool HasWebRequestAPIProxy(content::BrowserContext* browser_context);

// Backend capability only: the registered context has a ready ExtensionSystem
// and existing WebRequestAPI/RulesMonitorService with its native RulesetManager.
// Does not create services, certify loaded/indexed rules, or prove interception
// on a rebuilt browser. The caller must also wire the network hooks above.
bool IsDeclarativeNetRequestReady(content::BrowserContext* browser_context);

// These handshakes do not use URLLoaderFactory and need separate forwards.
// Chromium 150's WebSocket hook only supplies a frame (no frame-less workers).
bool WillInterceptWebSocket(content::RenderFrameHost* frame);
void CreateWebSocket(
    content::RenderFrameHost* frame,
    content::ContentBrowserClient::WebSocketFactory factory,
    const GURL& url,
    const net::SiteForCookies& site_for_cookies,
    const std::optional<std::string>& user_agent,
    mojo::PendingRemote<network::mojom::WebSocketHandshakeClient>
        handshake_client);
void WillCreateWebTransport(
    int process_id,
    int frame_routing_id,
    const GURL& url,
    const url::Origin& initiator_origin,
    mojo::PendingRemote<network::mojom::WebTransportHandshakeClient>
        handshake_client,
    content::ContentBrowserClient::WillCreateWebTransportCallback callback);

content::AllowServiceWorkerResult AllowServiceWorker(
    const GURL& scope,
    const net::SiteForCookies& site_for_cookies,
    const std::optional<url::Origin>& top_frame_origin,
    const blink::StorageKey& storage_key,
    const GURL& script_url,
    content::BrowserContext* context);
bool MayDeleteServiceWorkerRegistration(
    const GURL& scope,
    content::BrowserContext* browser_context);
bool ShouldTryToUpdateServiceWorkerRegistration(
    const GURL& scope,
    content::BrowserContext* browser_context);

void ExposeInterfacesToRenderer(
    service_manager::BinderRegistry* registry,
    blink::AssociatedInterfaceRegistry* associated_registry,
    content::RenderProcessHost* render_process_host);
void RegisterBrowserInterfaceBindersForFrame(
    content::RenderFrameHost* render_frame_host,
    mojo::BinderMapWithContext<content::RenderFrameHost*>* map);
// There are no core extension service-worker BrowserInterfaceBroker interfaces
// in Chromium 150 on Linux. MV3 uses the associated binders below, not a fake
// ordinary ServiceWorkerHost interface. This forward intentionally adds none.
void RegisterBrowserInterfaceBindersForServiceWorker(
    content::BrowserContext* browser_context,
    const content::ServiceWorkerVersionBaseInfo& service_worker_version_info,
    mojo::BinderMapWithContext<const content::ServiceWorkerVersionBaseInfo&>* map);
void RegisterAssociatedInterfaceBindersForRenderFrameHost(
    content::RenderFrameHost& render_frame_host,
    blink::AssociatedInterfaceRegistry& associated_registry);
void RegisterAssociatedInterfaceBindersForServiceWorker(
    const content::ServiceWorkerVersionBaseInfo& service_worker_version_info,
    blink::AssociatedInterfaceRegistry& associated_registry);
void RegisterMojoBinderPoliciesForSameOriginPrerendering(
    content::MojoBinderPolicyMap& policy_map);

}  // namespace pen::extensions_content

#endif  // PEN_BROWSER_PEN_EXTENSIONS_CONTENT_H_
