// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// Window::ToggleUpdateTestChannel, Window::ToggleDiagnosticsConsent
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_window.h"
#include "pen_browser/pen_announcements.h"
#include "pen_browser/pen_internal_page.h"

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
#include "pen_browser/pen_local_keyboard_theme.h"
#include "content/public/browser/gpu_data_manager.h"
#include "gpu/config/gpu_info.h"
#include "ui/gfx/text_constants.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/label.h"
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

views::Label* UpdateParagraph(views::View* list, std::u16string text, int width, SkColor color,
                              gfx::FontList font) {
  auto* label = list->AddChildView(std::make_unique<views::Label>(std::move(text)));
  label->SetMultiLine(true);
  label->SetMaxLines(0);
  label->SetAllowCharacterBreak(true);
  label->SetElideBehavior(gfx::NO_ELIDE);
  label->SetHorizontalAlignment(gfx::ALIGN_LEFT);
  label->SetFontList(std::move(font));
  label->SetEnabledColor(color);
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
      update_ready_notified_) return;
  update_ready_notified_ = true;
  if (announcements_) announcements_->BrowserReady();
  if (!update_controller_) return;
  auto* command=base::CommandLine::ForCurrentProcess();
  const auto trial=command->GetSwitchValueASCII("pen-update-download-trial");
  if (command->HasSwitch("pen-diagnostics") && !trial.empty())
    update_controller_->PrepareTransportTrial(GURL(trial));
  const auto install_trial=command->GetSwitchValueASCII("pen-update-install-trial");
  if (command->HasSwitch("pen-diagnostics") && !install_trial.empty())
    update_controller_->PrepareInstallTrial(install_trial,base::BindOnce(&Window::BeginUpdateInstall,weak_factory_.GetWeakPtr()));
  update_controller_->BrowserReady();
}

void Window::StopUpdates() {
  if (updates_stopped_) return;
  updates_stopped_ = true;
  update_consent_.reset();
  update_notice_dismissed_ = true;
  if (announcements_) announcements_->Shutdown();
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
  if (!self) return;
  if (check) CheckForUpdate();
  else if (update_controller_) update_controller_->RefreshInstallCapability();
}

void Window::CheckForUpdate() {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ || !update_controller_) return;
  LOG(WARNING) << "Pen update action=check";
  update_controller_->RefreshInstallCapability();
  update_controller_->Check();
}

void Window::PromptUpdateDownload() {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ || !update_controller_ ||
      panel_ != Panel::kUpdate || UpdateConsentMatches()) return;
  const auto& state = update_controller_->snapshot();
  if ((state.stage != UpdateStage::kAvailable && state.stage != UpdateStage::kVerified) ||
      state.channel_pending || state.target.empty() ||
      (state.stage==UpdateStage::kVerified && !state.install_available)) return;
  update_consent_ = UpdateConsent{panel_epoch_, update_controller_->generation(),
                                  state.target, state.test_channel, state.install_available};
  ++update_consent_serial_;
  RebuildPanel(0);
}

bool Window::UpdateConsentMatches() const {
  if (!update_consent_ || !update_controller_ || updates_stopped_ || closing_ ||
      exiting_ || pending_restart_ || panel_ != Panel::kUpdate) return false;
  const auto& offer = *update_consent_;
  const auto& state = update_controller_->snapshot();
  return (state.stage == UpdateStage::kAvailable || state.stage == UpdateStage::kVerified) && !state.channel_pending &&
      offer.panel_epoch == panel_epoch_ && offer.generation == update_controller_->generation() &&
      offer.target == state.target && offer.test_channel == state.test_channel &&
      offer.install == state.install_available;
}

void Window::ResolveUpdateConsent(uint64_t serial, bool accept) {
  if (serial != update_consent_serial_ || !UpdateConsentMatches()) return;
  const bool install = update_consent_->install;
  update_consent_.reset();
  if (!accept) {
    RebuildPanel(0);
    return;
  }
  update_notice_dismissed_ = true;
  UpdateController::Install handoff;
  if (install)
    handoff = base::BindOnce(&Window::BeginUpdateInstall, weak_factory_.GetWeakPtr());
  if (update_controller_->snapshot().stage==UpdateStage::kVerified)
    update_controller_->InstallVerified(std::move(handoff));
  else
    update_controller_->Download(std::move(handoff));
}

