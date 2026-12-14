// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// Window::RequestPageZoom, Window::FlushPageZoom, Window::LayoutPageToolsAudioDevices
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_window.h"

#include "pen_browser/pen_file_chooser.h"
#include "pen_browser/pen_audio_routes.h"
#include "pen_browser/pen_chrome_controls.h"
#include "pen_browser/pen_preferences.h"
#include "pen_browser/pen_local_keyboard_theme.h"
#include <algorithm>
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/utf_string_conversions.h"
#include "components/vector_icons/vector_icons.h"
#include "content/public/browser/host_zoom_map.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/web_contents.h"
#include "third_party/blink/public/common/page/page_zoom.h"
#include "pen_browser/pen_page_canvas.h"
#include "ui/views/border.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/scroll_view.h"
#include "ui/views/layout/box_layout.h"
#include "ui/views/widget/widget.h"


namespace pen {
std::u16string Window::OutputName(const BluetoothOutput& output,std::u16string fallback) {
  auto label=base::UTF8ToUTF16(output.label);
  for (char16_t& ch : label) {
    if (ch<32 || (ch>=0x7f && ch<=0x9f) || (ch>=0x202a && ch<=0x202e) ||
        (ch>=0x2066 && ch<=0x2069)) ch=u' ';
  }
  return label.empty()?std::move(fallback):std::move(label);
}
int PageToolsRightInset() {
  return CurrentPageToolsInset();
}

void Window::TogglePageSiteMode() {
  if (panel_!=Panel::kPageTools || !CanToggleToolbar() || active_tab_>=state_.tabs.size()) return;
  const auto next=EffectiveSiteMode()==SiteMode::kMobile ? SiteMode::kDesktop : SiteMode::kMobile;
  tab_site_modes_.Set(state_.tabs[active_tab_].id,next);
  auto weak=weak_factory_.GetWeakPtr();
  ApplyPreferences(true);
  if (weak && panel_==Panel::kPageTools) RebuildPanel();
}
bool Window::ApplyPageZoom() {
  double zoom=1;
  base::StringToDouble(Preference(state_.profile.settings,"page_zoom"),&zoom);
  if (temporary_page_zoom_) zoom=temporary_page_zoom_/100.;
  // Request-desktop layout is independent of DRM resolution. The native engine
  // zoom keeps a minimum 980 CSS-pixel desktop viewport usable on portrait SKUs.
  if (EffectiveSiteMode()==SiteMode::kDesktop)
    zoom*=std::min(1.,PageCanvasBounds(root_->width(),root_->height(),page_ratio_,0,
        page_canvas_fit_,PageToolsRightInset()).width/980.);
  auto* map=content::HostZoomMap::GetForWebContents(contents_.get());
  const auto* frame=contents_->GetPrimaryMainFrame();
  const double level=blink::ZoomFactorToZoomLevel(zoom);
  const bool temporary=frame && map->UsesTemporaryZoomLevel(frame->GetGlobalId());
  const bool same=blink::ZoomValuesEqual(content::HostZoomMap::GetZoomLevel(contents_.get()),level);
  if ((temporary_page_zoom_ || page_ratio_) && contents_->GetPrimaryMainFrame()) {
    if (temporary && same) return false;
    map->SetTemporaryZoomLevel(frame->GetGlobalId(),level);
  } else {
    if (!temporary && same) return false;
    if (temporary) map->ClearTemporaryZoomLevel(frame->GetGlobalId());
    if (!blink::ZoomValuesEqual(content::HostZoomMap::GetZoomLevel(contents_.get()),level))
      content::HostZoomMap::SetZoomLevel(contents_.get(),level);
  }
  return true;
}
void Window::RequestPageZoom(int percent) {
  if (panel_!=Panel::kPageTools || !CanToggleToolbar()) return;
  page_zoom_update_.Request(percent);
  if (!page_zoom_timer_.IsRunning()) FlushPageZoom();
}
void Window::FlushPageZoom() {
  if (closing_ || exiting_ || pending_restart_ || !contents_ || contents_->IsCrashed() ||
      page_zoom_update_.pending<0 || page_zoom_update_.in_flight) return;
  const int64_t now=base::TimeTicks::Now().since_origin().InMilliseconds();
  const auto delay=page_zoom_update_.delay(now);
  if (delay) {
    page_zoom_timer_.Start(FROM_HERE,base::Milliseconds(delay),this,&Window::FlushPageZoom);
    return;
  }
  const int percent=page_zoom_update_.Take(now);
  if (temporary_page_zoom_!=percent) {
    temporary_page_zoom_=percent;
    const auto weak=weak_factory_.GetWeakPtr();
    if (!ApplyPageZoom() || !weak || closing_ || exiting_ || pending_restart_) return;
    auto* frame=contents_->GetPrimaryMainFrame();
    if (!frame || !frame->IsRenderFrameLive()) return;
    page_zoom_update_.in_flight=true;
    const uint64_t epoch=++page_zoom_epoch_;
    frame->InsertVisualStateCallback(base::BindOnce([](base::WeakPtr<Window> window,
        uint64_t epoch,bool success) {
      if (!window || window->page_zoom_epoch_!=epoch || window->closing_ || window->exiting_) return;
      window->page_zoom_update_.in_flight=false;
      if (success) window->FlushPageZoom();
      else window->page_zoom_update_.pending=-1;
    },weak_factory_.GetWeakPtr(),epoch));
  }
}
void Window::AudioRoutesChanged(bool refresh_panel) {
  if (closing_ || exiting_ || !audio_routes_) return;
  if (!audio_routes_->host_accepts_input()) file_chooser_->Cancel();
  if (!audio_routes_->host_accepts_input() && panel_==Panel::kPageTools) ClosePanel();
  PublishGesturePolicy();
  MaybeShowAnnouncements();
  if (refresh_panel && panel_ == Panel::kAudioOutput) RebuildPanel();
  if (panel_==Panel::kPageTools && refresh_panel) {
    RefreshPageToolsAudio();
    if (page_audio_popup_->GetVisible()) LayoutPageToolsAudioDevices();
  }
}

void Window::RefreshPageToolsAudio() {
  if (!page_audio_output_ || !page_audio_mute_) return;
  page_audio_output_->SetEnabled(bool(audio_routes_));
  page_audio_mute_->SetEnabled(false);
  if (!audio_routes_) return;
  const auto& route=audio_routes_->state();
  auto output=Text(route.target().empty()?"audio_speaker":"audio_bluetooth");
  for (const auto& device : audio_routes_->outputs())
    if (device.address==route.target()) output=OutputName(device,std::move(output));
  if (route.unavailable()) output+=u" / "+Text("audio_not_ready");
  else if (!route.ready()) output+=u" / "+Text("audio_switching");
  else if (route.protected_mute()) output+=u" / "+Text("audio_protected_mute");
  page_audio_output_->SetText(output);
  page_audio_output_->SetElideBehavior(gfx::ELIDE_TAIL);
  page_audio_output_->SetTooltipText(output);
  page_audio_output_->SetAccessibleName(Text("audio_output")+u": "+output);
  const auto action=Text(route.muted()?"audio_restore":"audio_mute");
  page_audio_mute_->SetTooltipText(action);
  page_audio_mute_->SetAccessibleName(action);
  const auto& icon=route.muted()?vector_icons::kVolumeOffIcon:vector_icons::kVolumeUpIcon;
  page_audio_mute_->SetImageModel(views::Button::STATE_NORMAL,
      ui::ImageModel::FromVectorIcon(icon,ChromePalette(dark_).text,22));
  page_audio_mute_->SetEnabled(route.ready() || !route.muted());
}

void Window::ClosePageToolsAudio() {
  if (page_audio_popup_) page_audio_popup_->SetVisible(false);
}

void Window::ShowPageToolsAudio() {
  if (!audio_routes_ || panel_!=Panel::kPageTools || !CanToggleToolbar()) return;
  if (page_audio_popup_->GetVisible()) { ClosePageToolsAudio();return; }
  LayoutPageToolsAudioDevices();
}

void Window::LayoutPageToolsAudioDevices() {
  if (!page_audio_output_ || !audio_routes_ || panel_!=Panel::kPageTools) {
    ClosePageToolsAudio();return;
  }
  auto anchor=page_audio_output_->GetBoundsInScreen();
  const auto origin=root_->GetBoundsInScreen().origin();
  anchor.Offset(-origin.x(),-origin.y());
  const auto& devices=audio_routes_->outputs();
  const ScreenSafety safety{root_->width(),root_->height(),
      base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display")};
  const auto bounds=PageToolsAudioBounds(safety,
      {anchor.x(),anchor.y(),anchor.width(),anchor.height()},static_cast<int>(devices.size())+1);
  if (bounds.height<=0 || bounds.width<=0) { ClosePageToolsAudio();return; }
  auto contents=std::make_unique<views::View>();
  auto* list=contents->SetLayoutManager(std::make_unique<views::BoxLayout>(
      views::BoxLayout::Orientation::kVertical));
  list->set_cross_axis_alignment(views::BoxLayout::CrossAxisAlignment::kStretch);
  auto add=[&](std::string address,std::u16string name) {
    const bool selected=address==audio_routes_->state().target();
    auto* row=contents->AddChildView(std::make_unique<views::MdTextButton>(
        base::BindRepeating([](base::WeakPtr<Window> w,const std::string& id) {
          if (!w || w->panel_!=Panel::kPageTools || !w->page_audio_popup_->GetVisible()) return;
          w->ClosePageToolsAudio();
          if (w->audio_routes_) w->audio_routes_->Select(id);
        },weak_factory_.GetWeakPtr(),std::move(address)),selected?u"\u2713  "+name:name));
    row->SetPreferredSize(gfx::Size(std::max(1,bounds.width-2),kPageToolsButtonHeight));
    row->SetElideBehavior(gfx::ELIDE_TAIL);
    row->SetHorizontalAlignment(gfx::ALIGN_LEFT);
    row->SetTooltipText(name);
    row->SetEnabledTextColors(ChromePalette(dark_).text);
    row->SetBgColorOverrideDeprecated(ChromePalette(dark_).card);
  };
  add({},Text("audio_speaker"));
  for (const auto& output : devices) add(output.address,OutputName(output,Text("audio_bluetooth")));
  page_audio_devices_->SetContents(std::move(contents));
  page_audio_devices_->SetBorder(views::CreateRoundedRectBorder(1,8,ChromeOutlineColor(dark_)));
  page_audio_devices_->SetBackgroundColor(ChromePalette(dark_).card);
  page_audio_devices_->SetBounds(bounds.x,bounds.y,bounds.width,bounds.height);
  page_audio_popup_->SetVisible(true);
}
}  // namespace pen
