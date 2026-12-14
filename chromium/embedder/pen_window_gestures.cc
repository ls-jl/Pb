// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// Window::CanOpenPageTools, Window::PublishGesturePolicy, Window::ToolbarGestureEnabled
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
#include "content/public/browser/pen_root_scroll_feedback.h"
#include "pen_browser/pen_audio_routes.h"
#include "pen_browser/pen_web_dialog.h"
#include "pen_browser/pen_capture_prompt.h"
#include "pen_browser/pen_capture_sessions.h"
#include "pen_browser/pen_chrome_controls.h"
#include "pen_browser/pen_preferences.h"
#include "pen_browser/pen-keyboard-region.h"
#include <algorithm>
#include <cstdlib>
#include "base/containers/span.h"
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/logging.h"
#include "base/strings/string_number_conversions.h"
#include "content/public/browser/web_contents.h"
#include "pen_browser/pen_page_canvas.h"
#include "third_party/blink/public/common/input/web_input_event.h"
#include "third_party/blink/public/common/input/web_mouse_wheel_event.h"
#include "third_party/blink/public/common/input/web_gesture_event.h"
#include "ui/aura/window.h"
#include "pen_browser/pen_exit.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/webview/webview.h"
#include "ui/views/widget/widget.h"
#include "pen_browser/pen_native_keyboard.h"
#include <cmath>
#include "content/public/browser/render_widget_host_view.h"
#include "ui/events/event.h"

