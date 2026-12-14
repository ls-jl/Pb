// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// BrowserContext::ConfigureProxy, BrowserContext::ApplyNetworkPreferences
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_browser_context.h"
#include "pen_browser/pen_proxy_config.h"
#include "pen_browser/pen_downloads.h"
#include "pen_browser/pen_capture_permissions.h"
#include "base/files/file_util.h"
#include "base/functional/bind.h"
#include "base/functional/callback_helpers.h"
#include "base/rand_util.h"
#include "base/run_loop.h"
#include "pen_browser/pen_extensions_system.h"
#include "base/strings/string_number_conversions.h"
#include "pen_browser/pen_control.h"
#include "components/os_crypt/async/browser/os_crypt_async.h"
#include "components/os_crypt/async/browser/key_provider.h"
#include "components/os_crypt/async/common/algorithm.mojom.h"
#include "pen_browser/pen_cookie_key.h"
#include "pen_browser/pen_guest_directory.h"
#include "pen_browser/pen_profile_path.h"
#include "content/public/browser/zoom_level_delegate.h"
#include "content/public/browser/storage_partition.h"
#include "content/public/browser/web_contents.h"
#include "content/public/browser/web_contents_user_data.h"
#include "services/network/public/mojom/network_context.mojom.h"
#include "services/network/public/mojom/cookie_manager.mojom.h"
#include "components/content_settings/core/common/content_settings.h"
#include "components/content_settings/core/common/content_settings_pattern.h"
#include "components/content_settings/core/common/content_settings_types.h"
#include "components/content_settings/core/common/content_settings.mojom.h"

namespace pen {
namespace {
class ContentsSiteMode final : public content::WebContentsUserData<ContentsSiteMode> {
 public:
  SiteMode mode;

