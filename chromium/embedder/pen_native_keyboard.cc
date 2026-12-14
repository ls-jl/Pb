// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// NativeKeyboard::OpenSystem, NativeKeyboard::OnReply, NativeKeyboard::EndSystem
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_native_keyboard.h"
#include "pen_browser/pen_page_canvas.h"
#include "ui/events/event_target.h"
#include "pen_browser/pen_keyboard_edit.h"
#include "pen_browser/pen_keyboard_session.h"
#include "pen_browser/pen_local_keyboard_layout.h"
#include "pen_browser/pen_local_keyboard_surface.h"
#include "pen_browser/pen_local_keyboard_view.h"

#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/json/json_reader.h"
#include "base/json/json_writer.h"
#include "base/logging.h"
#include "base/strings/utf_string_conversions.h"
#include "base/strings/string_util.h"
#include "base/task/thread_pool.h"
#include "base/threading/platform_thread.h"
#include "base/uuid.h"
#include "base/values.h"
#include "content/public/browser/navigation_handle.h"
#include "content/public/browser/pen_text_input_constraint.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/web_contents.h"
#include "ui/aura/window.h"
#include "ui/views/touchui/touch_selection_menu_runner_views.h"
#include "ui/base/ime/input_method.h"
#include "ui/base/ime/text_input_client.h"
#include "ui/events/event.h"
#include "ui/views/controls/textfield/textfield.h"
#include "ui/views/widget/widget.h"

