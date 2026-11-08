// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_browser/pen_window.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdlib>
#include <iterator>
#include <string_view>
#include <utility>

#include "base/functional/bind.h"
#include "base/command_line.h"
#include "base/logging.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/stringprintf.h"
#include "base/strings/utf_string_conversions.h"
#include "pen_browser/pen_chrome_controls.h"
#include "content/public/browser/gpu_data_manager.h"
#include "gpu/config/gpu_info.h"
#include "ui/gfx/text_constants.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/button/toggle_button.h"
#include "ui/views/controls/label.h"
#include "ui/views/controls/progress_bar.h"
#include "ui/views/controls/webview/webview.h"
#include "ui/views/background.h"
#include "ui/views/layout/box_layout.h"
#include "ui/views/view.h"

namespace pen {
namespace {
const char* UpdateStageMessage(UpdateStage stage) {
  switch (stage) {
    case UpdateStage::kIdle: return "update_idle";
    case UpdateStage::kChecking: return "update_checking";
    case UpdateStage::kCurrent: return "update_current";
    case UpdateStage::kAvailable: return "update_available";
    case UpdateStage::kDownloading: return "update_downloading";
    case UpdateStage::kVerifying: return "update_verifying";
    case UpdateStage::kVerified: return "update_verified";
    case UpdateStage::kInstalling: return "update_installing";
    case UpdateStage::kCancelled: return "update_cancelled";
    case UpdateStage::kFailed: return "update_failed";
  }
  return "update_failed";
}

std::u16string UpdatePlainText(const std::string& source) {
  auto text = base::UTF8ToUTF16(source);
  for (auto& character : text) {
    if (character == u'\r') character = u'\n';
    else if ((character < 32 && character != u'\n' && character != u'\t') ||
             (character >= 0x7f && character <= 0x9f) ||
             (character >= 0x202a && character <= 0x202e) ||
             (character >= 0x2066 && character <= 0x2069)) character = u' ';
  }
  return text;
}

std::u16string UpdateBytes(double bytes) {
  if (!std::isfinite(bytes) || bytes < 0) return u"--";
  bytes = std::min(bytes, 1e15);
  constexpr std::array<const char*, 5> units = {"B", "KiB", "MiB", "GiB", "TiB"};
  size_t unit = 0;
  while (bytes >= 1024 && unit < std::size(units) - 1) { bytes /= 1024; ++unit; }
  return base::UTF8ToUTF16(base::StringPrintf("%.1f %s", bytes, units[unit]));
}

views::Label* UpdateParagraph(views::View* list, std::u16string text, int width, bool dark) {
  auto* label = list->AddChildView(std::make_unique<views::Label>(std::move(text)));
  label->SetMultiLine(true);
  label->SetMaxLines(0);
  label->SetAllowCharacterBreak(true);
  label->SetElideBehavior(gfx::NO_ELIDE);
  label->SetHorizontalAlignment(gfx::ALIGN_LEFT);
  label->SetEnabledColor(dark ? SkColorSetRGB(232,234,237) : SkColorSetRGB(32,33,36));
  label->SizeToFit(std::max(1, width));
  return label;
}
}  // namespace

std::u16string Window::CurrentApplicationVersion() const {
  if (!update_controller_ || update_controller_->snapshot().current.empty())
    return Text("update_version_unknown");
  return base::UTF8ToUTF16(update_controller_->snapshot().current);
}

void Window::NotifyUpdateBrowserReady() {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ ||
      update_ready_notified_ || !update_controller_) return;
  update_ready_notified_ = true;
  auto* command=base::CommandLine::ForCurrentProcess();
  const auto trial=command->GetSwitchValueASCII("pen-update-download-trial");
  if (command->HasSwitch("pen-diagnostics") && !trial.empty())
    update_controller_->PrepareTransportTrial(GURL(trial));
  update_controller_->BrowserReady();
}

void Window::StopUpdates() {
  if (updates_stopped_) return;
  updates_stopped_ = true;
  update_notice_dismissed_ = true;
  if (update_controller_) update_controller_->Shutdown();
}

