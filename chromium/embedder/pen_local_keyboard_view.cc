// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_browser/pen_local_keyboard_view.h"

#include <algorithm>
#include <array>
#include <cstdlib>
#include <memory>
#include <optional>
#include <utility>

#include "pen_browser/pen_chrome_controls.h"
#include "pen_browser/pen_local_keyboard_layout.h"
#include "pen_browser/pen_local_keyboard_preview.h"
#include "pen_browser/pen_local_keyboard_theme.h"
#include "pen_browser/pen_page_canvas.h"
#include "pen_browser/pen_keyboard_emoji.h"
#include "base/functional/bind.h"
#include "base/logging.h"
#include "base/timer/timer.h"
#include "components/vector_icons/vector_icons.h"
#include "ui/accessibility/ax_enums.mojom.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/base/models/image_model.h"
#include "ui/color/color_id.h"
#include "ui/compositor/layer.h"
#include "ui/events/event.h"
#include "ui/gfx/canvas.h"
#include "ui/gfx/font_list.h"
#include "ui/gfx/paint_vector_icon.h"
#include "ui/gfx/render_text.h"
#include "ui/gfx/text_utils.h"
#include "ui/gfx/vector_icon_types.h"
#include "ui/views/accessibility/view_accessibility.h"
#include "ui/views/animation/ink_drop.h"
#include "ui/views/background.h"
#include "ui/views/border.h"
#include "ui/views/painter.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/label.h"
#include "ui/views/controls/scroll_view.h"
#include "ui/views/controls/scrollbar/scroll_bar.h"
#include "ui/views/layout/box_layout.h"
#include "ui/views/layout/fill_layout.h"
#include "ui/views/view_targeter_delegate.h"
#include "ui/views/view_utils.h"
#include "ui/views/widget/root_view.h"
#include "ui/views/widget/root_view_targeter.h"
#include "ui/views/widget/widget.h"

