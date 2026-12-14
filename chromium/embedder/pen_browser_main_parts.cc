// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// BrowserMainParts::PrepareStartupState
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_browser_main_parts.h"
#include "base/command_line.h"
#include "base/files/file_util.h"
#include "base/run_loop.h"
#include "base/rand_util.h"
#include "base/strings/string_number_conversions.h"
#include "base/task/thread_pool.h"
#include "base/trace_event/trace_event.h"
#include "base/logging.h"
#include "components/memory_pressure/multi_source_memory_pressure_monitor.h"
#include "components/memory_pressure/pen_memory_pressure_evaluator.h"
#include "content/public/browser/devtools_agent_host.h"
#include "content/public/browser/browser_task_traits.h"
#include "content/public/browser/browser_thread.h"
#include <cerrno>
#include <unistd.h>
#include "content/public/browser/devtools_socket_factory.h"
#include "net/base/net_errors.h"
#include "net/log/net_log_source.h"
#include "net/socket/tcp_server_socket.h"
#include "pen_browser/pen_browser_context.h"
#include "pen_browser/pen_extensions_browser_client.h"
#include "pen_browser/pen_window.h"
#include "pen_browser/pen_browser_store.h"
#include "pen_browser/pen_session_restore.h"
#include "pen_browser/pen_shader_cache.h"
#include "ui/base/ime/init/input_method_initializer.h"
#include "ui/display/screen.h"
#include "ui/views/views_delegate.h"
#include "ui/views/layout/layout_provider.h"
#include "ui/views/touchui/touch_selection_menu_views.h"
#include "ui/views/view_utils.h"
#include "ui/views/widget/desktop_aura/desktop_native_widget_aura.h"
#include "ui/views/widget/desktop_aura/desktop_screen.h"
#include "ui/views/widget/native_widget_aura.h"
#include "ui/wm/core/wm_state.h"
#include "url/gurl.h"

