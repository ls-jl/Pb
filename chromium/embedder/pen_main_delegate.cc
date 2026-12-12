// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_browser/pen_main_delegate.h"
#include "pen_browser/pen-process-identity.h"
#include "pen_browser/pen_process_resources.h"
#include "base/rand_util.h"
#include "base/posix/pen_urandom_fd.h"
#include "pen_browser/pen_keyboard_grapheme.h"
#include "base/i18n/break_iterator.h"
#include "base/command_line.h"
#include "base/files/file_path.h"
#include "base/logging.h"
#include "pen_browser/pen_control.h"
#include "pen_browser/pen_capture_audio_config.h"
#include "pen_browser/pen-webgl-sync-policy.h"
#include "pen_browser/pen-code-cache-policy.h"
#include "base/strings/string_number_conversions.h"
#include <fcntl.h>
#include <cstdlib>
#include <limits>
#include <sys/stat.h>
#include <unistd.h>
#include "base/logging/logging_settings.h"
#include "base/path_service.h"
#include "components/web_cache/renderer/web_cache_impl.h"
#include "components/pen_memory/runtime_policy.h"
#include "components/memory_system/initializer.h"
#include "components/web_cache/public/mojom/web_cache.mojom.h"
#include "content/public/common/content_client.h"
#include "content/public/common/content_switches.h"
#include "content/public/renderer/content_renderer_client.h"
#include "content/public/utility/content_utility_client.h"
#include "pen_browser/pen_browser_client.h"
#include "pen_browser/pen_extensions_clients.h"
#include "pen_browser/pen_extensions_browser_client.h"
#include "pen_browser/pen_internal_page.h"
#include "pen_browser/pen_dino.h"
#include "net/base/net_errors.h"
#include "third_party/blink/public/platform/web_url_error.h"
#include "pen_browser/pen_centered_ime.mojom.h"
#include "content/public/renderer/render_frame.h"
#include "content/public/renderer/render_frame_observer.h"
#include "mojo/public/cpp/bindings/associated_receiver_set.h"
#include "mojo/public/cpp/bindings/associated_remote.h"
#include "base/timer/timer.h"
#include "third_party/blink/public/common/associated_interfaces/associated_interface_provider.h"
#include "third_party/blink/public/common/associated_interfaces/associated_interface_registry.h"
#include "third_party/blink/public/platform/web_common.h"
#include "third_party/blink/public/platform/web_text_input_info.h"
#include "third_party/blink/public/web/web_document.h"
#include "third_party/blink/public/web/web_element.h"
#include "third_party/blink/public/web/web_pen_internal_page.h"
#include "third_party/blink/public/web/web_frame_widget.h"
#include "third_party/blink/public/web/web_input_method_controller.h"
#include "third_party/blink/public/web/web_local_frame.h"
#include "third_party/blink/public/web/web_view.h"
#include "mojo/public/cpp/bindings/binder_map.h"
#include "base/task/single_thread_task_runner.h"
#include "third_party/blink/public/platform/web_runtime_features.h"
#include "ui/base/l10n/l10n_util.h"
#include "ui/base/resource/resource_bundle.h"

namespace blink {
BLINK_EXPORT void CenterPenFocusedEditable(WebLocalFrame*,int32_t,int32_t);
BLINK_EXPORT void SetPenDocumentScrollMargins(WebLocalFrame*,int32_t,int32_t);
}