namespace pen {
namespace {
constexpr gfx::PathElement kEmojiPath[] = {
    gfx::CANVAS_DIMENSIONS,24,gfx::STROKE,1.6f,gfx::CIRCLE,12,12,9,
    gfx::CIRCLE,9,10,.65f,gfx::CIRCLE,15,10,.65f,
    gfx::MOVE_TO,8,14,gfx::CUBIC_TO,10,17,14,17,16,14};
constexpr gfx::VectorIconRep kEmojiReps[]={{kEmojiPath}};
constexpr gfx::VectorIcon kEmojiIcon(kEmojiReps,1,"pen-keyboard-emoji");
constexpr gfx::PathElement kReturnPath[] = {
    gfx::CANVAS_DIMENSIONS, 24, gfx::STROKE, 2,
    gfx::MOVE_TO, 20, 5, gfx::LINE_TO, 20, 14, gfx::LINE_TO, 4, 14,
    gfx::MOVE_TO, 9, 9, gfx::LINE_TO, 4, 14, gfx::LINE_TO, 9, 19};
constexpr gfx::VectorIconRep kReturnReps[] = {{kReturnPath}};
constexpr gfx::VectorIcon kReturnIcon(kReturnReps, 1, "pen-keyboard-return");
constexpr gfx::PathElement kDeletePath[] = {
    gfx::CANVAS_DIMENSIONS, 24, gfx::STROKE, 2,
    gfx::MOVE_TO, 9, 6, gfx::LINE_TO, 21, 6, gfx::LINE_TO, 21, 18,
    gfx::LINE_TO, 9, 18, gfx::LINE_TO, 3, 12, gfx::CLOSE,
    gfx::MOVE_TO, 12, 9, gfx::LINE_TO, 18, 15,
    gfx::MOVE_TO, 18, 9, gfx::LINE_TO, 12, 15};
constexpr gfx::VectorIconRep kDeleteReps[] = {{kDeletePath}};
constexpr gfx::VectorIcon kDeleteIcon(kDeleteReps, 1, "pen-keyboard-delete");
constexpr gfx::PathElement kShiftLockPath[] = {
    gfx::CANVAS_DIMENSIONS, 24, gfx::STROKE, 2,
    gfx::MOVE_TO, 3, 11, gfx::LINE_TO, 12, 2, gfx::LINE_TO, 21, 11,
    gfx::LINE_TO, 16, 11, gfx::LINE_TO, 16, 17, gfx::LINE_TO, 8, 17,
    gfx::LINE_TO, 8, 11, gfx::CLOSE,
    gfx::MOVE_TO, 8, 21, gfx::LINE_TO, 16, 21};
constexpr gfx::VectorIconRep kShiftLockReps[] = {{kShiftLockPath}};
constexpr gfx::VectorIcon kShiftLockIcon(kShiftLockReps, 1, "pen-keyboard-shift-lock");
constexpr gfx::PathElement kLanguageGridPath[] = {
    gfx::CANVAS_DIMENSIONS, 24, gfx::STROKE, 1.5,
    gfx::CIRCLE, 12, 12, 9,
    gfx::MOVE_TO, 3, 12, gfx::LINE_TO, 21, 12,
    gfx::MOVE_TO, 4.2, 7.5, gfx::LINE_TO, 19.8, 7.5,
    gfx::MOVE_TO, 4.2, 16.5, gfx::LINE_TO, 19.8, 16.5,
    gfx::MOVE_TO, 12, 3, gfx::CUBIC_TO, 6, 7, 6, 17, 12, 21,
    gfx::CUBIC_TO, 18, 17, 18, 7, 12, 3,
    gfx::MOVE_TO, 12, 3, gfx::LINE_TO, 12, 21};
constexpr gfx::VectorIconRep kLanguageGridReps[] = {{kLanguageGridPath}};
constexpr gfx::VectorIcon kLanguageGridIcon(kLanguageGridReps, 1, "pen-keyboard-language-grid");

// Rect-based touch fuzzing can prefer a small toolbar button behind this
// full-screen modal over its large candidate View. Keep RootView's gesture/key
// machinery, but confine new pointer targets to the visible keyboard.
class KeyboardTargetDelegate final : public views::ViewTargeterDelegate {
 public:
  KeyboardTargetDelegate(views::View* root, base::WeakPtr<views::View> keyboard)
      : root_(root), keyboard_(std::move(keyboard)) {}
  views::View* TargetForRect(views::View* root, const gfx::Rect& rect) override {
    // Child Views without their own targeter reuse the RootView targeter.
    // Intercept only the root call, never recursive child hit testing.
    if (root == root_ && keyboard_ && keyboard_->IsDrawn()) {
      auto point = rect.CenterPoint();
      views::View::ConvertPointToTarget(root, keyboard_.get(), &point);
      if (keyboard_->HitTestPoint(point)) return keyboard_->GetEventHandlerForPoint(point);
    }
    return views::ViewTargeterDelegate::TargetForRect(root, rect);
  }
 private:
  raw_ptr<views::View> root_;
  base::WeakPtr<views::View> keyboard_;
};

class KeyboardRootTargeter final : public views::RootViewTargeter {
 public:
  KeyboardRootTargeter(views::internal::RootView* root,
                       std::unique_ptr<KeyboardTargetDelegate> delegate)
      : views::RootViewTargeter(delegate.get(), root), delegate_(std::move(delegate)) {}
 private:
  std::unique_ptr<KeyboardTargetDelegate> delegate_;
};

class LocalKeyboardButton final : public views::MdTextButton {
  METADATA_HEADER(LocalKeyboardButton, views::MdTextButton)
 public:
  void UseEmojiFont() {
    emoji_font_=true;
    label()->SetFontList(gfx::FontList("Noto Color Emoji, 21px"));
  }
  LocalKeyboardButton(PressedCallback callback, const std::u16string& text, bool key,
                      base::RepeatingClosure long_press, base::RepeatingClosure repeat)
      : MdTextButton(std::move(callback), text), key_(key),
        long_press_(std::move(long_press)), repeat_(std::move(repeat)) {
    // PenChat keys swap their cap color on press; no Material ripple/flash.
    views::InkDrop::Get(this)->SetMode(views::InkDropHost::InkDropMode::OFF);
    SetHasInkDropActionOnClick(false);
  }
  base::WeakPtr<LocalKeyboardButton> GetWeakPtr() { return weak_factory_.GetWeakPtr(); }
  void ConfigureColors(bool dark, bool selected, bool primary,bool bare=false) {
    if (dark_ == dark && selected_ == selected && primary_ == primary && bare_==bare) return;
    bare_=bare;
    dark_ = dark; selected_ = selected; primary_ = primary;
    SetTextColor(STATE_DISABLED, LocalKeyboardKeyColors(dark_, selected_, primary_,
                                                        KeyboardVisualState::kDisabled).foreground);
    UpdateColors();
  }
  // Layout-menu and clipboard rows use PenChat's pill popup rows, not keycaps.
  void SetPopupRow(bool popup_row) {
    if (popup_row_ == popup_row) return;
    popup_row_ = popup_row;
    UpdateColors();
  }
  void CancelPendingPress() {
    CancelRepeat();
    touch_id_.reset();
    touch_hold_timer_.Stop();
    long_pressed_ = true;
    if (GetEnabled()) SetState(STATE_NORMAL);
  }
  void FitText() {
    if (GetText().empty() || !width() || !height()) return;
    // Long captions (notably English) must fit the real content box, not just
    // a minimum 14px font. Refit after styling too, which can change captions.
    const auto content = GetContentsBounds();
    // PenChat Character/KeyFunction 23px and Function 17px, shrinking to fit.
    for (int size = emoji_font_ ? 21 : key_ ? kKeyboardDesign.character_font
                                            : kKeyboardDesign.function_font;
         size >= kKeyboardDesign.minimum_font; --size) {
      gfx::FontList font((emoji_font_ ? "Noto Color Emoji, " : "sans-serif, ") +
                         std::to_string(size) + "px");
      if (gfx::GetStringWidth(GetText(), font) <= content.width() &&
          font.GetHeight() <= content.height()) {
        if (label()->font_list().GetFontSize() != size) label()->SetFontList(font);
        break;
      }
    }
  }
  void HandleTouch(ui::TouchEvent* event,bool tap_only=false) {
    // Buttons are discrete controls, not double-tap/scroll targets. Commit on
    // raw UP; swallow any recognizer/synthetic mouse echo of the same touch.
    raw_touch_ = true;
    event->SetHandled();
    const int id = event->pointer_details().id;
    if (!GetEnabled() || !IsDrawn()) { CancelPendingPress(); return; }
    if (event->type() == ui::EventType::kTouchPressed) {
      if (touch_id_) { CancelPendingPress(); return; }
      touch_id_ = id;
      long_pressed_ = false;
      SetState(STATE_PRESSED);
      BeginRepeat(!tap_only);
      if (long_press_ && !tap_only)
        touch_hold_timer_.Start(FROM_HERE, base::Milliseconds(500), this,
                                &LocalKeyboardButton::TouchLongPress);
    } else if (event->type() == ui::EventType::kTouchCancelled) {
      CancelPendingPress();
    } else if (touch_id_ == id) {
      if (!HitTestPoint(event->location())) { CancelPendingPress(); return; }
      if (event->type() == ui::EventType::kTouchReleased) {
        const bool click = !long_pressed_ && !repeat_count_ && !repeat_cancelled_;
        CancelPendingPress();
        // NotifyClick may destroy this View. Nothing may follow the callback.
        if (click) NotifyClick(*event);
      }
    }
  }
 protected:
  void UpdateColors() override {
    MdTextButton::UpdateColors();
    if (bare_) { SetBackground(nullptr);return; }
    if (!GetWidget()) return;
    const auto state = GetVisualState() == STATE_DISABLED ? KeyboardVisualState::kDisabled :
        GetVisualState() == STATE_PRESSED ? KeyboardVisualState::kPressed :
        HasFocus() ? KeyboardVisualState::kFocused :
        GetVisualState() == STATE_HOVERED ? KeyboardVisualState::kHovered : KeyboardVisualState::kNormal;
    const auto colors = popup_row_ ? LocalKeyboardPopupRowColors(dark_, selected_, state)
                                   : LocalKeyboardKeyColors(dark_, selected_, primary_, state);
    // Paint the state outline without adding border insets or changing hit boxes.
    SetBackground(views::CreateBackgroundFromPainter(
        views::Painter::CreateRoundRectWith1PxBorderPainter(colors.background,
            colors.outline, popup_row_ ? gfx::RoundedCornersF(height() / 2.f) : GetCornerRadii(),
            SkBlendMode::kSrcOver, true, true)));
  }
  void OnGestureEvent(ui::GestureEvent* event) override {
    if (raw_touch_) { event->SetHandled(); return; }
    if (!GetEnabled()) { CancelRepeat(); return; }
    if (event->type() == ui::EventType::kGestureTapDown) {
      long_pressed_ = false;
      BeginRepeat();
    }
    if (repeat_) {
      const auto type = event->type();
      const bool suppress = repeat_count_ || repeat_cancelled_;
      if (type == ui::EventType::kGestureTapCancel ||
          type == ui::EventType::kGestureScrollBegin ||
          type == ui::EventType::kGesturePinchBegin ||
          type == ui::EventType::kGestureEnd ||
          (type == ui::EventType::kGestureBegin && event->details().touch_points() > 1)) {
        CancelRepeat();
        SetState(STATE_NORMAL);
        event->SetHandled();
        return;
      }
      if (type == ui::EventType::kGestureTap || type == ui::EventType::kGestureLongTap) {
        repeat_timer_.Stop();
        repeat_active_ = false;
        if (suppress || type == ui::EventType::kGestureLongTap) {
          SetState(STATE_NORMAL);
          event->SetHandled();
          return;
        }
      }
      if (type == ui::EventType::kGestureLongPress) {
        event->SetHandled();
        return;
      }
    }
    if (long_press_ && GetEnabled() &&
        event->type() == ui::EventType::kGestureLongPress) {
      // Use Chromium's configured native long-press timeout (default 500ms),
      // not PenChat's 450ms timer. Keep suppressing until the next touch.
      const bool first = !long_pressed_;
      long_pressed_ = true;
      SetState(STATE_NORMAL);
      event->SetHandled();
      auto callback = long_press_;
      if (first) callback.Run();
      return;
    }
    if (long_pressed_) {
      event->SetHandled();  // No extra language toggle on tap/long-tap/release.
      return;
    }
    MdTextButton::OnGestureEvent(event);
  }
  bool OnMousePressed(const ui::MouseEvent& event) override {
    if (event.flags() & (ui::EF_IS_SYNTHESIZED | ui::EF_FROM_TOUCH)) return false;
    raw_touch_ = false;
    long_pressed_ = false;
    const bool accepted = MdTextButton::OnMousePressed(event);
    if (accepted && event.IsOnlyLeftMouseButton()) BeginRepeat();
    return accepted;
  }
  bool OnMouseDragged(const ui::MouseEvent& event) override {
    if (event.flags() & (ui::EF_IS_SYNTHESIZED | ui::EF_FROM_TOUCH)) return false;
    if (key_ && !HitTestPoint(event.location())) CancelPendingPress();
    return MdTextButton::OnMouseDragged(event);
  }
  void OnMouseReleased(const ui::MouseEvent& event) override {
    if (event.flags() & (ui::EF_IS_SYNTHESIZED | ui::EF_FROM_TOUCH)) return;
    const bool suppress = long_pressed_ || repeat_count_ || repeat_cancelled_;
    repeat_timer_.Stop();
    repeat_active_ = false;
    if (suppress) { SetState(STATE_NORMAL); return; }
    MdTextButton::OnMouseReleased(event);
  }
  void OnMouseCaptureLost() override {
    if (!raw_touch_) CancelPendingPress();
    MdTextButton::OnMouseCaptureLost();
  }
  void VisibilityChanged(views::View* starting_from, bool visible) override {
    if (!visible) CancelPendingPress();
    MdTextButton::VisibilityChanged(starting_from, visible);
  }
  void OnEnabledChanged() override {
    if (!GetEnabled()) CancelPendingPress();
    MdTextButton::OnEnabledChanged();
  }
  void OnBoundsChanged(const gfx::Rect& previous) override {
    MdTextButton::OnBoundsChanged(previous);
    if (popup_row_ && previous.height() != height()) UpdateColors();
    FitText();
  }
 private:
  void TouchLongPress() {
    if (!touch_id_ || !GetEnabled() || !IsDrawn()) return;
    long_pressed_ = true;
    SetState(STATE_NORMAL);
    auto callback = long_press_;
    callback.Run();
  }
  void BeginRepeat(bool allowed=true) {
    repeat_timer_.Stop();
    repeat_active_ = false;
    repeat_cancelled_ = false;
    repeat_count_ = 0;
    if (!allowed || !repeat_ || !GetEnabled() || !IsDrawn()) return;
    repeat_active_ = true;
    repeat_timer_.Start(FROM_HERE, base::Milliseconds(450), this,
                        &LocalKeyboardButton::RepeatKey);
  }
  void CancelRepeat() {
    repeat_active_ = false;
    repeat_cancelled_ = true;
    repeat_timer_.Stop();
  }
  void RepeatKey() {
    if (!repeat_active_ || !GetEnabled() || !IsDrawn()) { CancelRepeat(); return; }
    ++repeat_count_;
    auto owner = weak_factory_.GetWeakPtr();
    auto callback = repeat_;
    callback.Run();
    // Native editing can close the keyboard or rebuild this button.
    if (!owner || !owner->repeat_active_ || !owner->GetEnabled() || !owner->IsDrawn()) return;
    const int delay = 180 - std::min(owner->repeat_count_, 6) * 20;
    owner->repeat_timer_.Start(FROM_HERE, base::Milliseconds(delay),
        owner.get(), &LocalKeyboardButton::RepeatKey);
  }
  bool key_;
  bool emoji_font_=false;
  bool raw_touch_ = false;
  std::optional<int> touch_id_;
  base::OneShotTimer touch_hold_timer_;
  bool dark_ = true, selected_ = false, primary_ = false;
  bool long_pressed_ = false;
  bool repeat_active_ = false, repeat_cancelled_ = false;
  bool bare_ = false;
  bool popup_row_ = false;
  int repeat_count_ = 0;
  base::RepeatingClosure long_press_, repeat_;
  base::OneShotTimer repeat_timer_;
  base::WeakPtrFactory<LocalKeyboardButton> weak_factory_{this};
};
BEGIN_METADATA(LocalKeyboardButton)
END_METADATA

class LocalKeyboardPopupBackdrop final : public views::View {
  METADATA_HEADER(LocalKeyboardPopupBackdrop, views::View)
 public:
  explicit LocalKeyboardPopupBackdrop(base::RepeatingClosure dismiss)
      : dismiss_(std::move(dismiss)) {
    SetFocusBehavior(FocusBehavior::NEVER);
  }
 protected:
  bool OnMousePressed(const ui::MouseEvent& event) override {
    return !(event.flags() & (ui::EF_FROM_TOUCH | ui::EF_IS_SYNTHESIZED));
  }
  void OnMouseReleased(const ui::MouseEvent& event) override {
    if (event.flags() & (ui::EF_FROM_TOUCH | ui::EF_IS_SYNTHESIZED)) return;
    if (event.IsOnlyLeftMouseButton()) Dismiss();
  }
  void OnGestureEvent(ui::GestureEvent* event) override {
    const bool tap = event->type() == ui::EventType::kGestureTap;
    event->SetHandled();
    if (tap) Dismiss();
  }
 private:
  void Dismiss() { auto callback = dismiss_; callback.Run(); }
  base::RepeatingClosure dismiss_;
};
BEGIN_METADATA(LocalKeyboardPopupBackdrop)
END_METADATA

SkColor Foreground(bool dark) {
  return LocalKeyboardPalette(dark).foreground;
}
SkColor Canvas(bool dark) {
  return LocalKeyboardPalette(dark).canvas;
}
// PenChat stylePopupPanel: popup fill, 1px border, 16px (24px portrait) radius.
std::unique_ptr<views::Background> KeyboardSurface(bool dark, bool portrait = false) {
  const auto p = LocalKeyboardPalette(dark);
  return views::CreateBackgroundFromPainter(views::Painter::CreateRoundRectWith1PxBorderPainter(
      p.popup, p.outline, gfx::RoundedCornersF(portrait ? kKeyboardDesign.portrait_menu_radius
                                                        : kKeyboardDesign.menu_radius),
      SkBlendMode::kSrcOver, true, true));
}
gfx::Rect Rect(LocalKeyboardRect r, int inset = 0) {
  r = LocalKeyboardInset(r, inset);
  return {r.x, r.y, r.width, r.height};
}
std::u16string ActionLabel(const std::string& action, std::u16string fallback,
                           const LocalKeyboardState& state) {
  const bool en = state.english_ui;
  if (action == "backspace") return en ? u"Backspace" : u"\u9000\u683c";
  if (action == "space") return en ? u"Space" : u"\u7a7a\u683c";
  if (action == "enter") return en ? u"Enter" : u"\u6362\u884c";
  if (action == "shift") return state.shift_locked
      ? (en ? u"Shift locked" : u"\u5927\u5199\u9501\u5b9a")
      : (en ? u"Shift" : u"\u5927\u5c0f\u5199");
  if (action == "language") return en ? u"Input language" : u"\u8f93\u5165\u8bed\u8a00";
  if (action == "layout") return en ? u"Keyboard layout" : u"\u952e\u76d8\u5e03\u5c40";
  if (action == "punctuation") return en ? u"Punctuation" : u"\u6807\u70b9";
  if (action == "numbers" && state.page != 0)
    return en ? u"Letters" : u"\u5b57\u6bcd";
  if (action == "numbers") return en ? u"Numbers" : u"\u6570\u5b57";
  if (action == "symbols") return state.page == 1
      ? (en ? u"Symbols" : u"\u7b26\u53f7") : (en ? u"Numbers" : u"\u6570\u5b57");
  if (action == "left") return en ? u"Move left" : u"\u5de6\u79fb";
  if (action == "right") return en ? u"Move right" : u"\u53f3\u79fb";
  if (action == "select_all") return en ? u"Select all" : u"\u5168\u9009";
  if (action == "copy") return en ? u"Copy" : u"\u590d\u5236";
  if (action == "clipboard") return en ? u"Clipboard" : u"\u526a\u8d34\u677f";
  if (action == "emoji-open") return en ? u"Emoji" : u"\u8868\u60c5";
  if (action == "emoji-back") return en ? u"Return to keyboard" : u"\u8fd4\u56de\u952e\u76d8";
  if (action == "emoji-delete") return en ? u"Backspace" : u"\u9000\u683c";
  if (action == "paste") return en ? u"Paste" : u"\u7c98\u8d34";
  if (action == "cut") return en ? u"Cut" : u"\u526a\u5207";
  if (action == "undo") return en ? u"Undo" : u"\u64a4\u9500";
  if (action == "cancel") return en ? u"Cancel" : u"\u53d6\u6d88";
  if (action == "done") return en ? u"Done" : u"\u5b8c\u6210";
  if (action == "official") return en ? u"System keyboard" : u"\u5b98\u65b9\u952e\u76d8";
  if (action == "candidates-expand") return en ? u"All candidates" : u"\u5168\u90e8\u5019\u9009";
  return fallback;
}
const gfx::VectorIcon* ActionIcon(const std::string& action) {
  if (action == "backspace") return &kDeleteIcon;
  if (action == "enter") return &kReturnIcon;
  if (action == "shift") return &vector_icons::kKeyboardArrowUpIcon;
  if (action == "language") return &kLanguageGridIcon;
  if (action == "left") return &vector_icons::kArrowBackIcon;
  if (action == "right") return &vector_icons::kArrowForwardIcon;
  if (action == "select_all") return &vector_icons::kSelectWindowIcon;
  if (action == "copy") return &vector_icons::kContentCopyIcon;
  if (action == "paste" || action == "clipboard") return &vector_icons::kContentPasteIcon;
  if (action == "emoji-open") return &kEmojiIcon;
  if (action == "emoji-delete") return &kDeleteIcon;
  if (action == "popup-close" || action == "emoji-back") return &vector_icons::kArrowBackIcon;
  if (action == "undo") return &vector_icons::kUndoIcon;
  if (action == "candidates-expand") return &vector_icons::kExpandMoreOldIcon;
  return nullptr;
}
}  // namespace

// Only visible rows are painted. The viewport is bounded by ScrollView; long
// lists do not allocate a child button per candidate or overflow horizontally.
class LocalKeyboardCandidates final : public views::View {
  METADATA_HEADER(LocalKeyboardCandidates, views::View)