void Window::BeginUpdateInstall(base::FilePath path, update::ArchiveResult archive) {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ || !update_controller_) return;
  if (path.empty() || !archive.ok()) { update_controller_->InstallFailed("update_invalid_archive"); return; }
  PrepareUpdateInstall(std::move(path),std::move(archive));
}

void Window::CancelUpdate() {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ || !update_controller_) return;
  update_controller_->Cancel();
}
void Window::ToggleUpdateTestChannel() {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ || !update_controller_) return;
  update_notice_dismissed_=false;
  update_controller_->ToggleTestChannel();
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
    if (notice) {
      update_notice_dot_->SetBackground(views::CreateRoundedRectBackground(
          dark_ ? SkColorSetRGB(138,180,248) : SkColorSetRGB(26,115,232), 3));
      update_notice_dot_->SetBounds(std::max(0, more_->width() - 10), 4, 6, 6);
    }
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

void Window::OnUpdateChanged() {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ || !update_controller_) return;
  RefreshUpdateNotice();
  if (panel_ == Panel::kUpdate) {
    if (UpdateConsentMatches()) return;
    const auto& state=update_controller_->snapshot();
    if (update_consent_ || update_panel_stage_ != state.stage ||
        update_panel_install_available_!=state.install_available ||
        update_panel_install_reason_!=state.install_reason ||
        base::TimeTicks::Now()-update_panel_refresh_>=base::Seconds(1)) RebuildPanel();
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
  geometry.browser_mode = CurrentBrowserMode();
  if(const auto current=CurrentOrientation()) {
    geometry.panel_width=current->geometry.width;geometry.panel_height=current->geometry.height;
    geometry.rotation=current->geometry.rotation;geometry.touch_rotation=current->geometry.touch_rotation;
  }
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
  update_controller_->SetLauncherDiagnosticsConsent(!update_controller_->diagnostics().enabled);
}
void Window::RetryDiagnostics() {
  if (closing_ || exiting_ || pending_restart_ || updates_stopped_ || !update_controller_) return;
  update_controller_->RetryDiagnostics();
}
void Window::CancelManualDiagnostics() {
  if(closing_ || exiting_ || pending_restart_ || updates_stopped_ || !update_controller_)return;
  update_controller_->CancelManualDiagnostics();
}
std::unique_ptr<views::View> Window::BuildDiagnosticsConfirmation() {
  // Same order and roles as the internal confirm page: the question, the
  // main (send) or destructive (clear) button with a quiet cancel, then the
  // explanation in small muted text. Enable conditions are unchanged.
  const double scale = UiScale(navigation_height_, root_->width(), root_->height());
  const auto palette = ChromePalette(dark_);
  auto list = std::make_unique<views::View>();
  auto* layout = list->SetLayoutManager(std::make_unique<views::BoxLayout>(
      views::BoxLayout::Orientation::kVertical, gfx::Insets(UiDp(16, scale)), UiDp(12, scale)));
  layout->set_cross_axis_alignment(views::BoxLayout::CrossAxisAlignment::kStretch);
  const int width = std::max(1, root_->width() - 2 * UiDp(16, scale));
  auto paragraph = [&](std::u16string text, SkColor color, int pixels, bool bold = false) {
    UpdateParagraph(list.get(), std::move(text), width, color, ChromeFont(scale, pixels, bold));
  };
  auto command = [&](const char* label, base::RepeatingClosure callback, bool enabled, ChromeButtonRole role) {
    auto* button = list->AddChildView(std::make_unique<views::MdTextButton>(std::move(callback), Text(label)));
    StyleChromeButton(button, dark_, scale, role);
    button->SetPreferredSize(gfx::Size(width, UiTouch(scale)));
    button->SetEnabled(enabled && !pending_restart_);
  };
  auto explanation = [&] {
    paragraph(Text("diagnostics_explanation"), palette.muted, 14);
  };
  if (!update_controller_ || updates_stopped_) {
    paragraph(Text("diagnostics_storage_failed"), palette.danger, 17);
    explanation();
    return list;
  }
  const auto& status = update_controller_->diagnostics();
  const bool send = confirmation_ == "diagnostics_send";
  paragraph(Text(send ? "diagnostics_send_confirm" : "diagnostics_clear_confirm"), palette.text, 17, true);
  command("confirm", base::BindRepeating(&Window::PerformConfirmedAction, weak_factory_.GetWeakPtr()),
      status.loaded && !status.busy && update_ready_notified_,
      send ? ChromeButtonRole::kPrimary : ChromeButtonRole::kDanger);
  command("cancel", base::BindRepeating(&Window::BackPanel, weak_factory_.GetWeakPtr()), true,
      ChromeButtonRole::kQuiet);
  explanation();
  return list;
}

