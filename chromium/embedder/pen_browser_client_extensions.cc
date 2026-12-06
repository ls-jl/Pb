// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_browser/pen_browser_client.h"
#include "pen_browser/pen_badging.h"
#include "base/functional/bind.h"
#include "mojo/public/cpp/bindings/binder_map.h"
#include "pen_browser/pen_internal_page.h"
#include "pen_browser/pen_extensions_content.h"
#include "content/public/browser/allow_service_worker_result.h"
#include "content/public/browser/render_frame_host.h"
#include "third_party/blink/public/common/associated_interfaces/associated_interface_registry.h"
#include "extensions/common/constants.h"
#include "services/network/public/mojom/ip_address_space.mojom.h"
#include "services/network/public/mojom/url_loader_factory.mojom.h"
#include "services/network/public/mojom/websocket.mojom.h"
#include "services/network/public/mojom/web_transport.mojom.h"

namespace pen {
network::mojom::IPAddressSpace BrowserClient::DetermineAddressSpaceFromURL(
    const GURL& url) {
  // Extension resources are browser-owned, not responses from a public server.
  // Match Chrome's classification without exempting HTTP(S) or changing their
  // CORS, address-space, host-permission or certificate checks.
  if (url.SchemeIs(::extensions::kExtensionScheme))
    return network::mojom::IPAddressSpace::kLoopback;
  return content::ContentBrowserClient::DetermineAddressSpaceFromURL(url);
}
bool BrowserClient::ShouldServiceWorkerInheritPolicyContainerFromCreator(
    const GURL& url) {
  // Match Chromium's extension worker path. The browser-authorized registration
  // has a secure policy container; a non-network script response must not
  // replace it with empty default (insecure) response policies.
  return url.SchemeIsLocal() || url.SchemeIs(::extensions::kExtensionScheme);
}
void BrowserClient::SiteInstanceGotProcessAndSite(content::SiteInstance* instance) {
  extensions_content::SiteInstanceGotProcessAndSite(instance);
}
bool BrowserClient::ShouldUseProcessPerSite(content::BrowserContext* context, const GURL& url) {
  return extensions_content::ShouldUseProcessPerSite(context, url);
}
bool BrowserClient::ShouldUseSpareRenderProcessHost(content::BrowserContext* context, const GURL& url,
    std::optional<SpareProcessRefusedByEmbedderReason>& reason) {
  return extensions_content::ShouldUseSpareRenderProcessHost(context, url, reason);
}
bool BrowserClient::DoesSiteRequireDedicatedProcess(content::BrowserContext* context, const GURL& url) {
  return extensions_content::DoesSiteRequireDedicatedProcess(context, url);
}
bool BrowserClient::ShouldAllowCrossProcessSandboxedFrameForPrecursor(content::BrowserContext* context,
    const GURL& precursor, const GURL& url) {
  return extensions_content::ShouldAllowCrossProcessSandboxedFrameForPrecursor(context, precursor, url);
}
bool BrowserClient::IsSuitableHost(content::RenderProcessHost* process, const GURL& url) {
  return extensions_content::IsSuitableHost(process, url);
}
bool BrowserClient::CanCommitURL(content::RenderProcessHost* process, const GURL& url) {
  return extensions_content::CanCommitURL(process, url);
}
bool BrowserClient::ShouldSwapBrowsingInstancesForNavigation(content::SiteInstance* instance,
    const GURL& current, const GURL& destination) {
  return extensions_content::ShouldSwapBrowsingInstancesForNavigation(instance, current, destination);
}
mojo::PendingRemote<network::mojom::URLLoaderFactory> BrowserClient::CreateNonNetworkNavigationURLLoaderFactory(
    const std::string& scheme, content::FrameTreeNodeId node) {
  if (scheme==kInternalScheme) return InternalPage::Factory(node);
  return extensions_content::CreateNonNetworkNavigationURLLoaderFactory(scheme, node);
}
void BrowserClient::RegisterNonNetworkWorkerMainResourceURLLoaderFactories(content::BrowserContext* context,
    const std::optional<url::Origin>& initiator, network::mojom::RequestDestination destination,
    NonNetworkURLLoaderFactoryMap* factories) {
  extensions_content::RegisterNonNetworkWorkerMainResourceURLLoaderFactories(context, initiator, destination, factories);
}
void BrowserClient::RegisterNonNetworkServiceWorkerUpdateURLLoaderFactories(content::BrowserContext* context,
    NonNetworkURLLoaderFactoryMap* factories) {
  extensions_content::RegisterNonNetworkServiceWorkerUpdateURLLoaderFactories(context, factories);
}
void BrowserClient::RegisterNonNetworkSubresourceURLLoaderFactories(int process, int frame,
    const std::optional<url::Origin>& initiator, NonNetworkURLLoaderFactoryMap* factories) {
  extensions_content::RegisterNonNetworkSubresourceURLLoaderFactories(process, frame, initiator, factories);
  if(auto* host=content::RenderFrameHost::FromID(process,frame)) {
    auto factory=InternalPage::Factory(host->GetFrameTreeNodeId(),true,host->GetGlobalId());
    if(factory)factories->emplace(kInternalScheme,std::move(factory));
  }
}
void BrowserClient::OverrideURLLoaderFactoryParams(content::BrowserContext* context, const url::Origin& origin,
    bool isolated, bool worker, network::mojom::URLLoaderFactoryParams* params) {
  extensions_content::OverrideURLLoaderFactoryParams(context, origin, isolated, worker, params);
}
void BrowserClient::WillCreateURLLoaderFactory(content::BrowserContext* context,
    content::RenderFrameHost* frame, int process, URLLoaderFactoryType type,
    const url::Origin& initiator, const net::IsolationInfo& isolation,
    std::optional<int64_t> navigation, ukm::SourceIdObj source,
    network::URLLoaderFactoryBuilder& builder,
    mojo::PendingRemote<network::mojom::TrustedURLLoaderHeaderClient>* header,
    bool* bypass, bool* disable_dns,
    network::mojom::URLLoaderFactoryOverridePtr* override_factory,
    scoped_refptr<base::SequencedTaskRunner> response_runner) {
  extensions_content::WillCreateURLLoaderFactory(context, frame, process, type,
      initiator, isolation, navigation, source, builder, header, bypass,
      disable_dns, override_factory, std::move(response_runner));
}
bool BrowserClient::HasWebRequestAPIProxy(content::BrowserContext* context) {
  return extensions_content::HasWebRequestAPIProxy(context);
}
bool BrowserClient::WillInterceptWebSocket(content::RenderFrameHost* frame) {
  return extensions_content::WillInterceptWebSocket(frame);
}
void BrowserClient::CreateWebSocket(content::RenderFrameHost* frame,
    WebSocketFactory factory, const GURL& url, const net::SiteForCookies& cookies,
    const std::optional<std::string>& agent,
    mojo::PendingRemote<network::mojom::WebSocketHandshakeClient> handshake) {
  extensions_content::CreateWebSocket(frame, std::move(factory), url, cookies,
      agent, std::move(handshake));
}
void BrowserClient::WillCreateWebTransport(int process, int routing, const GURL& url,
    const url::Origin& origin,
    mojo::PendingRemote<network::mojom::WebTransportHandshakeClient> handshake,
    WillCreateWebTransportCallback callback) {
  extensions_content::WillCreateWebTransport(process, routing, url, origin,
      std::move(handshake), std::move(callback));
}
content::AllowServiceWorkerResult BrowserClient::AllowServiceWorker(const GURL& scope,
    const net::SiteForCookies& cookies, const std::optional<url::Origin>& origin,
    const blink::StorageKey& key, const GURL& script, content::BrowserContext* context) {
  return extensions_content::AllowServiceWorker(scope, cookies, origin, key, script, context);
}
bool BrowserClient::MayDeleteServiceWorkerRegistration(const GURL& scope, content::BrowserContext* context) {
  return extensions_content::MayDeleteServiceWorkerRegistration(scope, context);
}
bool BrowserClient::ShouldTryToUpdateServiceWorkerRegistration(const GURL& scope, content::BrowserContext* context) {
  return extensions_content::ShouldTryToUpdateServiceWorkerRegistration(scope, context);
}
void BrowserClient::ExposeInterfacesToRenderer(service_manager::BinderRegistry* registry,
    blink::AssociatedInterfaceRegistry* associated, content::RenderProcessHost* process) {
  extensions_content::ExposeInterfacesToRenderer(registry, associated, process);
}
void BrowserClient::RegisterBrowserInterfaceBindersForFrame(content::RenderFrameHost* frame,
    mojo::BinderMapWithContext<content::RenderFrameHost*>* map) {
  extensions_content::RegisterBrowserInterfaceBindersForFrame(frame, map);
  map->Add<blink::mojom::BadgeService>(base::BindRepeating(&BindFrameBadgeService));
}
void BrowserClient::RegisterBrowserInterfaceBindersForServiceWorker(content::BrowserContext* context,
    const content::ServiceWorkerVersionBaseInfo& info,
    mojo::BinderMapWithContext<const content::ServiceWorkerVersionBaseInfo&>* map) {
  extensions_content::RegisterBrowserInterfaceBindersForServiceWorker(context, info, map);
  map->Add<blink::mojom::BadgeService>(base::BindRepeating(&BindWorkerBadgeService));
}
void BrowserClient::RegisterAssociatedInterfaceBindersForRenderFrameHost(content::RenderFrameHost& frame,
    blink::AssociatedInterfaceRegistry& registry) {
  extensions_content::RegisterAssociatedInterfaceBindersForRenderFrameHost(frame, registry);
  registry.AddInterface<mojom::InternalPageHost>(base::BindRepeating(
      [](content::GlobalRenderFrameHostId id,
         mojo::PendingAssociatedReceiver<mojom::InternalPageHost> receiver) {
        InternalPage::BindHost(std::move(receiver),content::RenderFrameHost::FromID(id));
      },frame.GetGlobalId()));
}
void BrowserClient::RegisterAssociatedInterfaceBindersForServiceWorker(const content::ServiceWorkerVersionBaseInfo& info,
    blink::AssociatedInterfaceRegistry& registry) {
  extensions_content::RegisterAssociatedInterfaceBindersForServiceWorker(info, registry);
}
void BrowserClient::RegisterMojoBinderPoliciesForSameOriginPrerendering(content::MojoBinderPolicyMap& map) {
  extensions_content::RegisterMojoBinderPoliciesForSameOriginPrerendering(map);
}
}  // namespace pen
