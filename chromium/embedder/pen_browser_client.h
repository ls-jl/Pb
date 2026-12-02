// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_CLIENT_H_
#define PEN_BROWSER_CLIENT_H_
#include "content/public/browser/content_browser_client.h"
#include "content/public/browser/media_observer.h"
#include "base/memory/weak_ptr.h"
#include "base/files/scoped_file.h"
#include "base/files/file_path.h"
#include "base/synchronization/lock.h"
#include "pen_shader_cache.h"

namespace pen {
class BrowserMainParts;
struct CaptureRequestKey;
class BrowserClient final : public content::ContentBrowserClient, public content::MediaObserver {
 public:
  void SetControlFd(base::ScopedFD fd) { control_fd_=std::move(fd); }
  BrowserClient();
  ~BrowserClient() override;
  std::unique_ptr<content::BrowserMainParts> CreateBrowserMainParts(bool) override;
  std::unique_ptr<content::DevToolsManagerDelegate> CreateDevToolsManagerDelegate() override;
  content::MediaObserver* GetMediaObserver() override;
  void OnAudioCaptureDevicesChanged() override {}
  void OnVideoCaptureDevicesChanged() override {}
  void OnCreatingAudioStream(int, int) override {}
  void OnSetCapturingLinkSecured(int, int, int, blink::mojom::MediaStreamType, bool) override {}
  void OnMediaRequestStateChanged(int, int, int, const GURL&, blink::mojom::MediaStreamType,
      content::MediaRequestState) override;
  bool IsHandledURL(const GURL&) override;
  std::string GetUserAgent() override;
  blink::UserAgentMetadata GetUserAgentMetadata() override;
  std::string GetAcceptLangs(content::BrowserContext*) override;
  content::GeneratedCodeCacheSettings GetGeneratedCodeCacheSettings(content::BrowserContext*) override;
  base::FilePath GetShaderDiskCacheDirectory() override;
  base::FilePath GetGrShaderDiskCacheDirectory() override;
  base::FilePath GetGraphiteDawnDiskCacheDirectory() override;
  base::FilePath GetGPUPersistentCacheDirectory() override;
  void AppendExtraCommandLineSwitches(base::CommandLine*, int) override;
  void GetAdditionalMappedFilesForChildProcess(const base::CommandLine&,int,
      content::PosixFileDescriptorInfo*) override;
  void OverrideWebPreferences(content::WebContents*, content::SiteInstance&,
      blink::web_pref::WebPreferences*) override;
  void CreateThrottlesForNavigation(content::NavigationThrottleRegistry&) override;
  bool CanCreateWindow(content::RenderFrameHost*, const GURL&, const GURL&, const url::Origin&,
      content::mojom::WindowContainerType, const GURL&, const content::Referrer&,
      const std::string&, WindowOpenDisposition, const blink::mojom::WindowFeatures&,
      bool, bool, bool*) override;
  void ConfigureNetworkContextParams(content::BrowserContext*, bool,
      const base::FilePath&, network::mojom::NetworkContextParams*,
      cert_verifier::mojom::CertVerifierCreationParams*) override;
  void SiteInstanceGotProcessAndSite(content::SiteInstance*) override;
  bool ShouldUseProcessPerSite(content::BrowserContext*, const GURL&) override;
  bool ShouldUseSpareRenderProcessHost(content::BrowserContext*, const GURL&,
      std::optional<SpareProcessRefusedByEmbedderReason>&) override;
  bool DoesSiteRequireDedicatedProcess(content::BrowserContext*, const GURL&) override;
  bool ShouldAllowCrossProcessSandboxedFrameForPrecursor(content::BrowserContext*, const GURL&, const GURL&) override;
  bool IsSuitableHost(content::RenderProcessHost*, const GURL&) override;
  bool CanCommitURL(content::RenderProcessHost*, const GURL&) override;
  bool ShouldSwapBrowsingInstancesForNavigation(content::SiteInstance*, const GURL&, const GURL&) override;
  mojo::PendingRemote<network::mojom::URLLoaderFactory> CreateNonNetworkNavigationURLLoaderFactory(
      const std::string&, content::FrameTreeNodeId) override;
  void RegisterNonNetworkWorkerMainResourceURLLoaderFactories(content::BrowserContext*,
      const std::optional<url::Origin>&, network::mojom::RequestDestination, NonNetworkURLLoaderFactoryMap*) override;
  void RegisterNonNetworkServiceWorkerUpdateURLLoaderFactories(content::BrowserContext*, NonNetworkURLLoaderFactoryMap*) override;
  void RegisterNonNetworkSubresourceURLLoaderFactories(int, int,
      const std::optional<url::Origin>&, NonNetworkURLLoaderFactoryMap*) override;
  void OverrideURLLoaderFactoryParams(content::BrowserContext*, const url::Origin&, bool, bool,
      network::mojom::URLLoaderFactoryParams*) override;
  void WillCreateURLLoaderFactory(content::BrowserContext*, content::RenderFrameHost*, int,
      URLLoaderFactoryType, const url::Origin&, const net::IsolationInfo&,
      std::optional<int64_t>, ukm::SourceIdObj, network::URLLoaderFactoryBuilder&,
      mojo::PendingRemote<network::mojom::TrustedURLLoaderHeaderClient>*, bool*, bool*,
      network::mojom::URLLoaderFactoryOverridePtr*,
      scoped_refptr<base::SequencedTaskRunner>) override;
  bool HasWebRequestAPIProxy(content::BrowserContext*) override;
  bool WillInterceptWebSocket(content::RenderFrameHost*) override;
  void CreateWebSocket(content::RenderFrameHost*, WebSocketFactory, const GURL&,
      const net::SiteForCookies&, const std::optional<std::string>&,
      mojo::PendingRemote<network::mojom::WebSocketHandshakeClient>) override;
  void WillCreateWebTransport(int, int, const GURL&, const url::Origin&,
      mojo::PendingRemote<network::mojom::WebTransportHandshakeClient>,
      WillCreateWebTransportCallback) override;
  content::AllowServiceWorkerResult AllowServiceWorker(const GURL&, const net::SiteForCookies&,
      const std::optional<url::Origin>&, const blink::StorageKey&, const GURL&, content::BrowserContext*) override;
  bool MayDeleteServiceWorkerRegistration(const GURL&, content::BrowserContext*) override;
  bool ShouldTryToUpdateServiceWorkerRegistration(const GURL&, content::BrowserContext*) override;
  bool ShouldServiceWorkerInheritPolicyContainerFromCreator(const GURL&) override;
  network::mojom::IPAddressSpace DetermineAddressSpaceFromURL(const GURL&) override;
  void ExposeInterfacesToRenderer(service_manager::BinderRegistry*, blink::AssociatedInterfaceRegistry*,
      content::RenderProcessHost*) override;
  void RegisterBrowserInterfaceBindersForFrame(content::RenderFrameHost*,
      mojo::BinderMapWithContext<content::RenderFrameHost*>*) override;
  void RegisterBrowserInterfaceBindersForServiceWorker(content::BrowserContext*,
      const content::ServiceWorkerVersionBaseInfo&,
      mojo::BinderMapWithContext<const content::ServiceWorkerVersionBaseInfo&>*) override;
  void RegisterAssociatedInterfaceBindersForRenderFrameHost(content::RenderFrameHost&,
      blink::AssociatedInterfaceRegistry&) override;
  void RegisterAssociatedInterfaceBindersForServiceWorker(const content::ServiceWorkerVersionBaseInfo&,
      blink::AssociatedInterfaceRegistry&) override;
  void RegisterMojoBinderPoliciesForSameOriginPrerendering(content::MojoBinderPolicyMap&) override;
 private:
  void SetShaderCacheRoot(base::FilePath);
  base::FilePath ShaderCacheDirectory(ShaderCacheKind);
  void CaptureDeviceClosedOnUI(CaptureRequestKey, unsigned, url::Origin);
  base::Lock shader_cache_lock_;
  base::FilePath shader_cache_root_ GUARDED_BY(shader_cache_lock_);
  bool shader_cache_ready_ GUARDED_BY(shader_cache_lock_) = false;
  base::ScopedFD control_fd_;
  base::WeakPtr<BrowserMainParts> main_parts_;
};
}  // namespace pen
#endif