void Window::OpenUpdatePanel() {
  if (closing_ || exiting_ || pending_restart_) return;
  const bool check = update_controller_ && !updates_stopped_ &&
      (update_controller_->snapshot().stage == UpdateStage::kIdle ||
       update_controller_->snapshot().stage == UpdateStage::kCurrent ||
       update_controller_->snapshot().stage == UpdateStage::kCancelled ||
       update_controller_->snapshot().stage == UpdateStage::kFailed);
  auto self = weak_factory_.GetWeakPtr();
  ShowPanel(Panel::kUpdate);
  if (self && check) self->CheckForUpdate();
}

void Window::CheckForUpdate() {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ || !update_controller_) return;
  LOG(WARNING) << "Pen update action=check";
  update_controller_->Check();
}

void Window::DownloadUpdate() {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ || !update_controller_ ||
      update_controller_->snapshot().stage != UpdateStage::kAvailable) return;
  update_notice_dismissed_ = true;
  update_controller_->Download(base::BindOnce(&Window::BeginUpdateInstall, weak_factory_.GetWeakPtr()));
}

void Window::BeginUpdateInstall(base::FilePath path, update::ArchiveResult archive) {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ || !update_controller_) return;
  // No native install handoff is connected yet. Keep the controller's verified
  // archive on disk; never claim installation, delete it, or restart the app.
  update_controller_->InstallFailed(path.empty() || !archive.ok() ?
      "update_invalid_archive" : "update_install_unavailable");
}

void Window::CancelUpdate() {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ || !update_controller_) return;
  update_controller_->Cancel();
}

void Window::LaterUpdate() {
  if (closing_ || exiting_ || pending_restart_) return;
  update_notice_dismissed_ = true;
  auto self = weak_factory_.GetWeakPtr();
  if (update_controller_ && !updates_stopped_) update_controller_->Later();
  if (self) self->ClosePanel();
}

void Window::RefreshUpdateNotice() {
  if (!more_) return;
  auto label = Text(OverflowStack(panel_) ? "close_menu" : "menu");
  const bool notice = !OverflowStack(panel_) && !updates_stopped_ && !update_notice_dismissed_ &&
      update_controller_ && update_controller_->snapshot().notice;
  if (notice) {
    label = Text("update_notice") + u" " +
        base::UTF8ToUTF16(update_controller_->snapshot().target) + u"; " + label;
  }
  more_->SetTooltipText(label);
  more_->SetAccessibleName(label);
  if (update_notice_dot_) {
    update_notice_dot_->SetBackground(views::CreateRoundedRectBackground(
        dark_ ? SkColorSetRGB(138,180,248) : SkColorSetRGB(26,115,232), 3));
    update_notice_dot_->SetBounds(std::max(0, more_->width() - 10), 4, 6, 6);
    update_notice_dot_->SetVisible(notice);
  }
}

void Window::LogUpdateUi() {
  if (closing_ || exiting_ || !root_ ||
      (panel_ != Panel::kNone && panel_ != Panel::kMenu && panel_ != Panel::kSettings &&
       panel_ != Panel::kAbout && panel_ != Panel::kUpdate)) return;
  const auto origin = root_->GetBoundsInScreen().origin();
  auto record = base::StringPrintf("panel=%d stage=%d version_known=%d",
      static_cast<int>(panel_), update_controller_ ? static_cast<int>(update_controller_->snapshot().stage) : -1,
      update_controller_ && !update_controller_->snapshot().current.empty());
  const std::pair<const char*, int> controls[] = {
      {"more", kUpdateMoreControlId}, {"settings", kUpdateSettingsControlId},
      {"about", kUpdateAboutControlId}, {"check", kUpdateCheckControlId}};
  for (const auto& [name, id] : controls) {
    gfx::Rect bounds;
    bool enabled = false;
    if (auto* view = root_->GetViewByID(id); view && view->IsDrawn()) {
      bounds = view->GetVisibleBounds();
      const auto screen = view->GetBoundsInScreen();
      bounds.Offset(screen.x() - origin.x(), screen.y() - origin.y());
      enabled = view->GetEnabled();
    }
    record += base::StringPrintf(" %s=%d,%d,%d,%d,%d", name,
        bounds.x(), bounds.y(), bounds.width(), bounds.height(), enabled);
  }
  if (record == update_ui_geometry_) return;
  update_ui_geometry_ = record;
  // Enumerated state and native control geometry only: no versions, release
  // notes, URLs, local paths, session/profile IDs, or HTTP response text.
  LOG(WARNING) << "Pen update geometry " << record;
}