namespace pen {
namespace {
std::string Json(const base::DictValue& dictionary) {
  return base::WriteJson(dictionary).value_or("");
}
bool Editable(ui::TextInputClient* client) {
  if (!client) return false;
  auto type = client->GetTextInputType();
  return type != ui::TEXT_INPUT_TYPE_NONE && type != ui::TEXT_INPUT_TYPE_NULL;
}
bool Numeric(ui::TextInputClient* client) {
  return client->GetTextInputType() == ui::TEXT_INPUT_TYPE_NUMBER ||
      client->GetTextInputType() == ui::TEXT_INPUT_TYPE_TELEPHONE ||
      client->GetTextInputMode() == ui::TEXT_INPUT_MODE_NUMERIC ||
      client->GetTextInputMode() == ui::TEXT_INPUT_MODE_DECIMAL;
}
}  // namespace
NativeKeyboard::NativeKeyboard(views::Widget* widget, views::Textfield* address,
    content::WebContents* contents, const base::FilePath& workdir,
    base::RepeatingCallback<void(std::u16string)> address_confirm)
    : content::WebContentsObserver(contents), widget_(widget), address_(address),
      mailbox_(std::make_shared<KeyboardMailbox>(workdir.value())),
      io_(base::ThreadPool::CreateSequencedTaskRunner(
          {base::MayBlock(), base::TaskPriority::USER_VISIBLE,
           base::TaskShutdownBehavior::BLOCK_SHUTDOWN})),
      address_confirm_(std::move(address_confirm)) {
  const auto* command = base::CommandLine::ForCurrentProcess();
  const auto bounds=widget_->GetWindowBoundsInScreen();
  phone_=LocalKeyboardDockedLayout(bounds.width(),bounds.height(),false,
      command->HasSwitch("pen-tall-display-ui"));
  bool required = command->HasSwitch("pen-runtime") || command->HasSwitch("pen-session");
  session_ = ResolveKeyboardSession(command->GetSwitchValueASCII("pen-session"), required,
      required ? std::string() : base::Uuid::GenerateRandomV4().AsLowercaseString());
  if (session_.empty()) LOG(ERROR) << "Pen keyboard disabled: invalid host session";
  input_method_ = widget_->GetInputMethod();
  if (input_method_) input_method_->AddObserver(this);
  widget_->GetNativeWindow()->AddPreTargetHandler(this,ui::EventTarget::Priority::kSystem);
  widget_->AddObserver(this);
}
NativeKeyboard::~NativeKeyboard() {
  Finish("cancelled", "window_destroyed");
  if (input_method_) input_method_->RemoveObserver(this);
  widget_->GetNativeWindow()->RemovePreTargetHandler(this);
  widget_->RemoveObserver(this);
  if (local_view_) widget_->GetContentsView()->RemoveChildViewT(local_view_.get());
}
void NativeKeyboard::OnFocus() {}
void NativeKeyboard::OnBlur() {
  local_default_revision_=0;
  ++clipboard_read_epoch_;
  // The external MiniApp IME may hide the host; that is not a cancellation.
  CancelTap();
  if (local_open_ && local_view_) {
    activation_contacts_.clear();
    key_contact_phone_=false;
    local_view_->CancelHeldKeys();
    local_view_->SetTouchBlocked(false);
  }
}
void NativeKeyboard::OnInputMethodDestroyed(const ui::InputMethod*) {
  Finish("cancelled", "input_method_destroyed");
  input_method_ = nullptr;
}
void NativeKeyboard::OnCaretBoundsChanged(const ui::TextInputClient*) {
  if (!id_.empty() && !CurrentTarget()) {
    if (IsDockedOpen()) { SchedulePhoneFocusCheck();return; }
    Finish("superseded", "focus_changed");
  }
  if (local_open_) { ScheduleLocalRefresh(false); return; }
  if (id_.empty()) TryOpen();
}
void NativeKeyboard::OnTextInputStateChanged(const ui::TextInputClient*) {
  // Even unchanged range and caret can describe a same-length replacement.
  if (local_open_ && CurrentTarget()) ScheduleLocalRefresh();
  else OnCaretBoundsChanged(nullptr);
}
void NativeKeyboard::SetWebInputBlocked(bool blocked) {
  web_input_blocked_ = blocked;
  if (blocked) CancelTap();
  if (blocked && !id_.empty() && !address_target_ && !editor_target_) Finish("cancelled", "native_panel_opened");
}
void NativeKeyboard::RegisterEditor(views::Textfield* field, std::string kind,
    base::RepeatingCallback<void(std::u16string)> confirm) {
  ClearEditor();
  editor_ = field->AsWeakPtr();
  editor_kind_ = std::move(kind);
  editor_confirm_ = std::move(confirm);
}
void NativeKeyboard::ClearEditor() {
  if (editor_target_ && !id_.empty()) Finish("superseded", "editor_closed");
  editor_.reset();
  editor_confirm_.Reset();
  editor_kind_.clear();
}
void NativeKeyboard::Activate(gfx::Point point, base::TimeTicks event_time) {
  if (!id_.empty() && !IsDockedOpen()) return;
  local_default_revision_=0;
  ++clipboard_read_epoch_;
  activated_ = base::TimeTicks::Now();
  activation_event_time_us_ = event_time.since_origin().InMicroseconds();
  activation_release_us_ = 0;
  activation_point_ = point + widget_->GetWindowBoundsInScreen().OffsetFromOrigin();
  retired_tap_frames_.clear();
  ++activation_;
  activation_pending_ = true;
}
void NativeKeyboard::CompleteTap(base::TimeTicks release) {
  if (!activation_pending_) return;
  activation_pending_ = false;
  activation_release_us_ = release.since_origin().InMicroseconds();
  evidence_retries_ = 3;
  activated_ = base::TimeTicks::Now();
  // Focus/text settle on release. DOWN alone cannot activate the keyboard.
  activation_timer_.Start(FROM_HERE, base::Milliseconds(80), this, &NativeKeyboard::TryOpen);
}
void NativeKeyboard::CancelTap() {
  activation_pending_ = false;
  consumed_activation_ = activation_;
  activation_timer_.Stop();
  retired_tap_frames_.clear();
}
void NativeKeyboard::RetireTapFrame(content::FrameTreeNodeId node) {
  if (activation_ == consumed_activation_) return;
  // An unrelated iframe can navigate before the renderer reports which frame
  // the tap focused. Keep only a bounded list for this activation and reject
  // a retired destination (or its descendants) once the web target is known.
  if (retired_tap_frames_.size() >= 64 && !retired_tap_frames_.contains(node)) {
    CancelTap();
    return;
  }
  retired_tap_frames_.insert(node);
}
void NativeKeyboard::OnTouchEvent(ui::TouchEvent* event) {
  if ((event->flags() & ui::EF_IS_SYNTHESIZED) &&
      event->type() != ui::EventType::kTouchCancelled) return;
  const int id = event->pointer_details().id;
  const gfx::Point screen=event->root_location()+widget_->GetWindowBoundsInScreen().OffsetFromOrigin();
  const auto type=event->type();
  const auto edge_event=type==ui::EventType::kTouchPressed?KeyboardEdgeContacts::Event::kDown:
      type==ui::EventType::kTouchReleased?KeyboardEdgeContacts::Event::kUp:
      type==ui::EventType::kTouchCancelled?KeyboardEdgeContacts::Event::kCancel:KeyboardEdgeContacts::Event::kMove;
  const bool over_keyboard=local_view_ && local_view_->ProtectedEdgeReady() &&
      DockedInputBounds().Contains(event->root_location());
  const bool consume_edge=edge_contacts_.Feed(edge_event,id,event->root_location().x(),
      event->root_location().y(),widget_->GetWindowBoundsInScreen().width(),PageToolsRightInset(),id_,over_keyboard);
  if(local_view_)local_view_->SetEdgeTapOnly(edge_contacts_.protected_group());
  if(consume_edge) {
    CancelTap();activation_contacts_.clear();key_contact_phone_=false;
    if(local_view_) {
      local_view_->CancelHeldKeys();
      local_view_->SetTouchBlocked(edge_contacts_.active());
    }
    event->StopPropagation();
    return;
  }
  if(event->type()==ui::EventType::kTouchPressed) {
    menu_contacts_.erase(id);
    if(views::TouchSelectionMenuRunnerViews::IsPointInRunningMenu(screen)) {
      menu_contacts_.insert(id);
      CancelTap();
      return;
    }
  } else if(menu_contacts_.contains(id)) {
    if(event->type()==ui::EventType::kTouchReleased ||
       event->type()==ui::EventType::kTouchCancelled)menu_contacts_.erase(id);
    return;
  }
  if ((event->type() == ui::EventType::kTouchReleased ||
       event->type() == ui::EventType::kTouchCancelled) && !activation_contacts_.count(id)) {
    if (local_open_ && !phone_) event->StopPropagation();
    return;  // A late terminal cannot cancel or complete a newer contact.
  }
  const bool over_keys=local_view_ && local_view_->GetBoundsInScreen().Contains(screen);
  if (local_open_ && (!phone_ || key_contact_phone_ ||
      (over_keys && event->type()==ui::EventType::kTouchPressed && activation_contacts_.empty()))) {
    if (event->type() == ui::EventType::kTouchPressed) {
      if (phone_) key_contact_phone_=true;
      activation_contacts_.insert(id);
      if (activation_contacts_.size() > 1 && local_view_) local_view_->SetTouchBlocked(true);
    } else if (event->type() == ui::EventType::kTouchReleased ||
               event->type() == ui::EventType::kTouchCancelled) {
      activation_contacts_.erase(id);
      if (activation_contacts_.empty()) key_contact_phone_=false;
      if (activation_contacts_.empty() && local_view_) local_view_->SetTouchBlocked(false);
      if (event->type() == ui::EventType::kTouchCancelled && local_view_)
        local_view_->CancelHeldKeys();
    }
    if (local_view_ && local_view_->HandleTouch(event)) event->StopPropagation();
    return;
  }
  if (event->type() == ui::EventType::kTouchPressed) {
    activation_contacts_.insert(id);
    if (activation_contacts_.size() == 1) Activate(event->root_location(), event->time_stamp()); else CancelTap();
  } else if (event->type() == ui::EventType::kTouchMoved) {
    const gfx::Point point = event->root_location() + widget_->GetWindowBoundsInScreen().OffsetFromOrigin();
    if ((point - activation_point_).LengthSquared() > 64) CancelTap();
  } else if (event->type() == ui::EventType::kTouchReleased) {
    activation_contacts_.erase(id);
    if (activation_contacts_.empty()) CompleteTap(event->time_stamp());
  } else if (event->type() == ui::EventType::kTouchCancelled) {
    activation_contacts_.erase(id); CancelTap();
  }
}
void NativeKeyboard::OnMouseEvent(ui::MouseEvent* event) {
  if(event->type()==ui::EventType::kMousePressed) {
    menu_mouse_contact_=false;
    const auto screen=event->root_location()+widget_->GetWindowBoundsInScreen().OffsetFromOrigin();
    if(views::TouchSelectionMenuRunnerViews::IsPointInRunningMenu(screen)) {
      menu_mouse_contact_=true;
      CancelTap();
      return;
    }
  } else if(menu_mouse_contact_) {
    if(event->type()==ui::EventType::kMouseReleased)menu_mouse_contact_=false;
    return;
  }
  if (local_open_ && (!phone_ || (local_view_ && local_view_->GetBoundsInScreen().Contains(
      event->root_location()+widget_->GetWindowBoundsInScreen().OffsetFromOrigin())))) return;
  if (event->flags() & ui::EF_IS_SYNTHESIZED) return;
  if (event->type() == ui::EventType::kMousePressed) Activate(event->root_location(), event->time_stamp());
  else if (event->type() == ui::EventType::kMouseReleased) CompleteTap(event->time_stamp());
  else if (event->type() == ui::EventType::kMouseDragged) {
    const gfx::Point point = event->root_location() + widget_->GetWindowBoundsInScreen().OffsetFromOrigin();
    if ((point - activation_point_).LengthSquared() > 64) CancelTap();
  }
}
void NativeKeyboard::OnFocusChangedInPage(const content::FocusedNodeDetails&) {
  if (IsDockedOpen()) { SchedulePhoneFocusCheck();return; }
  if (!id_.empty() && !address_target_ && !editor_target_) Finish("superseded", "editable_node_changed");
  TryOpen();
}
void NativeKeyboard::DidStartNavigation(content::NavigationHandle* navigation) {
  if (!navigation->IsSameDocument()) {
    if (navigation->IsInPrimaryMainFrame()) CancelTap();
    else RetireTapFrame(navigation->GetFrameTreeNodeId());
  }
  auto* frame = content::RenderFrameHost::FromID(frame_);
  if (!id_.empty() && !address_target_ && !editor_target_ &&
      (!navigation->IsSameDocument() || local_handoff_) &&
      (navigation->IsInPrimaryMainFrame() ||
       (frame && navigation->GetFrameTreeNodeId() == frame->GetFrameTreeNodeId())))
    Finish("superseded", "navigation");
}
void NativeKeyboard::RenderFrameDeleted(content::RenderFrameHost* frame) {
  RetireTapFrame(frame->GetFrameTreeNodeId());
  if (!id_.empty() && !address_target_ && !editor_target_ && frame->GetGlobalId() == frame_)
    Finish("superseded", "frame_deleted");
}
void NativeKeyboard::PrimaryMainFrameRenderProcessGone(base::TerminationStatus) {
  CancelTap();activation_contacts_.clear();activated_=base::TimeTicks();
  if(!id_.empty() && !address_target_ && !editor_target_) Finish("superseded","renderer_gone");
}
void NativeKeyboard::TryOpen() {
  const bool replacing=IsDockedOpen();
  if (session_.empty() || (!id_.empty() && !replacing) || activation_pending_ || !input_method_ || activation_ == consumed_activation_ ||
      activated_.is_null() || base::TimeTicks::Now() - activated_ < base::Milliseconds(80) ||
      base::TimeTicks::Now() - activated_ > base::Milliseconds(1500)) return;
  auto* client = input_method_->GetTextInputClient();
  if (!Editable(client)) return;
  const auto backend = base::CommandLine::ForCurrentProcess()->GetSwitchValueASCII("pen-keyboard-backend");
  if (!backend.empty() && backend != "local" && backend != "system") return;
  const bool local = backend != "system";
  auto* frame = web_contents()->GetFocusedFrame();
  const bool address = client == static_cast<ui::TextInputClient*>(address_.get());
  const bool editor = client == editor_.get();
  if ((address || editor) &&
      !static_cast<views::Textfield*>(client)->GetBoundsInScreen().Contains(activation_point_)) return;
  if (web_input_blocked_ && !address && !editor) return;
  if (!address && !editor && (!frame || !frame->IsRenderFrameLive())) return;
  int node = 0;
  if (!address && !editor) {
    for (auto* ancestor = frame; ancestor; ancestor = ancestor->GetParentOrOuterDocument()) {
      if (retired_tap_frames_.contains(ancestor->GetFrameTreeNodeId())) return;
    }
    auto constraint = content::GetPenTextInputConstraint(web_contents());
    const bool routed = constraint && constraint->frame == frame->GetGlobalId() &&
        activation_event_time_us_ > 0 && constraint->pointer_time_us > 0 &&
        (constraint->pointer_time_us == activation_event_time_us_ ||
         constraint->pointer_time_us == activation_release_us_);
    const bool focused_after_press = routed &&
        constraint->focus_time_us >= activation_event_time_us_ &&
        constraint->focus_time_us <= base::TimeTicks::Now().since_origin().InMicroseconds();
    if (!routed || (!constraint->pointer_hit && !focused_after_press)) {
      // TextInputState and the focus notification may arrive in either order.
      if (evidence_retries_ > 0 && !activation_timer_.IsRunning()) {
        --evidence_retries_;
        activation_timer_.Start(FROM_HERE, base::Milliseconds(180), this, &NativeKeyboard::TryOpen);
      }
      return;
    }
    node = constraint->node_id;
  }
  const auto next_frame=address || editor?content::GlobalRenderFrameHostId():frame->GetGlobalId();
  consumed_activation_ = activation_;
  if (replacing && client==target_.get() && frame_==next_frame && web_node_id_==node) return;
  address_target_=address;editor_target_=editor;web_node_id_=node;
  target_ = client->AsWeakPtr();
  frame_ = next_frame;
  id_ = base::Uuid::GenerateRandomV4().AsLowercaseString();
  const bool latin = address_target_ || client->GetTextInputType() == ui::TEXT_INPUT_TYPE_URL ||
      client->GetTextInputType() == ui::TEXT_INPUT_TYPE_EMAIL;
  if (local) {
    // These handles belong to the covered editor, not the keyboard preview.
    if (!phone_ && (address_target_ || editor_target_))
      static_cast<views::Textfield*>(client)->DestroyTouchSelection();
    OpenLocal(latin, Numeric(client),replacing);
    return;
  }
  OpenSystem();
}
void NativeKeyboard::SchedulePhoneFocusCheck() {
  if (!phone_focus_timer_.IsRunning())
    phone_focus_timer_.Start(FROM_HERE,base::Milliseconds(250),this,&NativeKeyboard::CheckPhoneFocus);
}
void NativeKeyboard::CheckPhoneFocus() {
  if (!IsDockedOpen()) return;
  if (activation_pending_) return;
  auto self=weak_factory_.GetWeakPtr();
  const auto request=id_;
  TryOpen();
  if (!self || id_!=request || !IsDockedOpen() || CurrentTarget()) return;
  // The renderer may publish the newly focused node before its matching tap.
  // Finish cancels activation_timer_, so let the existing bounded retry finish.
  if (activation_!=consumed_activation_ && activation_timer_.IsRunning()) {
    SchedulePhoneFocusCheck();
    return;
  }
  Finish("superseded", "docked_focus_changed");
}
void NativeKeyboard::OpenSystem() {
  if (id_.empty() || !system_id_.empty()) return;
  if (!CurrentTarget()) { Finish("superseded", "focus_changed"); return; }
  if (local_handoff_ && !LocalSnapshotCurrent()) {
    Finish("superseded", "local_snapshot_changed"); return;
  }
  std::u16string text;
  gfx::Range selection;
  if (!ReadText(&text)) {
    if (local_handoff_) ResumeLocal();
    else Finish("failed", "surrounding_text_unavailable");
    return;
  }
  auto* client = target_.get();
  if (!client->GetEditableSelectionRange(&selection)) selection = gfx::Range::InvalidRange();
  // The official editor starts with the visible pending value and original
  // UTF-16 selection, including raw preedit. Only clear verification uses the
  // separate composition-free baseline; suspension must not edit the client.
  system_text_ = text;
  if (local_handoff_ && local_handoff_->composition.IsValid()) {
    const auto& composition = local_handoff_->composition;
    system_text_.erase(composition.GetMin(), composition.length());
  }
  system_id_ = base::Uuid::GenerateRandomV4().AsLowercaseString();
  queue_ = KeyboardQueue();
  projector_ = KeyboardTextProjector();
  rejected_session_logged_ = false;
  opening_ = true;
  expires_ = base::TimeTicks::Now() + base::Seconds(120);
  int maximum = -1;
  if (!address_target_ && !editor_target_) {
    auto constraint = content::GetPenTextInputConstraint(web_contents());
    if (!constraint || constraint->frame != frame_ || constraint->node_id != web_node_id_) {
      Finish("superseded", "focus_changed"); return;
    }
    maximum = constraint->max_length;
  }
  const bool latin = address_target_ || client->GetTextInputType() == ui::TEXT_INPUT_TYPE_URL ||
      client->GetTextInputType() == ui::TEXT_INPUT_TYPE_EMAIL;
  base::DictValue request;
  request.Set("id", system_id_);
  request.Set("session", session_);
  const std::string kind = editor_target_ ? editor_kind_ : address_target_ ? "address" : "web_input";
  request.Set("kind", kind);
  request.Set("text", base::UTF16ToUTF8(text));
  if (selection.IsValid() &&
      KeyboardUtf16Boundary(text, selection.start()) && KeyboardUtf16Boundary(text, selection.end())) {
    request.Set("selectionStart", static_cast<int>(selection.start()));
    request.Set("selectionEnd", static_cast<int>(selection.end()));
    request.Set("selectionUnit", "utf16");
  }
  request.Set("placeholder", "");
  request.Set("inputType", Numeric(client) ? "Number" : (latin ? "EnUSPreferred" : "ZhCNPreferred"));
  request.Set("maxlength", KeyboardMaximumHint(maximum, text.size()));
  if (!address_target_ && !editor_target_) request.Set("htmlMaxlength", maximum);
  request.Set("multiLinesEditVisible", client->GetTextInputType() == ui::TEXT_INPUT_TYPE_TEXT_AREA ||
      client->GetTextInputType() == ui::TEXT_INPUT_TYPE_CONTENT_EDITABLE);
  request.Set("confirmButtonDisabledOnTextEmpty", false);
  LOG(WARNING) << "Pen keyboard request id=" << system_id_ << " kind=" << kind;
  // Bound publish latency too, not just the time after Open's reply.
  poll_timer_.Start(FROM_HERE, base::Milliseconds(50), this, &NativeKeyboard::Poll);
  io_->PostTaskAndReplyWithResult(FROM_HERE,
      base::BindOnce(&KeyboardMailbox::Open, mailbox_, system_id_, Json(request)),
      base::BindOnce(&NativeKeyboard::OnOpened, weak_factory_.GetWeakPtr(), system_id_));
}
bool NativeKeyboard::CurrentTarget() const {
  if (!target_ || !input_method_ || input_method_->GetTextInputClient() != target_.get() ||
      !Editable(target_.get())) return false;
  if (address_target_) return target_.get() == static_cast<ui::TextInputClient*>(address_.get());
  if (editor_target_) return target_.get() == editor_.get();
  auto* frame = web_contents()->GetFocusedFrame();
  auto constraint = content::GetPenTextInputConstraint(web_contents());
  return frame && frame->IsRenderFrameLive() && frame->GetGlobalId() == frame_ && constraint &&
      constraint->frame == frame_ && constraint->node_id == web_node_id_;
}
bool NativeKeyboard::ReadText(std::u16string* text) const {
  KeyboardPerformance::Scope measure(performance_.get(),KeyboardPerformance::kRead);
  gfx::Range range;
  return CurrentTarget() && target_->GetTextRange(&range) && range.IsValid() &&
      range.GetMin() == 0 && range.length() <= 32768 && target_->GetTextFromRange(range, text);
}
bool NativeKeyboard::CanInsertLocalWhole(size_t units) const {
  if (units>32768 || !CurrentTarget()) return false;
  if (address_target_ || editor_target_) return true;
  const auto constraint=content::GetPenTextInputConstraint(web_contents());
  if (!constraint || constraint->frame!=frame_ || constraint->node_id!=web_node_id_) return false;
  if (constraint->max_length<0) return true;
  gfx::Range text,replaced;
  if (!target_->GetTextRange(&text) || !text.IsValid() ||
      !(target_->HasCompositionText() ? target_->GetCompositionTextRange(&replaced) :
                                       target_->GetEditableSelectionRange(&replaced)) ||
      !replaced.IsValid() || replaced.GetMin()<text.GetMin() ||
      replaced.GetMax()>text.GetMax()) return false;
  const size_t retained=text.length()-replaced.length();
  const size_t maximum=constraint->max_length;
  return retained<=maximum && units<=maximum-retained;
}
void NativeKeyboard::OnOpened(std::string id, bool successful) {
  if (id != system_id_ || system_id_.empty()) return;
  opening_ = false;
  if (!CurrentTarget()) { Finish("superseded", "focus_changed"); return; }
  if (local_handoff_ && !queue_.terminal() && !LocalSnapshotCurrent()) {
    Finish("superseded", "local_snapshot_changed"); return;
  }
  if (!successful) { EndSystem("failed", "request_publish_failed", true); return; }
  Poll();
}
void NativeKeyboard::Poll() {
  if (system_id_.empty()) return;
  if (!CurrentTarget()) { Finish("superseded", "focus_changed"); return; }
  if (local_handoff_ && !queue_.terminal() && !LocalSnapshotCurrent()) {
    Finish("superseded", "local_snapshot_changed"); return;
  }
  if (base::TimeTicks::Now() >= expires_) {
    if (queue_.terminal()) Finish("expired", "timeout");
    else EndSystem("expired", "timeout", true);
    return;
  }
  if (opening_ || poll_inflight_ || queue_.terminal()) return;
  poll_inflight_ = true;
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(&KeyboardMailbox::Poll, mailbox_, system_id_),
      base::BindOnce(&NativeKeyboard::OnReply, weak_factory_.GetWeakPtr(), system_id_));
}
void NativeKeyboard::OnReply(std::string id, KeyboardMailbox::Reply reply) {
  if (id != system_id_ || system_id_.empty()) return;
  poll_inflight_ = false;
  if (!CurrentTarget()) { Finish("superseded", "focus_changed"); return; }
  if (local_handoff_ && !queue_.terminal() && !LocalSnapshotCurrent()) {
    Finish("superseded", "local_snapshot_changed"); return;
  }
  if (base::TimeTicks::Now() >= expires_) {
    if (queue_.terminal()) Finish("expired", "timeout");
    else EndSystem("expired", "timeout", true);
    return;
  }
  if (queue_.terminal()) return;
  if (reply.kind == KeyboardMailbox::Reply::kNone) return;
  if (reply.kind == KeyboardMailbox::Reply::kError) {
    EndSystem("failed", "response_read_failed", true); return;
  }
  auto payload = base::JSONReader::ReadDict(reply.payload, base::JSON_PARSE_RFC);
  const std::string* supplied_session = payload ? payload->FindString("session") : nullptr;
  if (!supplied_session || !KeyboardReplySessionMatches(session_, *supplied_session)) {
    if (!rejected_session_logged_) LOG(WARNING) << "Pen keyboard rejected stale response id=" << system_id_;
    rejected_session_logged_ = true;
    return;
  }
  if (reply.kind == KeyboardMailbox::Reply::kCancel) {
    EndSystem("cancelled", "user_cancelled", true); return;
  }
  const std::string* text = payload ? payload->FindString("text") : nullptr;
  int sequence = payload ? payload->FindInt("sequence").value_or(-1) : -1;
  if (!text || sequence < 0 || text->size() > 65536 || !base::IsStringUTF8(*text)) {
    EndSystem("failed", "invalid_response", true); return;
  }
  // Handoff updates are speculative system-editor state, not native edits.
  // Keep the legacy diagnostic system-only incremental path unchanged.
  // A terminal always carries its own text, even empty/older-sequence text.
  const bool terminal = reply.kind == KeyboardMailbox::Reply::kConfirm;
  if (queue_.Offer(sequence, *text, terminal) && (terminal || !local_handoff_)) ApplyNext();
}
void NativeKeyboard::ApplyNext() {
  if (applying_ || system_id_.empty() || (local_handoff_ && !queue_.terminal())) return;
  if (!CurrentTarget()) { Finish("superseded", "focus_changed"); return; }
  if (local_handoff_ && local_composing_) {
    if (!LocalSnapshotCurrent()) {
      Finish("superseded", "local_snapshot_changed"); return;
    }
    auto owner = weak_factory_.GetWeakPtr(); const auto request = system_id_;
    local_composing_ = false;
    system_clearing_composition_ = true;
    verify_deadline_ = base::TimeTicks::Now() + base::Milliseconds(1500);
    target_->ClearCompositionText();
    if (!owner || owner->system_id_ != request) return;
    // Web IME cancellation is asynchronous; range math must use the settled
    // committed value, not the old surrounding text containing raw preedit.
    verify_timer_.Start(FROM_HERE, base::Milliseconds(25), this, &NativeKeyboard::ApplyNext);
    return;
  }
  if (system_clearing_composition_) {
    std::u16string current;
    if (!ReadText(&current) || current != system_text_ || target_->HasCompositionText()) {
      if (base::TimeTicks::Now() >= verify_deadline_) Finish("failed", "composition_not_cleared");
      return;
    }
    system_clearing_composition_ = false;
    verify_timer_.Stop();
  } else if (local_handoff_) {
    if (!LocalSnapshotCurrent()) {
      Finish("superseded", "local_snapshot_changed"); return;
    }
  }
  auto next = queue_.Take();
  if (!next) return;
  std::u16string current;
  gfx::Range range;
  if (!ReadText(&current) || !target_->GetTextRange(&range)) {
    Finish("failed", "surrounding_text_unavailable"); return;
  }
  applying_ = std::move(next);
  const auto requested = base::UTF8ToUTF16(applying_->text);
  if (requested.size() > 32768) { Finish("failed", "input_too_long"); return; }
  int maximum = -1;
  if (!address_target_ && !editor_target_) {
    auto constraint = content::GetPenTextInputConstraint(web_contents());
    if (!constraint || constraint->frame != frame_ || constraint->node_id != web_node_id_) {
      Finish("superseded", "focus_changed"); return;
    }
    maximum = constraint->max_length;
  }
  applying_maximum_ = maximum;
  const auto edit = projector_.Prepare(current, requested, maximum);
  expected_ = current;
  expected_.replace(edit.start, edit.end-edit.start, edit.text);
  limited_ = expected_ != requested;
  verify_deadline_ = base::TimeTicks::Now() + base::Milliseconds(1500);
  verified_since_ = base::TimeTicks();
  const auto owner = weak_factory_.GetWeakPtr();
  const std::string request = system_id_;
  const auto result = ApplyKeyboardEdit(edit, current != expected_,
      [owner, request] { return owner && owner->system_id_ == request && owner->CurrentTarget(); },
      [owner](size_t start, size_t end) {
        return owner->target_->SetEditableSelectionRange(gfx::Range(start, end));
      },
      [owner](const std::u16string& text) {
        if (text.empty()) owner->target_->ExtendSelectionAndDelete(0, 0);
        else owner->target_->InsertText(text, ui::TextInputClient::InsertTextCursorBehavior::kMoveCursorAfterText);
      });
  if (!owner || owner->system_id_ != request) return;
  if (result == KeyboardApplyResult::kSuperseded) {
    Finish("superseded", "focus_changed_during_edit"); return;
  }
  if (result == KeyboardApplyResult::kSelectionUnsupported) {
    Finish("failed", "selection_unsupported"); return;
  }
  verify_timer_.Start(FROM_HERE, base::Milliseconds(25), this, &NativeKeyboard::Verify);
}
void NativeKeyboard::Verify() {
  if (!applying_ || id_.empty()) return;
  std::u16string observed;
  if (!ReadText(&observed)) { Finish("superseded", "target_unavailable"); return; }
  if (observed != expected_) {
    verified_since_ = base::TimeTicks();
    if (base::TimeTicks::Now() >= verify_deadline_) Finish("failed", "value_not_verified");
    return;
  }
  if (verified_since_.is_null()) verified_since_ = base::TimeTicks::Now();
  if (base::TimeTicks::Now() - verified_since_ < base::Milliseconds(50)) return;
  LOG(INFO) << "Pen keyboard verified id=" << system_id_ << " sequence=" << applying_->sequence
            << " terminal=" << applying_->terminal << " units=" << observed.size();
  bool terminal = applying_->terminal;
  projector_.Commit(base::UTF8ToUTF16(applying_->text), applying_maximum_, expected_);
  applying_.reset();
  verify_timer_.Stop();
  if (terminal) {
    bool address = address_target_;
    const auto owner = weak_factory_.GetWeakPtr();
    auto address_callback = address_confirm_;
    auto editor_callback = editor_target_ ? editor_confirm_ : base::RepeatingCallback<void(std::u16string)>();
    Finish("confirmed", limited_ ? "native_limit_verified" : "native_value_verified");
    if (!owner) return;
    if (address && address_callback) address_callback.Run(std::move(observed));
    else if (editor_callback) editor_callback.Run(std::move(observed));
  } else ApplyNext();
}
void NativeKeyboard::EndSystem(const char* status, const char* detail, bool resume_local) {
  if (system_id_.empty()) return;
  LOG(WARNING) << "Pen keyboard completion id=" << system_id_ << " status=" << status << " reason=" << detail;
  base::DictValue completion;
  completion.Set("id", system_id_);
  completion.Set("session", session_);
  completion.Set("status", status);
  completion.Set("detail", detail);
  io_->PostTask(FROM_HERE, base::BindOnce([](std::shared_ptr<KeyboardMailbox> mailbox,
                                          std::string id, std::string payload) {
    if (!mailbox->CompleteWithRetry(id, payload, [](unsigned delay_ms) {
          base::PlatformThread::Sleep(base::Milliseconds(delay_ms));
        }))
      LOG(ERROR) << "Pen keyboard completion publish failed id=" << id;
  }, mailbox_, system_id_, Json(completion)));
  // Retire ownership before any view/IME callback can re-enter the controller.
  system_id_.clear();
  applying_.reset();
  limited_ = false;
  system_text_.clear();
  system_clearing_composition_ = false;
  projector_ = KeyboardTextProjector();
  queue_ = KeyboardQueue();
  poll_inflight_ = opening_ = false;
  poll_timer_.Stop();
  verify_timer_.Stop();
  activation_timer_.Stop();
  if (resume_local) {
    if (local_handoff_) ResumeLocal();
    else Finish(status, detail);
  }
}
void NativeKeyboard::Finish(const char* status, const char* detail) {
  if (id_.empty()) return;
  CancelTap();
  if (!system_id_.empty()) EndSystem(status, detail, false);
  if (local_open_ || local_handoff_) { CloseLocal(status, detail); return; }
  id_.clear();
  target_.reset();
  web_node_id_ = 0;
}
}  // namespace pen