 public:
  explicit LocalKeyboardCandidates(base::RepeatingCallback<void(uint64_t, size_t)> choose,
                                    bool exact = false)
      : choose_(std::move(choose)), exact_mode_(exact) {
    SetFocusBehavior(FocusBehavior::NEVER);
    GetViewAccessibility().SetRole(ax::mojom::Role::kList);
    GetViewAccessibility().SetName(u"Candidates");
  }
  void ResetForPassword() {
    pressed_.Cancel();
    hovered_.reset();
    values_.clear();
    corrected_.clear();
    preedit_.clear();
    cells_.clear();
    password_ = true;
    SchedulePaint();
  }
  bool Update(const LocalKeyboardState& state, int width, bool expanded) {
    const bool language = !styled_ || english_ != state.english_ui;
    const bool theme = !styled_ || dark_ != state.dark;
    const bool captions = exact_mode_
        ? language || values_.size() != state.exact.size() + 1 ||
              !std::equal(state.exact.begin(), state.exact.end(), values_.begin() + 1)
        : values_ != state.candidates || corrected_ != state.corrected;
    const bool resize = width != viewport_width_ || expanded != expanded_;
    const bool reset = captions || state.revision != revision_ ||
        state.preedit != preedit_ || state.layout != layout_ || state.page != page_ ||
        state.password != password_;
    const bool busy_changed = state.busy != busy_;
    // A new edit target invalidates a press, not the measured candidate cells.
    const bool cancel = reset || resize || busy_changed ||
        state.text.revision() != text_revision_ || state.selection != selection_;
    if (!cancel && !theme && !language) return false;
    const bool highlight = pressed_.index.has_value() || hovered_.has_value();
    if (cancel) { pressed_.Cancel(); hovered_.reset(); }
    if (captions) {
      if (exact_mode_) {
        values_.assign(1, state.english_ui ? u"All" : u"\u5168\u90e8");
        values_.insert(values_.end(), state.exact.begin(), state.exact.end());
      } else {
        values_ = state.candidates;
        corrected_ = state.corrected;
      }
    }
    const bool measure = resize || captions || state.password != password_;
    viewport_width_ = width;
    expanded_ = expanded;
    revision_ = state.revision;
    preedit_ = state.preedit;
    text_revision_ = state.text.revision();
    selection_ = state.selection;
    layout_ = state.layout;
    page_ = state.page;
    password_ = state.password;
    busy_ = state.busy;
    dark_ = state.dark;
    english_ = state.english_ui;
    styled_ = true;
    if (busy_changed) SetEnabled(!busy_);
    if (language) GetViewAccessibility().SetName(exact_mode_
        ? (english_ ? u"Phonetic filter" : u"\u62fc\u97f3\u7b5b\u9009")
        : (english_ ? u"Candidates" : u"\u5019\u9009\u8bcd"));
    if (theme) SetBackground(views::CreateSolidBackground(Canvas(dark_)));
    if (measure) RebuildCells();
    else if (theme || busy_changed || highlight) SchedulePaint();
    return reset;
  }