void Window::ResetUpdatePanelViews() {
  update_panel_stage_.reset();
  update_progress_text_ = nullptr;
  update_progress_bar_ = nullptr;
}

void Window::RefreshUpdateProgress() {
  if (!update_controller_ || !update_progress_text_ || !update_progress_bar_) return;
  const auto& progress = update_controller_->snapshot().progress;
  auto text = UpdateBytes(static_cast<double>(progress.received)) + u" / " +
      (progress.total ? UpdateBytes(static_cast<double>(progress.total)) : Text("update_size_unknown"));
  text += u"\n" + UpdateBytes(progress.bytes_per_second) + u"/s  " + Text("update_connections") + u": " +
      base::NumberToString16(progress.concurrent) + u"  " + Text("update_servers") + u": " +
      base::NumberToString16(progress.active_servers);
  if (progress.single_connection) text += u"\n" + Text("update_single_connection");
  if (progress.comparing_servers) text += u"\n" + Text("update_comparing_servers");
  update_progress_text_->SetText(text);
  update_progress_text_->SizeToFit(std::max(1, root_->width() - 40));
  update_progress_bar_->SetValue(progress.total ? std::clamp(
      static_cast<double>(progress.received) / static_cast<double>(progress.total), 0.0, 1.0) : -1.0);
  root_->InvalidateLayout();
}

void Window::OnUpdateChanged() {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ || !update_controller_) return;
  RefreshUpdateNotice();
  if (panel_ == Panel::kUpdate) {
    if (update_panel_stage_ == UpdateStage::kDownloading &&
        update_controller_->snapshot().stage == UpdateStage::kDownloading) RefreshUpdateProgress();
    else RebuildPanel();
  } else if (panel_ == Panel::kAbout || panel_ == Panel::kDiagnostics ||
      (panel_ == Panel::kConfirm && confirmation_.starts_with("diagnostics_"))) RebuildPanel();
  LogUpdateUi();
}

