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
  base::FilePath GetShaderDiskCacheDirectory() override;
  base::FilePath GetGrShaderDiskCacheDirectory() override;
  base::FilePath GetGraphiteDawnDiskCacheDirectory() override;
  base::FilePath GetGPUPersistentCacheDirectory() override;
  void AppendExtraCommandLineSwitches(base::CommandLine*, int) override;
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
