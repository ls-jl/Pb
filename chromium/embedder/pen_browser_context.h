// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_CONTEXT_H_
#define PEN_BROWSER_CONTEXT_H_
#include "base/files/file_path.h"
#include "pen_browser/pen_preferences.h"
#include "pen_browser/pen_cookie_key.h"
#include "pen_browser/pen_extensions.h"
#include "pen_browser/pen_keyboard_clipboard.h"
#include "content/public/browser/browser_context.h"
#include "services/network/public/mojom/cookie_encryption_provider.mojom.h"
#include "mojo/public/cpp/bindings/receiver_set.h"

namespace os_crypt_async { class OSCryptAsync; }
namespace content { class WebContents; }
namespace net { class ProxyConfigService; }
namespace network::mojom { class NetworkContextParams; }

namespace pen {
void SetWebContentsSiteMode(content::WebContents*, SiteMode);
SiteMode WebContentsSiteMode(content::WebContents*);
class CapturePermissions;
class ExtensionContextServices;
class GuestDirectory;
class Downloads;
class ProfileProxyConfig;
class BrowserContext final : public content::BrowserContext,
                             public network::mojom::CookieEncryptionProvider {
 public:
  static std::unique_ptr<BrowserContext> Create(base::FilePath path, bool guest, Preferences preferences = {});
  ~BrowserContext() override;
  base::FilePath GetPath() const override;
  bool IsOffTheRecord() override;
  std::unique_ptr<content::ZoomLevelDelegate> CreateZoomLevelDelegate(const base::FilePath&) override;
  content::DownloadManagerDelegate* GetDownloadManagerDelegate() override;
  content::BrowserPluginGuestManager* GetGuestManager() override;
  storage::SpecialStoragePolicy* GetSpecialStoragePolicy() override;
  content::PlatformNotificationService* GetPlatformNotificationService() override;
  content::PushMessagingService* GetPushMessagingService() override;
  content::StorageNotificationService* GetStorageNotificationService() override;
  content::SSLHostStateDelegate* GetSSLHostStateDelegate() override;
  content::PermissionControllerDelegate* GetPermissionControllerDelegate() override;
  content::ReduceAcceptLanguageControllerDelegate* GetReduceAcceptLanguageControllerDelegate() override;
  content::ClientHintsControllerDelegate* GetClientHintsControllerDelegate() override;
  content::BackgroundFetchDelegate* GetBackgroundFetchDelegate() override;
  content::BackgroundSyncController* GetBackgroundSyncController() override;
  content::BrowsingDataRemoverDelegate* GetBrowsingDataRemoverDelegate() override;
  mojo::PendingRemote<network::mojom::CookieEncryptionProvider> BindCookieCrypto();
  void GetEncryptor(GetEncryptorCallback) override;
  const Preferences& preferences() const { return preferences_; }
  void SetPreferences(Preferences preferences);
  void ApplyNetworkPreferences();
  void ConfigureProxy(network::mojom::NetworkContextParams*);
  std::shared_ptr<net::ProxyConfigService> proxy_config() const;
  // Trusted browser-process API. No renderer/DOM/JSAPI management binding.
  bool InitializeExtensions(std::string session, uint32_t generation,
      std::unique_ptr<extensions::ExtensionsRuntime> runtime = nullptr);
  extensions::ExtensionService* extensions() { return extensions_.get(); }
  CapturePermissions& capture_permissions() { return *capture_permissions_; }
  // Memory-only clipboard survives logical tab/WebContents replacement, not
  // Profile/Guest context destruction. Secret fields never populate it.
  KeyboardClipboard& keyboard_clipboard() { return keyboard_clipboard_; }
  Downloads* downloads() { return downloads_.get(); }
 private:
  BrowserContext(base::FilePath path, bool guest, Preferences preferences, const CookieKey& key);
  std::unique_ptr<GuestDirectory> guest_directory_;
  std::shared_ptr<ProfileProxyConfig> proxy_config_;
  std::unique_ptr<Downloads> downloads_;
  base::FilePath path_;
  bool guest_;
  Preferences preferences_;
  KeyboardClipboard keyboard_clipboard_;
  std::unique_ptr<os_crypt_async::OSCryptAsync> crypto_;
  std::unique_ptr<CapturePermissions> capture_permissions_;
  std::unique_ptr<extensions::ExtensionService> extensions_;
  std::unique_ptr<ExtensionContextServices> extension_context_services_;
  mojo::ReceiverSet<network::mojom::CookieEncryptionProvider> crypto_receivers_;
};
}  // namespace pen
#endif