namespace pen {
namespace {
struct StartupResult {
  std::unique_ptr<BrowserSnapshot> state;
  std::string error;
  std::string shader_cache_root;
};
class LoopbackSocketFactory final : public content::DevToolsSocketFactory {
 public:
  explicit LoopbackSocketFactory(uint16_t port) : port_(port) {}
  std::unique_ptr<net::ServerSocket> CreateForHttpServer() override {
    auto socket = std::make_unique<net::TCPServerSocket>(nullptr, net::NetLogSource());
    if (socket->ListenWithAddressAndPort("127.0.0.1", port_, 10) != net::OK) return nullptr;
    return socket;
  }
  std::unique_ptr<net::ServerSocket> CreateForTethering(std::string*) override { return nullptr; }
 private:
  uint16_t port_;
};
class DesktopViewsDelegate final : public views::ViewsDelegate {
 public:
  void OnBeforeWidgetInit(views::Widget::InitParams* params,
      views::internal::NativeWidgetDelegate* delegate) override {
    if (params->native_widget) return;
    if (params->type == views::Widget::InitParams::TYPE_BUBBLE && params->parent &&
        params->delegate && views::IsViewClass<views::TouchSelectionMenuViews>(
            params->delegate->GetContentsView())) {
      // This nonactivating edit menu belongs to the editor's Aura tree.
      // A second desktop host cannot position it inside our fullscreen shell.
      TRACE_EVENT_INSTANT("ui", "PenSelectionMenuChildWidget");
      params->native_widget = new views::NativeWidgetAura(delegate);
      return;
    }
    params->native_widget = new views::DesktopNativeWidgetAura(delegate);
  }
};
}  // namespace
BrowserMainParts::BrowserMainParts(base::ScopedFD control,
    base::OnceCallback<void(base::FilePath)> shader_cache_ready)
    : shader_cache_ready_(std::move(shader_cache_ready)), control_fd_(std::move(control)) {}
BrowserMainParts::~BrowserMainParts() = default;
content::BrowserContext* BrowserMainParts::GetContext() { return context_.get(); }
base::WeakPtr<BrowserMainParts> BrowserMainParts::GetWeakPtr() { return weak_factory_.GetWeakPtr(); }
int BrowserMainParts::PreEarlyInitialization() {
  ui::InitializeInputMethod();
  return 0;
}
void BrowserMainParts::PostCreateThreads() {
  CHECK(!startup_prepared_);
  startup_prepared_ = true;
  // Content creates its GPU cache factories immediately after this hook.
  // The IO runner is usable now; publish one loaded Profile before that point.
  PrepareStartupState();
  if (shader_cache_ready_) std::move(shader_cache_ready_).Run(shader_cache_root_);
}
void BrowserMainParts::PrepareStartupState() {
  const auto* command = base::CommandLine::ForCurrentProcess();
  if (command->HasSwitch("pen-import-wpe-db")) {
    startup_error_ = "--pen-import-wpe-db is no longer supported; WPE database import was removed";
    return;
  }
  const auto path = command->GetSwitchValuePath("user-data-dir");
  if (path.empty()) { startup_error_ = "Missing user data directory"; return; }
  if (command->HasSwitch("pen-panel-width") &&
      !base::StringToInt(command->GetSwitchValueASCII("pen-panel-width"), &panel_width_)) {
    startup_error_ = "Invalid panel width"; return;
  }
  if (command->HasSwitch("pen-panel-height") &&
      !base::StringToInt(command->GetSwitchValueASCII("pen-panel-height"), &panel_height_)) {
    startup_error_ = "Invalid panel height"; return;
  }
  if (panel_width_ < 64 || panel_width_ > 4096 || panel_height_ < 64 || panel_height_ > 4096) {
    startup_error_ = "Invalid display dimensions"; return;
  }
  auto workdir = command->GetSwitchValuePath("pen-workdir");
  if (workdir.empty()) workdir = path.DirName();
  auto directory = workdir.AppendASCII("chromium");
  startup_directory_ = directory;
  store_ = std::make_shared<BrowserStore>();
  store_io_ = base::ThreadPool::CreateSequencedTaskRunner({base::MayBlock(),
      base::TaskPriority::USER_VISIBLE, base::TaskShutdownBehavior::BLOCK_SHUTDOWN});
  base::RunLoop startup;
  bool guest = command->HasSwitch("guest");
  store_io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(
      [](std::shared_ptr<BrowserStore> store, std::string directory,
         bool guest, bool resume) {
        auto snapshot = std::make_unique<BrowserSnapshot>();
        if (!store->Open(directory) || !store->Load(guest, snapshot.get()))
          return StartupResult{nullptr, store->error(), {}};
        if (!CanRestoreSession(*snapshot, resume))
          return StartupResult{nullptr, "Invalid saved tab navigation; original session retained", {}};
        auto mode=snapshot->global.find("session_profile_mode");
        if(mode!=snapshot->global.end() && mode->second!="guest" && mode->second!="persistent")
          return StartupResult{nullptr, "Invalid Profile session mode", {}};
        // An ordinary top-level launch must not resume a previous Guest. The
        // supervisor passes --guest only for an explicit/controlled resume.
        if(!guest && (mode==snapshot->global.end() || mode->second!="persistent")) {
          if(!store->SetGlobal("session_profile_mode","persistent"))
            return StartupResult{nullptr, store->error(), {}};
          snapshot->global["session_profile_mode"]="persistent";
        }
        auto pending=snapshot->global.find("pen_delete_profile");
        if(pending!=snapshot->global.end() && !pending->second.empty()) {
          auto intent=ParseProfileDeletionIntent(pending->second);
          if(intent.kind==ProfileDeletionIntent::Kind::kLegacy) {
            LOG(WARNING)<<"Unverified legacy Profile deletion retained; no data deleted";
          } else {
            if(intent.kind!=ProfileDeletionIntent::Kind::kCommitted || guest || snapshot->profile.id!=intent.fallback)
              return StartupResult{nullptr, "Invalid profile deletion marker", {}};
            bool fallback_default=false;
            for(const auto& profile:snapshot->profiles) if(profile.id==intent.fallback)fallback_default=profile.is_default;
            if(!fallback_default)return StartupResult{nullptr, "Invalid deletion fallback", {}};
            int64_t id=intent.target;
            for(const auto& profile:snapshot->profiles) if(profile.id==id && profile.is_default)
              return StartupResult{nullptr, "Cannot delete default profile", {}};
            bool exists=false;for(const auto& profile:snapshot->profiles) if(profile.id==id) exists=true;
            if(exists && !store->DeleteProfile(id)) return StartupResult{nullptr, store->error(), {}};
            auto root=base::FilePath(directory).AppendASCII("profiles");
            if(base::IsLink(root) || !base::DeletePathRecursively(root.AppendASCII("p"+base::NumberToString(id))) ||
               !store->SetGlobal("pen_delete_profile",""))
              return StartupResult{nullptr, "Profile directory cleanup failed", {}};
            if(!store->ListProfiles(&snapshot->profiles)) return StartupResult{nullptr, store->error(), {}};
          }
        }
        std::string cache;
        if (!PrepareShaderCacheRoot(directory, snapshot->profile.id, guest, &cache)) {
          LOG(WARNING) << "Pen private shader cache unavailable; continuing without it";
        } else if (const auto cache_clear = snapshot->profile.settings.find("pen_clear_shader_cache");
                   !cache.empty() && cache_clear != snapshot->profile.settings.end() && cache_clear->second == "1") {
          // Previous consumers have exited and the new factory is not yet published.
          bool cleared = true;
          for (const auto* name : kShaderCacheNames)
            cleared = base::DeletePathRecursively(base::FilePath(cache).AppendASCII(name)) && cleared;
          if (!cleared || !PrepareShaderCacheRoot(directory, snapshot->profile.id, guest, &cache) ||
              !store->SetSetting(snapshot->profile.id, "pen_clear_shader_cache", "0")) {
            cache.clear();
            LOG(WARNING) << "Pen private shader cache clear deferred; continuing without it";
          }
        }
        return StartupResult{std::move(snapshot), {}, std::move(cache)};
      }, store_, directory.value(), guest,
          command->HasSwitch("pen-resume-session")),
      base::BindOnce([](base::RunLoop* loop, std::unique_ptr<BrowserSnapshot>* state,
                        std::string* error, base::FilePath* cache, StartupResult result) {
        *state = std::move(result.state);
        *error = std::move(result.error);
        *cache = base::FilePath(result.shader_cache_root);
        loop->Quit();
      }, base::Unretained(&startup), base::Unretained(&startup_state_),
          base::Unretained(&startup_error_), base::Unretained(&shader_cache_root_)));
  startup.Run();
  if (startup_state_) LOG(WARNING) << "Pen shader cache ready profile=" << startup_state_->profile.id
      << " guest=" << guest << " persistent=" << !shader_cache_root_.empty();
}
int BrowserMainParts::PreMainMessageLoopRun() {
  CHECK(startup_prepared_);
  if (!startup_state_) { LOG(ERROR) << "Pen startup state unavailable: " << startup_error_; return 76; }
  const auto* command = base::CommandLine::ForCurrentProcess();
  // Generic Linux has no upstream system evaluator. OS pressure feedback is
  // independent of the optional balanced compression/compiler policy.
  if (command->GetSwitchValueASCII("pen-pressure-policy") == "on") {
    auto* monitor = memory_pressure::MultiSourceMemoryPressureMonitor::Get();
    if (!monitor) return 2;
    monitor->SetSystemEvaluator(std::make_unique<memory_pressure::PenMemoryPressureEvaluator>(monitor->CreateVoter()));
    pressure_active_ = true;
  }
  wm_state_ = std::make_unique<wm::WMState>();
  if (!display::Screen::HasScreen()) screen_ = views::CreateDesktopScreen();
  views_delegate_ = std::make_unique<DesktopViewsDelegate>();
  layout_provider_ = std::make_unique<views::LayoutProvider>();
  auto state = std::move(startup_state_);
  bool guest = command->HasSwitch("guest");
  LOG(WARNING) << "Pen session loaded profile=" << state->profile.id << " tabs=" << state->tabs.size();
  auto site_data = startup_directory_.AppendASCII("profiles").AppendASCII(
      guest ? "guest" : "p" + base::NumberToString(state->profile.id)).AppendASCII("site-data");
  context_ = BrowserContext::Create(site_data, guest, state->profile.settings);
  if (!context_) { LOG(ERROR) << "Pen profile storage unavailable; original data retained"; return 76; }
  auto extension_session = command->GetSwitchValueASCII("pen-session");
  unsigned extension_generation = 1;
  if (extension_session.empty() && !control_fd_.is_valid())
    extension_session = base::HexEncodeLower(base::RandBytesAsVector(16));
  if ((command->HasSwitch("pen-control-generation") &&
       !base::StringToUint(command->GetSwitchValueASCII("pen-control-generation"), &extension_generation)) ||
      (control_fd_.is_valid() && !command->HasSwitch("pen-control-generation")) ||
      !context_->InitializeExtensions(std::move(extension_session), extension_generation)) {
    LOG(ERROR) << "Pen extension context identity invalid";
    return 2;
  }
  window_ = std::make_unique<Window>(context_.get(), gfx::Size(panel_width_, panel_height_), std::move(*state), store_, store_io_);
  if (command->HasSwitch("remote-debugging-port")) {
    int port = 0;
    if (!command->HasSwitch("pen-diagnostics") ||
        !base::StringToInt(command->GetSwitchValueASCII("remote-debugging-port"), &port) ||
        port < 1 || port > 65535) return 2;
    content::DevToolsAgentHost::StartRemoteDebuggingServer(
        std::make_unique<LoopbackSocketFactory>(port), context_->GetPath(), base::FilePath());
  }
  const auto args = command->GetArgs();
  if (!args.empty()) window_->Load(GURL(args.front()));
  return 0;
}
void BrowserMainParts::WillRunMainMessageLoop(std::unique_ptr<base::RunLoop>& loop) {
  window_->SetQuitClosure(loop->QuitClosure());
  if(control_fd_.is_valid()) {
    const auto* command=base::CommandLine::ForCurrentProcess();
    unsigned generation=0;
    CHECK(base::StringToUint(command->GetSwitchValueASCII("pen-control-generation"),&generation) && generation);
    const auto session=command->GetSwitchValueASCII("pen-session");
    CHECK(session.size()==32 && session.find_first_not_of("0123456789abcdef")==std::string::npos);
    control_decoder_=std::make_unique<ControlDecoder>(session,generation);
    fd_watcher_=std::make_unique<base::FileDescriptorWatcher>(content::GetIOThreadTaskRunner({}));
    control_watcher_=base::FileDescriptorWatcher::WatchReadable(control_fd_.get(),
        base::BindRepeating(&BrowserMainParts::OnControlReadable,weak_factory_.GetWeakPtr()));
  }
}
bool BrowserMainParts::ArmDeferredPopup(content::RenderFrameHost* opener, const GURL& target, bool eligible) {
  return window_ && window_->ArmDeferredPopup(opener, target, eligible);
}

