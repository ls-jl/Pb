// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// Input behavior is adapted from PenChat (Apache-2.0); see
// input_method/licenses/PenChat-NOTICE.
#include "pen_browser/pen_native_keyboard.h"
#include "pen_browser/pen_keyboard_emoji.h"
#include "pen_browser/pen_keyboard_grapheme.h"
#include "base/i18n/break_iterator.h"
#include "pen_browser/pen_local_keyboard_view.h"
#include "pen_browser/pen_local_keyboard_surface.h"
#include "pen_browser/pen_local_keyboard_theme.h"
#include "pen_browser/pen_orientation_client.h"
#include "pen_browser/pen_browser_context.h"

#include <algorithm>
#include <array>
#include <cstdlib>
#include <string_view>
#include "base/base_paths.h"
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/functional/callback_helpers.h"
#include "base/logging.h"
#include "base/path_service.h"
#include "base/strings/string_number_conversions.h"
#include "base/strings/string_util.h"
#include "base/strings/utf_string_conversions.h"
#include "base/task/thread_pool.h"
#include "content/public/browser/browser_context.h"
#include "content/public/browser/pen_text_input_constraint.h"
#include "content/public/browser/render_frame_host.h"
#include "content/public/browser/web_contents.h"
#include "content/browser/renderer_host/render_widget_host_view_base.h"
#include "pen_browser/pen_centered_ime.mojom.h"
#include "mojo/public/cpp/bindings/associated_remote.h"
#include "third_party/blink/public/common/associated_interfaces/associated_interface_provider.h"
#include "ui/aura/window.h"
#include "ui/compositor/layer.h"
#include "ui/compositor/compositor.h"
#include "ui/compositor/layer_animator.h"
#include "ui/compositor/scoped_layer_animation_settings.h"
#include "ui/gfx/animation/tween.h"
#include "ui/base/clipboard/clipboard.h"
#include "ui/base/clipboard/clipboard_constants.h"
#include "ui/base/clipboard/scoped_clipboard_writer.h"
#include "ui/gfx/geometry/insets.h"
#include "ui/base/ime/composition_text.h"
#include "ui/base/ime/constants.h"
#include "ui/base/ime/input_method.h"
#include "ui/base/ime/text_input_client.h"
#include "ui/base/ime/text_input_flags.h"
#include "ui/base/ime/text_edit_commands.h"
#include "ui/events/event.h"
#include "ui/events/keycodes/keyboard_codes.h"
#include "ui/gfx/geometry/transform.h"
#include "ui/views/controls/textfield/textfield.h"
#include "ui/views/view.h"
#include "ui/views/widget/widget.h"

namespace content {
CONTENT_EXPORT void SetPenDockedKeyboardInsets(RenderWidgetHostView*,const gfx::Insets&);
}