std::vector<InternalPageRow> Window::BuildDiagnosticsRows() {
  // The switch and anything wrong first, then the local logs with their
  // actions; the long explanation sits at the bottom. Commands, ids and
  // enable conditions are unchanged.
  std::vector<InternalPageRow> rows;
  auto paragraph=[&](std::u16string value,std::string id={}) { rows.push_back({std::move(value),{},false,true,{},std::move(id)}); };
  auto style=[&](const char* kind,std::u16string detail={},std::u16string value={},bool checked=false) {
    auto& last=rows.back();last.kind=kind;last.detail=std::move(detail);last.value=std::move(value);last.checked=checked;
  };
  auto add=[&](const char* name,base::RepeatingClosure action,bool enabled,const char* kind="action",bool danger=false) {
    rows.push_back({Text(name),std::move(action),danger,enabled && !pending_restart_,{},name});style(kind);
  };
  auto explanation=[&] {
    rows.push_back({Text("diagnostics_section_about"),{},false,true,{},"section-about"});style("section");
    paragraph(Text("diagnostics_explanation"),"explanation");style("note");
  };
  if (!update_controller_ || updates_stopped_) {
    paragraph(Text("diagnostics_storage_failed"),"storage-failed");style("alert");
    explanation();return rows;
  }
  const auto& status=update_controller_->diagnostics();
  if (!status.loaded) {paragraph(Text("diagnostics_storage_failed"),"storage-failed");style("alert");}
  if(status.log_storage_error){paragraph(Text("diagnostics_log_storage"),"log-error");style("alert");}
  if(status.consent_storage_error || status.cleanup_pending){paragraph(Text("diagnostics_storage_failed"),"consent-error");style("alert");}
  if (!status.upload_configured) {paragraph(Text("diagnostics_no_token"),"no-token");style("alert",{},{},true);}
  if (status.busy) {paragraph(Text("busy"),"busy");style("loading");}
  rows.push_back({Text("diagnostics_auto"),base::BindRepeating(&Window::ToggleDiagnosticsConsent,weak_factory_.GetWeakPtr()),
      false,status.loaded && status.launcher_loaded && !status.busy && state_.profile.id!=0 && !pending_restart_,{},
      "diagnostics_auto",status.enabled?"on":"off"});
  style("toggle",{},{},status.enabled);
  if (state_.profile.id==0) {paragraph(Text("diagnostics_guest"),"guest");style("note");}
  if(!status.manual_status.empty()) {
    const auto a=status.manual_status.find(':'),b=status.manual_status.find(':',a+1);
    if(a==8 && b!=std::string::npos) {
      const auto phase=status.manual_status.substr(a+1,b-a-1);
      auto detail=Text("diagnostics_feedback")+u" "+base::UTF8ToUTF16(status.manual_status.substr(0,8));
      int http=0;
      const auto last=status.manual_status.rfind(':');
      if(last!=std::string::npos && base::StringToInt(status.manual_status.substr(last+1),&http) && http>0 && http<=599)
        detail+=u" · HTTP "+base::NumberToString16(http);
      paragraph(Text(("diagnostics_manual_"+phase).c_str()),"manual-status");style("status",std::move(detail));
      if(phase=="waiting" || phase=="uploading")add("diagnostics_cancel_manual",
          base::BindRepeating(&Window::CancelManualDiagnostics,weak_factory_.GetWeakPtr()),!status.busy);
    }
  }
  rows.push_back({Text("diagnostics_section_logs"),{},false,true,{},"section-logs"});style("section");
  paragraph(Text("diagnostics_local_logs"),"local-logs");style("info",{},UpdateBytes(status.log_bytes)+u" / 2 MiB");
  paragraph(Text("diagnostics_pending"),"pending");style("info",{},base::NumberToString16(status.pending));
  if (status.attempts) {
    paragraph(Text("diagnostics_attempts"),"attempts");
    style("info",{},base::NumberToString16(status.attempts)+u" · HTTP "+base::NumberToString16(status.last_http_status));
  }
  if(status.launch_status.size()>=8) {
    paragraph(Text("diagnostics_feedback"),"launch-feedback");style("info",{},base::UTF8ToUTF16(status.launch_status.substr(0,8)));
  }
  if (!status.message.empty()) {paragraph(Text(status.message.c_str()),"message");style("note");}
  add("diagnostics_send",base::BindRepeating(&Window::ConfirmAction,weak_factory_.GetWeakPtr(),
      std::string("diagnostics_send"),int64_t(0)),status.loaded && status.launcher_loaded &&
      status.upload_configured && status.log_bytes && !status.busy && update_ready_notified_ &&
      status.manual_status.find(":waiting:")==std::string::npos && status.manual_status.find(":uploading:")==std::string::npos,"primary");
  add("diagnostics_retry",base::BindRepeating(&Window::RetryDiagnostics,weak_factory_.GetWeakPtr()),
      status.loaded && !status.busy && status.pending!=0);
  add("diagnostics_clear",base::BindRepeating(&Window::ConfirmAction,weak_factory_.GetWeakPtr(),
      std::string("diagnostics_clear"),int64_t(0)),status.loaded && !status.busy && status.pending!=0,"action",true);
  explanation();
  return rows;
}