 protected:
  void VisibilityChanged(views::View*, bool visible) override {
    if (!visible) { pressed_.Cancel(); hovered_.reset(); }
  }
  // PenChat candidate cells: no resting fill, a 6px rounded cap only while
  // pressed, 1x26px dividers on shared edges and a 5px accent correction dot.
  void OnPaint(gfx::Canvas* canvas) override {
    views::View::OnPaint(canvas);
    if (password_) return;
    gfx::Rect clip;
    if (!canvas->GetClipBounds(&clip)) return;
    const auto palette = LocalKeyboardPalette(dark_);
    const auto& design = kKeyboardDesign;
    const gfx::FontList font(CandidateFont());
    for (size_t i = 0; i < cells_.size(); ++i) {
      const auto row = Rect(cells_[i]);
      if (!row.Intersects(clip)) continue;
      const bool corrected = i < corrected_.size() && corrected_[i];
      const auto foreground = busy_ ? palette.muted : palette.foreground;
      if (pressed_.index == i && !busy_) {
        cc::PaintFlags fill;
        fill.setAntiAlias(true);
        fill.setColor(palette.key);
        canvas->DrawRoundRect(gfx::RectF(row), design.candidate_radius, fill);
      } else if (hovered_ == i && !busy_) {
        cc::PaintFlags fill;
        fill.setAntiAlias(true);
        fill.setColor(palette.popup_highlight);
        canvas->DrawRoundRect(gfx::RectF(row), design.candidate_radius, fill);
      }
      if (i + 1 < cells_.size() && cells_[i + 1].y == cells_[i].y &&
          cells_[i + 1].x == cells_[i].x + cells_[i].width && row.width() > 1) {
        canvas->FillRect(gfx::Rect(row.right() - 1, row.y() + design.candidate_separator_inset,
            1, std::min(design.candidate_separator_height,
                        std::max(0, row.height() - design.candidate_separator_inset))),
            palette.divider);
      }
      if (corrected && row.width() >= design.correction_right) {
        cc::PaintFlags dot;
        dot.setAntiAlias(true);
        dot.setColor(busy_ ? foreground : palette.accent);
        const float radius = design.correction_size / 2.f;
        canvas->DrawCircle(gfx::PointF(row.right() - design.correction_right + radius,
                                       row.y() + design.correction_top + radius), radius, dot);
      }
      const int inset = corrected ? design.candidate_corrected_caption_inset
                                  : design.candidate_caption_inset;
      const int caption = std::max(0, row.width() - inset);
      canvas->DrawStringRectWithFlags(values_[i], font, foreground,
          gfx::Rect(row.x() + (corrected ? design.candidate_caption_inset / 2
                                         : (row.width() - caption) / 2),
                    row.y(), caption, row.height()),
          gfx::Canvas::TEXT_ALIGN_CENTER);
    }
  }
  bool OnMousePressed(const ui::MouseEvent& event) override {
    if (event.flags() & (ui::EF_FROM_TOUCH | ui::EF_IS_SYNTHESIZED)) return false;
    if (!event.IsOnlyLeftMouseButton()) return false;
    pressed_.Begin(Hit(event.location()), revision_);
    SchedulePaint();
    return true;
  }
  void OnMouseReleased(const ui::MouseEvent& event) override {
    if (!(event.flags() & (ui::EF_FROM_TOUCH | ui::EF_IS_SYNTHESIZED))) Choose(event.location());
  }
  void OnMouseCaptureLost() override { ClearPress(); }
  void OnMouseMoved(const ui::MouseEvent& event) override {
    const auto hit = Hit(event.location());
    if (hovered_ != hit) { hovered_ = hit; SchedulePaint(); }
  }
  void OnMouseExited(const ui::MouseEvent&) override {
    if (hovered_) { hovered_.reset(); SchedulePaint(); }
  }
  void OnGestureEvent(ui::GestureEvent* event) override {
    if (event->type() == ui::EventType::kGestureTapDown) {
      pressed_.Begin(Hit(event->location()), revision_);
      SchedulePaint();
      event->SetHandled();
    } else if (event->type() == ui::EventType::kGestureTap) {
      const auto point = event->location();
      event->SetHandled();
      Choose(point);
    } else if (event->type() == ui::EventType::kGestureTapCancel ||
               event->type() == ui::EventType::kGestureScrollBegin) {
      ClearPress();
      // Leave scroll gestures unhandled for the ancestor ScrollView.
    }
  }