namespace pen {
namespace {
bool Sensitive(ui::TextInputClient* client) {
  return client->GetTextInputType() == ui::TEXT_INPUT_TYPE_PASSWORD ||
      (client->GetTextInputFlags() & (ui::TEXT_INPUT_FLAG_HAS_BEEN_PASSWORD |
                                    ui::TEXT_INPUT_FLAG_HAS_BEEN_CUSTOM_PASSWORD));
}
bool EmojiAllowed(ui::TextInputClient* client) {
  const auto type=client->GetTextInputType();
  const auto mode=client->GetTextInputMode();
  return !Sensitive(client) && !(client->GetTextInputFlags() & kPenOneTimeCodeFlag) &&
      type!=ui::TEXT_INPUT_TYPE_NUMBER &&
      type!=ui::TEXT_INPUT_TYPE_TELEPHONE && mode!=ui::TEXT_INPUT_MODE_NUMERIC &&
      mode!=ui::TEXT_INPUT_MODE_DECIMAL && mode!=ui::TEXT_INPUT_MODE_TEL;
}
}  // namespace
bool NativeKeyboard::IsLocalOpen() const { return local_open_; }

void NativeKeyboard::SetLocalUi(bool dark, base::RepeatingClosure changed) {
  local_dark_ = dark;
  if (changed) local_changed_ = std::move(changed);
  if (local_open_) RefreshLocalState(false);
}

void NativeKeyboard::SetLocalChinesePreference(int layout,
    base::RepeatingCallback<void(int)> remember) {
  local_modes_.preferred_chinese = layout == 2 ? 2 : 0;
  local_remember_chinese_ = std::move(remember);
}

void NativeKeyboard::SetLocalLandscape(bool enabled) {
  const auto size=widget_->GetWindowBoundsInScreen().size();
  enabled=enabled && LocalKeyboardStripPanel(size.width(),size.height());
  const bool docked=LocalKeyboardDockedLayout(size.width(),size.height(),enabled,
      base::CommandLine::ForCurrentProcess()->HasSwitch("pen-tall-display-ui"));
  if (local_landscape_in_portrait_ == enabled && phone_==docked) return;
  if(local_open_ && phone_)ApplyPhoneInsets(false);
  local_landscape_in_portrait_ = enabled;
  phone_=docked;
  LayoutLocal();
  if(local_open_) {
    const auto owner=weak_factory_.GetWeakPtr();
    RefreshLocalState(true);
    if(!owner)return;
    if(local_open_)ApplyPhoneInsets(true);
    if(local_changed_)local_changed_.Run();
  }
}

void NativeKeyboard::LayoutLocal() {
  if (!local_view_) return;
  const auto size = widget_->GetContentsView()->GetLocalBounds().size();
  const bool rounded=base::CommandLine::ForCurrentProcess()->HasSwitch("pen-rounded-display");
  const auto surface = LocalKeyboardPresentation(size.width(),size.height(),
      local_landscape_in_portrait_,phone_,rounded,
      CurrentBrowserMode());
  local_view_->SetDockTop(surface.y);
  local_view_->SetBoundsRect(gfx::Rect(0, surface.y, surface.width, surface.height));
  const auto& m = surface.affine;
  // SetTransform drives both Views painting and event-target inverse mapping.
  // Do not rotate WebContents, the widget, DRM or raw touch a second time.
  local_view_->SetTransform(gfx::Transform::Affine(m[0], m[1], m[2], m[3], m[4], m[5]));
}

// PenChat slides its keyboard up (120ms landscape, 180ms portrait, ease-out).
// Only the compositor layer moves; the View transform used for event mapping
// is already final, so keys are never mis-targeted after the slide.
void NativeKeyboard::AnimateLocalIn() {
  if (!local_view_ || !local_view_->layer() || local_view_->height() <= 0) return;
  auto* layer = local_view_->layer();
  const gfx::Transform target = layer->transform();
  gfx::Transform start = target;
  start.Translate(0, local_view_->height());
  layer->GetAnimator()->StopAnimating();
  layer->SetTransform(start);
  ui::ScopedLayerAnimationSettings settings(layer->GetAnimator());
  const auto size = widget_->GetContentsView()->GetLocalBounds().size();
  settings.SetTransitionDuration(base::Milliseconds(size.height() > size.width()
      ? kKeyboardDesign.portrait_keyboard_slide_ms : kKeyboardDesign.keyboard_slide_ms));
  settings.SetTweenType(gfx::Tween::EASE_OUT);
  settings.SetPreemptionStrategy(ui::LayerAnimator::IMMEDIATELY_SET_NEW_TARGET);
  layer->SetTransform(target);
}

gfx::Rect NativeKeyboard::DockedInputBounds() const {
  if(!IsDockedOpen() || !local_view_ || !local_view_->IsDrawn() || !CurrentTarget() ||
      !widget_->IsActive())return {};
  const auto size=widget_->GetContentsView()->GetLocalBounds().size();
  if(size.width()>=size.height())return {};
  return local_view_->bounds();
}

void NativeKeyboard::SetProtectedEdgeReady(bool ready) {
  if(local_view_)local_view_->SetProtectedEdgeReady(ready);
}

void NativeKeyboard::ApplyPhoneInsets(bool visible) {
  if (!phone_) return;
  auto* view=web_contents()?web_contents()->GetRenderWidgetHostView():nullptr;
  if (!visible || !view || !local_view_) {
    if (phone_inset_view_ && phone_bottom_inset_)
      content::SetPenDockedKeyboardInsets(phone_inset_view_.get(),gfx::Insets());
    phone_inset_view_.reset();phone_inset_surface_={};center_on_present_=false;
    phone_bottom_inset_=0;
    return;
  }
  UpdateDockedInsets(view->GetViewBounds());
}

void NativeKeyboard::UpdateDockedInsets(const gfx::Rect& page_bounds) {
  if (!IsDockedOpen() || !local_view_ || page_bounds.IsEmpty() || !web_contents()) return;
  auto* view=static_cast<content::RenderWidgetHostViewBase*>(
      web_contents()->GetRenderWidgetHostView());
  if (!view) return;
  const auto panel=local_view_->GetBoundsInScreen();
  const int bottom=std::clamp(page_bounds.bottom()-panel.y(),0,page_bounds.height()-1);
  if (phone_inset_view_.get()==view && phone_bottom_inset_==bottom) return;
  if (phone_inset_view_ && phone_inset_view_.get()!=view && phone_bottom_inset_)
    content::SetPenDockedKeyboardInsets(phone_inset_view_.get(),gfx::Insets());
  phone_inset_view_=view->GetWeakPtr();
  phone_bottom_inset_=bottom;
  content::SetPenDockedKeyboardInsets(view,gfx::Insets::TLBR(0,0,bottom,0));
  auto* native=view->GetNativeView();
  phone_inset_surface_=native?native->GetLocalSurfaceId():viz::LocalSurfaceId();
}

void NativeKeyboard::OnViewportPresented(const viz::LocalSurfaceId& surface,int top_inset) {
  if (!center_on_present_ || !IsDockedOpen() || !phone_inset_surface_.is_valid() ||
      !surface.IsSameOrNewerThan(phone_inset_surface_)) return;
  center_on_present_=false;
  if (!CurrentTarget() || address_target_ || editor_target_) return;
  auto* frame=content::RenderFrameHost::FromID(frame_);
  if (frame && frame==web_contents()->GetFocusedFrame()) {
    mojo::AssociatedRemote<mojom::CenteredIme> input;
    frame->GetRemoteAssociatedInterfaces()->GetInterface(&input);
    if (input.is_bound()) input->Center(web_node_id_,top_inset);
  }
}

void NativeKeyboard::RememberLocalChinese() {
  if (!local_password_ && local_modes_.RememberChinese(local_layout_) && local_remember_chinese_)
    local_remember_chinese_.Run(local_layout_);
}

void NativeKeyboard::SwitchLocalLayout(int layout, bool globe) {
  if (local_password_ || layout < 0 || layout > 2 || !CurrentTarget()) return;
  auto owner = weak_factory_.GetWeakPtr(); const auto request = id_;
  const bool clear = local_composing_;
  local_composing_ = false;
  local_state_.reset(); local_text_dirty_ = local_candidates_dirty_ = true;
  local_query_pending_ = false;
  local_modes_.Switch(local_layout_, local_page_, local_preedit_, local_fixed_, layout);
  if (!globe) local_modes_.ContentChanged();
  local_candidates_ = {}; local_status_.clear(); ++local_revision_;
  // Remove only the native composition. Previously committed webpage text is
  // never replaced with an editor snapshot when a Chinese buffer is parked.
  if (clear) target_->ClearCompositionText();
  if (owner && owner->id_ == request && owner->CurrentTarget()) UpdateLocalComposition();
}

void NativeKeyboard::OpenLocal(bool latin, bool numeric,bool replacing) {
  if (!CurrentTarget()) { Finish("superseded", "local_target_unavailable"); return; }
  activation_contacts_.clear();
  local_open_ = true;
  key_contact_phone_=false;
  phone_focus_timer_.Stop();
  center_on_present_=phone_ && !replacing && !address_target_ && !editor_target_;
  local_password_ = Sensitive(target_.get());
  local_learning_ = !local_password_ && !web_contents()->GetBrowserContext()->IsOffTheRecord() &&
      target_->ShouldDoLearning();
  using Field = LocalKeyboardModes::Field;
  const auto type = target_->GetTextInputType();
  const auto mode = target_->GetTextInputMode();
  const bool web_text = !address_target_ && !editor_target_ &&
      !(target_->GetTextInputFlags() & kPenOneTimeCodeFlag) &&
      (type == ui::TEXT_INPUT_TYPE_TEXT || type == ui::TEXT_INPUT_TYPE_SEARCH ||
       type == ui::TEXT_INPUT_TYPE_TEXT_AREA || type == ui::TEXT_INPUT_TYPE_CONTENT_EDITABLE) &&
      (mode == ui::TEXT_INPUT_MODE_DEFAULT || mode == ui::TEXT_INPUT_MODE_TEXT ||
       mode == ui::TEXT_INPUT_MODE_SEARCH);
  const auto field = latin || numeric || local_password_ ? Field::kForceLatin :
                     web_text ? Field::kWebText : Field::kDefault;
  local_layout_ = local_modes_.BeginField(field, phone_ && replacing, local_layout_);
  local_page_ = numeric ? 1 : 0;
  local_composing_ = false;
  local_state_.reset(); local_text_dirty_ = local_candidates_dirty_ = true;
  local_query_pending_ = false;
  local_preedit_.clear(); local_fixed_.clear(); local_learned_.clear(); local_candidates_ = {};
  local_status_.clear(); local_text_.clear(); ++local_revision_;
  if (!pinyin_runner_) {
    pinyin_runner_ = base::ThreadPool::CreateSequencedTaskRunner(
        {base::MayBlock(), base::TaskPriority::USER_VISIBLE,
         base::TaskShutdownBehavior::BLOCK_SHUTDOWN});
    base::FilePath executable;
    base::PathService::Get(base::DIR_EXE, &executable);
    auto* context = web_contents()->GetBrowserContext();
    const auto data = context->IsOffTheRecord() ? std::string() :
        context->GetPath().AppendASCII("input-method").value();
    pinyin_ = base::SequenceBound<PinyinEngine>(pinyin_runner_,
        executable.AppendASCII("share").AppendASCII("pinyin").value(), data);
  }
  if (base::CommandLine::ForCurrentProcess()->HasSwitch("pen-diagnostics") &&
      !performance_)
    performance_=std::make_unique<KeyboardPerformance>();
  if(performance_){performance_->Take();performance_report_at_=KeyboardPerformance::Now();}
  if (!local_view_) {
    auto view = std::make_unique<LocalKeyboardView>(
        base::BindRepeating(&NativeKeyboard::LocalAction, weak_factory_.GetWeakPtr()),
        base::BindRepeating(&NativeKeyboard::LocalSelect, weak_factory_.GetWeakPtr()));
    local_view_ = widget_->GetContentsView()->AddChildView(std::move(view));
  }
  local_view_->SetPerformance(performance_.get());
  auto* parent = widget_->GetContentsView();
  parent->ReorderChildView(local_view_, parent->children().size() - 1);
  local_view_->ResetTransientUi();
  const bool was_visible = local_view_->GetVisible();
  LayoutLocal();
  local_view_->SetVisible(true);
  if (!was_visible) AnimateLocalIn();
  ApplyPhoneInsets(true);
  local_timer_.Start(FROM_HERE, base::Milliseconds(100), this, &NativeKeyboard::PollLocal);
  LOG(INFO) << "Pen keyboard open backend=local id=" << id_
            << " kind=" << (address_target_ ? "address" : editor_target_ ? editor_kind_ : "web_input");
  auto owner = weak_factory_.GetWeakPtr();
  const auto request = id_;
  RefreshLocal();
  if (!owner || owner->id_ != request || !owner->local_open_) return;
  owner->ProbeLocalClipboard(true);
  if (owner && owner->id_ == request && owner->local_open_ && owner->local_changed_)
    owner->local_changed_.Run();
}

void NativeKeyboard::CloseLocal(const char* status, const char* detail) {
  clipboard_page_open_=false;++clipboard_page_epoch_;++clipboard_read_epoch_;
  auto owner = weak_factory_.GetWeakPtr();
  const auto client = CurrentTarget() ? target_ : base::WeakPtr<ui::TextInputClient>();
  const bool clear = local_composing_;
  LOG(INFO) << "Pen keyboard completion backend=local id=" << id_
            << " status=" << status << " reason=" << detail;
  // Invalidate the session before native editing can re-enter focus observers.
  id_.clear(); local_open_ = local_composing_ = false;
  local_handoff_.reset();
  activation_contacts_.clear();
  local_timer_.Stop(); local_query_timer_.Stop(); activation_timer_.Stop();
  phone_focus_timer_.Stop();key_contact_phone_=false;
  ApplyPhoneInsets(false);
  local_refresh_timer_.Stop();
  target_.reset(); local_preedit_.clear(); local_fixed_.clear(); local_learned_.clear();
  local_state_.reset(); local_text_dirty_ = local_candidates_dirty_ = true;
  local_query_pending_ = false;
  local_candidates_ = {}; local_text_.clear(); local_status_.clear(); ++local_revision_;
  local_modes_.ResetSession();
  if (local_view_) {
    local_view_->SetProtectedEdgeReady(false);
    local_view_->SetVisible(false);
  }
  if (clear && client && client->HasCompositionText()) client->ClearCompositionText();
  if (owner && owner->local_changed_) owner->local_changed_.Run();
}

void NativeKeyboard::SuspendLocal() {
  local_default_revision_=0;
  if (!local_open_ || local_handoff_ || !system_id_.empty() || !CurrentTarget()) return;
  const auto unavailable = [&] {
    local_status_ = Preference(
        static_cast<BrowserContext*>(web_contents()->GetBrowserContext())->preferences(),
        "language") == "en-US" ? u"Official keyboard unavailable for this field" :
                                u"此输入框暂不支持官方键盘";
    RefreshLocal();
  };
  LocalHandoff snapshot;
  snapshot.input_type = target_->GetTextInputType();
  snapshot.input_flags = target_->GetTextInputFlags();
  if (!ReadText(&snapshot.text) ||
      !target_->GetEditableSelectionRange(&snapshot.selection) ||
      !snapshot.selection.IsValid() ||
      !KeyboardUtf16Boundary(snapshot.text, snapshot.selection.start()) ||
      !KeyboardUtf16Boundary(snapshot.text, snapshot.selection.end())) { unavailable(); return; }
  if (local_composing_ != target_->HasCompositionText()) { unavailable(); return; }
  if (local_composing_ &&
      (!target_->GetCompositionTextRange(&snapshot.composition) ||
       !snapshot.composition.IsValid() || snapshot.composition.is_empty() ||
       !KeyboardUtf16Boundary(snapshot.text, snapshot.composition.GetMin()) ||
       !KeyboardUtf16Boundary(snapshot.text, snapshot.composition.GetMax()) ||
       snapshot.text.substr(snapshot.composition.GetMin(), snapshot.composition.length()) !=
           base::UTF8ToUTF16(local_preedit_))) { unavailable(); return; }
  // Do not clear/confirm the native preedit here: clearing can lose the text it
  // replaced. The untouched client is the rollback snapshot; parked raw/fixed,
  // layout, candidates, learning and selection stay frozen in this controller.
  local_handoff_ = std::move(snapshot);
  local_open_ = false;
  ApplyPhoneInsets(false);
  CancelTap(); activation_contacts_.clear();
  local_timer_.Stop(); local_query_timer_.Stop();
  local_refresh_timer_.Stop();
  // Keep the one physical query accounted for until its reply. A handoff must
  // not allow another job to accumulate behind it on the engine sequence.
  local_query_pending_ = false;
  local_view_->CancelHeldKeys();
  local_view_->SetProtectedEdgeReady(false);
  local_view_->SetVisible(false);
  OpenSystem();
}

bool NativeKeyboard::LocalSnapshotCurrent() const {
  if (!local_handoff_ || !CurrentTarget()) return false;
  std::u16string text;
  gfx::Range selection, composition;
  return ReadText(&text) && text == local_handoff_->text &&
      target_->GetTextInputType() == local_handoff_->input_type &&
      target_->GetTextInputFlags() == local_handoff_->input_flags &&
      target_->GetEditableSelectionRange(&selection) && selection == local_handoff_->selection &&
      (local_composing_ ? target_->HasCompositionText() &&
       target_->GetCompositionTextRange(&composition) && composition == local_handoff_->composition :
       !target_->HasCompositionText());
}

void NativeKeyboard::ResumeLocal() {
  if (!local_handoff_) return;
  if (!LocalSnapshotCurrent()) {
    Finish("superseded", "local_snapshot_changed");
    return;
  }
  // Nothing has edited the native client, so neither a raw commit nor a second
  // SetCompositionText is needed to restore its original preedit/selection.
  local_handoff_.reset();
  local_open_ = true;
  local_view_->ResetTransientUi();
  LayoutLocal();
  local_view_->SetVisible(true);
  ApplyPhoneInsets(true);
  local_timer_.Start(FROM_HERE, base::Milliseconds(100), this, &NativeKeyboard::PollLocal);
  QueryLocal();
  auto owner = weak_factory_.GetWeakPtr(); const auto request = id_;
  RefreshLocal();
  if (!owner || owner->id_ != request || !owner->local_open_) return;
  owner->ProbeLocalClipboard(true);
  if (owner && owner->id_ == request && owner->local_open_ && owner->local_changed_)
    owner->local_changed_.Run();
}

void NativeKeyboard::RefreshLocal() {
  local_text_dirty_ = true;
  RefreshLocalState(true);
}

void NativeKeyboard::ProbeLocalClipboard(bool force) {
  if (!local_open_ || !widget_->IsActive() || local_password_) {
    clipboard_has_text_=false;
    clipboard_formats_sequence_.reset();
    return;
  }
  constexpr auto buffer=ui::ClipboardBuffer::kCopyPaste;
  auto* board=ui::Clipboard::GetForCurrentThread();
  const auto sequence=board->GetSequenceNumber(buffer);
  if (!force && clipboard_formats_sequence_==sequence) return;
  if (!CurrentTarget() || Sensitive(target_.get())) {
    clipboard_has_text_=false;
    clipboard_formats_sequence_.reset();
    return;
  }
  clipboard_formats_sequence_=sequence;
  clipboard_has_text_=false;
  board->GetStandardFormats(buffer,std::nullopt,base::BindOnce(
      [](base::WeakPtr<NativeKeyboard> owner,std::string request,
         ui::ClipboardSequenceNumberToken sequence,std::vector<std::u16string> formats) {
        if (!owner || !owner->local_open_ || owner->id_!=request ||
            owner->clipboard_formats_sequence_!=sequence) return;
        if (owner->local_password_ ||
            !owner->widget_->IsActive() || !owner->CurrentTarget() || Sensitive(owner->target_.get()) ||
            ui::Clipboard::GetForCurrentThread()->GetSequenceNumber(ui::ClipboardBuffer::kCopyPaste)!=sequence) {
          owner->clipboard_formats_sequence_.reset();
          return;
        }
        owner->clipboard_has_text_=std::ranges::find(formats,ui::kMimeTypePlainText16)!=formats.end();
      },weak_factory_.GetWeakPtr(),id_,sequence));
}

void NativeKeyboard::ReadLocalClipboard(bool show_history) {
  if (!local_open_ || !widget_->IsActive() || local_password_ || !CurrentTarget()) return;
  gfx::Range selection;
  if (!show_history && (!target_->GetEditableSelectionRange(&selection) || !selection.IsValid())) return;
  const auto epoch=++clipboard_read_epoch_;
  const auto page_epoch=clipboard_page_epoch_;
  auto* board=ui::Clipboard::GetForCurrentThread();
  const auto sequence=board->GetSequenceNumber(ui::ClipboardBuffer::kCopyPaste);
  board->ReadText(ui::ClipboardBuffer::kCopyPaste,
      std::nullopt,base::BindOnce([](base::WeakPtr<NativeKeyboard> owner,std::string request,
          uint64_t epoch,ui::ClipboardSequenceNumberToken sequence,bool show_history,
          uint64_t page_epoch,gfx::Range selection,std::u16string text) {
        if (!owner || (!show_history && owner->clipboard_read_epoch_!=epoch) || owner->id_!=request ||
            !owner->widget_->IsActive() || !owner->RefreshLocalPrivacy() || owner->local_password_) return;
        if(show_history && (!owner->clipboard_page_open_ || owner->clipboard_page_epoch_!=page_epoch))return;
        auto* board=ui::Clipboard::GetForCurrentThread();
        if (board->GetSequenceNumber(ui::ClipboardBuffer::kCopyPaste)!=sequence) return;
        gfx::Range current;
        if (!show_history && (!owner->target_->GetEditableSelectionRange(&current) || current!=selection)) return;
        auto& history=static_cast<BrowserContext*>(owner->web_contents()->GetBrowserContext())
            ->keyboard_clipboard();
        owner->clipboard_has_text_=!text.empty() && text.size()<=32768;
        if (!board->IsMarkedByOriginatorAsConfidential()) history.Copy(text);
        if (!show_history && !text.empty() && owner->local_preedit_.empty()) {
          owner->PasteLocalText(std::move(text));
          return;
        }
        if (show_history && owner->local_view_)
          owner->local_view_->ShowClipboard(history.entries(),history.revision(),page_epoch);
        owner->RefreshLocalState(false);
      },weak_factory_.GetWeakPtr(),id_,epoch,sequence,show_history,page_epoch,selection));
}

bool NativeKeyboard::WriteLocalClipboard(const std::u16string& text) {
  auto& history=static_cast<BrowserContext*>(web_contents()->GetBrowserContext())
      ->keyboard_clipboard();
  if (!history.Copy(text)) return false;
  clipboard_has_text_=true;
  ++clipboard_read_epoch_;
  ui::ScopedClipboardWriter writer(ui::ClipboardBuffer::kCopyPaste);
  writer.WriteText(text);
  return true;
}

bool NativeKeyboard::PasteLocalText(std::u16string text) {
  const auto owner=weak_factory_.GetWeakPtr();
  const auto request=id_;
  const auto epoch=clipboard_read_epoch_;
  const auto active=[&] {
    return owner && owner->id_==request && owner->clipboard_read_epoch_==epoch &&
        owner->local_open_ && owner->widget_->IsActive() && owner->CurrentTarget() &&
        !owner->local_password_ && !Sensitive(owner->target_.get());
  };
  gfx::Range intended,check;
  if (!active() || !target_->GetEditableSelectionRange(&intended) || !intended.IsValid() || !active()) return false;
  const bool fits=CanInsertLocalWhole(text.size());
  if (!active() || !target_->GetEditableSelectionRange(&check) || intended!=check || !active()) return false;
  if (fits) {InsertLocal(std::move(text));return bool(owner) && owner->id_==request;}
  else {
    local_status_=Preference(static_cast<BrowserContext*>(web_contents()->GetBrowserContext())->preferences(),
        "language")=="en-US"?u"Text does not fit in this field":u"输入框放不下这段文字";
    RefreshLocalState(false);
  }
  return false;
}

void NativeKeyboard::ScheduleLocalRefresh(bool read_text) {
  // InsertText may synchronously emit selection, caret and text notifications.
  // Never shape/read the whole mirror in the middle of that native edit.
  const bool was_password = local_password_;
  if (!RefreshLocalPrivacy()) return;
  // A field becoming sensitive must clear the old preview immediately, not
  // wait behind the coalesced text task.
  if (was_password != local_password_) { RefreshLocal(); return; }
  local_text_dirty_ = local_text_dirty_ || read_text;
  if (local_open_ && !local_refresh_timer_.IsRunning()) {
    const auto* compositor=widget_->GetCompositor();
    const int delay=LocalKeyboardRefreshMilliseconds(compositor?compositor->refresh_rate():60);
    local_refresh_timer_.Start(FROM_HERE, base::Milliseconds(delay), this,
                                &NativeKeyboard::FlushLocalRefresh);
  }
}

void NativeKeyboard::FlushLocalRefresh() {
  // A caret-only task must not promote itself to a text notification.
  RefreshLocalState(true);
}

void NativeKeyboard::PollLocal() {
  ProbeLocalClipboard(false);
  const bool secret=local_password_;
  if(!RefreshLocalPrivacy())return;
  if(secret!=local_password_)RefreshLocal();
  else if(!local_refresh_timer_.IsRunning())RefreshLocalState(false);
  ReportLocalPerformance();
}

void NativeKeyboard::ReportLocalPerformance() {
  if(!performance_)return;
  const auto now=KeyboardPerformance::Now();
  if(now-performance_report_at_<2000000)return;
  performance_report_at_=now;
  const auto samples=performance_->Take();
  for(size_t i=0;i<samples.size();++i) {
    const auto& sample=samples[i];
    if(sample.count)LOG(WARNING)<<"Pen local: event=browser session="<<session_<<" stage="<<(30+i)
        <<" count="<<sample.count<<" total_us="<<sample.total_us
        <<" max_us="<<sample.max_us<<" p95_us="<<sample.P95();
  }
}

void NativeKeyboard::RefreshLocalState(bool read_text) {
  KeyboardPerformance::Scope measure(performance_.get(),KeyboardPerformance::kState);
  if (!local_open_) return;
  if (local_refreshing_) { if (read_text) local_text_dirty_ = true; return; }
  if(read_text)local_refresh_timer_.Stop();
  if (!CurrentTarget()) {
    if (phone_) { SchedulePhoneFocusCheck();return; }
    Finish("superseded", "local_focus_changed");return;
  }
  if (!RefreshLocalPrivacy()) return;
  local_refreshing_ = true;
  auto owner = weak_factory_.GetWeakPtr(); const auto request = id_;
  base::ScopedClosureRunner refreshing(base::BindOnce([](base::WeakPtr<NativeKeyboard> keyboard) {
    if (keyboard) keyboard->local_refreshing_ = false;
  }, owner));
  if (!local_state_) local_state_ = std::make_shared<LocalKeyboardState>();
  const auto cached = local_state_;
  auto& state = *cached;
  const auto client = target_;
  const bool password = local_password_;
  const auto current = [&] {
    return owner && owner->id_ == request && owner->local_open_ &&
        owner->target_.get() == client.get() && owner->local_state_ == cached &&
        owner->local_password_ == password && owner->CurrentTarget();
  };
  const bool revised = state.revision != local_revision_;
  state.dark = local_dark_; state.layout = local_layout_; state.page = local_page_;
  state.phone=phone_;
  const auto* command=base::CommandLine::ForCurrentProcess();
  state.tall_display_ui=command->HasSwitch("pen-tall-display-ui");
  state.rounded_display=command->HasSwitch("pen-rounded-display");
  state.english_ui = Preference(static_cast<BrowserContext*>(web_contents()->GetBrowserContext())->preferences(),
                                "language") == "en-US";
  state.shift = local_modes_.shift != 0;
  state.shift_locked = local_modes_.shift == 2;
  state.parked_composition = local_layout_ == 1 && local_modes_.HasParked();
  state.password = local_password_;
  state.can_emoji = EmojiAllowed(target_.get());
  state.revision = local_revision_;
  state.busy = (local_query_busy_ || local_query_pending_ || local_query_timer_.IsRunning()) && !local_preedit_.empty();
  const bool edit_commands = !local_password_ && !local_query_busy_ &&
      !local_query_timer_.IsRunning() && local_preedit_.empty();
  state.can_paste = edit_commands && clipboard_has_text_;
  state.can_undo = edit_commands && target_->IsTextEditCommandEnabled(ui::TextEditCommand::UNDO);
  if (!current()) return;
  if (!clipboard_page_open_) state.selection = gfx::Range::InvalidRange();
  // In docked mode the native field paints its own text and caret. Only an
  // active composition still needs the text snapshot to invalidate candidate presses.
  if (!local_password_ && !clipboard_page_open_ && (!phone_ || !local_preedit_.empty())) {
    gfx::Range range, selection;
    const bool have_range = client->GetTextRange(&range);
    if (!current()) return;
    const bool have_selection = client->GetEditableSelectionRange(&selection);
    if (!current()) return;
    const auto now = base::TimeTicks::Now();
    const bool valid = have_range && range.IsValid() && range.GetMin() == 0 &&
        range.length() <= 32768;
    const bool changed = valid ? range.length() != local_text_.value().size()
                               : !local_text_.value().empty();
    // Poll selection independently. Back off only identical idle reads, never
    // edits, composition or failed reads. Silent replacements still converge.
    const bool dirty = local_text_dirty_ || changed || local_text_read_at_.is_null();
    const int interval = local_preedit_.empty() ? local_recheck_ms_ : 500;
    const bool refresh = dirty || now - local_text_read_at_ >= base::Milliseconds(interval);
    if (refresh && !read_text) ScheduleLocalRefresh(false);
    if (refresh && read_text) {
      local_text_dirty_ = false;
      std::u16string text;
      const bool read = valid && ReadText(&text);
      if (!current()) return;
      if (!read) text.clear();
      const bool replaced = local_text_.Update(std::move(text));
      local_recheck_ms_ = dirty || replaced || !read || !local_preedit_.empty()
          ? 500 : std::min(2000, interval * 2);
      local_text_read_at_ = now;
    }
    state.text = local_text_;
    const auto& value = state.text.value();
    if (have_selection && selection.IsValid() && selection.GetMax() <= value.size() &&
        KeyboardUtf16Boundary(value, selection.start()) && KeyboardUtf16Boundary(value, selection.end()))
      state.selection = selection;
  } else if(!clipboard_page_open_) {
    local_text_.clear();
    state.text = local_text_;
    local_text_read_at_ = {};
  }
  if (revised || local_candidates_dirty_) {
    state.preedit = base::UTF8ToUTF16(local_preedit_);
    state.fixed = base::UTF8ToUTF16(local_fixed_);
    state.candidates.clear(); state.corrected.clear(); state.exact.clear();
    for (const auto& candidate : local_candidates_.candidates) {
      state.candidates.push_back(base::UTF8ToUTF16(candidate.text));
      state.corrected.push_back(candidate.corrected);
    }
    for (const auto& exact : local_candidates_.exact) state.exact.push_back(base::UTF8ToUTF16(exact));
    local_candidates_dirty_ = false;
  }
  state.status = local_status_;
  local_view_->Update(state);
}

bool NativeKeyboard::RefreshLocalPrivacy() {
  if (!local_open_ || !CurrentTarget()) return false;
  // Sensitivity is sticky for this session, including a revealed password.
  if (local_password_ || !Sensitive(target_.get())) return true;
  auto owner = weak_factory_.GetWeakPtr(); const auto request = id_;
  local_password_ = true; local_learning_ = false;
  clipboard_page_open_=false;++clipboard_page_epoch_;++clipboard_read_epoch_;
  local_modes_.ResetSession(); local_layout_ = 1; local_page_ = 0;
  local_query_timer_.Stop();
  local_query_pending_ = false;
  local_state_.reset(); local_text_dirty_ = local_candidates_dirty_ = true;
  local_preedit_.clear(); local_fixed_.clear(); local_learned_.clear();
  local_candidates_ = {}; local_text_.clear(); ++local_revision_;
  const bool clear = local_composing_;
  local_composing_ = false;
  if (clear) target_->ClearCompositionText();
  return owner && owner->id_ == request && owner->CurrentTarget();
}

void NativeKeyboard::OnWidgetBoundsChanged(views::Widget*, const gfx::Rect&) {
  LayoutLocal();
  if (IsDockedOpen()) ApplyPhoneInsets(true);
}
void NativeKeyboard::GeometryChanged() {
  CancelPendingCenter();LayoutLocal();
  if(IsDockedOpen())ApplyPhoneInsets(true);
}

void NativeKeyboard::OnKeyEvent(ui::KeyEvent* event) {
  // The system editor owns input during a handoff; physical keys must not also
  // edit the retained native composition underneath it.
  if (local_handoff_ && !system_id_.empty()) { event->StopPropagation(); return; }
  if (!local_open_ || event->key_code() != ui::VKEY_ESCAPE) return;
  event->StopPropagation();
  if (event->type() == ui::EventType::kKeyPressed) Finish("cancelled", "escape");
}

void NativeKeyboard::UpdateLocalComposition() {
  if (!local_open_ || !CurrentTarget()) return;
  auto owner = weak_factory_.GetWeakPtr();
  const auto request = id_;
  local_text_dirty_ = true;
  if (local_preedit_.empty()) {
    const bool clear = local_composing_;
    local_composing_ = false;
    if (clear) target_->ClearCompositionText();
  } else if (target_->CanComposeInline()) {
    ui::CompositionText composition;
    composition.text = base::UTF8ToUTF16(local_preedit_);
    composition.selection = gfx::Range(composition.text.size());
    local_composing_ = true;
    target_->SetCompositionText(composition);
  }
  if (!owner || owner->id_ != request) return;
  QueryLocal();
  ScheduleLocalRefresh();
}

void NativeKeyboard::QueryLocal() {
  if (!local_open_ || local_preedit_.empty()) {
    local_query_timer_.Stop(); local_query_pending_ = false; return;
  }
  local_query_pending_ = true;
  if (local_query_busy_) return;
  // Coalesce into the first deadline, rather than trailing-edge starvation.
  if (local_query_timer_.IsRunning()) return;
  local_query_timer_.Start(FROM_HERE, base::Milliseconds(35), this, &NativeKeyboard::RunLocalQuery);
}

void NativeKeyboard::RunLocalQuery() {
  if (!local_open_ || local_preedit_.empty() || local_query_busy_) return;
  if (!RefreshLocalPrivacy() || local_preedit_.empty()) return;
  local_query_pending_ = false;
  local_query_busy_ = true;
  const auto job = ++local_query_job_;
  query_started_us_=performance_?KeyboardPerformance::Now():0;
  pinyin_.AsyncCall(&PinyinEngine::Query)
      .WithArgs(local_preedit_, local_layout_ == 2, true, local_fixed_)
      .Then(base::BindOnce(&NativeKeyboard::LocalQueryReady, weak_factory_.GetWeakPtr(),
                           job, id_, local_revision_));
}

void NativeKeyboard::LocalQueryReady(uint64_t job, std::string request,
    uint64_t revision, PinyinEngine::Result result) {
  if (job != local_query_job_) return;
  if(performance_ && query_started_us_)
    performance_->Record(KeyboardPerformance::kQuery,KeyboardPerformance::Now()-query_started_us_);
  local_query_busy_ = false;
  if (!local_open_) { local_query_pending_ = false; return; }
  if (!RefreshLocalPrivacy()) { RefreshLocalState(false); return; }
  if (request != id_ || revision != local_revision_) {
    if (local_query_pending_ && !local_preedit_.empty()) RunLocalQuery();
    RefreshLocalState(false);
    return;
  }
  local_query_pending_ = false;
  local_candidates_ = std::move(result);
  local_candidates_dirty_ = true;
  local_status_ = local_candidates_.ok ? std::u16string() :
      u"拼音词典未就绪，可切换英文输入";
  if (ConsumeLocalDefault(revision)) return;
  RefreshLocalState(false);
}

void NativeKeyboard::InsertLocal(std::u16string text) {
  if (!local_open_ || !CurrentTarget()) return;
  auto owner = weak_factory_.GetWeakPtr(); const auto request = id_;
  local_composing_ = false;
  local_preedit_.clear(); local_fixed_.clear(); local_candidates_ = {}; ++local_revision_;
  local_query_timer_.Stop(); local_status_.clear();
  local_query_pending_ = false; local_text_dirty_ = true;
  local_modes_.ContentChanged();
  {
    KeyboardPerformance::Scope measure(performance_.get(),KeyboardPerformance::kEdit);
    target_->InsertText(text, ui::TextInputClient::InsertTextCursorBehavior::kMoveCursorAfterText);
  }
  if (owner && owner->id_ == request) ScheduleLocalRefresh();
}

void NativeKeyboard::CommitLocalCandidate(size_t index) {
  if (!local_open_ || !CurrentTarget() || local_query_busy_ || local_query_timer_.IsRunning() ||
      index >= local_candidates_.candidates.size()) return;
  const auto candidate = local_candidates_.candidates[index];
  if (!candidate.consumed || candidate.consumed > local_preedit_.size()) return;
  auto text=base::UTF8ToUTF16(candidate.text);
  if (text.empty()) return;
  if (!CanInsertLocalWhole(text.size())) {
    local_status_=Preference(static_cast<BrowserContext*>(web_contents()->GetBrowserContext())->preferences(),
        "language")=="en-US" ? u"Candidate does not fit in this field" : u"输入框放不下这个候选词";
    RefreshLocalState(false);
    return;
  }
  const auto remaining = local_preedit_.substr(candidate.consumed);
  std::string fixed = local_fixed_;
  size_t used = 0, offset = 0;
  while (offset < fixed.size() && used < candidate.consumed) {
    if (fixed[offset++] != '\'') ++used;
  }
  while (offset < fixed.size() && fixed[offset] == '\'') ++offset;
  fixed = used == candidate.consumed ? fixed.substr(offset) : std::string();
  auto owner = weak_factory_.GetWeakPtr(); const auto request = id_;
  InsertLocal(std::move(text));
  if (!owner || owner->id_ != request || !CurrentTarget()) return;
  if (local_learning_ && local_learned_.size() < 256) local_learned_.push_back(candidate);
  RememberLocalChinese();
  local_preedit_ = remaining;
  local_fixed_ = std::move(fixed);
  if (!remaining.empty()) UpdateLocalComposition();
}

void NativeKeyboard::LocalKey(int key, int flags) {
  if (!local_open_ || !CurrentTarget() || !input_method_) return;
  auto owner = weak_factory_.GetWeakPtr(); const auto request = id_;
  const auto client = target_;
  const bool native = address_target_ || editor_target_;
  if (std::getenv("CHROMIUM_CAPTURE_SOCKET"))
    LOG(INFO) << "Pen local key native=" << native << " active=" << widget_->IsActive()
              << " focus=" << (native && static_cast<views::Textfield*>(client.get())->HasFocus());
  const auto current = [owner, request, client, native] {
    return owner && owner->id_ == request && owner->local_open_ &&
        owner->target_.get() == client.get() && owner->CurrentTarget() &&
        (!native || owner->widget_->IsActive());
  };
  if (!current()) return;
  if (native) {
    auto* field = static_cast<views::Textfield*>(client.get());
    if (!field->HasFocus()) {
      // InputMethod can retain this client while Views key routing has lost
      // the real editor. RequestFocus is safe only on an already active
      // widget: FocusManager otherwise tries to activate it (including Home).
      const gfx::Range selection = field->GetSelectedRange();
      if (!selection.IsValid()) return;
      field->RequestFocus();
      if (!current() || !field->HasFocus()) return;
      if (field->GetSelectedRange() != selection) field->SetSelectedRange(selection);
      if (!current() || !field->HasFocus()) return;
    }
  }
  const auto key_target = [&] {
    return current() && (!native || static_cast<views::Textfield*>(client.get())->HasFocus());
  };
  std::u16string before;
  // Only the rapid language-switch chain distinguishes a no-op native key
  // from an edit. Other keys need no before/after copies of the entire field.
  const bool known_before = !local_password_ && !Sensitive(client.get()) &&
      local_modes_.RapidGlobeActive(base::TimeTicks::Now().since_origin().InMilliseconds()) &&
      ReadText(&before);
  if (!key_target()) return;
  ui::Event::Properties properties;
  properties.emplace(ui::kPropertyFromVK, std::vector<uint8_t>(ui::kPropertyFromVKSize, 0));
  ui::KeyEvent down(ui::EventType::kKeyPressed, static_cast<ui::KeyboardCode>(key), flags);
  // Wayland IME expects physical keys to arrive as peek/key pairs. Native
  // keyboard commands must take Chromium's virtual-keyboard post-IME route.
  down.SetProperties(properties);
  const auto pressed = input_method_->DispatchKeyEvent(&down);
  if (pressed.dispatcher_destroyed || pressed.target_destroyed || !key_target()) return;
  ui::KeyEvent up(ui::EventType::kKeyReleased, static_cast<ui::KeyboardCode>(key), flags);
  up.SetProperties(properties);
  const auto released = input_method_->DispatchKeyEvent(&up);
  if (!released.dispatcher_destroyed && !released.target_destroyed && key_target()) {
    std::u16string after;
    const bool changed = known_before && !owner->local_password_ && !Sensitive(client.get()) &&
        owner->ReadText(&after) && before != after;
    if (!key_target()) return;
    if (changed) owner->local_modes_.ContentChanged();
    const bool selection_only = key == ui::VKEY_LEFT || key == ui::VKEY_RIGHT ||
        (key == ui::VKEY_A && flags == ui::EF_CONTROL_DOWN);
    owner->ScheduleLocalRefresh(!selection_only || changed);
  }
}

void NativeKeyboard::LocalSelect(gfx::Range selection) {
  if (phone_) return; // In-place selection belongs to Views or Blink.
  ++clipboard_read_epoch_;
  local_default_revision_=0;
  if (!RefreshLocalPrivacy() || local_password_ || !selection.IsValid()) return;
  const auto snapshot = local_text_;
  if (!KeyboardUtf16Boundary(snapshot.value(), selection.start()) ||
      !KeyboardUtf16Boundary(snapshot.value(), selection.end())) return;
  auto owner = weak_factory_.GetWeakPtr(); const auto request = id_;
  const auto client = target_;
  const auto current_target = [&] {
    return owner && owner->id_ == request && owner->local_open_ &&
        owner->target_.get() == client.get() && owner->CurrentTarget() &&
        !owner->local_password_ && !Sensitive(client.get());
  };
  std::u16string current;
  const bool read = ReadText(&current);
  if (!current_target()) return;
  if (!read || current != snapshot.value() || !(snapshot == local_text_)) {
    RefreshLocal();
    return;
  }
  if (!local_preedit_.empty()) {
    InsertLocal(base::UTF8ToUTF16(local_preedit_));
    if (!current_target()) return;
    // Commit can synchronously run webpage editing/maxlength logic. Keep the
    // preview's indices only while their complete prefix is still identical;
    // never move selection into shortened, transformed or surrogate-split text.
    std::u16string committed;
    if (!ReadText(&committed) || !current_target()) return;
    if (selection.GetMax() > committed.size() ||
        !KeyboardUtf16Boundary(committed, selection.start()) ||
        !KeyboardUtf16Boundary(committed, selection.end()) ||
        std::u16string_view(committed).substr(0, selection.GetMax()) !=
            std::u16string_view(current).substr(0, selection.GetMax())) {
      RefreshLocal();
      return;
    }
  }
  client->SetEditableSelectionRange(selection);
  if (owner && owner->id_ == request) owner->FlushLocalRefresh();
}

void NativeKeyboard::AcceptLocalDefault() {
  if (local_query_busy_ || local_query_timer_.IsRunning()) {
    if (!widget_->IsActive() || !target_->GetEditableSelectionRange(&local_default_selection_) ||
        !local_default_selection_.IsValid()) return;
    local_default_revision_=local_revision_;
    // An explicit accept need not wait for the typing debounce.
    if (!local_query_busy_) {
      local_query_timer_.Stop();
      RunLocalQuery();
    }
    return;
  }
  if (local_candidates_.ok && !local_candidates_.candidates.empty()) CommitLocalCandidate(0);
  else { if (local_candidates_.ok) local_status_ = u"暂无有效候选"; RefreshLocalState(false); }
}

bool NativeKeyboard::ConsumeLocalDefault(uint64_t revision) {
  if (!local_default_revision_ || local_default_revision_!=revision) return false;
  local_default_revision_=0;
  gfx::Range selection;
  if (!widget_->IsActive() || local_preedit_.empty() || !CurrentTarget() ||
      !target_->GetEditableSelectionRange(&selection) || selection!=local_default_selection_) return false;
  AcceptLocalDefault();
  return true;
}

void NativeKeyboard::DoneLocal() {
  if (!RefreshLocalPrivacy()) return;
  if (!local_preedit_.empty()) { AcceptLocalDefault(); return; }
  std::u16string value;
  const bool known = ReadText(&value);
  if ((address_target_ || editor_target_) && !known) return;
  if (local_learning_ && known && target_->ShouldDoLearning() && !local_learned_.empty())
    pinyin_.AsyncCall(&PinyinEngine::Learn).WithArgs(local_learned_, base::UTF16ToUTF8(value))
        .Then(base::BindOnce([](bool) {}));
  const bool address = address_target_;
  auto callback = editor_target_ ? editor_confirm_ : base::RepeatingCallback<void(std::u16string)>();
  auto owner = weak_factory_.GetWeakPtr();
  Finish("confirmed", "local_done");
  if (!owner) return;
  if (address && address_confirm_) address_confirm_.Run(std::move(value));
  else if (callback) callback.Run(std::move(value));
}

void NativeKeyboard::DeleteWebEmoji() {
  if (!local_open_ || !widget_->IsActive() || !CurrentTarget() || !EmojiAllowed(target_.get())) return;
  const auto constraint=content::GetPenTextInputConstraint(web_contents());
  auto* frame=web_contents()->GetFocusedFrame();
  if (!frame || !frame->IsRenderFrameLive() || frame->GetGlobalId()!=frame_ ||
      !constraint || constraint->frame!=frame_ || constraint->node_id!=web_node_id_ ||
      web_node_id_<=0 || constraint->focus_time_us<=0) return;
  mojo::AssociatedRemote<mojom::CenteredIme> input;
  frame->GetRemoteAssociatedInterfaces()->GetInterface(&input);
  input->DeleteEmoji(web_node_id_,constraint->focus_time_us);
}

void NativeKeyboard::DeleteLocalEmoji() {
  auto owner=weak_factory_.GetWeakPtr();
  const auto request=id_;
  const auto client=target_;
  const auto current=[&] {
    return owner && owner->id_==request && owner->local_open_ && owner->widget_->IsActive() &&
        owner->CurrentTarget() && owner->target_.get()==client.get() && EmojiAllowed(client.get());
  };
  gfx::Range document,selection;
  if (!current() || !client->GetTextRange(&document) || !current() ||
      !client->GetEditableSelectionRange(&selection) || !selection.IsValid() ||
      !document.IsValid() || selection.GetMin()<document.GetMin() ||
      selection.GetMax()>document.GetMax() || selection.GetMax()==document.GetMin()) return;

  const auto edit=PlanEmojiBackspace<base::i18n::BreakIterator>(
      document.GetMin(),document.GetMax(),selection.start(),selection.end(),
      [&](size_t first,size_t last,std::u16string& out) {
        return current() && client->GetTextFromRange(gfx::Range(first,last),&out);
      });
  gfx::Range check;
  if (!edit || !current() || !client->GetEditableSelectionRange(&check) || check!=selection || !current()) return;
  if (edit->expand_selection) {
    client->SetEditableSelectionRange(selection.start()>selection.end()
        ? gfx::Range(edit->right,edit->left) : gfx::Range(edit->left,edit->right));
  } else {
    client->ExtendSelectionAndDelete(selection.is_empty()?selection.start()-edit->left:0,0);
  }
  if (current()) owner->RefreshLocalState(false);
}

void NativeKeyboard::LocalAction(std::string action) {
  if(action=="clipboard-close") {
    if(!clipboard_page_open_)return;
    clipboard_page_open_=false;++clipboard_page_epoch_;++clipboard_read_epoch_;
    if(local_open_ && CurrentTarget())RefreshLocal();
    if(local_view_)local_view_->CloseClipboard();
    return;
  }
  constexpr std::array<std::string_view, 18> commands = {
      "cancel", "done", "language", "shift", "backspace", "space", "enter",
      "left", "right", "undo", "select_all", "copy", "cut", "paste", "clipboard",
      "numbers", "symbols", "official"};
  if (!action.starts_with("text:") && !action.starts_with("candidate:") &&
      !action.starts_with("exact:") && !action.starts_with("layout:") &&
      !action.starts_with("clipboard:") &&
      !action.starts_with("emoji:") && action!="emoji-delete" &&
      std::find(commands.begin(), commands.end(), action) == commands.end()) return;
  if (!RefreshLocalPrivacy()) return;
  ++clipboard_read_epoch_;
  local_default_revision_=0;
  if (action.starts_with("emoji:") || action=="emoji-delete") {
    if (!EmojiAllowed(target_.get())) return;
    if (action!="emoji-delete") {
      size_t index=0;
      if (!base::StringToSizeT(action.substr(6),&index)) return;
      const auto emoji=KeyboardEmoji(index);
      if (!emoji.empty()) {
        auto value=base::UTF8ToUTF16(local_preedit_)+std::u16string(emoji);
        if (CanInsertLocalWhole(value.size())) InsertLocal(std::move(value));
      }
    } else if (!local_preedit_.empty()) {
      LocalAction("backspace");
    } else if (address_target_ || editor_target_) {
      DeleteLocalEmoji();
    } else {
      DeleteWebEmoji();
    }
    return;
  }
  if (action == "official") { SuspendLocal(); return; }
  if ((action == "paste" || action == "undo") &&
      (local_password_ || !local_preedit_.empty() || local_query_busy_ ||
       local_query_timer_.IsRunning())) return;
  if (action == "clipboard" || action.starts_with("clipboard:")) {
    if (local_password_ || !widget_->IsActive()) return;
    const auto& history = static_cast<BrowserContext*>(
        web_contents()->GetBrowserContext())->keyboard_clipboard();
    if (action == "clipboard") {
      if(clipboard_page_open_){LocalAction("clipboard-close");return;}
      clipboard_page_open_=true;++clipboard_page_epoch_;
      if(local_view_)local_view_->ShowClipboard(history.entries(),history.revision(),clipboard_page_epoch_);
      ReadLocalClipboard(true);
    } else {
      const auto separator=action.find(':',10);
      const auto version_end=separator==std::string::npos?separator:action.find(':',separator+1);
      uint64_t page_epoch,revision;
      size_t index;
      if (clipboard_page_open_ && separator!=std::string::npos && version_end!=std::string::npos &&
          base::StringToUint64(action.substr(10,separator-10),&page_epoch) && page_epoch==clipboard_page_epoch_ &&
          base::StringToUint64(action.substr(separator+1,version_end-separator-1),&revision) &&
          revision==history.revision() && base::StringToSizeT(action.substr(version_end+1),&index) &&
          index<history.entries().size()) {
        // Merely opening or dismissing history must never commit the preedit.
        const auto owner=weak_factory_.GetWeakPtr();const auto request=id_;
        if(PasteLocalText(base::UTF8ToUTF16(local_preedit_)+history.entries()[index]) &&
            owner && owner->id_==request)owner->LocalAction("clipboard-close");
      }
    }
    return;
  }
  if (action == "undo" && !target_->IsTextEditCommandEnabled(ui::TextEditCommand::UNDO)) return;
  if (action == "cancel") { Finish("cancelled", "local_cancel"); return; }
  if (action == "done") {
    if (phone_) CloseLocal("cancelled","docked_hide"); else DoneLocal();
    return;
  }
  if (action == "language") {
    if (!local_password_)
      SwitchLocalLayout(local_modes_.GlobeTarget(local_layout_,
          base::TimeTicks::Now().since_origin().InMilliseconds()), true);
    return;
  }
  if (action.starts_with("layout:")) {
    int layout;
    if (base::StringToInt(action.substr(7), &layout)) SwitchLocalLayout(layout, false);
    return;
  }
  if (action == "shift") {
    if (local_page_ == 0) {
      local_modes_.PressShift(base::TimeTicks::Now().since_origin().InMilliseconds());
      RefreshLocalState(false);
    }
    return;
  }
  if (action.starts_with("candidate:")) {
    const auto separator = action.find(':', 10);
    uint64_t revision;
    size_t index;
    if (separator != std::string::npos &&
        base::StringToUint64(action.substr(10, separator - 10), &revision) && revision == local_revision_ &&
        base::StringToSizeT(action.substr(separator + 1), &index)) CommitLocalCandidate(index);
    return;
  }
  if (action.starts_with("exact:")) {
    if (local_layout_ != 2 || local_query_busy_ || local_query_timer_.IsRunning()) return;
    const auto separator = action.find(':', 6);
    uint64_t revision;
    if (separator == std::string::npos ||
        !base::StringToUint64(action.substr(6, separator - 6), &revision) || revision != local_revision_) return;
    const auto item = action.substr(separator + 1);
    if (item == "all") local_fixed_.clear();
    else {
      size_t index;
      if (!base::StringToSizeT(item, &index) || index >= local_candidates_.exact.size()) return;
      if (!local_fixed_.empty() && local_fixed_.back() != '\'') local_fixed_ += '\'';
      local_fixed_ += local_candidates_.exact[index];
    }
    local_modes_.ContentChanged();
    local_status_.clear();
    ++local_revision_; local_candidates_ = {}; QueryLocal(); RefreshLocalState(false); return;
  }
  if (action.starts_with("text:")) {
    auto text = action.substr(5);
    if (!base::IsStringUTF8(text) || text.empty() || text.size() > 32) return;
    if (local_page_ == 0 && text.size() == 1 && base::IsAsciiAlpha(text[0]))
      text[0] = local_modes_.shift ? base::ToUpperASCII(text[0]) : base::ToLowerASCII(text[0]);
    const bool compose = !local_password_ && local_page_ == 0 && local_layout_ != 1 &&
        text.size() == 1 && ((local_layout_ == 2 && text[0] >= '2' && text[0] <= '9') ||
        (local_layout_ == 0 && text[0] >= 'a' && text[0] <= 'z'));
    if (compose) {
      if (local_preedit_.size() >= 128) { local_status_ = u"请先选词或按回车保留原文"; RefreshLocalState(false); return; }
      local_preedit_ += text; local_candidates_ = {}; ++local_revision_;
      local_status_.clear();
      local_modes_.ContentChanged(); RememberLocalChinese();
      UpdateLocalComposition();
    } else {
      const bool letter = text.size() == 1 && base::IsAsciiAlpha(text[0]);
      if (local_page_ == 0 && local_modes_.shift && letter) text[0] = base::ToUpperASCII(text[0]);
      if (letter) local_modes_.LetterCommitted();
      text = LocalKeyboardModes::Punctuation(std::move(text), local_layout_ != 1 && !local_password_);
      InsertLocal(base::UTF8ToUTF16(local_preedit_ + text));
    }
    return;
  }
  if (action == "backspace") {
    if (!local_preedit_.empty()) {
      local_preedit_.pop_back(); local_candidates_ = {}; ++local_revision_;
      local_fixed_.clear();
      local_status_.clear();
      local_modes_.ContentChanged();
      UpdateLocalComposition();
    } else LocalKey(ui::VKEY_BACK);
    return;
  }
  if (action == "space" && !local_preedit_.empty()) {
    AcceptLocalDefault();
    return;
  }
  if (action == "enter" && !local_preedit_.empty()) {
    InsertLocal(base::UTF8ToUTF16(local_preedit_)); return;
  }
  if (!local_preedit_.empty()) {
    // Commit the raw composition before changing layouts or moving the native
    // caret, then perform the command on this same tap.
    auto owner = weak_factory_.GetWeakPtr(); const auto request = id_;
    InsertLocal(base::UTF8ToUTF16(local_preedit_));
    if (!owner || owner->id_ != request || !owner->CurrentTarget()) return;
  }
  auto owner = weak_factory_.GetWeakPtr(); const auto request = id_;
  if (action == "space") InsertLocal(u" ");
  else if (action == "enter") {
    if (address_target_ || editor_target_) DoneLocal(); else LocalKey(ui::VKEY_RETURN);
  } else if (action == "left" || action == "right")
    LocalKey(action == "left" ? ui::VKEY_LEFT : ui::VKEY_RIGHT);
  else if (action == "undo") LocalKey(ui::VKEY_Z, ui::EF_CONTROL_DOWN);
  else if (action == "select_all") {
    if ((address_target_ || editor_target_) && !local_password_) {
      if (!widget_->IsActive()) return;
      gfx::Range range;
      if (target_->GetTextRange(&range) && range.IsValid() && range.GetMin() == 0 &&
          owner && owner->id_ == request && owner->CurrentTarget() && owner->widget_->IsActive())
        owner->target_->SetEditableSelectionRange(range);
    } else LocalKey(ui::VKEY_A, ui::EF_CONTROL_DOWN);
  }
  else if (action == "copy" || action == "cut") {
    if (local_password_) return;
    const auto client=target_;
    auto current_target=[&] {
      return owner && owner->id_==request && owner->local_open_ && owner->widget_->IsActive() &&
          owner->CurrentTarget() && owner->target_.get()==client.get() && !Sensitive(client.get());
    };
    std::u16string value; gfx::Range selection;
    if (current_target() && client->GetEditableSelectionRange(&selection) && current_target() &&
        selection.IsValid() && !selection.is_empty() && selection.length()<=32768 &&
        client->GetTextFromRange(gfx::Range(selection.GetMin(),selection.GetMax()),&value) &&
        value.size()==selection.length() && current_target()) {
      const bool copied=WriteLocalClipboard(value);
      if (copied && action=="cut" && current_target()) {
        gfx::Range current;
        std::u16string current_text;
        if (client->GetTextFromRange(gfx::Range(selection.GetMin(),selection.GetMax()),&current_text) &&
            current_text==value && current_target() && client->GetEditableSelectionRange(&current) &&
            current==selection && current_target()) {
          owner->local_modes_.ContentChanged();
          owner->target_->ExtendSelectionAndDelete(0,0);
        }
      }
    }
  } else if (action == "paste") {
    ReadLocalClipboard(false);
    return;
  } else if (action == "numbers") local_page_ = local_page_ ? 0 : 1;
  else if (action == "symbols") local_page_ = local_page_ == 1 ? 2 : 1;
  if (owner && owner->id_ == request) {
    if (action == "cut") owner->RefreshLocal();
    else owner->FlushLocalRefresh();
  }
}
}  // namespace pen
