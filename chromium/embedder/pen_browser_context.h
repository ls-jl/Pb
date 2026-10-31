// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#ifndef PEN_BROWSER_CONTEXT_H_
#define PEN_BROWSER_CONTEXT_H_
#include "base/files/file_path.h"
#include "pen_browser/pen_preferences.h"
#include "pen_browser/pen_cookie_key.h"
#include "content/public/browser/browser_context.h"
#include "services/network/public/mojom/cookie_encryption_provider.mojom.h"
#include "mojo/public/cpp/bindings/receiver_set.h"

namespace os_crypt_async { class OSCryptAsync; }

namespace pen {
class CapturePermissions;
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
  CapturePermissions& capture_permissions() { return *capture_permissions_; }
 private:
  BrowserContext(base::FilePath path, bool guest, Preferences preferences, const CookieKey& key);
  base::FilePath path_;
  bool guest_;
  Preferences preferences_;
  std::unique_ptr<os_crypt_async::OSCryptAsync> crypto_;
  std::unique_ptr<CapturePermissions> capture_permissions_;
  mojo::ReceiverSet<network::mojom::CookieEncryptionProvider> crypto_receivers_;
};
}  // namespace pen
#endif