namespace pen {
namespace {
class CenteredImeFrame final : public content::RenderFrameObserver, public mojom::CenteredIme {
 public:
  explicit CenteredImeFrame(content::RenderFrame* frame):content::RenderFrameObserver(frame) {
    frame->GetAssociatedInterfaceRegistry()->AddInterface<mojom::CenteredIme>(
        base::BindRepeating(&CenteredImeFrame::Bind,weak_.GetWeakPtr()));
  }
  void OnDestruct() override { delete this; }
  void Center(int32_t node,int32_t top) override {
    blink::CenterPenFocusedEditable(render_frame()->GetWebFrame(),node,top);
  }
  void SetScrollMargins(int32_t top,int32_t bottom) override {
    blink::SetPenDocumentScrollMargins(render_frame()->GetWebFrame(),top,bottom);
  }
  void UpdateInternalPage(const std::string& route,const std::string& owner,const std::string& title,
                          std::vector<mojom::InternalRowPtr> rows,bool dark,int32_t top,int32_t side,
                          float scale,const std::string& layout) override {
    auto* frame=render_frame()->GetWebFrame();
    if (!frame || frame->Parent() || owner.empty() || rows.size()>4096 || title.size()>65536 ||
        !(scale>=.5f && scale<=3.f) || (layout!="single" && layout!="wide" && layout!="compact")) return;
    auto doc=frame->GetDocument();
    const GURL url(doc.Url());
    if (!url.SchemeIs(kInternalScheme) || url.spec()!=route) return;
    if(url==GURL(kDinoUrl)) {
      auto body=doc.QuerySelector("body");
      if(body.IsNull() || body.GetAttribute("data-pen-owner").Utf8()!=owner || top<0 || top>4096 || side<0 || side>256)return;
      body.SetAttribute("style",blink::WebString::FromUtf8("--pb-top:"+base::NumberToString(top)+
          "px;--pb-side:"+base::NumberToString(side)+"px"));
      return;
    }
    auto main=doc.QuerySelector("main");
    if (main.IsNull() || main.GetAttribute("data-pen-owner").Utf8()!=owner) return;
    std::vector<blink::WebPenInternalRow> model;
    for (const auto& row:rows)
      model.push_back({blink::WebString::FromUtf8(row->id),blink::WebString::FromUtf8(row->label),
          blink::WebString::FromUtf8(row->href),row->command,row->enabled,row->danger,
          blink::WebString::FromUtf8(row->image),row->gallery,row->rotation_demo,row->rotation_landscape,
          blink::WebString::FromUtf8(row->kind),blink::WebString::FromUtf8(row->detail),
          blink::WebString::FromUtf8(row->value),row->checked,blink::WebString::FromUtf8(row->edge),row->index,
          row->column_break});
    if (!blink::PresentPenInternalPage(main,blink::WebString::FromUtf8(owner),
        blink::WebString::FromUtf8(title),model,dark,top,side,scale,blink::WebString::FromUtf8(layout))) return;
    // Only a validated internal main document can opt into scroll reporting.
    visible_rows_enabled_=true;
    ScheduleVisibleRows();
  }
  // Long internal lists are windowed by the browser; tell it which indexed
  // rows are on screen, coalesced while a scroll is in progress.
  void DidChangeScrollOffset() override {
    if (visible_rows_enabled_) ScheduleVisibleRows();
  }
  void DeleteEmoji(int32_t node, int64_t focus_time) override {
    auto* frame=render_frame()->GetWebFrame();
    if (!frame || node<=0 || focus_time<=0 || !frame->View() || frame->View()->FocusedFrame()!=frame)
      return;
    auto* widget=frame->LocalRoot()->FrameWidget();
    auto* ime=frame->GetInputMethodController();
    if (!widget || !ime || !widget->HasFocus() || widget->GetActiveWebInputMethodController()!=ime)
      return;
    const auto alive=weak_.GetWeakPtr();
    const auto info=ime->TextInputInfo();
    if (!alive || render_frame()->GetWebFrame()!=frame || !frame->View() ||
        frame->View()->FocusedFrame()!=frame) return;
    const auto field=frame->GetDocument().FocusedElement();
    if (field.IsNull() || field.GetDomNodeId()!=node || !field.IsEditable() ||
        info.node_id!=node || info.pen_focus_time_us!=focus_time ||
        info.type==blink::kWebTextInputTypeNone || info.type==blink::kWebTextInputTypePassword ||
        info.type==blink::kWebTextInputTypeNumber || info.type==blink::kWebTextInputTypeTelephone ||
        info.input_mode==blink::kWebTextInputModeNumeric || info.input_mode==blink::kWebTextInputModeDecimal ||
        info.input_mode==blink::kWebTextInputModeTel || info.composition_start>=0 ||
        (info.flags & (blink::kWebTextInputFlagHasBeenPasswordField |
                       blink::kWebTextInputFlagHasBeenCustomPassword | blink::kWebTextInputFlagPenOneTimeCode)) ||
        info.selection_start<0 || info.selection_end<0 ||
        info.value.length()>static_cast<size_t>(std::numeric_limits<int>::max())) return;
    const auto edit=PlanEmojiBackspace<base::i18n::BreakIterator>(
        0,info.value.length(),info.selection_start,info.selection_end,
        [&](size_t first,size_t last,std::u16string& out) {
          out=info.value.Substring(first,last-first).Utf16();
          return true;
        });
    if (!edit) return;
    if (edit->expand_selection) {
      const bool reverse=info.selection_start!=info.selection_end && !frame->IsSelectionAnchorFirst();
      frame->SetEditableSelectionOffsets(reverse?edit->right:edit->left,reverse?edit->left:edit->right);
    } else {
      frame->ExtendSelectionAndDelete(info.selection_start==info.selection_end ?
          static_cast<size_t>(info.selection_start)-edit->left : 0,0);
    }
  }
  void DidCreateNewDocument() override {
    visible_rows_enabled_=false;
    visible_rows_timer_.Stop();
    host_.reset();
    reported_route_.clear();
    reported_owner_.clear();
    reported_first_=reported_last_=-1;
    SetScrollMargins(0,0);
  }
 private:
  void Bind(mojo::PendingAssociatedReceiver<mojom::CenteredIme> receiver) {
    receivers_.Add(this,std::move(receiver));
  }
  void ScheduleVisibleRows() {
    if (!visible_rows_timer_.IsRunning())
      visible_rows_timer_.Start(FROM_HERE,base::Milliseconds(100),this,&CenteredImeFrame::ReportVisibleRows);
  }
  void ReportVisibleRows() {
    auto* frame=render_frame()->GetWebFrame();
    if (!frame || frame->Parent()) return;
    auto doc=frame->GetDocument();
    const GURL url(doc.Url());
    if (!url.SchemeIs(kInternalScheme)) return;
    auto main=doc.QuerySelector("main");
    if (main.IsNull()) return;
    const auto owner=main.GetAttribute("data-pen-owner").Utf8();
    int first=-1,last=-1;
    if (owner.empty() || !blink::PenInternalPageVisibleRows(main,&first,&last) ||
        (url.spec()==reported_route_ && owner==reported_owner_ && first==reported_first_ && last==reported_last_))
      return;
    reported_route_=url.spec();reported_owner_=owner;reported_first_=first;reported_last_=last;
    if (!host_) render_frame()->GetRemoteAssociatedInterfaces()->GetInterface(&host_);
    host_->ReportVisibleRows(reported_route_,owner,first,last);
  }
  mojo::AssociatedReceiverSet<mojom::CenteredIme> receivers_;
  mojo::AssociatedRemote<mojom::InternalPageHost> host_;
  base::OneShotTimer visible_rows_timer_;
  bool visible_rows_enabled_=false;
  std::string reported_route_,reported_owner_;
  int reported_first_=-1,reported_last_=-1;
  base::WeakPtrFactory<CenteredImeFrame> weak_{this};
};

class ResourceClient final : public content::ContentClient {
 public:
  void AddAdditionalSchemes(Schemes* schemes) override {
    AddPenExtensionSchemes(schemes);
    schemes->standard_schemes.push_back(kInternalScheme);
    schemes->no_access_schemes.push_back(kInternalScheme);
  }
  std::u16string GetLocalizedString(int id) override {
    return l10n_util::GetStringUTF16(id);
  }
  std::string_view GetDataResource(int id, ui::ResourceScaleFactor scale) override {
    return ui::ResourceBundle::GetSharedInstance().GetRawDataResourceForScale(id, scale);
  }
  base::RefCountedMemory* GetDataResourceBytes(int id) override {
    return ui::ResourceBundle::GetSharedInstance().LoadDataResourceBytes(id);
  }
  std::string GetDataResourceString(int id) override {
    return ui::ResourceBundle::GetSharedInstance().LoadDataResourceString(id);
  }
  gfx::Image& GetNativeImageNamed(int id) override {
    return ui::ResourceBundle::GetSharedInstance().GetNativeImageNamed(id);
  }
};
class RendererClient final : public PenExtensionsRendererHooks {
 public:
  RendererClient() : PenExtensionsRendererHooks(
      base::CommandLine::ForCurrentProcess()->HasSwitch("pen-extension-guest-process")) {}
  void PrepareErrorPage(content::RenderFrame* frame,const blink::WebURLError& error,
      const std::string&,content::mojom::AlternativeErrorPageOverrideInfoPtr,
      std::string* error_html) override {
    if(!error_html || !frame || !frame->GetWebFrame() || frame->GetWebFrame()->Parent() ||
       error.reason()!=net::ERR_INTERNET_DISCONNECTED || !GURL(error.url()).SchemeIsHTTPOrHTTPS())return;
    const bool english=base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("lang").starts_with("en");
    *error_html=DinoPage(english,true,12,16);
  }
  void SetRuntimeFeaturesDefaultsBeforeBlinkInitialization() override {
    PenExtensionsRendererHooks::SetRuntimeFeaturesDefaultsBeforeBlinkInitialization();
    // Mobile sites use this legacy API alongside screen.orientation. Blink
    // derives its value from ScreenInfo; never substitute the DRM transport
    // size or rotate pointer coordinates a second time for CSS transforms.
    blink::WebRuntimeFeatures::EnableFeatureFromString("OrientationEvent", true);
  }
  void RenderThreadStarted() override {
    PenExtensionsRendererHooks::RenderThreadStarted();
    cache_ = std::make_unique<web_cache::WebCacheImpl>();
  }
  void RenderFrameCreated(content::RenderFrame* frame) override {
    PenExtensionsRendererHooks::RenderFrameCreated(frame);
    new CenteredImeFrame(frame);
  }
  void ExposeInterfacesToBrowser(mojo::BinderMap* binders) override {
    binders->Add<web_cache::mojom::WebCache>(
        base::BindRepeating(&web_cache::WebCacheImpl::BindReceiver,
                            base::Unretained(cache_.get())),
        base::SingleThreadTaskRunner::GetCurrentDefault());
  }
 private:
  std::unique_ptr<web_cache::WebCacheImpl> cache_;
};
}  // namespace
MainDelegate::MainDelegate() = default;
MainDelegate::~MainDelegate() = default;
std::optional<int> MainDelegate::BasicStartupComplete() {
  logging::LoggingSettings settings;
  settings.logging_dest = logging::LOG_TO_STDERR;
  logging::InitLogging(settings);
  logging::SetLogItems(true, true, true, false);
  const auto* identity_command=base::CommandLine::ForCurrentProcess();
  if(identity_command->HasSwitch("pen-process-uid")) {
    unsigned uid=0;
    if(!identity_command->HasSwitch("pen-runtime") ||
        (identity_command->GetSwitchValueASCII("type").empty() && !identity_command->HasSwitch("pen-diagnostics")) ||
        !base::StringToUint(identity_command->GetSwitchValueASCII("pen-process-uid"),&uid))return 2;
    if(geteuid()==0) {
      // Open the kernel random source while privileged, then pass only this
      // read capability through Content's normal child descriptor mappings.
      base::GetUrandomFD();
    } else {
      if(!base::SetUrandomFDForSandbox(security::kInheritedEntropyFd)) {
        LOG(ERROR)<<"Pen process identity: delegated kernel entropy unavailable";
        return 78;
      }
      close(security::kInheritedEntropyFd);
    }
    const auto result=security::DropIdentity(uid);
    LOG(WARNING)<<"Pen process identity: stage="<<result.stage<<" errno="<<result.error<<" uid="<<geteuid();
    if(!result.ok)return 78;
  }
  InitializePenExtensionsClient();
  auto* command = base::CommandLine::ForCurrentProcess();
  if (!GeneratedCodeCacheCommandAllowed(command->HasSwitch("pen-generated-code-cache"),
          command->GetSwitchValueASCII("pen-generated-code-cache"),command->HasSwitch("pen-diagnostics"),
          command->HasSwitch("pen-runtime"),command->GetSwitchValueASCII("type"))) {
    LOG(ERROR) << "Generated code cache trial is browser-only bounded diagnostics";
    return 2;
  }
  const auto sync_experiment = command->GetSwitchValueASCII("pen-webgl-sync-experiment");
  if (!WebGLSyncEnvironmentAllowed(sync_experiment,
          std::getenv("ANGLE_FEATURE_OVERRIDES_ENABLED"), std::getenv("ANGLE_FEATURE_OVERRIDES_DISABLED")) ||
      (sync_experiment == "driver-default" && command->HasSwitch("disable-angle-features"))) {
    LOG(ERROR) << "Driver-default diagnostics cannot inherit ANGLE overrides";
    return 2;
  }
  if ((command->HasSwitch("pen-webgl-sync-experiment") && command->GetSwitchValueASCII("pen-webgl-sync-experiment").empty()) ||
      !WebGLSyncTimingCommandAllowed(command->GetSwitchValueASCII("enable-angle-features"),
      command->HasSwitch("pen-webgl-sync-timing"), command->HasSwitch("pen-diagnostics"),
      command->HasSwitch("pen-runtime"), command->GetSwitchValueASCII("type"),
      command->GetSwitchValueASCII("pen-webgl-sync-experiment"))) {
    LOG(ERROR) << "WebGL sync timing is explicit GPU diagnostics only";
    return 2;
  }
  if (!command->HasSwitch(switches::kTouchEventFeatureDetection)) {
    // Linux defaults this web-facing API to disabled even with a Wayland
    // touch seat. Use actual device availability, independently of site UA.
    command->AppendSwitchASCII(switches::kTouchEventFeatureDetection,
                               switches::kTouchEventFeatureDetectionAuto);
  }
  if(command->HasSwitch("pen-control-fd")) {
    int descriptor=-1;
    struct stat st;
    if(!command->GetSwitchValueASCII("type").empty() ||
        !base::StringToInt(command->GetSwitchValueASCII("pen-control-fd"),&descriptor) ||
        descriptor!=kControlDescriptor || fstat(descriptor,&st) || !S_ISFIFO(st.st_mode)) return 2;
    control_fd_.reset(fcntl(descriptor,F_DUPFD_CLOEXEC,3));
    close(descriptor);
    if(!control_fd_.is_valid()) return 2;
  }
  if (command->HasSwitch("run-web-tests") || command->HasSwitch("run-layout-test")) {
    LOG(ERROR) << "pen_browser has no web-test runtime";
    return 2;
  }
  if (command->HasSwitch("ignore-certificate-errors")) {
    LOG(ERROR) << "pen_browser requires strict TLS verification";
    return 2;
  }
  // System-discovered sources and isolated diagnostics share native consent.
  // Neither source selection nor a diagnostic switch is a permission grant.
  if (command->GetSwitchValueASCII("type").empty()) {
    const bool probe = command->HasSwitch("pen-capture-consent-probe");
    const bool audio = command->HasSwitch("pen-capture-audio");
    const bool camera = command->HasSwitch("pen-camera-current-format");
    if (!CaptureLaunchAllowed(command->GetSwitchValueASCII("pen-capture-source"),
        command->HasSwitch("pen-diagnostics"), probe, audio, camera, control_fd_.is_valid())) return 2;
    if (probe || audio || camera) {
      if (!command->HasSwitch("pen-runtime") ||
          command->GetSwitchValueASCII("pen-session").empty() ||
          command->GetSwitchValuePath("pen-workdir").empty() ||
          command->HasSwitch("pen-deny-local-capture") ||
          (probe && (audio || camera))) return 2;
      if (camera && !CaptureCameraDevice(command->GetSwitchValueASCII("pen-camera-current-format"))) return 2;
      if (audio &&
          !CaptureAudioDevice(command->GetSwitchValueASCII("alsa-input-device"))) return 2;
      command->AppendSwitch("pen-capture-consent");
      if (command->HasSwitch("pen-capture-consent-probe"))
        LOG(WARNING) << "Pen capture consent probe: device access remains disabled";
    } else command->AppendSwitch("pen-deny-local-capture");
  }
  return content::ConfigurePenRuntimePolicy(*base::CommandLine::ForCurrentProcess());
}
void MainDelegate::PreSandboxStartup() {
  base::FilePath directory;
  CHECK(base::PathService::Get(base::DIR_ASSETS, &directory));
  ui::ResourceBundle::InitSharedInstanceWithPakPath(directory.AppendASCII("pen_browser.pak"));
}
std::optional<int> MainDelegate::PostEarlyInitialization(InvokedIn invoked_in) {
  auto result = content::ContentMainDelegate::PostEarlyInitialization(invoked_in);
  if (result) return result;
  const auto process_type = base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII(
      switches::kProcessType);
  // Register the production allocation dispatcher, not an active recording.
  // DevTools' explicit native sampler otherwise silently returns no samples.
  memory_system::Initializer()
      .SetDispatcherParameters(memory_system::DispatcherParameters::
                                   PoissonAllocationSamplerInclusion::kEnforce,
                               memory_system::DispatcherParameters::
                                   AllocationTraceRecorderInclusion::kIgnore,
                               process_type)
      .Initialize(memory_system_);
  LOG(INFO) << "Pen memory dispatcher ready process="
            << (process_type.empty() ? "browser" : process_type);
  return std::nullopt;
}
content::ContentClient* MainDelegate::CreateContentClient() {
  content_client_ = std::make_unique<ResourceClient>();
  return content_client_.get();
}
content::ContentBrowserClient* MainDelegate::CreateContentBrowserClient() {
  InitializeExtensionsBrowserClient();
  browser_client_ = std::make_unique<BrowserClient>();
  browser_client_->SetControlFd(std::move(control_fd_));
  return browser_client_.get();
}
content::ContentRendererClient* MainDelegate::CreateContentRendererClient() {
  renderer_client_ = std::make_unique<RendererClient>();
  return renderer_client_.get();
}
content::ContentUtilityClient* MainDelegate::CreateContentUtilityClient() {
  utility_client_ = std::make_unique<content::ContentUtilityClient>();
  return utility_client_.get();
}
}  // namespace pen
