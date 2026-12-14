// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// Window::ExpandCapsuleManually, Window::QueueCapsuleSettle, Window::CanDragCapsule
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
#include "ui/views/controls/progress_bar.h"
#include "pen_browser/pen_web_dialog.h"
#include "pen_browser/pen_capture_prompt.h"
#include "pen_browser/pen_chrome_controls.h"
#include "pen_browser/pen_preferences.h"
#include "pen_browser/pen_capsule.h"
#include <algorithm>
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "content/public/browser/web_contents.h"
#include "ui/gfx/animation/animation.h"
#include "content/browser/renderer_host/render_widget_host_impl.h"
#include "ui/views/widget/widget.h"
#include "pen_browser/pen_native_keyboard.h"
#include <cmath>
#include "content/public/browser/render_frame_host.h"

namespace pen {
bool Window::CanEnterFullscreenModeForTab(content::RenderFrameHost*) {return true;}
void Window::EnterFullscreenModeForTab(content::RenderFrameHost*,const blink::mojom::FullscreenOptions&) {
  fullscreen_=true;
  ResetPageTools();
  ApplyPageZoom();
  CancelToolbarVisibility();
  toolbar_presentation_.fullscreen_reveal=false;ClosePanel();SyncToolbarPresentation();
  PublishGesturePolicy();
}
void Window::ExitFullscreenModeForTab(content::WebContents*) {
  CancelToolbarVisibility();
  fullscreen_=false;toolbar_presentation_.fullscreen_reveal=false;SyncToolbarPresentation();
  PublishGesturePolicy();
}
bool Window::IsFullscreenForTabOrPending(const content::WebContents*) {return fullscreen_;}

void Window::SetToolbarVisible(bool visible) {
  if(!CanToggleToolbar() || panel_!=Panel::kNone)return;
  toolbar_presentation_.hidden=!visible;
  toolbar_->SetVisible(visible);
  if(visible)AnimateCapsule(true);
  RefreshCapsule();
}
void Window::SyncToolbarPresentation() {
  const auto next=toolbar_presentation_.Mode(fullscreen_);
  toolbar_->SetVisible(next!=ToolbarMode::kHidden);
  if(next!=ToolbarMode::kHidden)AnimateCapsule(next==ToolbarMode::kExpanded);
  progress_->SetVisible(next!=ToolbarMode::kHidden && DisplayedContents() &&
      DisplayedContents()->IsLoading() && progress_->GetValue()<1);
  root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();
}
bool Window::CanToggleToolbar() const {
  return contents_ && !closing_ && !exiting_ && !pending_restart_ && !tab_departure_.busy() &&
      !(keyboard_ && (keyboard_->IsLocalOpen() || keyboard_->IsSystemOpen() || keyboard_->IsAddressEditing())) &&
      !dialogs_->GetVisible() && !capture_prompt_->GetVisible() && !file_chooser_->GetVisible();
}
void Window::ToggleToolbarManually() {
  if(!CanToggleToolbar())return;
  CancelToolbarVisibility();
  ClosePanel();
  toolbar_presentation_.Toggle(fullscreen_);
  SyncToolbarPresentation();
}

void Window::RefreshToolbarInputWidgets() {
  auto* displayed=DisplayedContents();
  if (toolbar_observed_page_!=displayed) {
    CancelToolbarVisibility();
    capsule_metadata_.Reset();capsule_metadata_widget_=nullptr;
    toolbar_input_.RemoveAllObservations();toolbar_widget_lifetime_.RemoveAllObservations();
    toolbar_observed_page_=displayed;
    page_at_top_=true;
  }
  if (!displayed) return;
  displayed->ForEachRenderFrameHost([this](content::RenderFrameHost* frame) {
    if (!frame->IsRenderFrameLive()) return;
    auto* widget = frame->GetRenderWidgetHost();
    if (widget && !toolbar_input_.IsObservingSource(widget)) {
      toolbar_widget_lifetime_.AddObservation(widget);
      toolbar_input_.AddObservation(widget);
    }
  });
  auto* primary = displayed->GetPrimaryMainFrame();
  auto* widget = primary ? primary->GetRenderWidgetHost() : nullptr;
  if (widget != capsule_metadata_widget_) {
    CancelToolbarVisibility();
    capsule_metadata_.Reset();capsule_metadata_widget_=widget;
    if (widget) {
      // Even an initial, not-yet-live primary widget owns a metadata provider.
      if(!toolbar_widget_lifetime_.IsObservingSource(widget))toolbar_widget_lifetime_.AddObservation(widget);
      if(!toolbar_input_.IsObservingSource(widget))toolbar_input_.AddObservation(widget);
      capsule_metadata_.Observe(static_cast<content::RenderWidgetHostImpl*>(widget)->render_frame_metadata_provider());
    }
    page_at_top_=!widget || capsule_metadata_.GetSource()->LastRenderFrameMetadata().is_scroll_offset_at_top;
    if (displayed==contents_.get() && !page_at_top_) SetPageHeadRevealed(false,false);
  }
}
void Window::RenderFrameCreated(content::RenderFrameHost*) {
  RefreshToolbarInputWidgets();
}
void Window::RenderWidgetHostDestroyed(content::RenderWidgetHost* widget) {
  if (widget==capsule_scroll_widget_) CancelToolbarVisibility();
  if(widget==capsule_metadata_widget_) {
    capsule_metadata_.Reset();capsule_metadata_widget_=nullptr;
    CancelToolbarVisibility();capsule_.SetProgress(capsule_.expanded()?0:1);RefreshCapsule();
  }
  if (toolbar_input_.IsObservingSource(widget)) toolbar_input_.RemoveObservation(widget);
  if (toolbar_widget_lifetime_.IsObservingSource(widget)) toolbar_widget_lifetime_.RemoveObservation(widget);
}
CapsuleGeometry Window::CurrentCapsuleGeometry() const {
  const auto metrics=address_->MeasureAddress();
  return CapsuleBounds(root_->width(),root_->height(),capsule_.progress(),metrics.domain,
      metrics.body,metrics.scheme,capsule_forward_,toolbar_->GetVisible(),
      base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display"),panel_==Panel::kTabs,
      UsesLargeNavigation(root_->width(),root_->height(),
          base::CommandLine::ForCurrentProcess()->HasSwitch("pen-tall-display-ui")),
      navigation_height_,metrics.compact_domain,portrait_navigation_);
}
void Window::RefreshCapsule() {
  if(closing_ || !root_ || !widget_)return;
  root_->InvalidateLayout();widget_->LayoutRootViewIfNecessary();
}
void Window::ExpandCapsuleManually() {
  if (CanToggleToolbar() && !portrait_navigation_ && !InternalPageVisible() && !fullscreen_)
    SetPageHeadRevealed(page_at_top_ && PageCanvasAtTop(),true);
  AnimateCapsule(true);
}
void Window::AnimateCapsule(bool expanded) {
  if(closing_ || exiting_ || pending_restart_ || !toolbar_->GetVisible())return;
  if (portrait_navigation_) expanded=true;
  if(capsule_animation_.IsRunning() && capsule_animation_to_==(expanded?0:1))return;
  toolbar_timer_.Stop();capsule_animation_.Stop();
  capsule_.SetExpanded(expanded);
  toolbar_presentation_.style=expanded?ToolbarMode::kExpanded:ToolbarMode::kCapsule;
  capsule_animation_from_=capsule_.progress();capsule_animation_to_=expanded?0:1;
  if(portrait_navigation_ || !gfx::Animation::ShouldRenderRichAnimation() ||
      std::abs(capsule_animation_from_-capsule_animation_to_)<.001) {
    capsule_.SetProgress(capsule_animation_to_);RefreshCapsule();return;
  }
  capsule_animation_started_=base::TimeTicks::Now();
  capsule_animation_.Start(FROM_HERE,base::Milliseconds(16),this,&Window::TickCapsule);
}
void Window::TickCapsule() {
  if(closing_ || exiting_ || pending_restart_ || !toolbar_->GetVisible()) {CancelToolbarVisibility();return;}
  const double time=(base::TimeTicks::Now()-capsule_animation_started_).InMillisecondsF()/300.;
  capsule_.SetProgress(time>=1 ? capsule_animation_to_ : capsule_animation_from_+
      (capsule_animation_to_-capsule_animation_from_)*CapsuleState::Ease(time));
  if(time>=1)capsule_animation_.Stop();
  RefreshCapsule();
}
void Window::QueueCapsuleSettle(base::TimeTicks released) {
  if (!capsule_web_gesture_ || !capsule_release_.is_null()) return;
  capsule_release_=released;
  const auto epoch = toolbar_visibility_epoch_;
  toolbar_timer_.Start(FROM_HERE, base::Milliseconds(140), base::BindOnce(
      [](base::WeakPtr<Window> window, uint64_t epoch) {
        if (!window || epoch!=window->toolbar_visibility_epoch_) return;
        window->capsule_web_gesture_=false;
        window->capsule_scroll_widget_=nullptr;
        if (!window->CanDragCapsule()) { window->CancelToolbarVisibility(); return; }
        const bool reveal=window->page_head_pull_.End();
        const bool moved=window->capsule_.End();
        if (reveal && window->page_at_top_ && !window->InternalPageVisible() &&
            !window->fullscreen_ && window->PageCanvasAtTop()) {
          window->SetPageHeadRevealed(true,true);window->AnimateCapsule(true);
        } else if (moved) window->AnimateCapsule(window->capsule_.expanded());
      }, weak_factory_.GetWeakPtr(), epoch));
}
void Window::CancelToolbarVisibility() {
  capsule_direct_swipe_.Cancel();capsule_direct_block_=false;
  toolbar_timer_.Stop();capsule_animation_.Stop();
  const double progress=capsule_.progress();
  const bool editable=capsule_.CanEditAddress();
  capsule_.SnapToTarget();capsule_web_gesture_=false;
  page_head_pull_.Cancel();page_head_at_down_=false;
  capsule_controls_held_ = false;
  if (root_ && !closing_ && !exiting_ &&
      (progress!=capsule_.progress() || editable!=capsule_.CanEditAddress())) root_->InvalidateLayout();
  capsule_scroll_widget_=nullptr;
  capsule_scroll_begin_={};capsule_scroll_sent_={};capsule_scroll_ack_={};capsule_release_={};
  ++toolbar_visibility_epoch_;
}
void Window::ResetToolbarTouchTracking() {
  contacts_.clear();
  CancelToolbarVisibility();
  RefreshCapsule();
}
bool Window::CanDragCapsule() const {
  return !portrait_navigation_ && CanToggleToolbar() && DisplaysScrollablePage() && widget_->IsActive() &&
      toolbar_->GetVisible() && !address_->HasFocus() &&
      PreferenceEnabled(state_.global,"toolbar_auto_hide");
}

void Window::OnRenderFrameMetadataChangedAfterActivation(base::TimeTicks) {
  if(!capsule_metadata_.IsObserving())return;
  const auto& metadata=capsule_metadata_.GetSource()->LastRenderFrameMetadata();
  const bool at_top=metadata.is_scroll_offset_at_top;
  if (!InternalPageVisible() && !at_top && contacts_.empty()) SetPageHeadRevealed(false,true);
  if (!InternalPageVisible() && keyboard_ && metadata.local_surface_id)
    keyboard_->OnViewportPresented(*metadata.local_surface_id,
        std::max(0,CurrentCapsuleGeometry().panel_top-CommittedPageTop()));
  page_at_top_=at_top;
}
}  // namespace pen
