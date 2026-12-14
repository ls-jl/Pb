// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// CameraStreamMirrorSource, BrowserClient::SetShaderCacheRoot, BrowserClient::ShaderCacheDirectory
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_browser_client.h"
#include "pen_browser/pen_internal_page.h"
#include "base/command_line.h"
#include "base/rand_util.h"
#include "content/public/browser/posix_file_descriptor_info.h"
#include "pen_browser/pen_process_resources.h"
#include "base/files/file_util.h"
#include "base/json/json_reader.h"
#include "pen_browser/pen_camera_orientation.h"
#include "pen_browser/pen_capture_audio_config.h"
#include "base/time/time.h"
#include <vector>
#include "components/embedder_support/user_agent_utils.h"
#include "content/public/browser/generated_code_cache_settings.h"
#include "pen_browser/pen-code-cache-policy.h"
#include "content/public/browser/browser_context.h"
#include "content/public/browser/devtools_manager_delegate.h"
#include "content/public/browser/histogram_fetcher.h"
#include "third_party/inspector_protocol/crdtp/dispatch.h"
#include "content/public/browser/web_contents.h"
#include "content/public/browser/browser_task_traits.h"
#include "content/public/browser/browser_thread.h"
#include "base/functional/bind.h"
#include "pen_browser/pen_capture_device_state.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/navigation_throttle.h"
#include "content/public/browser/navigation_throttle_registry.h"
#include "content/public/browser/navigation_handle.h"
#include "pen_browser/pen_browser_main_parts.h"
#include "pen_browser/pen_browser_context.h"
#include "pen_browser/pen_extensions_content.h"
#include "services/network/public/mojom/network_context.mojom.h"
#include "services/network/public/mojom/cookie_manager.mojom.h"
#include "third_party/blink/public/common/web_preferences/web_preferences.h"
#include "components/content_settings/core/common/content_settings.h"
#include "components/content_settings/core/common/content_settings_pattern.h"
#include "components/content_settings/core/common/content_settings_types.h"
#include "components/content_settings/core/common/content_settings.mojom.h"
#include "base/logging.h"
#include "ui/native_theme/native_theme.h"
#include "third_party/blink/public/common/user_agent/user_agent_metadata.h"
#include "url/gurl.h"
#include "url/origin.h"