 private:
  void RebuildCells() {
    std::vector<int> widths;
    const gfx::FontList font(CandidateFont());
    // PenChat keyboardStyle::candidateWidth: corrected cells pad 38px, not 24px.
    if (!password_) for (size_t i = 0; i < values_.size(); ++i)
      widths.push_back(gfx::GetStringWidth(values_[i], font) +
          (i < corrected_.size() && corrected_[i]
               ? kKeyboardDesign.candidate_correction_padding - kKeyboardDesign.candidate_padding
               : 0));
    cells_ = LocalKeyboardCandidateCells(viewport_width_, widths, expanded_, exact_mode_);
    int width = viewport_width_, height = 1;
    for (const auto& cell : cells_) {
      width = std::max(width, cell.x + cell.width);
      height = std::max(height, cell.y + cell.height);
    }
    SetPreferredSize(gfx::Size(width, height));
    SchedulePaint();
  }
  std::string CandidateFont() const {
    return "sans-serif, " + std::to_string(exact_mode_ ? kKeyboardDesign.filter_font
                                                       : kKeyboardDesign.candidate_font) + "px";
  }
  std::optional<size_t> Hit(gfx::Point point) const {
    if (busy_ || password_ || !GetLocalBounds().Contains(point)) return std::nullopt;
    for (size_t i = 0; i < cells_.size(); ++i)
      if (Rect(cells_[i]).Contains(point)) return i;
    return std::nullopt;
  }
  void ClearPress() { pressed_.Cancel(); SchedulePaint(); }
  void Choose(gfx::Point point) {
    const auto hit = Hit(point);
    const bool accepted = pressed_.Matches(hit, revision_);
    const uint64_t revision = pressed_.revision;
    if (std::getenv("CHROMIUM_CAPTURE_SOCKET"))
      LOG(INFO) << "Pen candidate press accepted=" << accepted << " busy=" << busy_
                << " revision=" << revision << " current=" << revision_;
    ClearPress();
    auto choose = choose_;
    if (accepted && choose) choose.Run(revision, *hit);
  }
  base::RepeatingCallback<void(uint64_t, size_t)> choose_;
  const bool exact_mode_;
  uint64_t revision_ = 0;
  std::vector<std::u16string> values_;
  std::vector<bool> corrected_;
  std::u16string preedit_;
  uint64_t text_revision_ = 0;
  gfx::Range selection_;
  int layout_ = 0, page_ = 0;
  bool dark_ = false, password_ = false, busy_ = false;
  bool styled_ = false, english_ = false;
  bool expanded_ = false;
  int viewport_width_ = 0;
  std::vector<LocalKeyboardRect> cells_;
  LocalKeyboardChoicePress pressed_;
  std::optional<size_t> hovered_;
};
BEGIN_METADATA(LocalKeyboardCandidates)
END_METADATA

LocalKeyboardView::LocalKeyboardView(
    base::RepeatingCallback<void(std::string)> action,
    base::RepeatingCallback<void(gfx::Range)> select)
    : action_(std::move(action)), select_(std::move(select)) {
  SetFocusBehavior(FocusBehavior::NEVER);
  SetPaintToLayer();
  layer()->SetFillsBoundsOpaquely(true);
  preview_ = AddChildView(std::make_unique<LocalKeyboardPreview>(base::BindRepeating(
      &LocalKeyboardView::Select, weak_factory_.GetWeakPtr()), base::BindRepeating(
      &LocalKeyboardView::Dispatch, weak_factory_.GetWeakPtr())));
  preedit_ = AddChildView(std::make_unique<views::Label>());
  status_ = AddChildView(std::make_unique<views::Label>());
  for (auto* label : {preedit_.get(), status_.get()}) {
    label->SetFocusBehavior(FocusBehavior::NEVER);
    label->SetCanProcessEventsWithinSubtree(false);
    label->SetHorizontalAlignment(gfx::ALIGN_LEFT);
    label->SetFontList(gfx::FontList("sans-serif, " +
        std::to_string(kKeyboardDesign.composition_font) + "px"));
    label->SetBorder(views::CreateEmptyBorder(gfx::Insets::VH(0, 4)));
  }
  scroll_ = AddChildView(std::make_unique<views::ScrollView>(
      views::ScrollView::ScrollWithLayers::kEnabled));
  scroll_->SetFocusBehavior(FocusBehavior::NEVER);
  scroll_->SetUseContentsPreferredSize(true);
  scroll_->SetHorizontalScrollBarMode(views::ScrollView::ScrollBarMode::kHiddenButEnabled);
  scroll_->SetVerticalScrollBarMode(views::ScrollView::ScrollBarMode::kHiddenButEnabled);
  scroll_->horizontal_scroll_bar()->SetFocusBehavior(FocusBehavior::NEVER);
  scroll_->vertical_scroll_bar()->SetFocusBehavior(FocusBehavior::NEVER);
  candidates_ = scroll_->SetContents(std::make_unique<LocalKeyboardCandidates>(
      base::BindRepeating(&LocalKeyboardView::SelectCandidate, weak_factory_.GetWeakPtr())));
  exact_scroll_ = AddChildView(std::make_unique<views::ScrollView>(
      views::ScrollView::ScrollWithLayers::kEnabled));
  exact_scroll_->SetFocusBehavior(FocusBehavior::NEVER);
  exact_scroll_->SetUseContentsPreferredSize(true);
  exact_scroll_->SetHorizontalScrollBarMode(views::ScrollView::ScrollBarMode::kDisabled);
  exact_scroll_->SetVerticalScrollBarMode(views::ScrollView::ScrollBarMode::kHiddenButEnabled);
  exact_scroll_->horizontal_scroll_bar()->SetFocusBehavior(FocusBehavior::NEVER);
  exact_scroll_->vertical_scroll_bar()->SetFocusBehavior(FocusBehavior::NEVER);
  exact_ = exact_scroll_->SetContents(std::make_unique<LocalKeyboardCandidates>(
      base::BindRepeating(&LocalKeyboardView::SelectExact, weak_factory_.GetWeakPtr()), true));
  keys_ = AddChildView(std::make_unique<views::View>());
  keys_->SetFocusBehavior(FocusBehavior::NEVER);
  // The key container spans the bottom row, including the rail's x range.
  // Keep the rail above that transparent container for native hit testing.
  ReorderChildView(exact_scroll_, children().size() - 1);
  ReorderChildView(scroll_, children().size() - 1);
  finish_buttons_.push_back(AddAction(this, "cancel", u"Cancel"));
  finish_buttons_.push_back(AddAction(this, "done", u"Done"));
  official_ = AddAction(this, "official", u"System keyboard");
  clipboard_ = AddAction(this, "clipboard", u"Clipboard");
  candidate_expand_ = AddAction(this, "candidates-expand", u"All");
  AddChildView(preview_->CreateHandle(false));
  AddChildView(preview_->CreateHandle(true));
  AddChildView(preview_->CreateEditMenu());
  popup_ = AddChildView(std::make_unique<LocalKeyboardPopupBackdrop>(
      base::BindRepeating(&LocalKeyboardView::Dispatch, weak_factory_.GetWeakPtr(),
                          "popup-close")));
  popup_->SetVisible(false);
  AddChildView(preview_->CreateMagnifier());
  Update(LocalKeyboardState());
}
LocalKeyboardView::~LocalKeyboardView() = default;
void LocalKeyboardView::SetPerformance(KeyboardPerformance* value) {
  performance_=value;
  preview_->SetPerformance(value);
}

void LocalKeyboardView::CancelHeldKeys() {
  if (history_press_ && key_touch_target_)
    static_cast<LocalKeyboardButton*>(key_touch_target_.get())->CancelPendingPress();
  history_press_.reset();
  key_touch_target_.reset();
  key_touch_contacts_.clear();
  preview_->CancelInteraction();
  for (const auto& button : key_buttons_)
    static_cast<LocalKeyboardButton*>(button.get())->CancelPendingPress();
  for (const auto& button : finish_buttons_)
    static_cast<LocalKeyboardButton*>(button.get())->CancelPendingPress();
  for (auto* button : {official_.get(), clipboard_.get(), candidate_expand_.get()})
    if (button) static_cast<LocalKeyboardButton*>(button)->CancelPendingPress();
  for (const auto& button : popup_buttons_)
    static_cast<LocalKeyboardButton*>(button.get())->CancelPendingPress();
  for (const auto& button : history_buttons_)
    static_cast<LocalKeyboardButton*>(button.get())->CancelPendingPress();
}

bool LocalKeyboardView::HandleTouch(ui::TouchEvent* event) {
  const int id = event->pointer_details().id;
  gfx::Point point = event->root_location() +
      GetWidget()->GetWindowBoundsInScreen().OffsetFromOrigin();
  views::View::ConvertPointFromScreen(this, &point);
  if (event->type() == ui::EventType::kTouchPressed) {
    auto* handler = GetEventHandlerForPoint(point);
    const bool history = history_scroll_ && handler && history_scroll_->Contains(handler);
    while (handler && handler != this && !views::AsViewClass<LocalKeyboardButton>(handler))
      handler = handler->parent();
    auto* button = views::AsViewClass<LocalKeyboardButton>(handler);
    if (!button && !history) return false;  // Preview and candidates keep native gestures.
    key_touch_contacts_.insert(id);
    if (!touch_blocked_ && key_touch_contacts_.size() == 1) {
      if (history)
        history_press_ = HistoryPress{id, point.x(), point.y(), history_scroll_->GetVisibleRect().y()};
      if (button) key_touch_target_ = button->GetWeakPtr();
    }
  }
  if (!key_touch_contacts_.contains(id)) return false;
  if (history_press_ && history_press_->id == id) {
    const auto type = event->type();
    if (type == ui::EventType::kTouchMoved || type == ui::EventType::kTouchReleased) {
      const int dy = point.y() - history_press_->y;
      if (!history_press_->dragging &&
          std::max(std::abs(point.x() - history_press_->x), std::abs(dy)) > 8) {
        history_press_->dragging = true;
        if (key_touch_target_) {
          static_cast<LocalKeyboardButton*>(key_touch_target_.get())->CancelPendingPress();
          key_touch_target_.reset();
        }
      }
      // Anchor to DOWN, not the last row hit. Reversing direction or reaching
      // the edge of a short list must never turn an established drag into Paste.
      if (history_press_->dragging && history_scroll_)
        history_scroll_->ScrollToPosition(history_scroll_->vertical_scroll_bar(), history_press_->offset - dy);
    }
    if (type == ui::EventType::kTouchReleased || type == ui::EventType::kTouchCancelled)
      history_press_.reset();
  }
  const auto target = key_touch_target_;
  if (event->type() == ui::EventType::kTouchReleased ||
      event->type() == ui::EventType::kTouchCancelled) {
    key_touch_contacts_.erase(id);
    key_touch_target_.reset();
  }
  if (target && !touch_blocked_) {
    views::View::ConvertPointToTarget(this, target.get(), &point);
    ui::TouchEvent forwarded(*event);
    forwarded.set_location(point);
    static_cast<LocalKeyboardButton*>(target.get())->HandleTouch(&forwarded,edge_tap_only_);
  }
  return true;
}

void LocalKeyboardView::SetTouchBlocked(bool blocked) {
  touch_blocked_ = blocked;
  preview_->SetInteractionBlocked(blocked);
  if (blocked) {
    CancelHeldKeys();
    CloseClipboard();
    ShowPopup(LocalKeyboardPopup::kNone);
  }
}

void LocalKeyboardView::ResetTransientUi() {
  CancelHeldKeys();
  CloseClipboard();
  touch_blocked_ = false;
  preview_->CancelInteraction();
  preview_->SetInteractionBlocked(false);
  candidates_expanded_ = false;
  ShowPopup(LocalKeyboardPopup::kNone);
  SetEmojiPage(std::nullopt);
  layout_inputs_.reset();
  InvalidateLayout();
}

views::MdTextButton* LocalKeyboardView::AddAction(
    views::View* parent, std::string action, std::u16string label) {
  const auto name = ActionLabel(action, label, state_);
  const auto caption = action == "space" || action == "enter" || action == "cut"
      ? name : label;
  auto* button = parent->AddChildView(std::make_unique<LocalKeyboardButton>(
      parent == keys_ ? base::BindRepeating(&LocalKeyboardView::DispatchKey,
          weak_factory_.GetWeakPtr(), key_buttons_.size())
          : base::BindRepeating(&LocalKeyboardView::Dispatch,
              weak_factory_.GetWeakPtr(), action),
      ActionIcon(action) ? std::u16string() : caption, parent == keys_,
      action == "language" ? base::BindRepeating(&LocalKeyboardView::Dispatch,
          weak_factory_.GetWeakPtr(), "layout") : base::RepeatingClosure(),
      action == "backspace" ? base::BindRepeating(&LocalKeyboardView::Dispatch,
          weak_factory_.GetWeakPtr(), action) : base::RepeatingClosure()));
  button->SetFocusBehavior(FocusBehavior::NEVER);
  button->SetRequestFocusOnPress(false);
  button->SetTooltipText(name);
  button->GetViewAccessibility().SetName(name);
  button->SetCornerRadius(8);
  button->SetCustomPadding(gfx::Insets::VH(0, 2));
  button->SetMinSize(gfx::Size());
  if (action.starts_with("emoji:")) button->UseEmojiFont();
  StyleChromeAction(button);
  StyleAction(button, action);
  return button;
}

void LocalKeyboardView::DispatchKey(size_t index) {
  if (index < key_actions_.size()) Dispatch(key_actions_[index]);
}

void LocalKeyboardView::UpdateKeys() {
  auto rows = emoji_category_ ? LocalKeyboardEmojiKeys(*emoji_category_,state_.english_ui)
      : LocalKeyboardKeys(state_.layout,state_.page,state_.shift,state_.password);
  const bool rebuild = !LocalKeyboardSameTopology(key_rows_, rows);
  if (rebuild) {
    layout_inputs_.reset();
    key_bounds_dirty_ = true;
    key_buttons_.clear();
    key_actions_.clear();
    keys_->RemoveAllChildViews();
  }
  size_t i = 0;
  for (const auto& row : rows) {
    for (const auto& key : row) {
      if (rebuild) {
        key_buttons_.push_back(AddAction(keys_, key.action, key.label));
        key_actions_.push_back(key.action);
      } else {
        auto* button = key_buttons_[i].get();
        const auto caption = ActionIcon(key.action) ? std::u16string() :
            key.action == "space" ? (state_.layout == 1 ? u"English" : u"\u62fc\u97f3") : key.label;
        const bool changed = key_actions_[i] != key.action || button->GetText() != caption;
        key_actions_[i] = key.action;
        if (button->GetText() != caption) button->SetText(caption);
        if (changed || key.action == "shift") StyleAction(button, key.action);
        if (changed) static_cast<LocalKeyboardButton*>(button)->FitText();
      }
      ++i;
    }
  }
  key_rows_ = std::move(rows);
}

void LocalKeyboardView::StyleAction(views::MdTextButton* button,
                                    const std::string& action) {
  const bool hide=state_.phone && action=="done";
  const bool bare=state_.phone && (action=="done" || action=="language");
  const auto name = hide?(state_.english_ui?u"Hide keyboard":u"\u6536\u8d77\u952e\u76d8"):
      ActionLabel(action, std::u16string(button->GetText()), state_);
  button->SetTooltipText(name);
  button->GetViewAccessibility().SetName(name);
  bool caption_changed = false;
  const auto caption = [&](const std::u16string& value) {
    if (button->GetText() == value) return;
    button->SetText(value);
    caption_changed = true;
  };
  if (action == "cut") caption(name);
  const int layout_height=height()+dock_top_;
  const bool portrait=layout_height>width() && LocalKeyboardUsesPenChat(width(),layout_height);
  if (action == "done" || action == "cancel" || action == "official") caption(
      action=="done" && (portrait||hide)?std::u16string():action=="official" && portrait?
      (state_.english_ui?u"System":u"\u5b98\u65b9"):name);
  if (action == "candidates-expand") caption({});
  if (action == "layout") caption(state_.layout == 1 ? u"EN" : state_.layout == 2 ? u"9" : u"26");
  if (action == "symbols") caption(state_.page == 1 ? u"#+=" : u"123");
  if (action == "space") caption(state_.layout == 1 ? u"English"
      : u"\u62fc\u97f3");
  const bool primary=action=="done" && !bare;
  const bool active = (action == "shift" && (state_.shift || state_.shift_locked)) ||
      (emoji_category_ && emoji_category_==LocalKeyboardEmojiCategory(action)) ||
      (action == "candidates-expand" && candidates_expanded_) ||
      action == "layout:" + std::to_string(state_.layout) ||
      (action == "numbers" && state_.page == 1) ||
      (action == "symbols" && state_.page == 2) || primary;
  const auto colors = LocalKeyboardKeyColors(state_.dark, active, primary,
                                             KeyboardVisualState::kNormal);
  button->SetCornerRadius(primary ? kKeyboardDesign.primary_radius : kKeyboardDesign.key_radius);
  button->SetBgColorOverrideDeprecated(bare?SK_ColorTRANSPARENT:colors.background);
  button->SetEnabledTextColors(colors.foreground);
  if (const auto* icon = action=="done" && (portrait||hide)? &vector_icons::kKeyboardArrowDownIcon : action == "shift" && state_.shift_locked
                            ? &kShiftLockIcon : action == "candidates-expand" && candidates_expanded_
                            ? &vector_icons::kKeyboardArrowUpIcon : ActionIcon(action)) {
    button->SetImageModel(views::Button::STATE_NORMAL,
        ui::ImageModel::FromVectorIcon(*icon, colors.foreground,
            button->width() ? std::clamp(button->width() - 4, 14, 24) : 24));
    for (const auto& [native, visual] : std::array{
             std::pair{views::Button::STATE_HOVERED, KeyboardVisualState::kHovered},
             std::pair{views::Button::STATE_PRESSED, KeyboardVisualState::kPressed},
             std::pair{views::Button::STATE_DISABLED, KeyboardVisualState::kDisabled}}) {
      button->SetImageModel(native, ui::ImageModel::FromVectorIcon(*icon,
          LocalKeyboardKeyColors(state_.dark, active, primary, visual).foreground,
          button->width() ? std::clamp(button->width() - 4, 14, 24) : 24));
    }
  }
  button->SetEnabled(LocalKeyboardActionAllowed(action, state_.busy, state_.password));
  // All action buttons are created by AddAction as LocalKeyboardButton.
  static_cast<LocalKeyboardButton*>(button)->ConfigureColors(state_.dark, active, primary,bare);
  if (caption_changed) static_cast<LocalKeyboardButton*>(button)->FitText();
}

void LocalKeyboardView::UpdateEnabledActions() {
  const auto update = [this](views::MdTextButton* button, const std::string& action) {
    const bool enabled = LocalKeyboardActionAllowed(action, state_.busy, state_.password);
    if (button->GetEnabled() != enabled) button->SetEnabled(enabled);
  };
  for (size_t i = 0; i < key_buttons_.size(); ++i)
    update(key_buttons_[i], key_actions_[i]);
  update(finish_buttons_[0], "cancel");
  update(finish_buttons_[1], "done");
  update(official_, "official");
  update(clipboard_, "clipboard");
  update(candidate_expand_, "candidates-expand");
  for (size_t i = 0; i < popup_buttons_.size(); ++i)
    update(popup_buttons_[i], popup_actions_[i]);
  for (size_t i = 0; i < history_buttons_.size(); ++i)
    update(history_buttons_[i], history_actions_[i]);
}

void LocalKeyboardView::Update(const LocalKeyboardState& state) {
  if (!key_buttons_.empty() && state == state_) return;
  const bool initial = key_buttons_.empty();
  const bool leave_emoji=emoji_category_ && (!state.can_emoji || state.password ||
      state.layout!=state_.layout || state.page!=state_.page || state.english_ui!=state_.english_ui);
  if (leave_emoji) {
    CancelHeldKeys();
    emoji_category_.reset();
  }
  const bool keys_changed = initial || leave_emoji || state.layout != state_.layout ||
      state.page != state_.page || state.shift != state_.shift ||
      state.english_ui != state_.english_ui || state.password != state_.password;
  const bool preview_changed = initial || state.dark != state_.dark ||
      state.rounded_display != state_.rounded_display ||
      state.tall_display_ui != state_.tall_display_ui ||
      state.english_ui != state_.english_ui || state.text != state_.text ||
      state.selection != state_.selection || state.password != state_.password ||
      state.can_paste != state_.can_paste || state.can_undo != state_.can_undo ||
      state.busy != state_.busy;
  const bool style_changed = initial || state.dark != state_.dark || state.phone != state_.phone ||
      state.english_ui != state_.english_ui || state.password != state_.password ||
      state.layout != state_.layout || state.page != state_.page;
  const bool shift_style_changed = state.shift_locked != state_.shift_locked;
  const bool enabled_changed = initial || state.busy != state_.busy ||
      state.password != state_.password;
  const bool background_changed = initial || state.dark != state_.dark;
  const bool hints_changed = style_changed || state.status != state_.status ||
      state.preedit != state_.preedit || state.busy != state_.busy ||
      state.parked_composition != state_.parked_composition;
  if (state.rounded_display != state_.rounded_display) key_bounds_dirty_ = true;
  const bool can_expand = LocalKeyboardCanExpand(state.layout, state.page,
      state.password, state.preedit, state.candidates.size());
  const bool was_expanded = candidates_expanded_;
  if (state.password && !state_.password) {
    candidates_->ResetForPassword();
    exact_->ResetForPassword();
    preedit_->SetText({});
  }
  if (state.password != state_.password || state.phone != state_.phone)
    CloseClipboard();
  if (state.layout != state_.layout || state.page != state_.page ||
      state.password != state_.password || state.english_ui != state_.english_ui ||
      state.can_emoji != state_.can_emoji)
    ShowPopup(LocalKeyboardPopup::kNone);
  if (!can_expand) candidates_expanded_ = false;
  state_ = state;
  state_.layout = std::clamp(state_.layout, 0, 2);
  state_.page = std::clamp(state_.page, 0, 2);
  if (background_changed) {
    SetBackground(views::CreateSolidBackground(LocalKeyboardPalette(state_.dark).canvas));
    preedit_->SetEnabledColor(Foreground(state_.dark));
    status_->SetEnabledColor(LocalKeyboardPalette(state_.dark).muted);
    scroll_->SetBackgroundColor(Canvas(state_.dark));
    exact_scroll_->SetBackgroundColor(Canvas(state_.dark));
  }
  if (keys_changed) UpdateKeys();
  if (!keys_changed && shift_style_changed)
    for (size_t i = 0; i < key_buttons_.size(); ++i)
      if (key_actions_[i] == "shift") StyleAction(key_buttons_[i], key_actions_[i]);
  if (was_expanded != candidates_expanded_)
    StyleAction(candidate_expand_, "candidates-expand");
  if (style_changed) {
    for (size_t i = 0; i < key_buttons_.size(); ++i)
      StyleAction(key_buttons_[i], key_actions_[i]);
    StyleAction(finish_buttons_[0], "cancel");
    StyleAction(finish_buttons_[1], "done");
    StyleAction(official_, "official");
    StyleAction(clipboard_, "clipboard");
    StyleAction(candidate_expand_, "candidates-expand");
    if (popup_panel_ && popup_->GetVisible()) {
      popup_panel_->SetBackground(KeyboardSurface(state_.dark, height()+dock_top_>width()));
      for (size_t i = 0; i < popup_buttons_.size(); ++i)
        StyleAction(popup_buttons_[i], popup_actions_[i]);
    }
    if (clipboard_open_) {
      history_page_->SetBackground(KeyboardSurface(state_.dark, height()+dock_top_>width()));
      for (size_t i = 0; i < history_buttons_.size(); ++i)
        StyleAction(history_buttons_[i], history_actions_[i]);
    } else {
      history_revision_.reset();
    }
  }
  if (enabled_changed) UpdateEnabledActions();
  if (!GetVisible() || layout_inputs_ != GetLayoutInputs()) {
    // A preedit commit can change the strip geometry inside Select(). Keep
    // the live preview synchronous so its in-progress drag stays anchored.
    if (preview_changed && GetVisible() && preview_->GetVisible() &&
        !state_.phone && !clipboard_open_ && preview_->width() > 0)
      preview_->Update(state_);
    layout_inputs_.reset();
    InvalidateLayout();
  } else {
    UpdateVisibleContent(preview_changed, hints_changed);
  }
}

void LocalKeyboardView::UpdateVisibleContent(bool preview, bool hints) {
  if (clipboard_open_) return;
  if (preview && preview_->GetVisible()) preview_->Update(state_);
  if (hints) {
    const bool show_status = state_.password || state_.preedit.empty();
    preedit_->SetVisible(!show_status);
    status_->SetVisible(show_status && (height()+dock_top_>=width() || !state_.status.empty()));
    if (!show_status) {
      // Composition errors occupy the hint, never the interactive candidate strip.
      preedit_->SetText(state_.status.empty() ? state_.preedit : state_.status);
      if (floating_preedit_) {
        const int width = std::min(preedit_bounds_.width(),
            std::max(28, preedit_->GetPreferredSize({}).width() + 8));
        auto bounds = preedit_bounds_;
        bounds.Offset(2, 2);
        bounds.set_width(std::max(0, width - 4));
        bounds.set_height(std::min(24, bounds.height()));
        preedit_->SetBoundsRect(bounds);
        preedit_->SetBackground(views::CreateRoundedRectBackground(KeyboardBlend(
            LocalKeyboardPalette(state_.dark).canvas,
            PenChatPalette(state_.dark).keyboard_canvas, 51), kKeyboardDesign.input_radius));
      } else {
        preedit_->SetBoundsRect(preedit_bounds_);
        preedit_->SetBackground(nullptr);
      }
    } else if (status_->GetVisible()) {
      status_->SetBoundsRect(status_bounds_);
      status_->SetText(LocalKeyboardStatus(state_.status, state_.busy, state_.english_ui,
          state_.layout, state_.parked_composition, state_.password));
    }
  }
  if (scroll_->GetVisible() && scroll_->width() > 0 &&
      candidates_->Update(state_, scroll_->width(), candidates_expanded_)) {
    scroll_->ScrollToPosition(scroll_->vertical_scroll_bar(), 0);
    scroll_->ScrollToPosition(scroll_->horizontal_scroll_bar(), 0);
  }
  if (exact_scroll_->GetVisible() && exact_scroll_->width() > 0 &&
      exact_->Update(state_, exact_scroll_->width(), false))
    exact_scroll_->ScrollToPosition(exact_scroll_->vertical_scroll_bar(), 0);
}

void LocalKeyboardView::Dispatch(std::string action) {
  if (touch_blocked_) { CancelHeldKeys(); return; }
  if (!LocalKeyboardActionAllowed(action, state_.busy, state_.password)) return;
  if (action=="emoji-open") {
    if (popup_kind_==LocalKeyboardPopup::kLayout) SetEmojiPage(0);
    return;
  }
  if (action=="emoji-back") {
    SetEmojiPage(std::nullopt);
    return;
  }
  if (action.starts_with("emoji-category:")) {
    if (emoji_category_) {
      if (const auto category=LocalKeyboardEmojiCategory(action)) SetEmojiPage(category);
    }
    return;
  }
  if (action.starts_with("emoji:") || action=="emoji-delete") {
    if (!state_.can_emoji || !emoji_category_) return;
    preview_->CancelInteraction();
    auto callback=action_;
    if (callback) callback.Run(std::move(action));
    return;
  }
  if (std::getenv("CHROMIUM_CAPTURE_SOCKET") &&
      (action == "backspace" || action == "select_all" || action.starts_with("candidate:")))
    LOG(INFO) << "Pen local command=" << action;
  if (action == "layout" || action == "punctuation" || action == "popup-close") {
    ShowPopup(action == "layout" ? LocalKeyboardPopup::kLayout
        : action == "punctuation" ? LocalKeyboardPopup::kPunctuation
                                 : LocalKeyboardPopup::kNone);
    return;
  }
  preview_->CancelInteraction();
  if (action == "candidates-expand") {
    if (clipboard_open_ || emoji_category_ || !LocalKeyboardCanExpand(state_.layout, state_.page, state_.password,
                                state_.preedit, state_.candidates.size())) return;
    candidates_expanded_ = !candidates_expanded_;
    StyleAction(candidate_expand_, action);
    scroll_->ScrollToPosition(scroll_->vertical_scroll_bar(), 0);
    scroll_->ScrollToPosition(scroll_->horizontal_scroll_bar(), 0);
    InvalidateLayout();
    return;
  }
  ShowPopup(LocalKeyboardPopup::kNone);
  auto callback = action_;
  if (callback) callback.Run(std::move(action));
}
void LocalKeyboardView::SetEmojiPage(std::optional<size_t> category) {
  if (category==emoji_category_ || (category &&
      (!state_.can_emoji || state_.password || *category>=kKeyboardEmoji.size()))) return;
  CancelHeldKeys();
  CloseClipboard();
  ShowPopup(LocalKeyboardPopup::kNone);
  emoji_category_=category;
  candidates_expanded_=false;
  StyleAction(candidate_expand_,"candidates-expand");
  UpdateKeys();
  for (size_t i=0;i<key_buttons_.size();++i)
    if (LocalKeyboardEmojiCategory(key_actions_[i])) StyleAction(key_buttons_[i],key_actions_[i]);
  InvalidateLayout();
}

void LocalKeyboardView::ShowPopup(LocalKeyboardPopup popup) {
  if (popup != LocalKeyboardPopup::kNone) CloseClipboard();
  popup_kind_ = popup;
  popup_->SetVisible(popup != LocalKeyboardPopup::kNone);
  if (popup == LocalKeyboardPopup::kNone) return;
  layout_inputs_.reset();
  popup_buttons_.clear();
  popup_actions_.clear();
  popup_panel_ = nullptr;
  popup_->RemoveAllChildViews();
  popup_panel_ = popup_->AddChildView(std::make_unique<views::View>());
  popup_panel_->SetFocusBehavior(FocusBehavior::NEVER);
  popup_panel_->SetBackground(KeyboardSurface(state_.dark, height()+dock_top_>width()));
  for (const auto& key : LocalKeyboardPopupKeys(popup,state_.english_ui,state_.can_emoji)) {
    popup_buttons_.push_back(AddAction(popup_panel_, key.action, key.label));
    popup_actions_.push_back(key.action);
    if (popup == LocalKeyboardPopup::kLayout)
      static_cast<LocalKeyboardButton*>(popup_buttons_.back().get())->SetPopupRow(true);
  }
  InvalidateLayout();
}
void LocalKeyboardView::CloseClipboard() {
  if (!clipboard_open_) return;
  clipboard_open_ = false;
  history_press_.reset();
  CancelHeldKeys();
  history_page_->SetVisible(false);
  InvalidateLayout();
  auto callback = action_;
  if (callback) callback.Run("clipboard-close");
}

void LocalKeyboardView::ShowClipboard(const std::deque<std::u16string>& entries,uint64_t revision,uint64_t epoch) {
  ShowPopup(LocalKeyboardPopup::kNone);
  const bool opening = !clipboard_open_;
  if (opening) {
    CancelHeldKeys();
    preview_->CancelInteraction();
  }
  clipboard_open_ = true;
  if (!history_page_) {
    history_page_ = AddChildView(std::make_unique<views::View>());
    history_page_->SetLayoutManager(std::make_unique<views::FillLayout>());
  }
  history_page_->SetVisible(true);
  history_page_->SetBackground(KeyboardSurface(state_.dark, height()+dock_top_>width()));
  if (history_revision_ == revision && history_epoch_ == epoch) {
    if (opening) InvalidateLayout();
    return;
  }
  const int offset = !opening && history_scroll_ ? history_scroll_->GetVisibleRect().y() : 0;
  history_press_.reset();
  history_scroll_ = nullptr;
  history_buttons_.clear();
  history_actions_.clear();
  history_page_->RemoveAllChildViews();
  history_revision_ = revision;
  history_epoch_ = epoch;
  auto* scroll = history_page_->AddChildView(std::make_unique<views::ScrollView>(
      views::ScrollView::ScrollWithLayers::kEnabled));
  history_scroll_ = scroll;
  scroll->SetHorizontalScrollBarMode(views::ScrollView::ScrollBarMode::kDisabled);
  scroll->SetVerticalScrollBarMode(views::ScrollView::ScrollBarMode::kHiddenButEnabled);
  scroll->SetUseContentsPreferredSize(true);
  auto* list = scroll->SetContents(std::make_unique<views::View>());
  auto* layout=list->SetLayoutManager(std::make_unique<views::BoxLayout>(
      views::BoxLayout::Orientation::kVertical, gfx::Insets(4), 4));
  layout->set_cross_axis_alignment(views::BoxLayout::CrossAxisAlignment::kStretch);
  // A preferred-size ScrollView cannot obtain its list width from zero-width
  // rows. Give it the same content extent used to place and hit the popup.
  const auto geometry=LocalKeyboardBounds(width(),height()+dock_top_,state_.layout,state_.page,
      false,state_.password,false,state_.rounded_display,dock_top_,PageToolsRightInset());
  const int list_width=LocalKeyboardClipboardBounds(geometry,dock_top_).width;
  const int rows=std::max(1,static_cast<int>(entries.size()));
  list->SetPreferredSize(gfx::Size(list_width,4+48*rows));
  for (size_t i = 0; i < entries.size(); ++i) {
    auto caption = entries[i].substr(0, 80);
    if (caption.size() < entries[i].size()) {
      if (caption.back() >= 0xd800 && caption.back() <= 0xdbff)
        caption.pop_back();
      caption += u"\u2026";
    }
    std::replace(caption.begin(), caption.end(), u'\n', u' ');
    const auto action = "clipboard:" + std::to_string(epoch) + ":" +
        std::to_string(revision) + ":" + std::to_string(i);
    auto* button = AddAction(list, action, std::move(caption));
    history_buttons_.push_back(button);
    history_actions_.push_back(action);
    button->SetPreferredSize(gfx::Size(std::max(1,list_width-8), 44));
    static_cast<LocalKeyboardButton*>(button)->SetPopupRow(true);
    button->SetEnabled(LocalKeyboardActionAllowed(action,state_.busy,state_.password));
  }
  if (entries.empty()) {
    auto* empty = list->AddChildView(std::make_unique<views::Label>(
        state_.english_ui ? u"Clipboard empty" : u"\u526a\u8d34\u677f\u4e3a\u7a7a"));
    empty->SetPreferredSize(gfx::Size(std::max(1,list_width-8), 44));
  }
  scroll->ScrollToPosition(scroll->vertical_scroll_bar(), offset);
  InvalidateLayout();
}
void LocalKeyboardView::Select(gfx::Range selection) {
  if (touch_blocked_ || clipboard_open_) return;
  auto callback = select_;
  if (callback) callback.Run(selection);
}
void LocalKeyboardView::SelectCandidate(uint64_t revision, size_t index) {
  if (clipboard_open_ || state_.password || state_.busy || revision != state_.revision ||
      index >= state_.candidates.size()) return;
  Dispatch(LocalKeyboardChoiceAction(false, revision, index));
}
void LocalKeyboardView::SelectExact(uint64_t revision, size_t index) {
  if (clipboard_open_ || state_.password || state_.busy || revision != state_.revision ||
      state_.layout != 2 || state_.page != 0 ||
      (index && index - 1 >= state_.exact.size())) return;
  Dispatch(LocalKeyboardChoiceAction(true, revision,
      index ? std::optional<size_t>(index - 1) : std::nullopt));
}

void LocalKeyboardView::SetDockTop(int top) {
  if (top==dock_top_) return;
  dock_top_=top;
  key_bounds_dirty_=true;
  InvalidateLayout();
}

void LocalKeyboardView::SetProtectedEdgeReady(bool ready) {
  if(protected_edge_ready_==ready)return;
  protected_edge_ready_=ready;
  layout_inputs_.reset();
  key_bounds_dirty_=true;
  InvalidateLayout();
}

LocalKeyboardView::LayoutInputs LocalKeyboardView::GetLayoutInputs() const {
  const bool composing = LocalKeyboardHasComposition(state_.layout, state_.page,
      state_.password, state_.preedit);
  const bool expandable = !emoji_category_ && LocalKeyboardCanExpand(state_.layout,
      state_.page, state_.password, state_.preedit, state_.candidates.size());
  const int inset = LocalKeyboardContentRightInset(width(), height()+dock_top_, state_.phone,
      protected_edge_ready_, PageToolsRightInset());
  return {width(), height(), dock_top_, inset, state_.layout, state_.page,
          state_.rounded_display, state_.phone, state_.password, composing,
          expandable, expandable && candidates_expanded_, emoji_category_.has_value(),
          clipboard_open_};
}

void LocalKeyboardView::Layout(PassKey) {
  if (!GetVisible()) return;
  KeyboardPerformance::Scope measure(performance_,KeyboardPerformance::kLayout);
  const auto inputs = GetLayoutInputs();
  if (layout_inputs_ == inputs) {
    // Views can invalidate a caption or a scroll child independently.
    LayoutSuperclass<views::View>(this);
    return;
  }
  layout_inputs_ = inputs;
  auto g = LocalKeyboardBounds(width(), height()+dock_top_, state_.layout, state_.page,
      inputs.expandable, state_.password, inputs.expanded, state_.rounded_display,
      dock_top_, inputs.right_inset);
  const auto place=[this](LocalKeyboardRect rect,int inset=0) {
    auto bounds=Rect(rect,inset);
    bounds.Offset(0,-dock_top_);
    return bounds;
  };
  const bool composing = inputs.composing;
  const bool expanded = inputs.expanded;
  preview_->SetVisible(!clipboard_open_ && !state_.phone && g.preview.height>0);
  if (preview_->GetVisible()) preview_->SetBoundsRect(place(g.preview,1));
  preedit_bounds_ = place(g.preedit);
  floating_preedit_ = g.landscape && !g.wide_dock && !expanded;
  status_bounds_ = floating_preedit_
      ? place({g.candidates.x,g.candidates.y,g.candidates.width,std::min(44,g.candidates.height)})
      : place(g.status);
  scroll_->SetVisible(!clipboard_open_ && g.candidates.height > 0 && (!g.penchat || composing));
  if (scroll_->GetVisible()) {
    scroll_->SetBoundsRect(place(g.candidates,1));
    scroll_->SetHorizontalScrollBarMode(expanded
        ? views::ScrollView::ScrollBarMode::kDisabled
        : views::ScrollView::ScrollBarMode::kHiddenButEnabled);
    scroll_->SetVerticalScrollBarMode(expanded
        ? views::ScrollView::ScrollBarMode::kHiddenButEnabled
        : views::ScrollView::ScrollBarMode::kDisabled);
  }
  const bool candidates_over_keys=expanded && (g.shared_candidate_actions || g.wide_dock);
  exact_scroll_->SetVisible(!clipboard_open_ && !emoji_category_ && state_.layout==2 &&
      state_.page==0 && !state_.password && !candidates_over_keys);
  if (exact_scroll_->GetVisible()) exact_scroll_->SetBoundsRect(place(g.exact,1));
  const bool split_clipboard = clipboard_open_ && g.landscape && !g.wide_dock && !state_.phone;
  keys_->SetVisible(!clipboard_open_ || split_clipboard);
  if (keys_->GetVisible()) {
    const bool place_keys = key_bounds_dirty_ || keys_->bounds() != place(g.keyboard);
    if (place_keys) keys_->SetBoundsRect(place(g.keyboard));
    const auto emoji_bounds = place_keys && emoji_category_ ? LocalKeyboardEmojiKeyBounds(g)
                                                            : std::vector<LocalKeyboardRect>{};
    const auto& bounds_for_keys=emoji_category_?emoji_bounds:g.keys;
    for (size_t i = 0; i < key_buttons_.size(); ++i) {
      const bool visible = !candidates_over_keys ||
          (g.shared_candidate_actions && key_actions_[i] == "language");
      if (key_buttons_[i]->GetVisible() != visible) key_buttons_[i]->SetVisible(visible);
      if (!visible || !place_keys) continue;
      auto bounds = Rect(bounds_for_keys[i],emoji_category_?2:g.key_inset);
      bounds.Offset(-g.keyboard.x, -g.keyboard.y);
      if (key_buttons_[i]->bounds() == bounds) continue;
      const bool width_changed = key_buttons_[i]->width() != bounds.width();
      key_buttons_[i]->SetBoundsRect(bounds);
      if (width_changed) StyleAction(key_buttons_[i], key_actions_[i]);
    }
    key_bounds_dirty_ = place_keys && candidates_over_keys;
  }
  const bool show_actions = clipboard_open_ || !g.shared_candidate_actions || !composing;
  finish_buttons_[0]->SetVisible(show_actions);
  official_->SetVisible(show_actions);
  clipboard_->SetVisible(show_actions);
  if (show_actions) {
    finish_buttons_[0]->SetBoundsRect(place(g.finish[0],1));
    official_->SetBoundsRect(place(g.official,1));
    clipboard_->SetBoundsRect(place(g.clipboard,1));
  }
  candidate_expand_->SetVisible(!clipboard_open_ && g.candidate_expand.width > 0);
  if (candidate_expand_->GetVisible()) {
    const auto expand_bounds = place(g.candidate_expand,2);
    const bool expand_width_changed = candidate_expand_->width() != expand_bounds.width();
    candidate_expand_->SetBoundsRect(expand_bounds);
    if (expand_width_changed) StyleAction(candidate_expand_, "candidates-expand");
  }
  finish_buttons_[1]->SetVisible(!split_clipboard);
  if (!split_clipboard) finish_buttons_[1]->SetBoundsRect(place(g.finish[1],1));
  if (clipboard_open_) {
    preedit_->SetVisible(false);
    status_->SetVisible(false);
    history_page_->SetBoundsRect(place(LocalKeyboardClipboardBounds(g,dock_top_)));
  } else UpdateVisibleContent(true, true);
  if (popup_kind_ != LocalKeyboardPopup::kNone) {
    g.overlay.y=dock_top_;
    g.overlay.height=height();
    const auto popup = LocalKeyboardPopupBounds(g, popup_kind_,state_.can_emoji);
    popup_->SetBounds(0,0,g.overlay.width,height());
    popup_panel_->SetBoundsRect(place(popup.panel));
    for (size_t i = 0; i < popup_buttons_.size(); ++i) {
      auto bounds = Rect(popup.items[i], 2);
      bounds.Offset(-popup.panel.x, -popup.panel.y);
      const bool width_changed = popup_buttons_[i]->width() != bounds.width();
      popup_buttons_[i]->SetBoundsRect(bounds);
      if (width_changed) StyleAction(popup_buttons_[i], popup_actions_[i]);
    }
  }
  RaiseLayer();
  // Caption/font changes can invalidate a button without changing its bounds.
  // Its LabelButton layout manager must still get a pass (e.g. Pinyin -> English).
  LayoutSuperclass<views::View>(this);
}
void LocalKeyboardView::RaiseLayer() {
  if (layer()->parent()) layer()->parent()->StackAtTop(layer());
}
void LocalKeyboardView::AddedToWidget() {
  views::View::AddedToWidget();
  // Widget owns the interposer. A hidden or destroyed keyboard falls back to
  // standard targeting; the weak reference cannot outlive its view.
  auto* root = static_cast<views::internal::RootView*>(GetWidget()->GetRootView());
  root->SetEventTargeter(std::make_unique<KeyboardRootTargeter>(root,
      std::make_unique<KeyboardTargetDelegate>(root, weak_factory_.GetWeakPtr())));
  RaiseLayer();
}
bool LocalKeyboardView::OnMousePressed(const ui::MouseEvent& event) {
  if (event.flags() & (ui::EF_FROM_TOUCH | ui::EF_IS_SYNTHESIZED)) return false;
  if (!preview_->bounds().Contains(event.location())) preview_->CancelInteraction();
  return true;
}
void LocalKeyboardView::OnGestureEvent(ui::GestureEvent* event) {
  if ((event->type() == ui::EventType::kGestureTapDown ||
       event->type() == ui::EventType::kGestureTap ||
       event->type() == ui::EventType::kGestureDoubleTap) &&
      !preview_->bounds().Contains(event->location()))
    preview_->CancelInteraction();
  event->SetHandled();
}

BEGIN_METADATA(LocalKeyboardView)
END_METADATA
}  // namespace pen