void Window::ConfigureDiagnostics() {
  if (!update_controller_) return;
  DiagnosticsInputs inputs;
  const auto* command = base::CommandLine::ForCurrentProcess();
  inputs.log_directory = command->GetSwitchValuePath("pen-workdir");
  inputs.engine_build = PEN_BROWSER_VERSION;
  auto native_number = [](const char* key, int unknown) {
    int value = unknown;
    const char* text = std::getenv(key);
    if (!text || !base::StringToInt(text, &value)) return unknown;
    return value;
  };
  auto& geometry = inputs.geometry;
  geometry.width = root_->width(); geometry.height = root_->height();
  base::StringToInt(command->GetSwitchValueASCII("pen-panel-width"), &geometry.panel_width);
  base::StringToInt(command->GetSwitchValueASCII("pen-panel-height"), &geometry.panel_height);
  geometry.viewport_width = web_view_->width(); geometry.viewport_height = web_view_->height();
  geometry.rotation = native_number("CHROMIUM_PANEL_ROTATION", -1);
  geometry.touch_rotation = native_number("CHROMIUM_TOUCH_ROTATION", -1);
  geometry.output_x = native_number("CHROMIUM_SCANOUT_X", -16385);
  geometry.output_y = native_number("CHROMIUM_SCANOUT_Y", -16385);
  // The launcher does not publish the resolved DRM envelope to this process.
  // Leave output extent/mode unknown rather than inventing it from the panel.
  geometry.browser_mode = command->GetSwitchValueASCII("pen-browser-mode");
  const auto gpu = content::GpuDataManager::GetInstance()->GetGPUInfo();
  inputs.gpu_renderer = gpu.gl_renderer; inputs.gpu_vendor = gpu.gl_vendor;
  // No WebContents/Profile data or media activation is passed to collection.
  update_controller_->ConfigureDiagnostics(std::move(inputs), state_.profile.id == 0);
}
void Window::OpenDiagnosticsPanel() {
  if (closing_ || exiting_ || pending_restart_) return;
  ShowPanel(Panel::kDiagnostics);
  if (update_controller_ && !updates_stopped_) update_controller_->RefreshDiagnostics();
}
void Window::ToggleDiagnosticsConsent() {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ || !update_controller_ || state_.profile.id == 0) return;
  update_controller_->SetDiagnosticsConsent(!update_controller_->diagnostics().enabled);
}
void Window::RetryDiagnostics() {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ || !update_controller_) return;
  update_controller_->RetryDiagnostics();
}
std::unique_ptr<views::View> Window::BuildDiagnosticsPanel(bool confirmation) {
  auto list = std::make_unique<views::View>();
  auto* layout = list->SetLayoutManager(std::make_unique<views::BoxLayout>(
      views::BoxLayout::Orientation::kVertical, gfx::Insets(12), 12));
  layout->set_cross_axis_alignment(views::BoxLayout::CrossAxisAlignment::kStretch);
  const int width = std::max(1, root_->width() - 40);
  auto paragraph = [&](std::u16string text) { UpdateParagraph(list.get(), std::move(text), width, dark_); };
  auto command = [&](const char* label, base::RepeatingClosure callback, bool enabled) {
    auto* button = list->AddChildView(std::make_unique<views::MdTextButton>(std::move(callback), Text(label)));
    StyleChromeAction(button); button->SetCornerRadius(8);
    button->SetPreferredSize(gfx::Size(width, 48)); button->SetEnabled(enabled && !pending_restart_);
    button->SetEnabledTextColors(dark_ ? SkColorSetRGB(232,234,237) : SkColorSetRGB(32,33,36));
    button->SetBgColorOverrideDeprecated(dark_ ? SkColorSetRGB(60,64,67) : SK_ColorWHITE);
  };
  paragraph(Text("diagnostics_explanation"));
  paragraph(Text("diagnostics_no_server_delete"));
  if (!update_controller_ || updates_stopped_) { paragraph(Text("diagnostics_storage_failed")); return list; }
  const auto& status = update_controller_->diagnostics();
  if (confirmation) {
    paragraph(Text(confirmation_ == "diagnostics_send" ? "diagnostics_send_confirm" : "diagnostics_clear_confirm"));
    command("confirm", base::BindRepeating(&Window::PerformConfirmedAction, weak_factory_.GetWeakPtr()),
        status.loaded && !status.busy && update_ready_notified_);
    command("cancel", base::BindRepeating(&Window::BackPanel, weak_factory_.GetWeakPtr()), true);
    return list;
  }
  auto* row = list->AddChildView(std::make_unique<views::View>());
  auto* horizontal = row->SetLayoutManager(std::make_unique<views::BoxLayout>(views::BoxLayout::Orientation::kHorizontal));
  auto* label = row->AddChildView(std::make_unique<views::Label>(Text("diagnostics_auto")));
  label->SetMultiLine(true); label->SetMaxLines(0); label->SetAllowCharacterBreak(true);
  label->SetHorizontalAlignment(gfx::ALIGN_LEFT);
  label->SetEnabledColor(dark_ ? SkColorSetRGB(232,234,237) : SkColorSetRGB(32,33,36));
  horizontal->SetFlexForView(label, 1);
  auto* toggle = row->AddChildView(std::make_unique<views::ToggleButton>(
      base::BindRepeating(&Window::ToggleDiagnosticsConsent, weak_factory_.GetWeakPtr())));
  toggle->SetIsOn(status.enabled); toggle->SetAccessibleName(Text("diagnostics_auto"));
  toggle->SetEnabled(status.loaded && state_.profile.id != 0 && !pending_restart_);
  if (state_.profile.id == 0) paragraph(Text("diagnostics_guest"));
  if (!status.loaded) paragraph(Text("diagnostics_storage_failed"));
  if (status.busy) paragraph(Text("busy"));
  if (!status.upload_configured) paragraph(Text("diagnostics_no_token"));
  paragraph(Text("diagnostics_pending") + u": " + base::NumberToString16(status.pending));
  if (status.attempts) paragraph(Text("diagnostics_attempts") + u": " + base::NumberToString16(status.attempts) +
      u"  HTTP " + base::NumberToString16(status.last_http_status));
  if (!status.message.empty()) paragraph(Text(status.message.c_str()));
  command("diagnostics_send", base::BindRepeating(&Window::ConfirmAction, weak_factory_.GetWeakPtr(),
      std::string("diagnostics_send"), int64_t(0)), status.loaded && !status.busy && update_ready_notified_);
  command("diagnostics_retry", base::BindRepeating(&Window::RetryDiagnostics, weak_factory_.GetWeakPtr()),
      status.loaded && !status.busy && status.pending != 0);
  command("diagnostics_clear", base::BindRepeating(&Window::ConfirmAction, weak_factory_.GetWeakPtr(),
      std::string("diagnostics_clear"), int64_t(0)), status.loaded && !status.busy && status.pending != 0);
  return list;
}