namespace pen {
bool Window::ToolbarGestureEnabled() const {
  const auto& url = contents_->GetLastCommittedURL();
  const bool immersive = fullscreen_ || url.DomainIs("yunys.mihoyo.com") || url.DomainIs("ys.mihoyo.com");
  return !immersive || PreferenceEnabled(state_.global, "toolbar_gesture_in_immersive");
}

bool Window::CanSwipeBack() const {
  return CanToggleToolbar() && DisplaysScrollablePage() && !fullscreen_ &&
      (InternalPageVisible() || !recovery_needed_) && !DisplayedContents()->IsCrashed() &&
      CanNavigateChrome(false);
}
bool Window::CanOpenPageTools() const {
  return contents_ && widget_ && widget_->IsActive() && CanToggleToolbar() &&
      (!fullscreen_ || PreferenceEnabled(state_.global,"page_tools_in_fullscreen")) &&
      !recovery_needed_ && !contents_->IsCrashed() && !panel_closing_ &&
      panel_==Panel::kNone && root_->width()>=200 && root_->height()>=180 && PageToolsRightInset()>=0 &&
      (!audio_routes_ || audio_routes_->host_accepts_input());
}
void Window::PublishGesturePolicy() {
  const auto workdir=base::CommandLine::ForCurrentProcess()->GetSwitchValuePath("pen-workdir");
  if(workdir.empty())return;
  const auto keyboard_region=keyboard_?keyboard_->DockedInputBounds():gfx::Rect();
  if(PageToolsRightInset()>0 && keyboard_input_region_!=keyboard_region) {
    keyboard_input_region_=keyboard_region;
    const auto* command=base::CommandLine::ForCurrentProcess();
    const auto session=command->GetSwitchValueASCII("pen-session");
    const char* ipc=std::getenv("XDG_RUNTIME_DIR");
    unsigned generation=0;
    bool written=false;
    if(ipc && ipc[0]=='/' && session.size()==32 &&
        base::StringToUint(command->GetSwitchValueASCII("pen-control-generation"),&generation) && generation) {
      pen_keyboard_region region={};
      region.magic=PEN_KEYBOARD_REGION_MAGIC;region.version=1;
      region.width=root_->width();region.height=root_->height();
      region.top=keyboard_region.y();region.bottom=keyboard_region.bottom();
      region.generation=generation;base::span(region.session).copy_from(base::span(session));
      // One small /run tmpfs publication per transition, before painting the
      // full-width keys. Failure retains the existing tappable-width layout.
      written=WriteSessionFile(ipc,PEN_KEYBOARD_REGION_FILE,
          std::string(reinterpret_cast<const char*>(&region),sizeof(region)));
    }
    keyboard_input_region_written_=written;
    if(!written && !keyboard_region.IsEmpty())LOG(WARNING)<<"Pen keyboard edge region publication failed";
  }
  if(keyboard_)keyboard_->SetProtectedEdgeReady(keyboard_input_region_written_ && !keyboard_region.IsEmpty());
  const bool enabled = CanToggleToolbar() && ToolbarGestureEnabled();
  const bool tools=CanOpenPageTools();
  SetPageToolsHandleVisible(tools);
  const char policy='0'+(enabled ? 1 : 0)+(CanSwipeBack() ? 2 : 0)+(tools ? 4 : 0);
  if(gesture_policy_==policy)return;
  gesture_policy_=policy;
  io_->PostTaskAndReplyWithResult(FROM_HERE,base::BindOnce([](base::FilePath directory,char flags) {
    const bool written=WriteSessionFile(directory.value(),"toolbar-gesture.enabled",std::string(1,flags));
    if(!written)
      LOG(ERROR)<<"Pen gesture policy publication failed";
    return written;
  },workdir,policy),base::BindOnce([](base::WeakPtr<Window> window,char flags,bool written) {
    if(!written && window && window->gesture_policy_==flags)window->gesture_policy_.reset();
  },weak_factory_.GetWeakPtr(),policy));
}
void Window::OnKeyEvent(ui::KeyEvent* event) {
  if (file_chooser_->GetVisible()) { file_chooser_->HandleKey(event); return; }
  if(event->key_code()==ui::VKEY_F8) {
    event->StopPropagation();
    if(event->type()==ui::EventType::kKeyPressed && CanOpenPageTools())
      ShowPanel(Panel::kPageTools);
    return;
  }
  if(event->key_code()==ui::VKEY_F10) {
    // Reserved Weston command. Never pass it to website shortcuts.
    event->StopPropagation();
    if(event->type()==ui::EventType::kKeyPressed && CanSwipeBack()) {
      CancelToolbarVisibility();
      NavigateChrome(false);
    }
    return;
  }
  if (keyboard_ && keyboard_->IsLocalOpen()) {
    if (event->key_code() == ui::VKEY_F9) event->StopPropagation();
    return;
  }
  if(capture_prompt_->GetVisible()){capture_prompt_->HandleKey(event);return;}
  if(dialogs_->GetVisible()){dialogs_->HandleKey(event);return;}
  if (page_audio_popup_->GetVisible()) {
    if (event->key_code() == ui::VKEY_ESCAPE || event->key_code() == ui::VKEY_BROWSER_BACK) {
      event->StopPropagation();
      if (event->type() == ui::EventType::kKeyPressed)
        ClosePageToolsAudio();
    }
    return;
  }
  if(event->key_code()!=ui::VKEY_F9)return;
  event->StopPropagation();
  if(exiting_ || pending_restart_) return;
  if(event->type()!=ui::EventType::kKeyPressed)return;
  if (!ToolbarGestureEnabled()) return;
  ToggleToolbarManually();
}


void Window::OnTouchEvent(ui::TouchEvent* event) {
  if (keyboard_ && keyboard_->IsLocalOpen()) return;
  if(event->type()==ui::EventType::kTouchPressed) {
    if (contacts_.empty() && capsule_web_gesture_) CancelToolbarVisibility();
    if (contacts_.empty()) {
      capsule_direct_block_=false;
      capsule_direct_swipe_.Begin(event->pointer_details().id,event->root_location().x(),
          event->root_location().y(),navigation_height_,
          root_->width()>root_->height() && CanToggleToolbar() && widget_->IsActive() &&
          (panel_==Panel::kNone || InternalPageVisible()) && toolbar_->GetVisible() && capsule_.CanEditAddress() &&
          !address_->HasFocus() && toolbar_->bounds().Contains(event->root_location()));
      auto* view=contents_?contents_->GetRenderWidgetHostView():nullptr;
      page_head_at_down_=CanDragCapsule() && !InternalPageVisible() && !fullscreen_ && PageCanvasAtTop() &&
          content::PenRootScrollAtTop(view,page_document_started_)==true;
    }
    if (contacts_.empty() && capsule_animation_.IsRunning() && DisplaysScrollablePage()) {
      const auto point = event->root_location();
      auto hit = [&](views::View* view) { return view->GetVisible() && view->bounds().Contains(point); };
      if (hit(toolbar_) || hit(back_) || hit(forward_) || hit(tabs_button_) || hit(tabs_new_button_)) {
        // Keep moving hit targets under the finger until the tap resolves.
        capsule_animation_.Stop();
        capsule_controls_held_ = true;
      }
    }
    contacts_.insert(event->pointer_details().id);
    if (contacts_.size()>1) {
      capsule_direct_swipe_.Cancel();
      capsule_top_swipe_allowed_=false;page_head_at_down_=false;page_head_pull_.Cancel();
    }
  }
  if(event->type()==ui::EventType::kTouchMoved)
    capsule_direct_swipe_.Move(event->pointer_details().id,event->root_location().x(),event->root_location().y());
  if(event->type()==ui::EventType::kTouchReleased || event->type()==ui::EventType::kTouchCancelled) contacts_.erase(event->pointer_details().id);
  if(event->type()==ui::EventType::kTouchCancelled) {
    ResetToolbarTouchTracking();
  } else if(event->type()==ui::EventType::kTouchReleased && contacts_.empty()) {
    if(capsule_direct_swipe_.End(event->pointer_details().id,event->root_location().x(),event->root_location().y()) &&
        CanToggleToolbar() && widget_->IsActive() && !address_->HasFocus()) {
      capsule_direct_block_=true;
      capsule_controls_held_=false;
      AnimateCapsule(false);
    }
    const bool held = std::exchange(capsule_controls_held_, false);
    if (!page_at_top_ && page_head_revealed_)SetPageHeadRevealed(false,true);
    if (capsule_web_gesture_) QueueCapsuleSettle(event->time_stamp());
    else if (held) AnimateCapsule(capsule_.expanded());
  }
  if (contacts_.empty() && (event->type()==ui::EventType::kTouchReleased ||
                           event->type()==ui::EventType::kTouchCancelled))
    MaybeShowAnnouncements();
  if (capture_sessions_) capture_sessions_->Touch(event, CaptureWebPoint(event->root_location()), contacts_.size());
}
void Window::OnMouseEvent(ui::MouseEvent* event) {
  if (keyboard_ && keyboard_->IsLocalOpen()) return;
  if (capture_sessions_) capture_sessions_->Mouse(event, CaptureWebPoint(event->root_location()));
}

void Window::OnInputEvent(const content::RenderWidgetHost& widget,
    const blink::WebInputEvent& event, InputEventSource) {
  using Type=blink::WebInputEvent::Type;
  const auto type=event.GetType();
  if (type!=Type::kGestureScrollBegin && type!=Type::kGestureScrollUpdate &&
      type!=Type::kGestureScrollEnd && type!=Type::kGestureFlingStart) return;
  const auto& gesture=static_cast<const blink::WebGestureEvent&>(event);
  if (gesture.SourceDevice()!=blink::WebGestureDevice::kTouchscreen || !CanDragCapsule()) return;
  if (type==Type::kGestureScrollBegin && !contacts_.empty() && !capsule_controls_held_) {
    const bool head=page_head_at_down_;
    CancelToolbarVisibility();
    page_head_pull_.Begin(head && contacts_.size()==1);
    capsule_web_gesture_=true;
    capsule_top_swipe_allowed_=contacts_.size()==1;
    capsule_scroll_widget_=&widget;
    capsule_scroll_begin_=event.TimeStamp();
    capsule_.Begin();
  } else if (capsule_web_gesture_ && capsule_scroll_widget_==&widget &&
             event.TimeStamp()>=capsule_scroll_begin_) {
    if (type==Type::kGestureScrollUpdate && capsule_release_.is_null() &&
        gesture.data.scroll_update.inertial_phase!=blink::WebGestureEvent::InertialPhaseState::kMomentum)
      capsule_scroll_sent_=std::max(capsule_scroll_sent_,event.TimeStamp());
    if (type==Type::kGestureScrollEnd || type==Type::kGestureFlingStart)
      QueueCapsuleSettle(event.TimeStamp());
  }
}
void Window::OnInputEventAck(const content::RenderWidgetHost& widget,
    blink::mojom::InputEventResultSource source, blink::mojom::InputEventResultState ack,
    const blink::WebInputEvent& event) {
  if (event.GetType()==blink::WebInputEvent::Type::kGestureScrollUpdate &&
      capsule_web_gesture_ && capsule_scroll_widget_==&widget &&
      event.TimeStamp()>=capsule_scroll_begin_ && event.TimeStamp()>=capsule_scroll_ack_ &&
      !capsule_scroll_sent_.is_null() && event.TimeStamp()<=capsule_scroll_sent_ &&
      (capsule_release_.is_null() || event.TimeStamp()<=capsule_release_) && CanDragCapsule()) {
    const auto& gesture=static_cast<const blink::WebGestureEvent&>(event);
    const auto& update=gesture.data.scroll_update;
    if (gesture.SourceDevice()==blink::WebGestureDevice::kTouchscreen &&
        update.inertial_phase!=blink::WebGestureEvent::InertialPhaseState::kMomentum) {
      capsule_scroll_ack_=event.TimeStamp();
      // A compositor-consumed gesture scroll moves a real scroller, including
      // nested frames. Unconsumed reverse motion can only undo a prior drag.
      const bool applied=source==blink::mojom::InputEventResultSource::kCompositorThread &&
          ack==blink::mojom::InputEventResultState::kConsumed;
      const bool vertical=std::abs(update.delta_y)>std::abs(update.delta_x);
      const bool head_unconsumed=&widget==capsule_metadata_widget_ && !InternalPageVisible() &&
          ((source==blink::mojom::InputEventResultSource::kCompositorThread &&
            ack==blink::mojom::InputEventResultState::kNoConsumerExists) ||
           ((source==blink::mojom::InputEventResultSource::kMainThread ||
             source==blink::mojom::InputEventResultSource::kCompositorThread) &&
            ack==blink::mojom::InputEventResultState::kNotConsumed) ||
           content::PenRootTopOverscrollSince(contents_->GetRenderWidgetHostView(),event.TimeStamp()));
      page_head_pull_.Move(update.delta_x,update.delta_y,head_unconsumed);
      const bool top_swipe=capsule_top_swipe_allowed_ && page_at_top_ && !InternalPageVisible() && !fullscreen_ &&
          &widget==capsule_metadata_widget_ && vertical && update.delta_y<0 &&
          ((source==blink::mojom::InputEventResultSource::kCompositorThread &&
            ack==blink::mojom::InputEventResultState::kNoConsumerExists) ||
           ((source==blink::mojom::InputEventResultSource::kMainThread ||
             source==blink::mojom::InputEventResultSource::kCompositorThread) &&
            ack==blink::mojom::InputEventResultState::kNotConsumed));
      if ((applied || top_swipe || (vertical && capsule_.ReversesDrag(update.delta_y))) &&
          capsule_.Move(update.delta_y))
        RefreshCapsule();
    }
  }
  if(inertia_ack_pending_ && event.GetType()==blink::WebInputEvent::Type::kGestureScrollUpdate &&
      static_cast<const blink::WebGestureEvent&>(event).data.scroll_update.inertial_phase==
          blink::WebGestureEvent::InertialPhaseState::kMomentum) {
    inertia_ack_pending_=false;
    LOG(WARNING)<<"Pen local: event=browser stage=11 result="<<static_cast<int>(ack)
        <<" generation="<<tab_document_epoch_<<" count="<<inertia_trace_count_;
  }
}
bool Window::PreHandleGestureEvent(content::WebContents* source,const blink::WebGestureEvent& event) {
  if(source==contents_.get() && !closing_ && !exiting_ && inertia_trace_count_<8 &&
      event.GetType()==blink::WebInputEvent::Type::kGestureFlingStart) {
    ++inertia_trace_count_;inertia_ack_pending_=true;
    auto* view=contents_->GetRenderWidgetHostView();
    LOG(WARNING)<<"Pen local: event=browser stage=10 result="<<(view && view->HasFocus())
        <<" input="<<(view && view->IsShowing())<<" presented="<<(view && view->GetNativeView() && view->GetNativeView()->GetHost())
        <<" generation="<<tab_document_epoch_<<" count="<<inertia_trace_count_;
  }
  return false;
}
void Window::TraceGestureRoute(const ui::GestureEvent& event) {
  const bool begin=event.type()==ui::EventType::kGestureScrollBegin;
  if(closing_ || exiting_)return;
  if(begin) {
    inertia_route_pending_=inertia_route_count_<8;
    if(!inertia_route_pending_)return;
    ++inertia_route_count_;
  } else {
    if(event.type()!=ui::EventType::kScrollFlingStart || !inertia_route_pending_)return;
    inertia_route_pending_=false;
  }
  auto* view=contents_?contents_->GetRenderWidgetHostView():nullptr;
  auto* native=view?view->GetNativeView():nullptr;
  LOG(WARNING)<<"Pen local: event=browser stage="<<(begin?12:13)
      <<" result="<<(native && event.target()==native)
      <<" input="<<(event.target()==widget_->GetNativeWindow())
      <<" route="<<(native?static_cast<int>(native->event_targeting_policy()):-1)
      <<" observed="<<web_view_->GetCanProcessEventsWithinSubtree()
      <<" presented="<<(view && view->IsShowing())<<" released="<<widget_->IsActive()
      <<" elapsed_ms="<<(base::TimeTicks::Now()-event.time_stamp()).InMilliseconds()
      <<" generation="<<tab_document_epoch_<<" count="<<inertia_route_count_;
}
void Window::OnGestureEvent(ui::GestureEvent* event) {
  const auto type=event->type();
  if (type==ui::EventType::kGestureLongPress || type==ui::EventType::kGestureLongTap)
    capsule_direct_swipe_.Cancel();
  const bool scroll=type==ui::EventType::kGestureScrollBegin || type==ui::EventType::kGestureScrollUpdate ||
      type==ui::EventType::kGestureScrollEnd || type==ui::EventType::kScrollFlingStart;
  // Let TapCancel reach the original control to clear its pressed state. A
  // successful swipe must not become a late Tap after the address shrinks.
  if ((scroll && capsule_direct_swipe_.active()) ||
      (capsule_direct_block_ && type!=ui::EventType::kGestureTapCancel)) {
    if(type==ui::EventType::kGestureEnd)capsule_direct_block_=false;
    event->SetHandled();event->StopPropagation();return;
  }
  TraceGestureRoute(*event);
}
}  // namespace pen
