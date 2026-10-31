// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
#include "pen_browser/pen_native_keyboard.h"
#include "pen_browser/pen_keyboard_edit.h"
#include "pen_browser/pen_keyboard_session.h"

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
  bool required = command->HasSwitch("pen-runtime") || command->HasSwitch("pen-session");
  session_ = ResolveKeyboardSession(command->GetSwitchValueASCII("pen-session"), required,
      required ? std::string() : base::Uuid::GenerateRandomV4().AsLowercaseString());
  if (session_.empty()) LOG(ERROR) << "Pen keyboard disabled: invalid host session";
  input_method_ = widget_->GetInputMethod();
  if (input_method_) input_method_->AddObserver(this);
  widget_->GetNativeWindow()->AddPreTargetHandler(this);
}
NativeKeyboard::~NativeKeyboard() {
  Finish("cancelled", "window_destroyed");
  if (input_method_) input_method_->RemoveObserver(this);
  widget_->GetNativeWindow()->RemovePreTargetHandler(this);
}
void NativeKeyboard::OnFocus() {}
void NativeKeyboard::OnBlur() {
  // The external MiniApp IME may hide the host; that is not a cancellation.
  activation_timer_.Stop();
}
void NativeKeyboard::OnInputMethodDestroyed(const ui::InputMethod*) {
  Finish("cancelled", "input_method_destroyed");
  input_method_ = nullptr;
}
void NativeKeyboard::OnCaretBoundsChanged(const ui::TextInputClient*) {
  if (!id_.empty() && !CurrentTarget()) Finish("superseded", "focus_changed");
  if (id_.empty()) TryOpen();
}
void NativeKeyboard::OnTextInputStateChanged(const ui::TextInputClient*) {
  OnCaretBoundsChanged(nullptr);
}
void NativeKeyboard::SetWebInputBlocked(bool blocked) {
  web_input_blocked_ = blocked;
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
void NativeKeyboard::Activate(gfx::Point point) {
  if (!id_.empty()) return;
  activated_ = base::TimeTicks::Now();
  activation_point_ = point + widget_->GetWindowBoundsInScreen().OffsetFromOrigin();
  ++activation_;
  activation_pending_ = true;
}
void NativeKeyboard::CompleteTap() {
  if (!activation_pending_) return;
  activation_pending_ = false;
  activated_ = base::TimeTicks::Now();
  // Focus/text settle on release. DOWN alone cannot activate the keyboard.
  activation_timer_.Start(FROM_HERE, base::Milliseconds(80), this, &NativeKeyboard::TryOpen);
}
void NativeKeyboard::CancelTap() {
  activation_pending_ = false;
  consumed_activation_ = activation_;
  activation_timer_.Stop();
}
void NativeKeyboard::OnTouchEvent(ui::TouchEvent* event) {
  if (event->flags() & ui::EF_IS_SYNTHESIZED) return;
  const int id = event->pointer_details().id;
  if (event->type() == ui::EventType::kTouchPressed) {
    activation_contacts_.insert(id);
    if (activation_contacts_.size() == 1) Activate(event->root_location()); else CancelTap();
  } else if (event->type() == ui::EventType::kTouchMoved) {
    const gfx::Point point = event->root_location() + widget_->GetWindowBoundsInScreen().OffsetFromOrigin();
    if ((point - activation_point_).LengthSquared() > 64) CancelTap();
  } else if (event->type() == ui::EventType::kTouchReleased) {
    activation_contacts_.erase(id);
    if (activation_contacts_.empty()) CompleteTap();
  } else if (event->type() == ui::EventType::kTouchCancelled) {
    activation_contacts_.erase(id); CancelTap();
  }
}
void NativeKeyboard::OnMouseEvent(ui::MouseEvent* event) {
  if (event->flags() & ui::EF_IS_SYNTHESIZED) return;
  if (event->type() == ui::EventType::kMousePressed) Activate(event->root_location());
  else if (event->type() == ui::EventType::kMouseReleased) CompleteTap();
  else if (event->type() == ui::EventType::kMouseDragged) {
    const gfx::Point point = event->root_location() + widget_->GetWindowBoundsInScreen().OffsetFromOrigin();
    if ((point - activation_point_).LengthSquared() > 64) CancelTap();
  }
}
void NativeKeyboard::OnFocusChangedInPage(const content::FocusedNodeDetails&) {
  if (!id_.empty() && !address_target_ && !editor_target_) Finish("superseded", "editable_node_changed");
  TryOpen();
}
void NativeKeyboard::DidStartNavigation(content::NavigationHandle* navigation) {
  auto* frame = content::RenderFrameHost::FromID(frame_);
  if (!id_.empty() && !address_target_ && !editor_target_ && !navigation->IsSameDocument() &&
      (navigation->IsInPrimaryMainFrame() ||
       (frame && navigation->GetFrameTreeNodeId() == frame->GetFrameTreeNodeId())))
    Finish("superseded", "navigation");
}
void NativeKeyboard::RenderFrameDeleted(content::RenderFrameHost* frame) {
  if (!id_.empty() && !address_target_ && !editor_target_ && frame->GetGlobalId() == frame_)
    Finish("superseded", "frame_deleted");
}
void NativeKeyboard::PrimaryMainFrameRenderProcessGone(base::TerminationStatus) {
  CancelTap();activation_contacts_.clear();activated_=base::TimeTicks();
  if(!id_.empty() && !address_target_ && !editor_target_) Finish("superseded","renderer_gone");
}
void NativeKeyboard::TryOpen() {
  if (session_.empty() || !id_.empty() || activation_pending_ || !input_method_ || activation_ == consumed_activation_ ||
      activated_.is_null() || base::TimeTicks::Now() - activated_ < base::Milliseconds(80) ||
      base::TimeTicks::Now() - activated_ > base::Milliseconds(1500)) return;
  auto* client = input_method_->GetTextInputClient();
  if (!Editable(client)) return;
  gfx::Range range;
  std::u16string text;
  if (!client->GetTextRange(&range) || !range.IsValid() || range.GetMin() != 0 ||
      range.length() > 32768 || !client->GetTextFromRange(range, &text)) return;
  auto* frame = web_contents()->GetFocusedFrame();
  address_target_ = client == static_cast<ui::TextInputClient*>(address_.get());
  editor_target_ = client == editor_.get();
  if (address_target_ && !address_->GetBoundsInScreen().Contains(activation_point_)) return;
  if (web_input_blocked_ && !address_target_ && !editor_target_) return;
  if (!address_target_ && !editor_target_ && (!frame || !frame->IsRenderFrameLive())) return;
  int maximum = -1;
  web_node_id_ = 0;
  if (!address_target_ && !editor_target_) {
    auto constraint = content::GetPenTextInputConstraint(web_contents());
    if (!constraint || constraint->frame != frame->GetGlobalId()) return;
    web_node_id_ = constraint->node_id;
    maximum = constraint->max_length;
  }
  target_ = client->AsWeakPtr();
  frame_ = address_target_ || editor_target_ ? content::GlobalRenderFrameHostId() : frame->GetGlobalId();
  consumed_activation_ = activation_;
  id_ = base::Uuid::GenerateRandomV4().AsLowercaseString();
  queue_ = KeyboardQueue();
  rejected_session_logged_ = false;
  opening_ = true;
  expires_ = base::TimeTicks::Now() + base::Seconds(120);
  base::DictValue request;
  request.Set("id", id_);
  request.Set("session", session_);
  const std::string kind = editor_target_ ? editor_kind_ : address_target_ ? "address" : "web_input";
  request.Set("kind", kind);
  request.Set("text", base::UTF16ToUTF8(text));
  gfx::Range selection;
  if (client->GetEditableSelectionRange(&selection) && selection.IsValid() &&
      KeyboardUtf16Boundary(text, selection.start()) && KeyboardUtf16Boundary(text, selection.end())) {
    request.Set("selectionStart", static_cast<int>(selection.start()));
    request.Set("selectionEnd", static_cast<int>(selection.end()));
    request.Set("selectionUnit", "utf16");
  }
  request.Set("placeholder", "");
  bool latin = address_target_ || client->GetTextInputType() == ui::TEXT_INPUT_TYPE_URL ||
      client->GetTextInputType() == ui::TEXT_INPUT_TYPE_EMAIL;
  request.Set("inputType", Numeric(client) ? "Number" : (latin ? "EnUSPreferred" : "ZhCNPreferred"));
  request.Set("maxlength", KeyboardMaximumHint(maximum, text.size()));
  if (!address_target_ && !editor_target_) request.Set("htmlMaxlength", maximum);
  request.Set("multiLinesEditVisible", client->GetTextInputType() == ui::TEXT_INPUT_TYPE_TEXT_AREA ||
      client->GetTextInputType() == ui::TEXT_INPUT_TYPE_CONTENT_EDITABLE);
  request.Set("confirmButtonDisabledOnTextEmpty", false);
  LOG(WARNING) << "Pen keyboard request id=" << id_ << " kind=" << kind;
  io_->PostTaskAndReplyWithResult(FROM_HERE,
      base::BindOnce(&KeyboardMailbox::Open, mailbox_, id_, Json(request)),
      base::BindOnce(&NativeKeyboard::OnOpened, weak_factory_.GetWeakPtr(), id_));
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
  gfx::Range range;
  return CurrentTarget() && target_->GetTextRange(&range) && range.IsValid() &&
      range.GetMin() == 0 && range.length() <= 32768 && target_->GetTextFromRange(range, text);
}
void NativeKeyboard::OnOpened(std::string id, bool successful) {
  if (id != id_) return;
  opening_ = false;
  if (!successful) { Finish("failed", "request_publish_failed"); return; }
  poll_timer_.Start(FROM_HERE, base::Milliseconds(50), this, &NativeKeyboard::Poll);
  Poll();
}
void NativeKeyboard::Poll() {
  if (id_.empty()) return;
  if (!CurrentTarget()) { Finish("superseded", "focus_changed"); return; }
  if (base::TimeTicks::Now() >= expires_) { Finish("expired", "timeout"); return; }
  if (opening_ || poll_inflight_ || queue_.terminal()) return;
  poll_inflight_ = true;
  io_->PostTaskAndReplyWithResult(FROM_HERE, base::BindOnce(&KeyboardMailbox::Poll, mailbox_, id_),
      base::BindOnce(&NativeKeyboard::OnReply, weak_factory_.GetWeakPtr(), id_));
}
void NativeKeyboard::OnReply(std::string id, KeyboardMailbox::Reply reply) {
  if (id != id_) return;
  poll_inflight_ = false;
  if (reply.kind == KeyboardMailbox::Reply::kNone) return;
  if (reply.kind == KeyboardMailbox::Reply::kError) {
    Finish("failed", "response_read_failed"); return;
  }
  auto payload = base::JSONReader::ReadDict(reply.payload, base::JSON_PARSE_RFC);
  const std::string* supplied_session = payload ? payload->FindString("session") : nullptr;
  if (!supplied_session || !KeyboardReplySessionMatches(session_, *supplied_session)) {
    if (!rejected_session_logged_) LOG(WARNING) << "Pen keyboard rejected stale response id=" << id_;
    rejected_session_logged_ = true;
    return;
  }
  if (reply.kind == KeyboardMailbox::Reply::kCancel) {
    Finish("cancelled", "user_cancelled"); return;
  }
  const std::string* text = payload ? payload->FindString("text") : nullptr;
  int sequence = payload ? payload->FindInt("sequence").value_or(-1) : -1;
  if (!text || sequence < 0 || text->size() > 65536 || !base::IsStringUTF8(*text)) {
    Finish("failed", "invalid_response"); return;
  }
  if (queue_.Offer(sequence, *text, reply.kind == KeyboardMailbox::Reply::kConfirm)) ApplyNext();
}
void NativeKeyboard::ApplyNext() {
  if (applying_ || id_.empty()) return;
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
  const std::string request = id_;
  const auto result = ApplyKeyboardEdit(edit, current != expected_,
      [owner, request] { return owner && owner->id_ == request && owner->CurrentTarget(); },
      [owner](size_t start, size_t end) {
        return owner->target_->SetEditableSelectionRange(gfx::Range(start, end));
      },
      [owner](const std::u16string& text) {
        if (text.empty()) owner->target_->ExtendSelectionAndDelete(0, 0);
        else owner->target_->InsertText(text, ui::TextInputClient::InsertTextCursorBehavior::kMoveCursorAfterText);
      });
  if (!owner || owner->id_ != request) return;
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
  LOG(INFO) << "Pen keyboard verified id=" << id_ << " sequence=" << applying_->sequence
            << " terminal=" << applying_->terminal << " units=" << observed.size();
  bool terminal = applying_->terminal;
  projector_.Commit(base::UTF8ToUTF16(applying_->text), applying_maximum_, expected_);
  applying_.reset();
  verify_timer_.Stop();
  if (terminal) {
    bool address = address_target_;
    auto editor_callback = editor_target_ ? editor_confirm_ : base::RepeatingCallback<void(std::u16string)>();
    Finish("confirmed", limited_ ? "native_limit_verified" : "native_value_verified");
    if (address && address_confirm_) address_confirm_.Run(std::move(observed));
    else if (editor_callback) editor_callback.Run(std::move(observed));
  } else ApplyNext();
}
void NativeKeyboard::Finish(const char* status, const char* detail) {
  if (id_.empty()) return;
  LOG(WARNING) << "Pen keyboard completion id=" << id_ << " status=" << status << " reason=" << detail;
  base::DictValue completion;
  completion.Set("id", id_);
  completion.Set("session", session_);
  completion.Set("status", status);
  completion.Set("detail", detail);
  io_->PostTask(FROM_HERE, base::BindOnce([](std::shared_ptr<KeyboardMailbox> mailbox,
                                          std::string id, std::string payload) {
    if (!mailbox->CompleteWithRetry(id, payload, [](unsigned delay_ms) {
          base::PlatformThread::Sleep(base::Milliseconds(delay_ms));
        }))
      LOG(ERROR) << "Pen keyboard completion publish failed id=" << id;
  }, mailbox_, id_, Json(completion)));
  id_.clear();
  target_.reset();
  applying_.reset();
  web_node_id_ = 0;
  limited_ = false;
  projector_ = KeyboardTextProjector();
  queue_ = KeyboardQueue();
  poll_inflight_ = opening_ = false;
  poll_timer_.Stop();
  verify_timer_.Stop();
  activation_timer_.Stop();
}
}  // namespace pen