void BrowserMainParts::CaptureDeviceClosed(const CaptureRequestKey& request, unsigned mask,
    const url::Origin& origin) {
  if (window_) window_->CaptureDeviceClosed(request, mask, origin);
}
void BrowserMainParts::OnControlReadable() {
  std::array<char,256> bytes;
  const auto count=read(control_fd_.get(),bytes.data(),bytes.size());
  if(count<0 && (errno==EAGAIN || errno==EINTR)) return;
  bool stop=count<=0;
  for(ssize_t index=0;index<count;++index) {
    const auto result=control_decoder_->Feed(bytes[index]);
    if(result==ControlDecoder::Result::kStop) stop=true;
    if(result==ControlDecoder::Result::kRejected) LOG(WARNING)<<"Rejected stale/invalid native stop command";
  }
  if(stop) {
    control_watcher_.reset();control_fd_.reset();
    LOG(WARNING)<<"Pen native control: orderly host shutdown";
    window_->ShutdownFromHost();
  }
}
void BrowserMainParts::PostMainMessageLoopRun() {
  StartExtensionsBrowserClientTearDown();
  control_watcher_.reset();control_fd_.reset();fd_watcher_.reset();
  if (pressure_active_) {
    memory_pressure::MultiSourceMemoryPressureMonitor::Get()->SetSystemEvaluator(nullptr);
    pressure_active_ = false;
  }
  if (base::CommandLine::ForCurrentProcess()->HasSwitch("remote-debugging-port"))
    content::DevToolsAgentHost::StopRemoteDebuggingServer();
  window_.reset();
  if (store_io_) store_io_->PostTask(FROM_HERE, base::BindOnce([](std::shared_ptr<BrowserStore>) {}, std::move(store_)));
  context_.reset();
  ShutdownExtensionsBrowserClient();
  views_delegate_.reset();
  layout_provider_.reset();
  screen_.reset();
  wm_state_.reset();
}
void BrowserMainParts::PostDestroyThreads() { ui::ShutdownInputMethod(); }
}  // namespace pen