namespace pen {
namespace {
std::string CameraStreamMirrorSource() {
  const auto source = base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII(
      "pen-camera-current-format");
  if (!CaptureCameraDevice(source)) return {};
  std::string raw;
  if (!base::ReadFileToStringWithMaxSize(
          base::FilePath("/etc/miniapp/resources/cfg.json"), &raw, 16384)) return {};
  const auto config = base::JSONReader::ReadDict(raw, base::JSON_PARSE_RFC);
  const auto* screen = config ? config->FindDict("screen") : nullptr;
  const auto* device = config ? config->FindDict("device") : nullptr;
  const auto* touch = device ? device->FindString("tp") : nullptr;
  if (!screen || !touch) return {};
  const char* profile = CameraStreamMirrorProfile({
      screen->FindInt("width"), screen->FindInt("height"), screen->FindInt("direction"),
      screen->FindInt("tp_direction"), screen->FindInt("tp_xoffset"),
      screen->FindInt("tp_yoffset"), *touch});
  if (!profile) return {};
  LOG(INFO) << "Pen camera orientation profile=" << profile
            << " stream_mirror_x=1 still_pixels=unchanged user_validation=pending";
  return source;
}

bool ShouldFetchGpuHistograms(bool diagnostics, crdtp::span<uint8_t> message) {
  if (!diagnostics) return false;
  crdtp::Dispatchable command(message, {}, {});
  return command.ok() && command.HasCallId() &&
      crdtp::SpanEquals(command.Method(), crdtp::SpanFrom("Browser.getHistograms"));
}
bool NavigationUrl(const GURL& url) {
  return url.is_valid() && (url.SchemeIsHTTPOrHTTPS() || url.SchemeIs("file") || url.SchemeIs("about"));
}
class NavigationPolicy final : public content::NavigationThrottle {
 public:
  explicit NavigationPolicy(content::NavigationThrottleRegistry& registry) : NavigationThrottle(registry) {}
  ThrottleCheckResult WillStartRequest() override { return Check(); }
  ThrottleCheckResult WillRedirectRequest() override { return Check(); }
  const char* GetNameForLogging() override { return "PenNavigationPolicy"; }
 private:
  ThrottleCheckResult Check() {
    auto* handle = navigation_handle();
    if (auto* internal=InternalPage::FromWebContents(handle->GetWebContents()))
      return internal->Navigate(*handle);
    if (handle->GetURL().SchemeIs(kInternalScheme)) return CANCEL_AND_IGNORE;
    if (handle->GetURL().SchemeIs("chrome-extension") &&
        extensions_content::IsEnabledExtensionURL(handle->GetWebContents()->GetBrowserContext(), handle->GetURL()))
      return PROCEED;
    if (!navigation_handle()->IsInPrimaryMainFrame() || NavigationUrl(navigation_handle()->GetURL())) return PROCEED;
    LOG(WARNING) << "Blocked navigation scheme=" << navigation_handle()->GetURL().scheme();
    return CANCEL_AND_IGNORE;
  }
};
class DebuggingDelegate final : public content::DevToolsManagerDelegate {
 public:
  explicit DebuggingDelegate(base::WeakPtr<BrowserMainParts> parts) : parts_(std::move(parts)) {}
  content::BrowserContext* GetDefaultBrowserContext() override {
    return parts_ ? parts_->GetContext() : nullptr;
  }
  void HandleCommand(content::DevToolsAgentHostClientChannel*, base::span<const uint8_t> message,
      NotHandledCallback forward) override {
    if (ShouldFetchGpuHistograms(base::CommandLine::ForCurrentProcess()->HasSwitch("pen-diagnostics"),
                                crdtp::SpanFrom(message))) {
        // Content's handler reads local StatisticsRecorder only. Import child
        // deltas first; forward is session-weak and the copied message is owned.
        content::FetchHistogramsAsynchronously(content::GetUIThreadTaskRunner({}),
            base::BindOnce([](NotHandledCallback callback, std::vector<uint8_t> request) {
              callback.Run(request);
            }, std::move(forward), std::vector<uint8_t>(message.begin(), message.end())), base::Seconds(1));
        return;
    }
    forward.Run(message);
  }
 private:
  base::WeakPtr<BrowserMainParts> parts_;
};
}
BrowserClient::BrowserClient() = default;
BrowserClient::~BrowserClient() = default;
content::MediaObserver* BrowserClient::GetMediaObserver() { return this; }
void BrowserClient::OnMediaRequestStateChanged(int process, int frame, int request,
    const GURL& origin, blink::mojom::MediaStreamType type, content::MediaRequestState state) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::IO);
  if (state != content::MEDIA_REQUEST_STATE_CLOSING && state != content::MEDIA_REQUEST_STATE_ERROR) return;
  const unsigned mask = type == blink::mojom::MediaStreamType::DEVICE_AUDIO_CAPTURE ? 1 :
      type == blink::mojom::MediaStreamType::DEVICE_VIDEO_CAPTURE ? 2 : 0;
  if (!mask) return;
  // ContentBrowserClient outlives BrowserMainParts and the IO thread. Only the
  // UI task touches main_parts_; late events see its invalidated weak pointer.
  content::GetUIThreadTaskRunner({})->PostTask(FROM_HERE, base::BindOnce(
      &BrowserClient::CaptureDeviceClosedOnUI, base::Unretained(this),
      CaptureRequestKey{process, frame, request}, mask, url::Origin::Create(origin)));
}
void BrowserClient::CaptureDeviceClosedOnUI(CaptureRequestKey request, unsigned mask, url::Origin origin) {
  DCHECK_CURRENTLY_ON(content::BrowserThread::UI);
  if (main_parts_) main_parts_->CaptureDeviceClosed(request, mask, origin);
}
std::unique_ptr<content::BrowserMainParts> BrowserClient::CreateBrowserMainParts(bool) {
  auto parts = std::make_unique<BrowserMainParts>(std::move(control_fd_),
      base::BindOnce(&BrowserClient::SetShaderCacheRoot, base::Unretained(this)));
  main_parts_ = parts->GetWeakPtr();
  return parts;
}
std::unique_ptr<content::DevToolsManagerDelegate> BrowserClient::CreateDevToolsManagerDelegate() {
  return std::make_unique<DebuggingDelegate>(main_parts_);
}
bool BrowserClient::IsHandledURL(const GURL& url) {
  return url.is_valid() && (url.SchemeIsHTTPOrHTTPS() || url.SchemeIs("about") ||
      url.SchemeIs("file") || url.SchemeIs("data") || url.SchemeIs("blob") ||
      url.SchemeIs("filesystem") || url.SchemeIs("ws") || url.SchemeIs("wss") ||
      url.SchemeIs("chrome-extension") || url.SchemeIs(kInternalScheme));
}
std::string BrowserClient::GetUserAgent() {
  auto custom = embedder_support::GetUserAgentFromCommandLine();
  return custom.value_or(embedder_support::GetUserAgent());
}
blink::UserAgentMetadata BrowserClient::GetUserAgentMetadata() {
  return embedder_support::GetUserAgentMetadata();
}
std::string BrowserClient::GetAcceptLangs(content::BrowserContext* context) {
  return AcceptLanguages(static_cast<BrowserContext*>(context)->preferences());
}
content::GeneratedCodeCacheSettings BrowserClient::GetGeneratedCodeCacheSettings(
    content::BrowserContext* context) {
  const auto* command = base::CommandLine::ForCurrentProcess();
  if (command->GetSwitchValueASCII("pen-generated-code-cache") != kGeneratedCodeCacheProfile ||
      !context || context->IsOffTheRecord() || !context->GetPath().IsAbsolute())
    return content::GeneratedCodeCacheSettings(false, 0, base::FilePath());
  // Content owns Code Cache and its partition subdirectories, origin/version
  // validation and eviction. Zero uses its standard disk-size heuristic.
  return content::GeneratedCodeCacheSettings(true, 0, context->GetPath());
}
void BrowserClient::SetShaderCacheRoot(base::FilePath root) {
  base::AutoLock lock(shader_cache_lock_);
  CHECK(!shader_cache_ready_);
  shader_cache_root_ = std::move(root);
  shader_cache_ready_ = true;
}
base::FilePath BrowserClient::ShaderCacheDirectory(ShaderCacheKind kind) {
  base::AutoLock lock(shader_cache_lock_);
  CHECK(shader_cache_ready_);
  const char* name = ShaderCacheName(kind);
  CHECK(name);
  return shader_cache_root_.empty() ? base::FilePath() : shader_cache_root_.AppendASCII(name);
}
base::FilePath BrowserClient::GetShaderDiskCacheDirectory() {
  return ShaderCacheDirectory(ShaderCacheKind::kShader);
}
base::FilePath BrowserClient::GetGrShaderDiskCacheDirectory() {
  return ShaderCacheDirectory(ShaderCacheKind::kGanesh);
}
base::FilePath BrowserClient::GetGraphiteDawnDiskCacheDirectory() {
  return ShaderCacheDirectory(ShaderCacheKind::kGraphiteDawn);
}
base::FilePath BrowserClient::GetGPUPersistentCacheDirectory() {
  return ShaderCacheDirectory(ShaderCacheKind::kPersistent);
}
void BrowserClient::GetAdditionalMappedFilesForChildProcess(const base::CommandLine& command,int,
    content::PosixFileDescriptorInfo* mappings) {
  if(command.HasSwitch("pen-process-uid"))
    mappings->Share(security::kEntropyDescriptor,base::GetUrandomFD());
}
void BrowserClient::AppendExtraCommandLineSwitches(base::CommandLine* command, int child) {
  extensions_content::AppendExtraCommandLineSwitches(command, child);
  const char* const switches[] = {"pen-runtime", "pen-process-uid", "pen-memory-policy",
      "pen-compiler-profile", "pen-deny-local-capture", "pen-capture-consent", "pen-mpp-output", "pen-mpp-encode", "pen-audio-mixer", "pen-audio-library", "lang"};
  command->CopySwitchesFrom(*base::CommandLine::ForCurrentProcess(), switches);
  const auto* browser = base::CommandLine::ForCurrentProcess();
  if (command->GetSwitchValueASCII("type") == "renderer" &&
      browser->HasSwitch("pen-runtime") &&
      browser->GetSwitchValueASCII("pen-keyboard-backend") != "system" &&
      !browser->HasSwitch("pen-allow-invisible-focus-scroll")) {
    command->AppendSwitch("pen-invisible-ime-no-scroll");
  }
  if (command->GetSwitchValueASCII("type") == "utility" &&
      command->GetSwitchValueASCII("utility-sub-type") == "video_capture.mojom.VideoCaptureService") {
    const char* const camera_switches[] = {"pen-camera-current-format"};
    command->CopySwitchesFrom(*base::CommandLine::ForCurrentProcess(), camera_switches);
    const auto mirror_source = CameraStreamMirrorSource();
    if (!mirror_source.empty())
      command->AppendSwitchASCII("pen-camera-stream-mirror-x", mirror_source);
  }
  if (command->GetSwitchValueASCII("type") == "gpu-process") {
    if (browser->HasSwitch("pen-diagnostics") &&
        (browser->HasSwitch("pen-webgl-sync-timing") || browser->HasSwitch("pen-webgl-sync-experiment"))) {
      const char* const timing_switches[] = {"pen-diagnostics", "pen-webgl-sync-timing", "pen-webgl-sync-experiment", "enable-angle-features"};
      command->CopySwitchesFrom(*browser, timing_switches);
    }
    const char* const gpu_switches[] = {"pen-direct-mpp", "pen-direct-mpp-encoder", "pen-mpp-cpu-cacheable", "pen-mpp-hevc"};
    command->CopySwitchesFrom(*base::CommandLine::ForCurrentProcess(), gpu_switches);
  }
}
void BrowserClient::ConfigureNetworkContextParams(content::BrowserContext* context,
    bool in_memory, const base::FilePath& partition, network::mojom::NetworkContextParams* params,
    cert_verifier::mojom::CertVerifierCreationParams*) {
  params->user_agent = GetUserAgent();
  params->accept_language = GetAcceptLangs(context);
  params->enable_zstd = true;
  static_cast<BrowserContext*>(context)->ConfigureProxy(params);
  const auto& preferences = static_cast<BrowserContext*>(context)->preferences();
  params->cookie_manager_params = network::mojom::CookieManagerParams::New();
  auto policy = Preference(preferences, "cookie_policy");
  params->cookie_manager_params->block_third_party_cookies = policy == "1";
  params->cookie_manager_params->content_settings[ContentSettingsType::COOKIES].emplace_back(
      ContentSettingsPattern::Wildcard(), ContentSettingsPattern::Wildcard(),
      base::Value(policy == "2" ? CONTENT_SETTING_BLOCK : CONTENT_SETTING_ALLOW),
      content_settings::mojom::ProviderType::kPrefProvider, context->IsOffTheRecord());
  if (!in_memory && !context->IsOffTheRecord()) {
    const auto directory = context->GetPath().Append(partition);
    params->file_paths = network::mojom::NetworkContextFilePaths::New();
    params->file_paths->data_directory = directory.AppendASCII("Network");
    params->file_paths->cookie_database_name = base::FilePath("Cookies");
    params->file_paths->http_cache_directory = directory.AppendASCII("Cache");
    params->http_cache_enabled = true;
    params->cookie_encryption_provider = static_cast<BrowserContext*>(context)->BindCookieCrypto();
  }
}
void BrowserClient::OverrideWebPreferences(content::WebContents* contents, content::SiteInstance&,
                                          blink::web_pref::WebPreferences* prefs) {
  const auto& settings = static_cast<BrowserContext*>(contents->GetBrowserContext())->preferences();
  prefs->javascript_enabled = PreferenceEnabled(settings, "javascript_enabled");
  if(auto* internal=InternalPage::FromWebContents(contents))prefs->javascript_enabled=internal->IsDino();
  prefs->force_dark_mode_enabled = false;
  prefs->preferred_color_scheme = ui::NativeTheme::GetInstanceForWeb()->preferred_color_scheme() == ui::NativeTheme::PreferredColorScheme::kDark ?
      blink::mojom::PreferredColorScheme::kDark : blink::mojom::PreferredColorScheme::kLight;
  auto font = Preference(settings, "default_font_size");
  prefs->default_font_size = font == "14" ? 14 : font == "20" ? 20 : 16;
  prefs->enable_scroll_animator = PreferenceEnabled(settings, "smooth_scrolling");
  prefs->autoplay_policy = PreferenceEnabled(settings, "autoplay_requires_gesture") ?
      blink::mojom::AutoplayPolicy::kUserGestureRequired : blink::mojom::AutoplayPolicy::kNoUserGestureRequired;
  const bool mobile = WebContentsSiteMode(contents) == SiteMode::kMobile;
  prefs->viewport_enabled = mobile;
  prefs->viewport_meta_enabled = mobile;
  prefs->viewport_style = mobile ? blink::mojom::ViewportStyle::kMobile : blink::mojom::ViewportStyle::kDefault;
  prefs->shrinks_viewport_contents_to_fit = mobile;
  prefs->default_minimum_page_scale_factor = mobile ? 0.25f : 1.f;
}
void BrowserClient::CreateThrottlesForNavigation(content::NavigationThrottleRegistry& registry) {
  extensions_content::CreateThrottlesForNavigation(registry);
  registry.AddThrottle(std::make_unique<NavigationPolicy>(registry));
}
bool BrowserClient::CanCreateWindow(content::RenderFrameHost* opener, const GURL&, const GURL&,
    const url::Origin&, content::mojom::WindowContainerType, const GURL& target,
    const content::Referrer&, const std::string&, WindowOpenDisposition,
    const blink::mojom::WindowFeatures&, bool gesture, bool opener_suppressed, bool* no_javascript_access) {
  if (InternalPage::FromWebContents(content::WebContents::FromRenderFrameHost(opener))) return false;
  const auto& preferences = static_cast<BrowserContext*>(opener->GetBrowserContext())->preferences();
  const bool allowed = (target.is_empty() || NavigationUrl(target)) &&
      (!PreferenceEnabled(preferences, "block_popups") || gesture);
  // Content alone decides origin isolation, COOP and noopener. The only live
  // opener exception is a user-activated blank window awaiting its first URL.
  *no_javascript_access = !(main_parts_ && main_parts_->ArmDeferredPopup(opener, target,
      allowed && gesture && opener->HasTransientUserActivation() && !opener_suppressed));
  return allowed;
}
}  // namespace pen
