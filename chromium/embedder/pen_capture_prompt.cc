// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
#include "pen_browser/pen_capture_prompt.h"
#include "pen_browser/pen_window.h"
#include "pen_browser/pen_native_keyboard.h"
#include "pen_browser/pen_chrome_controls.h"
#include "pen_browser/pen_local_keyboard_theme.h"
#include "pen_browser/pen_web_dialog.h"
#include "pen_browser/pen_web_dialog_state.h"
#include "pen_browser/pen_browser_context.h"
#include "pen_browser/pen_capture_permissions.h"
#include "base/functional/bind.h"
#include "base/command_line.h"
#include "base/logging.h"
#include "base/strings/utf_string_conversions.h"
#include "content/public/browser/navigation_handle.h"
#include "content/public/browser/render_frame_host.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/compositor/layer.h"
#include "ui/events/event.h"
#include "ui/views/background.h"
#include "ui/views/border.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/label.h"
#include "ui/views/controls/scroll_view.h"
#include "ui/views/controls/webview/webview.h"
#include "ui/views/focus/focus_manager.h"
#include "ui/views/widget/widget.h"

namespace pen {
namespace {
gfx::Rect Rect(UiRect r) { return {r.x, r.y, r.width, r.height}; }
}
CapturePrompt::CapturePrompt(Window* window) : window_(window->weak_factory_.GetWeakPtr()) {
  SetPaintToLayer();
  layer()->SetFillsBoundsOpaquely(true);
  SetVisible(false);
}
CapturePrompt::~CapturePrompt() { SetContents(nullptr); }
void CapturePrompt::SetContents(content::WebContents* contents) {
  auto weak = weak_factory_.GetWeakPtr();
  transitioning_ = true;
  Cancel();
  if (!weak) return;
  Observe(contents);
  transitioning_ = false;
}
void CapturePrompt::Show(content::RenderFrameHost* frame, bool audio, bool video,
    base::OnceCallback<void(bool)> callback) {
  if (transitioning_ || callback_ || !window_ || window_->closing_ || window_->exiting_ ||
      window_->pending_restart_ || window_->tab_departure_.busy() ||
      window_->dialogs_->GetVisible() || !frame ||
      content::WebContents::FromRenderFrameHost(frame) != web_contents() ||
      window_->root_->width() < 200 || window_->root_->height() < 180) {
    if (window_ && frame) static_cast<BrowserContext*>(window_->context_.get())->capture_permissions()
        .ReportFailure(frame, (audio ? 1 : 0) | (video ? 2 : 0), "capture_prompt_unavailable");
    std::move(callback).Run(false);
    return;
  }
  auto window = window_;
  window->ClosePanel();
  window->ResetToolbarTouchTracking();
  document_ = frame->GetWeakDocumentPtr();
  requested_mask_ = (audio ? 1 : 0) | (video ? 2 : 0);
  callback_ = std::move(callback);
  const auto serial = ++serial_;
  layout_logged_ = false;
  bool dark = window->dark_;
  // Same card as the web dialogs (palette, Pen UI scale). Allow and deny are
  // equal-weight pills: consent must not be nudged toward either answer.
  const double scale = UiScale(window->navigation_height_, window->root_->width(), window->root_->height());
  const auto palette = ChromePalette(dark);
  const SkColor foreground = palette.text, surface = palette.card;
  SetBackground(views::CreateSolidBackground(palette.page));
  card_ = AddChildView(std::make_unique<views::View>());
  card_->SetBackground(views::CreateRoundedRectBackground(surface, UiDp(20, scale)));
  card_->SetBorder(views::CreateRoundedRectBorder(1, UiDp(20, scale), ChromeOutlineColor(dark)));
  title_ = AddChildView(std::make_unique<views::Label>(window->Text("capture_permission")));
  title_->SetEnabledColor(foreground);
  title_->SetFontList(ChromeFont(scale, 16, true));
  title_->SetHorizontalAlignment(gfx::ALIGN_LEFT);
  origin_ = AddChildView(std::make_unique<views::Label>(window->Text(
      audio && video ? "capture_camera_mic" : audio ? "capture_mic" : "capture_camera")));
  origin_->SetEnabledColor(palette.muted);
  origin_->SetFontList(ChromeFont(scale, 13));
  origin_->SetHorizontalAlignment(gfx::ALIGN_LEFT);
  scroll_ = AddChildView(std::make_unique<views::ScrollView>(views::ScrollView::ScrollWithLayers::kEnabled));
  scroll_->SetBackgroundColor(surface);
  scroll_->SetHorizontalScrollBarMode(views::ScrollView::ScrollBarMode::kDisabled);
  scroll_->SetVerticalScrollBarMode(views::ScrollView::ScrollBarMode::kHiddenButEnabled);
  // Show complete serialized origins, not titles/URLs supplied by the page.
  // Wrapping plus scrolling preserves the end of long host names and ports.
  auto text = window->Text("capture_requesting") + u"\n" +
      base::UTF8ToUTF16(frame->GetLastCommittedOrigin().Serialize()) + u"\n" +
      window->Text("capture_embedding") + u"\n" +
      base::UTF8ToUTF16(web_contents()->GetPrimaryMainFrame()->GetLastCommittedOrigin().Serialize());
  auto message = std::make_unique<views::Label>(text);
  message_ = message.get();
  message->SetEnabledColor(foreground);
  message->SetFontList(ChromeFont(scale, 15));
  message->SetMultiLine(true);
  message->SetAllowCharacterBreak(true);
  message->SetHorizontalAlignment(gfx::ALIGN_LEFT);
  scroll_->SetContents(std::move(message));
  accept_ = AddChildView(std::make_unique<views::MdTextButton>(base::BindRepeating(
      &CapturePrompt::Complete, weak_factory_.GetWeakPtr(), serial, true), window->Text("capture_allow")));
  cancel_ = AddChildView(std::make_unique<views::MdTextButton>(base::BindRepeating(
      &CapturePrompt::Deny, weak_factory_.GetWeakPtr(), serial), window->Text("capture_deny")));
  StyleChromeAction(accept_);
  StyleChromeAction(cancel_);
  for (views::MdTextButton* button : {accept_.get(), cancel_.get()}) {
    StyleChromeButton(button, dark, scale, ChromeButtonRole::kChoice);
    button->SetMinSize(gfx::Size());
  }
  if (window->keyboard_) window->keyboard_->SetWebInputBlocked(true);
  SetVisible(true);
  window->UpdateToolbar();
  window->root_->InvalidateLayout();
  window->widget_->LayoutRootViewIfNecessary();
  cancel_->RequestFocus();
  timeout_.Start(FROM_HERE, base::Seconds(30), base::BindOnce(
      &CapturePrompt::Complete, weak_factory_.GetWeakPtr(), serial, false));
  LOG(INFO) << "Pen capture consent opened id=" << serial << " audio=" << audio << " video=" << video;
}
void CapturePrompt::Cancel() { Complete(serial_, false); }
void CapturePrompt::Deny(uint64_t serial) {
  if (serial != serial_ || !callback_ || !window_) return;
  auto weak = weak_factory_.GetWeakPtr();
  auto* frame = document_.AsRenderFrameHostIfValid();
  if (frame) static_cast<BrowserContext*>(window_->context_.get())->capture_permissions()
      .SetDocumentBlocked(frame, requested_mask_, true);
  if (weak) Complete(serial, false);
}
void CapturePrompt::Complete(uint64_t serial, bool accepted) {
  if (serial != serial_ || !callback_) return;
  bool valid = document_.AsRenderFrameHostIfValid() != nullptr;
  LOG(INFO) << "Pen capture consent completed id=" << serial << " accepted=" << (accepted && valid);
  CompleteWebDialog(serial, serial_, callback_, [this] { CloseSurface(); },
      [accepted, valid](base::OnceCallback<void(bool)> callback) {
        std::move(callback).Run(accepted && valid);
      });
}
void CapturePrompt::CloseSurface() {
  timeout_.Stop();
  document_ = {};
  requested_mask_ = 0;
  accept_ = cancel_ = nullptr;
  title_ = origin_ = message_ = nullptr;
  scroll_ = nullptr;
  card_ = nullptr;
  SetVisible(false);
  RemoveAllChildViews();
  if (window_ && !window_->closing_ && !window_->exiting_) {
    window_->ResetToolbarTouchTracking();
    window_->UpdateToolbar();
    window_->web_view_->RequestFocus();
  }
}
void CapturePrompt::Layout(PassKey) {
  LayoutSuperclass<views::View>(this);
  if (!callback_) return;
  const double scale = window_ ? UiScale(window_->navigation_height_, window_->root_->width(),
                                         window_->root_->height()) : 1;
  auto geometry = WebDialogBounds(width(), height(), false, true, scale);
  card_->SetBoundsRect(Rect(geometry.card));
  title_->SetBoundsRect(Rect(geometry.title));
  origin_->SetBoundsRect(Rect(geometry.origin));
  scroll_->SetBoundsRect(Rect(geometry.message));
  message_->SizeToFit(geometry.message.width);
  accept_->SetBoundsRect(Rect(geometry.accept));
  cancel_->SetBoundsRect(Rect(geometry.cancel));
  if (!layout_logged_ && base::CommandLine::ForCurrentProcess()->HasSwitch("pen-diagnostics")) {
    layout_logged_ = true;
    LOG(INFO) << "Pen capture consent layout id=" << serial_ << " allow="
        << geometry.accept.x << "," << geometry.accept.y << "," << geometry.accept.width << "," << geometry.accept.height
        << " deny=" << geometry.cancel.x << "," << geometry.cancel.y << "," << geometry.cancel.width << "," << geometry.cancel.height;
  }
}
void CapturePrompt::DidStartNavigation(content::NavigationHandle* navigation) {
  if (!navigation->IsSameDocument() && window_) {
    auto& permissions = static_cast<BrowserContext*>(window_->context_.get())->capture_permissions();
    if (navigation->IsInPrimaryMainFrame()) permissions.RevokeAll();
    else web_contents()->ForEachRenderFrameHost([&](content::RenderFrameHost* current) {
      if (current->GetFrameTreeNodeId() == navigation->GetFrameTreeNodeId()) permissions.RevokeDocument(current);
    });
  }
  auto* frame = document_.AsRenderFrameHostIfValid();
  bool ancestor = false;
  for (auto* current = frame; current; current = current->GetParent())
    ancestor |= current->GetFrameTreeNodeId() == navigation->GetFrameTreeNodeId();
  if (callback_ && !navigation->IsSameDocument() &&
      (navigation->IsInPrimaryMainFrame() || !frame || ancestor)) Cancel();
}
void CapturePrompt::RenderFrameDeleted(content::RenderFrameHost* frame) {
  if (!document_.AsRenderFrameHostIfValid() || document_.AsRenderFrameHostIfValid() == frame) Cancel();
}
void CapturePrompt::OnVisibilityChanged(content::Visibility visibility) {
  if (visibility != content::Visibility::VISIBLE) {
    if (window_) static_cast<BrowserContext*>(window_->context_.get())->capture_permissions().RevokeAll();
    Cancel();
  }
}
void CapturePrompt::WebContentsDestroyed() { SetContents(nullptr); }
bool CapturePrompt::OnMousePressed(const ui::MouseEvent&) { return true; }
void CapturePrompt::OnGestureEvent(ui::GestureEvent* event) { event->SetHandled(); }
void CapturePrompt::HandleKey(ui::KeyEvent* event) {
  if (event->key_code() == ui::VKEY_F9) { event->StopPropagation(); return; }
  if (event->type() == ui::EventType::kKeyPressed && event->key_code() == ui::VKEY_ESCAPE) {
    event->StopPropagation(); Cancel();
    return;
  }
  if (event->type() == ui::EventType::kKeyPressed && event->key_code() == ui::VKEY_TAB) {
    event->StopPropagation();
    (GetFocusManager()->GetFocusedView() == cancel_ ? accept_ : cancel_)->RequestFocus();
  }
}
BEGIN_METADATA(CapturePrompt)
END_METADATA
}  // namespace pen