std::vector<InternalPageRow> Window::BuildUpdateRows() {
  // What is happening and what to do first (status, progress, the main
  // action), then the versions and channel, then release notes. Commands,
  // ids and action keys are unchanged; only roles and order are.
  std::vector<InternalPageRow> rows;
  auto paragraph=[&](std::u16string text,std::string id={}) {rows.push_back({std::move(text),{},false,true,{},std::move(id)});};
  auto style=[&](const char* kind,std::u16string detail={},std::u16string value={},bool checked=false) {
    auto& last=rows.back();last.kind=kind;last.detail=std::move(detail);last.value=std::move(value);last.checked=checked;
  };
  auto action_key=[&] {
    return update_controller_?base::NumberToString(update_controller_->generation())+":"+
        update_controller_->snapshot().target+":"+(update_controller_->snapshot().test_channel?"test":"stable"):std::string();
  };
  auto command=[&](const char* id,auto method,const char* kind="action") {
    rows.push_back({Text(id),base::BindRepeating(method,weak_factory_.GetWeakPtr()),false,!pending_restart_,{},id,action_key()});
    style(kind);
  };
  auto version=[&] {paragraph(Text("app_version"),"app-version");style("info",{},CurrentApplicationVersion());};
  if (!update_controller_ || updates_stopped_) {
    paragraph(Text("update_unavailable"),"unavailable");style("alert");
    version();command("update_later",&Window::LaterUpdate);return rows;
  }
  const auto& state=update_controller_->snapshot();
  update_panel_stage_=state.stage;update_panel_refresh_=base::TimeTicks::Now();
  update_panel_install_available_=state.install_available;update_panel_install_reason_=state.install_reason;
  if (UpdateConsentMatches()) {
    paragraph(Text(state.install_available?"update_consent_falcon":"update_consent_download_only"),"consent");
    style("status",Text("update_target")+u" "+base::UTF8ToUTF16(state.target));
    paragraph(Text("update_source"),"source");style("info",base::UTF8ToUTF16(update_controller_->CatalogRoot()));
    for (bool accept : {true, false}) {
      const char* label = !accept ? "cancel" : state.install_available ?
          "update_confirm_install" : "update_confirm_download";
      rows.push_back({Text(label),base::BindRepeating(&Window::ResolveUpdateConsent,
          weak_factory_.GetWeakPtr(),update_consent_serial_,accept),false,true,{},label,base::NumberToString(update_consent_serial_)});
      style(accept?"primary":"action");
    }
    return rows;
  }
  update_consent_.reset();
  if (state.channel_pending) {
    paragraph(Text("update_channel_changing"),"channel-pending");style("loading");
    version();return rows;
  }
  // Status card: the stage, with the target version underneath.
  paragraph(Text(UpdateStageMessage(state.stage)),"stage");
  style("status",state.target.empty()?std::u16string():Text("update_target")+u" "+base::UTF8ToUTF16(state.target),
      {},state.stage==UpdateStage::kFailed);
  if (!state.install_available && !state.install_reason.empty()) {
    paragraph(Text(state.install_reason.c_str()),"install-reason");style("alert",{},{},true);
  }
  if ((state.stage==UpdateStage::kFailed || state.stage==UpdateStage::kVerified) && !state.message.empty()) {
    auto message=Text(state.message.c_str());
    paragraph(message==u"?"?Text("update_failed"):std::move(message),"message");
    style(state.stage==UpdateStage::kFailed?"alert":"note");
  }
  switch (state.stage) {
    case UpdateStage::kDownloading: {
      // Progress card: bytes as the title, speed and connections below, a
      // bar when the size is known.
      const auto& p=state.progress;
      auto text=UpdateBytes(static_cast<double>(p.received))+u" / "+
          (p.total?UpdateBytes(static_cast<double>(p.total)):Text("update_size_unknown"));
      auto detail=UpdateBytes(p.bytes_per_second)+u"/s · "+Text("update_connections")+u" "+
          base::NumberToString16(p.concurrent)+u" · "+Text("update_servers")+u" "+base::NumberToString16(p.active_servers);
      if (p.single_connection) detail+=u"\n"+Text("update_single_connection");
      if (p.comparing_servers) detail+=u"\n"+Text("update_comparing_servers");
      paragraph(std::move(text),"progress");
      style("task",std::move(detail),p.total>0?base::NumberToString16(
          std::clamp<int64_t>(static_cast<int64_t>(p.received*100/p.total),0,100)):std::u16string());
      command("cancel",&Window::CancelUpdate);break;
    }
    case UpdateStage::kChecking: case UpdateStage::kVerifying:
      paragraph(Text("busy"),"busy");style("loading");
      command("cancel",&Window::CancelUpdate);break;
    case UpdateStage::kInstalling:
      paragraph(Text("busy"),"busy");style("loading");break;
    case UpdateStage::kAvailable:
      if (state.install_available) {paragraph(Text("update_auto_install"),"next-step");style("note");}
      command(state.install_available?"update_download_install":"update_download_verify",&Window::PromptUpdateDownload,"primary");
      command("update_later",&Window::LaterUpdate);break;
    case UpdateStage::kVerified:
      if (state.install_available) command("update_install_verified",&Window::PromptUpdateDownload,"primary");
      command("retry",&Window::CheckForUpdate,state.install_available?"action":"primary");
      command("update_later",&Window::LaterUpdate);break;
    case UpdateStage::kFailed: case UpdateStage::kCancelled:
      command("retry",&Window::CheckForUpdate,"primary");command("update_later",&Window::LaterUpdate);break;
    case UpdateStage::kIdle: case UpdateStage::kCurrent:
      command("update_check",&Window::CheckForUpdate,"primary");command("update_later",&Window::LaterUpdate);break;
  }
  // Versions and channel.
  rows.push_back({Text("update_section_version"),{},false,true,{},"section-version"});style("section");
  version();
  if (state.stage!=UpdateStage::kInstalling && !state.current.empty()) {
    rows.push_back({Text("update_test_channel"),base::BindRepeating(&Window::ToggleUpdateTestChannel,weak_factory_.GetWeakPtr()),
        false,!pending_restart_,{},state.test_channel?"update_channel_disable":"update_channel_enable",action_key()});
    style("toggle",Text(state.test_channel?"update_channel_test":"update_channel_stable"),{},state.test_channel);
  } else {
    paragraph(Text("update_test_channel"),"channel");
    style("info",Text(state.test_channel?"update_channel_test":"update_channel_stable"));
  }
  if (!state.notes.empty()) {
    rows.push_back({Text("update_notes"),{},false,true,{},"section-notes"});style("section");
    for (const auto& note : state.notes) {
      paragraph(base::UTF8ToUTF16(note.version.ToString()),"release-"+note.version.ToString());
      style("info",UpdatePlainText(note.text));
    }
  }
  return rows;
}
}  // namespace pen