std::unique_ptr<views::View> Window::BuildUpdatePanel() {
  auto list = std::make_unique<views::View>();
  auto* layout = list->SetLayoutManager(std::make_unique<views::BoxLayout>(
      views::BoxLayout::Orientation::kVertical, gfx::Insets(12), 12));
  layout->set_cross_axis_alignment(views::BoxLayout::CrossAxisAlignment::kStretch);
  const int width = std::max(1, root_->width() - 40);
  auto paragraph = [&](std::u16string text) { return UpdateParagraph(list.get(), std::move(text), width, dark_); };
  auto command = [&](const char* id, auto method, bool primary = false) {
    auto* button = list->AddChildView(std::make_unique<views::MdTextButton>(
        base::BindRepeating(method, weak_factory_.GetWeakPtr()), Text(id)));
    StyleChromeAction(button);
    button->SetCornerRadius(8);
    button->SetPreferredSize(gfx::Size(width, 48));
    button->SetEnabledTextColors(primary ? SK_ColorWHITE :
        dark_ ? SkColorSetRGB(232,234,237) : SkColorSetRGB(32,33,36));
    button->SetBgColorOverrideDeprecated(primary ? SkColorSetRGB(26,115,232) :
        dark_ ? SkColorSetRGB(60,64,67) : SK_ColorWHITE);
    if (std::string_view(id) == "update_check" || std::string_view(id) == "retry")
      button->SetID(kUpdateCheckControlId);
  };
  paragraph(Text("app_version") + u": " + CurrentApplicationVersion());
  if (!update_controller_ || updates_stopped_) {
    paragraph(Text("update_unavailable"));
    command("update_later", &Window::LaterUpdate);
    return list;
  }
  const auto& state = update_controller_->snapshot();
  update_panel_stage_ = state.stage;
  paragraph(Text(UpdateStageMessage(state.stage)));
  if (!state.target.empty()) paragraph(Text("update_target") + u": " + base::UTF8ToUTF16(state.target));
  if ((state.stage == UpdateStage::kFailed || state.stage == UpdateStage::kVerified) && !state.message.empty()) {
    auto message = Text(state.message.c_str());
    paragraph(message == u"?" ? Text("update_failed") : std::move(message));
  }
  switch (state.stage) {
    case UpdateStage::kDownloading:
      update_progress_text_ = paragraph(u"");
      update_progress_bar_ = list->AddChildView(std::make_unique<views::ProgressBar>());
      update_progress_bar_->SetForegroundColor(SkColorSetRGB(26,115,232));
      update_progress_bar_->SetPreferredHeight(4);
      RefreshUpdateProgress();
      command("cancel", &Window::CancelUpdate);
      break;
    case UpdateStage::kChecking: case UpdateStage::kVerifying:
      command("cancel", &Window::CancelUpdate);
      break;
    case UpdateStage::kInstalling:
      break;
    case UpdateStage::kAvailable:
      paragraph(Text(state.install_available ? "update_auto_install" : "update_download_only"));
      command(state.install_available ? "update_download_install" : "update_download_verify",
          &Window::DownloadUpdate, true);
      command("update_later", &Window::LaterUpdate);
      break;
    case UpdateStage::kVerified: case UpdateStage::kFailed: case UpdateStage::kCancelled:
      command("retry", &Window::CheckForUpdate, true);
      command("update_later", &Window::LaterUpdate);
      break;
    case UpdateStage::kIdle: case UpdateStage::kCurrent:
      command("update_check", &Window::CheckForUpdate, true);
      command("update_later", &Window::LaterUpdate);
      break;
  }
  if (!state.notes.empty()) {
    paragraph(Text("update_notes"));
    for (const auto& note : state.notes)
      paragraph(base::UTF8ToUTF16(note.version.ToString()) + u"\n" + UpdatePlainText(note.text));
  }
  return list;
}
}  // namespace pen