 private:
  friend class content::WebContentsUserData<ContentsSiteMode>;
  ContentsSiteMode(content::WebContents* contents, SiteMode value)
      : WebContentsUserData(*contents), mode(value) {}
  WEB_CONTENTS_USER_DATA_KEY_DECL();
};
WEB_CONTENTS_USER_DATA_KEY_IMPL(ContentsSiteMode);
}  // namespace

void SetWebContentsSiteMode(content::WebContents* contents, SiteMode mode) {
  if (auto* state = ContentsSiteMode::FromWebContents(contents))
    state->mode = mode;
  else
    ContentsSiteMode::CreateForWebContents(contents, mode);
}

SiteMode WebContentsSiteMode(content::WebContents* contents) {
  if (const auto* state = ContentsSiteMode::FromWebContents(contents))
    return state->mode;
  return ProfileSiteMode(
      static_cast<BrowserContext*>(contents->GetBrowserContext())->preferences());
}

namespace {
class ProfileKeyProvider final : public os_crypt_async::KeyProvider {
 public:
  explicit ProfileKeyProvider(const CookieKey& key) : key_(key) {}
  void GetKey(KeyCallback callback) override {
    std::move(callback).Run("pen", os_crypt_async::Encryptor::Key(
        key_, os_crypt_async::mojom::Algorithm::kAES256GCM));
  }
  bool UseForEncryption() override { return true; }
  bool IsCompatibleWithOsCryptSync() override { return false; }
 private:
  CookieKey key_;
};
}
std::unique_ptr<BrowserContext> BrowserContext::Create(base::FilePath path, bool guest, Preferences preferences) {
  const auto normalized = ProfileDirectory(path.value());
  if (!normalized) return nullptr;
  path = base::FilePath(*normalized);
  CookieKey generated, key;
  base::RandBytes(generated);
  std::unique_ptr<GuestDirectory> temporary;
  if (guest) {
    key = generated;
    temporary = GuestDirectory::Create();
    if (!temporary) return nullptr;
    path = base::FilePath(temporary->path());
  }
  else if (!PrepareCookieStoreDirectory(path.value()) ||
      !LoadOrCreateCookieKey(path.AppendASCII("CookieKey").value(), generated, &key)) return nullptr;
  auto context = std::unique_ptr<BrowserContext>(new BrowserContext(std::move(path), guest, std::move(preferences), key));
  context->guest_directory_ = std::move(temporary);
  return context;
}
BrowserContext::BrowserContext(base::FilePath path, bool guest, Preferences preferences, const CookieKey& key)
    : path_(std::move(path)), guest_(guest), preferences_(std::move(preferences)) {
  std::vector<std::pair<os_crypt_async::OSCryptAsync::Precedence,
                        std::unique_ptr<os_crypt_async::KeyProvider>>> providers;
  providers.emplace_back(1, std::make_unique<ProfileKeyProvider>(key));
  crypto_ = std::make_unique<os_crypt_async::OSCryptAsync>(std::move(providers));
  capture_permissions_ = std::make_unique<CapturePermissions>();
  proxy_config_ = std::make_shared<ProfileProxyConfig>(preferences_);
  downloads_=std::make_unique<Downloads>(this,path_,guest_);
}
BrowserContext::~BrowserContext() {
  downloads_->Shutdown();
  if (extensions_) extensions_->Shutdown();
  extensions_.reset();
  NotifyWillBeDestroyed();
  if (extension_context_services_) extension_context_services_->Shutdown();
  ShutdownStoragePartitions();
  extension_context_services_.reset();
  RetireGuestDirectory(std::move(guest_directory_));
}
bool BrowserContext::InitializeExtensions(std::string session, uint32_t generation,
    std::unique_ptr<extensions::ExtensionsRuntime> runtime) {
  if (extensions_ || !ControlSession(session) || !generation) return false;
  if (!runtime) {
    extension_context_services_ = std::make_unique<ExtensionContextServices>(this);
    base::RunLoop startup;
    bool initialized = false;
    extension_context_services_->Initialize(base::BindOnce(
        [](bool* result, base::OnceClosure quit, bool success) {
          *result = success; std::move(quit).Run();
        }, &initialized, startup.QuitClosure()));
    startup.Run();
    if (!initialized) { extension_context_services_.reset(); return false; }
    runtime = extension_context_services_->CreateRuntime();
    if (!runtime) return false;
  }
  extensions::Context scope;
  scope.session = std::move(session);
  scope.generation = generation;
  scope.context_nonce = base::HexEncodeLower(base::RandBytesAsVector(16));
  scope.guest = guest_;
  extensions_ = std::make_unique<extensions::ExtensionService>(std::move(scope), std::move(runtime));
  return true;
}
base::FilePath BrowserContext::GetPath() const { return path_; }
bool BrowserContext::IsOffTheRecord() { return guest_; }
std::unique_ptr<content::ZoomLevelDelegate> BrowserContext::CreateZoomLevelDelegate(const base::FilePath&) { return nullptr; }
content::DownloadManagerDelegate* BrowserContext::GetDownloadManagerDelegate() {
  downloads_->BindManager(GetDownloadManager());
  return downloads_.get();
}
content::BrowserPluginGuestManager* BrowserContext::GetGuestManager() { return nullptr; }
storage::SpecialStoragePolicy* BrowserContext::GetSpecialStoragePolicy() { return nullptr; }
content::PlatformNotificationService* BrowserContext::GetPlatformNotificationService() { return nullptr; }
content::PushMessagingService* BrowserContext::GetPushMessagingService() { return nullptr; }
content::StorageNotificationService* BrowserContext::GetStorageNotificationService() { return nullptr; }
content::SSLHostStateDelegate* BrowserContext::GetSSLHostStateDelegate() { return nullptr; }
content::PermissionControllerDelegate* BrowserContext::GetPermissionControllerDelegate() { return capture_permissions_.get(); }
content::ReduceAcceptLanguageControllerDelegate* BrowserContext::GetReduceAcceptLanguageControllerDelegate() { return nullptr; }
content::ClientHintsControllerDelegate* BrowserContext::GetClientHintsControllerDelegate() { return nullptr; }
content::BackgroundFetchDelegate* BrowserContext::GetBackgroundFetchDelegate() { return nullptr; }
content::BackgroundSyncController* BrowserContext::GetBackgroundSyncController() { return nullptr; }
content::BrowsingDataRemoverDelegate* BrowserContext::GetBrowsingDataRemoverDelegate() { return nullptr; }
mojo::PendingRemote<network::mojom::CookieEncryptionProvider> BrowserContext::BindCookieCrypto() {
  mojo::PendingRemote<network::mojom::CookieEncryptionProvider> remote;
  crypto_receivers_.Add(this, remote.InitWithNewPipeAndPassReceiver());
  return remote;
}
void BrowserContext::GetEncryptor(GetEncryptorCallback callback) {
  crypto_->GetInstance(base::BindOnce(
      [](GetEncryptorCallback done, scoped_refptr<os_crypt_async::Encryptor> encryptor) {
        CHECK(encryptor->IsEncryptionAvailable());
        std::move(done).Run(std::move(encryptor));
      }, std::move(callback)));
}
void BrowserContext::SetPreferences(Preferences preferences) {
  preferences_ = std::move(preferences);
  proxy_config_->SetPreferences(preferences_);
  ApplyNetworkPreferences();
}
void BrowserContext::ConfigureProxy(network::mojom::NetworkContextParams* params) {
  proxy_config_->Bind(params);
}
std::shared_ptr<net::ProxyConfigService> BrowserContext::proxy_config() const {
  return proxy_config_;
}
void BrowserContext::ApplyNetworkPreferences() {
  ForEachLoadedStoragePartition([&](content::StoragePartition* partition) {
    partition->GetNetworkContext()->SetAcceptLanguage(AcceptLanguages(preferences_));
    auto policy = Preference(preferences_, "cookie_policy");
    auto* manager = partition->GetCookieManagerForBrowserProcess();
    manager->BlockThirdPartyCookies(policy == "1");
    std::vector<ContentSettingPatternSource> rules;
    rules.emplace_back(ContentSettingsPattern::Wildcard(), ContentSettingsPattern::Wildcard(),
        base::Value(policy == "2" ? CONTENT_SETTING_BLOCK : CONTENT_SETTING_ALLOW),
        content_settings::mojom::ProviderType::kPrefProvider, guest_);
    manager->SetContentSettings(ContentSettingsType::COOKIES, std::move(rules), base::DoNothing());
  });
}
}  // namespace pen
