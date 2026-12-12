// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_browser/pen_local_keyboard_preview.h"
#include "pen_browser/pen_local_keyboard_layout.h"
#include "pen_browser/pen_screen_safety.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <utility>
#include "pen_browser/pen_local_keyboard_view.h"
#include "pen_browser/pen_local_keyboard_theme.h"
#include "base/functional/bind.h"
#include "base/logging.h"
#include "base/trace_event/trace_event.h"
#include "ui/accessibility/ax_enums.mojom.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/gfx/canvas.h"
#include "ui/gfx/font_list.h"
#include "ui/gfx/render_text.h"
#include "ui/views/accessibility/view_accessibility.h"
#include "ui/views/background.h"
#include "ui/compositor/layer.h"

namespace pen {
namespace {
constexpr std::array<const char*, 5> kCommands = {
    "select_all", "copy", "cut", "paste", "undo"};
constexpr std::array<const char16_t*, 5> kEnglish = {
    u"All", u"Copy", u"Cut", u"Paste", u"Undo"};
constexpr std::array<const char16_t*, 5> kChinese = {
    u"\u5168\u9009", u"\u590d\u5236", u"\u526a\u5207", u"\u7c98\u8d34", u"\u64a4\u9500"};
// PenChat caret (green dark / blue light) and accent selection grips.
SkColor CursorColor(bool dark) { return LocalKeyboardPalette(dark).caret; }
SkColor GripColor(bool dark) { return LocalKeyboardPalette(dark).accent; }
// PenChat selection-start/end: a filled circle whose quadrant facing the
// caret is square, so the grip points at the selected text edge.
void DrawGrip(gfx::Canvas* canvas, gfx::Point center, int diameter, bool start, SkColor color) {
  const int radius = std::max(1, diameter / 2);
  cc::PaintFlags flags;
  flags.setAntiAlias(true);
  flags.setColor(color);
  canvas->DrawCircle(center, radius, flags);
  canvas->FillRect(gfx::Rect(start ? center.x() : center.x() - radius,
                             center.y() - radius, radius, radius), color);
}
bool Near(gfx::Point a, gfx::Point b, int radius) {
  return std::abs(a.x() - b.x()) <= radius && std::abs(a.y() - b.y()) <= radius;
}
}  // namespace

class LocalKeyboardMagnifier final : public views::View {
  METADATA_HEADER(LocalKeyboardMagnifier, views::View)
 public:
  explicit LocalKeyboardMagnifier(base::RepeatingCallback<void(gfx::Canvas*)> paint)
      : paint_(std::move(paint)) {
    SetFocusBehavior(FocusBehavior::NEVER);
    SetCanProcessEventsWithinSubtree(false);
    SetPaintToLayer();
    layer()->SetFillsBoundsOpaquely(false);
    SetVisible(false);
  }
  ~LocalKeyboardMagnifier() override = default;
  base::WeakPtr<LocalKeyboardMagnifier> GetWeakPtr() { return weak_factory_.GetWeakPtr(); }
 protected:
  void OnPaint(gfx::Canvas* canvas) override { paint_.Run(canvas); }
 private:
  base::RepeatingCallback<void(gfx::Canvas*)> paint_;
  base::WeakPtrFactory<LocalKeyboardMagnifier> weak_factory_{this};
};
BEGIN_METADATA(LocalKeyboardMagnifier)
END_METADATA

class LocalKeyboardHandle final : public views::View {
  METADATA_HEADER(LocalKeyboardHandle, views::View)
 public:
  LocalKeyboardHandle(base::WeakPtr<LocalKeyboardPreview> owner,bool end)
      : owner_(std::move(owner)), end_(end) {
    SetFocusBehavior(FocusBehavior::NEVER);
    SetPaintToLayer();
    layer()->SetFillsBoundsOpaquely(false);
    SetVisible(false);
  }
  base::WeakPtr<LocalKeyboardHandle> GetWeakPtr() { return weak_factory_.GetWeakPtr(); }
  void SetGrip(bool start, int diameter) {
    if (start_shape_ == start && diameter_ == diameter) return;
    start_shape_ = start; diameter_ = diameter;
    SchedulePaint();
  }
 protected:
  void OnPaint(gfx::Canvas* canvas) override {
    if (!owner_) return;
    // The View is the >=44px touch target; the visible grip is centered in it.
    DrawGrip(canvas, gfx::Point(width()/2,height()/2), diameter_, start_shape_,
             GripColor(owner_->dark_));
  }
  void OnGestureEvent(ui::GestureEvent* event) override {
    event->SetHandled();
    const auto owner=owner_;
    if (!owner) return;
    auto p=event->location();
    views::View::ConvertPointToTarget(this,owner.get(),&p);
    if (event->details().touch_points()>1) owner->CancelInteraction();
    else if (event->type()==ui::EventType::kGestureTapDown) Begin(p);
    else if (event->type()==ui::EventType::kGestureScrollBegin ||
             event->type()==ui::EventType::kGestureScrollUpdate) owner->Move(p);
    else if (event->type()==ui::EventType::kGestureEnd ||
             event->type()==ui::EventType::kGestureTap ||
             event->type()==ui::EventType::kGestureLongTap) owner->End(p,0);
  }
  bool OnMousePressed(const ui::MouseEvent& event) override {
    if (!owner_ || !event.IsOnlyLeftMouseButton() ||
        (event.flags() & (ui::EF_FROM_TOUCH | ui::EF_IS_SYNTHESIZED))) return false;
    auto p=event.location();views::View::ConvertPointToTarget(this,owner_.get(),&p);
    Begin(p);return true;
  }
  bool OnMouseDragged(const ui::MouseEvent& event) override {
    if (!owner_) return false;
    auto p=event.location();views::View::ConvertPointToTarget(this,owner_.get(),&p);
    owner_->Move(p);return true;
  }
  void OnMouseReleased(const ui::MouseEvent& event) override {
    if (!owner_) return;
    auto p=event.location();views::View::ConvertPointToTarget(this,owner_.get(),&p);
    owner_->End(p,0);
  }
  void OnMouseCaptureLost() override { if (owner_) owner_->CancelInteraction(); }
 private:
  void Begin(gfx::Point p) {
    auto& target=*owner_.get();
    if (target.blocked_ || target.busy_ || target.text_->selection().is_empty()) return;
    target.Begin(p);
    target.hold_timer_.Stop();
    target.drag_=end_?LocalKeyboardPreview::Drag::kEnd:LocalKeyboardPreview::Drag::kStart;
    const auto selection=target.text_->selection();
    target.anchor_=end_?selection.start():selection.end();
    const auto caret=target.Caret(end_?selection.end():selection.start());
    target.handle_to_text_={caret.x()-p.x(),caret.CenterPoint().y()-p.y()};
  }
  base::WeakPtr<LocalKeyboardPreview> owner_;
  const bool end_;
  bool start_shape_ = true;
  int diameter_ = kKeyboardDesign.handle_minimum;
  base::WeakPtrFactory<LocalKeyboardHandle> weak_factory_{this};
};
BEGIN_METADATA(LocalKeyboardHandle)
END_METADATA

class LocalKeyboardEditMenu final : public views::View {
  METADATA_HEADER(LocalKeyboardEditMenu, views::View)
 public:
  explicit LocalKeyboardEditMenu(base::WeakPtr<LocalKeyboardPreview> owner)
      : owner_(std::move(owner)) {
    SetFocusBehavior(FocusBehavior::NEVER);
    SetPaintToLayer();
    layer()->SetFillsBoundsOpaquely(false);
    SetVisible(false);
  }
  base::WeakPtr<LocalKeyboardEditMenu> GetWeakPtr() { return weak_factory_.GetWeakPtr(); }
 protected:
  void OnPaint(gfx::Canvas* canvas) override {
    if (!owner_) return;
    const auto rect = owner_->MenuBounds();
    canvas->Translate(gfx::Vector2d(-rect.x(),-rect.y()));
    owner_->DrawMenu(canvas);
  }
  void OnGestureEvent(ui::GestureEvent* event) override {
    event->SetHandled();
    const auto owner = owner_;
    if (!owner) return;
    auto point = event->location();
    const auto rect = owner->MenuBounds();
    point.Offset(rect.x(), rect.y());
    if (event->details().touch_points() > 1) owner->CancelInteraction();
    else if (event->type() == ui::EventType::kGestureTapDown) owner->Begin(point);
    else if (event->type() == ui::EventType::kGestureTap) owner->End(point, 1);
    else if (event->type() == ui::EventType::kGestureTapCancel ||
             event->type() == ui::EventType::kGestureScrollBegin) owner->CancelInteraction();
  }
  bool OnMousePressed(const ui::MouseEvent& event) override {
    if (!owner_ || !event.IsOnlyLeftMouseButton() ||
        (event.flags() & (ui::EF_FROM_TOUCH | ui::EF_IS_SYNTHESIZED))) return false;
    auto point = event.location();
    const auto rect = owner_->MenuBounds();
    point.Offset(rect.x(), rect.y());
    owner_->Begin(point);
    return true;
  }
  void OnMouseReleased(const ui::MouseEvent& event) override {
    if (!owner_) return;
    auto point = event.location();
    const auto rect = owner_->MenuBounds();
    point.Offset(rect.x(), rect.y());
    owner_->End(point,1);
  }
  void OnMouseCaptureLost() override { if (owner_) owner_->CancelInteraction(); }
 private:
  base::WeakPtr<LocalKeyboardPreview> owner_;
  base::WeakPtrFactory<LocalKeyboardEditMenu> weak_factory_{this};
};
BEGIN_METADATA(LocalKeyboardEditMenu)
END_METADATA

LocalKeyboardPreview::LocalKeyboardPreview(
    base::RepeatingCallback<void(gfx::Range)> select,
    base::RepeatingCallback<void(std::string)> action)
    : select_(std::move(select)), action_(std::move(action)),
      text_(gfx::RenderText::CreateRenderText()) {
  trace_ = std::getenv("CHROMIUM_CAPTURE_SOCKET") != nullptr;
  SetFocusBehavior(FocusBehavior::NEVER);
  text_->SetFontList(gfx::FontList("sans-serif, 18px"));
  text_->SetMultiline(true);
  text_->SetWordWrapBehavior(gfx::WRAP_LONG_WORDS);
  text_->SetVerticalAlignment(gfx::ALIGN_TOP);
  text_->SetCursorEnabled(true);
  text_->set_focused(true);
  text_->set_clip_to_display_rect(true);
  GetViewAccessibility().SetRole(ax::mojom::Role::kStaticText);
}
LocalKeyboardPreview::~LocalKeyboardPreview() {
  if (magnifier_view_) magnifier_view_->SetVisible(false);
  if (edit_menu_) edit_menu_->SetVisible(false);
  for (auto& view : handle_views_) if (view) view->SetVisible(false);
}

void LocalKeyboardPreview::Update(const LocalKeyboardState& state) {
  KeyboardPerformance::Scope measure(performance_,KeyboardPerformance::kPreview);
  const bool theme_changed = !styled_ || state.dark != dark_;
  const bool language_changed = !styled_ || state.english_ui != english_;
  const bool text_changed = state.text.revision() != text_revision_;
  const bool content_changed = text_changed || state.password != password_;
  const bool selection_changed=content_changed || state.selection!=native_selection_ || pending_selection_;
  const bool decoration_changed=state.rounded_display!=rounded_ || state.tall_display_ui!=vertical_menu_ ||
      state.busy!=busy_ || state.can_paste!=can_paste_ || state.can_undo!=can_undo_;
  if(!content_changed && !selection_changed && !theme_changed && !language_changed && !decoration_changed)return;
  if ((!selecting_ && text_changed) || state.password != password_)
    CancelInteraction();
  dark_ = state.dark; english_ = state.english_ui; password_ = state.password;
  rounded_ = state.rounded_display;
  vertical_menu_ = state.tall_display_ui;
  busy_ = state.busy; can_paste_ = state.can_paste; can_undo_ = state.can_undo;
  const auto& value = state.text.value();
  if (text_changed) {
    text_revision_ = state.text.revision();
    text_->SetText(value);
  }
  if (content_changed) {
    text_->SetObscured(password_);
    text_->SetObscuredRevealIndex(std::nullopt);
  }
  const auto palette = LocalKeyboardPalette(dark_);
  if(theme_changed) {
    text_->SetColor(palette.foreground);
    text_->set_selection_color(palette.selection_foreground);
    text_->set_selection_background_focused_color(palette.selection_background);
  }
  if (language_changed)
    GetViewAccessibility().SetName(english_ ? u"Text preview" : u"\u6587\u672c\u9884\u89c8");
  auto range = state.selection.IsValid() && state.selection.GetMax() <= value.size()
      ? state.selection : gfx::Range(value.size());
  if (selection_changed && (!text_->IsValidCursorIndex(range.start()) || !text_->IsValidCursorIndex(range.end())))
    range = gfx::Range(value.size());
  native_selection_ = range;
  if (pending_selection_) {
    if (range == *pending_selection_) {
      pending_selection_.reset(); selection_timer_.Stop();
    } else range = *pending_selection_;
  }
  if (range != text_->selection()) text_->SelectRange(range);
  if (range.is_empty()) { handles_ = false; menu_ = false; }
  if (theme_changed)
    SetBackground(views::CreateRoundedRectBackground(palette.surface, kKeyboardDesign.input_radius));
  styled_ = true;
  if(content_changed || selection_changed)caret_visible_=true;
  UpdateBlink();
  SyncMagnifier();
  SyncMenu();
  SyncHandles();
  SchedulePaint();
}

void LocalKeyboardPreview::CancelInteraction() {
  const bool redraw = drag_ != Drag::kNone || menu_ || magnifier_ || pending_selection_;
  hold_timer_.Stop();
  selection_timer_.Stop();
  if (pending_selection_) ReconcileSelection();
  drag_ = Drag::kNone; pressed_menu_ = -1;
  menu_ = magnifier_ = false;
  tap_ready_ = false;
  SyncMagnifier();
  SyncMenu();
  SyncHandles();
  if (redraw) SchedulePaint();
}
void LocalKeyboardPreview::SetInteractionBlocked(bool blocked) {
  blocked_ = blocked;
  if (blocked) CancelInteraction();
  else SyncHandles();
  UpdateBlink();
}
void LocalKeyboardPreview::VisibilityChanged(views::View*, bool visible) {
  if (!visible) { handles_ = false; CancelInteraction(); }
  UpdateBlink();
}
void LocalKeyboardPreview::UpdateBlink() {
  if (!IsDrawn() || blocked_ || !text_->selection().is_empty()) {
    blink_timer_.Stop(); return;
  }
  if (!blink_timer_.IsRunning()) {
    caret_visible_ = true;
    blink_timer_.Start(FROM_HERE, base::Milliseconds(kKeyboardDesign.caret_blink_ms), this,
                       &LocalKeyboardPreview::Blink);
  }
}
void LocalKeyboardPreview::Blink() {
  if (magnifier_) return;
  caret_visible_ = !caret_visible_;
  SchedulePaintInRect(text_->GetUpdatedCursorBounds());
}
void LocalKeyboardPreview::UpdateDisplayRect() {
  auto bounds = GetLocalBounds();
  bounds.Inset(6);
  if (bounds != text_->display_rect()) text_->SetDisplayRect(bounds);
}
void LocalKeyboardPreview::OnBoundsChanged(const gfx::Rect&) {
  CancelInteraction(); UpdateDisplayRect();
}
gfx::Rect LocalKeyboardPreview::Caret(size_t index) {
  const auto selection = text_->selection();
  const auto model = index == selection.end() ? text_->selection_model() :
      gfx::SelectionModel(index, index == selection.GetMin() ? gfx::CURSOR_FORWARD : gfx::CURSOR_BACKWARD);
  auto bounds = text_->GetCursorBounds(model, true);
  bounds.set_width(2);
  return bounds;
}
int LocalKeyboardPreview::GripDiameter(size_t index) {
  // PenChat: about one line height, clamped to 18..40px.
  return std::clamp(Caret(index).height(), kKeyboardDesign.handle_minimum,
                    kKeyboardDesign.handle_maximum);
}
bool LocalKeyboardPreview::StartGrip(size_t index) {
  const auto selection = text_->selection();
  return !selection.is_empty() && index == selection.GetMin();
}
gfx::Point LocalKeyboardPreview::Handle(size_t index) {
  auto bounds = Caret(index);
  // The square corner touches the caret foot; the round side faces away.
  const int radius = GripDiameter(index) / 2;
  const int x = bounds.x() + (StartGrip(index) ? -radius : radius);
  const int y = bounds.bottom() + radius;
  if (handle_views_[0]) return gfx::Point(x, y);
  return gfx::Point(std::clamp(x, 7, std::max(7, width() - 7)),
      std::clamp(y, 7, std::max(7, height() - 7)));
}
bool LocalKeyboardPreview::VisibleHandle(size_t index) {
  return Caret(index).Intersects(text_->display_rect());
}
void LocalKeyboardPreview::DrawHandle(gfx::Canvas* canvas, size_t index) {
  if (!VisibleHandle(index)) return;
  const auto caret = Caret(index);
  // PenChat: a 2px accent stem reaches the top of the selected line.
  canvas->FillRect(gfx::Rect(caret.x() - kKeyboardDesign.caret_width / 2, caret.y(),
                             kKeyboardDesign.caret_width, caret.height()), GripColor(dark_));
  if (!handle_views_[0])
    DrawGrip(canvas, Handle(index), GripDiameter(index), StartGrip(index), GripColor(dark_));
}
void LocalKeyboardPreview::OnPaint(gfx::Canvas* canvas) {
  KeyboardPerformance::Scope measure(performance_,KeyboardPerformance::kPaint);
  views::View::OnPaint(canvas);
  UpdateDisplayRect();
  // Keep RenderText's cursor enabled for its correct pan-to-caret calculation,
  // but paint the visible cursor ourselves in the keyboard's green token.
  gfx::Rect caret;
  {
    TRACE_EVENT0("ui", "LocalKeyboardPreview::CaretLayout");
    KeyboardPerformance::Scope caret_measure(performance_,KeyboardPerformance::kCaret);
    caret = text_->GetUpdatedCursorBounds();
  }
  {
    TRACE_EVENT0("ui", "LocalKeyboardPreview::GlyphPaint");
    KeyboardPerformance::Scope glyph_measure(performance_,KeyboardPerformance::kGlyphs);
    text_->Draw(canvas, false);
  }
  if (text_->selection().is_empty() && (caret_visible_ || magnifier_)) {
    auto line = caret; line.set_width(kKeyboardDesign.caret_width);
    canvas->FillRect(line, CursorColor(dark_));
  }
  if (handles_ && !text_->selection().is_empty()) {
    DrawHandle(canvas, text_->selection().start());
    DrawHandle(canvas, text_->selection().end());
  }
  if (menu_ && !edit_menu_) DrawMenu(canvas);
}

bool LocalKeyboardPreview::InSelection(gfx::Point point) {
  if (text_->selection().is_empty()) return false;
  for (auto bounds : text_->GetSubstringBounds(text_->selection())) {
    bounds.Outset(3);
    if (bounds.Contains(point)) return true;
  }
  return false;
}
void LocalKeyboardPreview::Begin(gfx::Point point) {
  if (blocked_ || busy_) return;
  hold_timer_.Stop();
  tap_ready_ = true;
  down_ = point_ = point; magnifier_ = false; caret_dragged_ = false;
  scroll_origin_ = text_->GetUpdatedDisplayOffset();
  SyncMagnifier();
  if (menu_) {
    pressed_menu_ = MenuHit(point);
    if (pressed_menu_ >= 0) { drag_ = Drag::kMenu; SyncMenu(); SchedulePaint(); return; }
    menu_ = false; SyncMenu();
  }
  if (!handle_views_[0] && handles_ && !text_->selection().is_empty()) {
    const auto range = text_->selection();
    const bool start = VisibleHandle(range.start()) && Near(Handle(range.start()), point, 18);
    const bool end = VisibleHandle(range.end()) && Near(Handle(range.end()), point, 18);
    if (start || end) {
      // The opposite endpoint stays fixed even when the dragged end crosses it.
      const bool first = start && (!end ||
          std::abs(point.x() - Handle(range.start()).x()) <=
          std::abs(point.x() - Handle(range.end()).x()));
      drag_ = first ? Drag::kStart : Drag::kEnd;
      anchor_ = first ? range.end() : range.start();
      const auto grip=Handle(first?range.start():range.end());
      handle_to_text_={grip.x()-point.x(),grip.y()-8-point.y()};
      return;
    }
  }
  drag_ = Drag::kPending;
  hold_timer_.Start(FROM_HERE, base::Milliseconds(450),
      base::BindOnce(&LocalKeyboardPreview::Hold, weak_factory_.GetWeakPtr()));
}
void LocalKeyboardPreview::Hold() {
  if (blocked_ || busy_ || drag_ != Drag::kPending) return;
  tap_ready_ = false;
  if (InSelection(down_)) {
    drag_ = Drag::kHoldSelection; return;
  }
  drag_ = Drag::kCaret;
  handles_ = false; magnifier_ = true;
  Point(point_);
}
void LocalKeyboardPreview::Move(gfx::Point point) {
  if (blocked_ || busy_) { CancelInteraction(); return; }
  point_ = point;
  if (!Near(point, down_, 8)) caret_dragged_ = true;
  if (drag_ == Drag::kHoldSelection && caret_dragged_) {
    drag_ = Drag::kCancelled;
    return;
  }
  if (drag_ == Drag::kScroll) { Scroll(point); return; }
  if (drag_ == Drag::kPending || drag_ == Drag::kMenu || drag_ == Drag::kCancelled) {
    if (!Near(point, down_, 8)) {
      if (drag_ != Drag::kMenu &&
          text_->GetStringSize().height() > text_->display_rect().height()) {
        hold_timer_.Stop(); drag_ = Drag::kScroll;
        tap_ready_ = false; handles_ = menu_ = false;
        Scroll(point); return;
      }
      hold_timer_.Stop(); drag_ = Drag::kCancelled; pressed_menu_ = -1; SchedulePaint();
      tap_ready_ = false;
    }
    return;
  }
  if (drag_ != Drag::kCaret && drag_ != Drag::kStart && drag_ != Drag::kEnd) return;
  magnifier_ = true;
  // Keep the offset measured on DOWN even as the captured View moves.
  if (drag_ == Drag::kStart || drag_ == Drag::kEnd)
    point.Offset(handle_to_text_.x(),handle_to_text_.y());
  const auto viewport = text_->display_rect();
  if (point.y() < viewport.y() || point.y() >= viewport.bottom()) {
    auto offset = text_->GetUpdatedDisplayOffset();
    offset.Add(gfx::Vector2d(0, point.y() < viewport.y() ? 18 : -18));
    text_->SetDisplayOffset(offset);
  }
  const auto hit = text_->FindCursorPosition(point);
  handles_ = drag_ != Drag::kCaret;
  Select(drag_ == Drag::kCaret ? gfx::Range(hit.caret_pos()) : gfx::Range(anchor_, hit.caret_pos()),
      hit.caret_affinity());
}
void LocalKeyboardPreview::End(gfx::Point point, int taps) {
  hold_timer_.Stop();
  const auto mode = drag_;
  const auto command = pressed_menu_;
  drag_ = Drag::kNone; pressed_menu_ = -1; magnifier_ = false;
  SyncMagnifier();
  if (blocked_ || busy_) { SchedulePaint(); return; }
  if (mode == Drag::kMenu) {
    const bool accepted = command == MenuHit(point) && MenuEnabled(command);
    menu_ = false; SyncMenu(); SchedulePaint();
    if (accepted) { auto action = action_; action.Run(kCommands[command]); }
    return;
  }
  if (mode == Drag::kHoldSelection ||
      (mode == Drag::kCaret && !caret_dragged_ && (can_paste_ || can_undo_))) {
    menu_anchor_ = down_;
    menu_ = true; SyncMenu(); SchedulePaint(); return;
  }
  if (mode == Drag::kPending ||
      ((mode == Drag::kNone || mode == Drag::kCancelled) && taps == 2 && tap_ready_)) {
    if (taps == 2) Word(point);
    else Point(point);
    return;
  }
  SchedulePaint();
  SyncHandles();
}
void LocalKeyboardPreview::Point(gfx::Point point) {
  handles_ = false; menu_ = false;
  SyncMenu();
  const auto hit = text_->FindCursorPosition(point);
  Select(gfx::Range(hit.caret_pos()), hit.caret_affinity());
}
void LocalKeyboardPreview::Word(gfx::Point point) {
  if (password_) { Point(point); return; }
  const auto hit=text_->FindCursorPosition(point);
  const auto& value=text_->text();
  const size_t at=hit.caret_pos();
  const size_t start=at && (at>=value.size() || hit.caret_affinity()==gfx::CURSOR_BACKWARD)
      ? text_->IndexOfAdjacentGrapheme(at,gfx::CURSOR_BACKWARD) : at;
  if (start<value.size()) {
    const char16_t unit=value[start];
    const size_t end=text_->IndexOfAdjacentGrapheme(start,gfx::CURSOR_FORWARD);
    const auto cluster=std::u16string_view(value).substr(start,end-start);
    if ((unit>=0x3400 && unit<=0x9fff) || (unit>=0xd800 && unit<=0xdbff) ||
        (unit>=0x2600 && unit<=0x27ff) || cluster.find(u'\u20e3')!=cluster.npos) {
      handles_=true; menu_=false; SyncMenu();
      Select(gfx::Range(start,end));
      return;
    }
  }
  text_->SetCursorPosition(at);
  text_->SelectWord();
  handles_ = !text_->selection().is_empty(); menu_ = false;
  SyncMenu();
  Select(text_->selection(), text_->selection_model().caret_affinity());
}
void LocalKeyboardPreview::Select(gfx::Range range, gfx::LogicalCursorDirection affinity) {
  if (!text_->IsValidCursorIndex(range.start()) || !text_->IsValidCursorIndex(range.end())) return;
  text_->SetSelection(gfx::SelectionModel(range, affinity)); caret_visible_ = true;
  pending_selection_ = range;
  selection_timer_.Start(FROM_HERE, base::Milliseconds(350),
      base::BindOnce(&LocalKeyboardPreview::SelectionTimeout, weak_factory_.GetWeakPtr()));
  UpdateBlink(); SchedulePaint();
  SyncMagnifier();
  SyncHandles();
  auto select = select_;
  auto alive = weak_factory_.GetWeakPtr();
  selecting_ = true;
  select.Run(range);
  if (alive) alive->selecting_ = false;
}
void LocalKeyboardPreview::SelectionTimeout() {
  if (drag_ == Drag::kCaret || drag_ == Drag::kStart || drag_ == Drag::kEnd) {
    selection_timer_.Start(FROM_HERE, base::Milliseconds(350),
        base::BindOnce(&LocalKeyboardPreview::SelectionTimeout, weak_factory_.GetWeakPtr()));
    return;
  }
  ReconcileSelection();
}
void LocalKeyboardPreview::ReconcileSelection() {
  pending_selection_.reset();
  if (native_selection_.IsValid() && native_selection_.GetMax() <= text_->text().size() &&
      text_->IsValidCursorIndex(native_selection_.start()) &&
      text_->IsValidCursorIndex(native_selection_.end()) && native_selection_ != text_->selection())
    text_->SelectRange(native_selection_);
  if (text_->selection().is_empty()) handles_ = menu_ = false;
  UpdateBlink(); SyncMagnifier(); SyncHandles(); SyncMenu(); SchedulePaint();
}
void LocalKeyboardPreview::Scroll(gfx::Point point) {
  text_->SetDisplayOffset(gfx::Vector2d(scroll_origin_.x(),
      scroll_origin_.y() + point.y() - down_.y()));
  SyncHandles();
  SyncMenu();
  SchedulePaint();
}

bool LocalKeyboardPreview::OnMousePressed(const ui::MouseEvent& event) {
  if (!event.IsOnlyLeftMouseButton()) return false;
  if (event.flags() & (ui::EF_FROM_TOUCH | ui::EF_IS_SYNTHESIZED)) return false;
  Begin(event.location()); return true;
}
bool LocalKeyboardPreview::OnMouseDragged(const ui::MouseEvent& event) {
  if (!(event.flags() & (ui::EF_FROM_TOUCH | ui::EF_IS_SYNTHESIZED))) Move(event.location());
  return true;
}
void LocalKeyboardPreview::OnMouseReleased(const ui::MouseEvent& event) {
  if (!(event.flags() & (ui::EF_FROM_TOUCH | ui::EF_IS_SYNTHESIZED)))
    End(event.location(), event.GetClickCount());
}
void LocalKeyboardPreview::OnMouseCaptureLost() { CancelInteraction(); }
void LocalKeyboardPreview::OnGestureEvent(ui::GestureEvent* event) {
  const auto type = event->type();
  event->SetHandled();
  if (trace_ && (type == ui::EventType::kGestureTapDown ||
      type == ui::EventType::kGestureTap || type == ui::EventType::kGestureDoubleTap ||
      type == ui::EventType::kGestureTapCancel || type == ui::EventType::kGestureEnd))
    LOG(INFO) << "Pen preview gesture type=" << static_cast<int>(type)
              << " taps=" << event->details().tap_count() << " mode=" << static_cast<int>(drag_)
              << " armed=" << tap_ready_;
  if (blocked_ || busy_) return;
  if (event->details().touch_points() > 1 ||
      type == ui::EventType::kGesturePinchBegin) {
    CancelInteraction(); return;
  }
  if (type == ui::EventType::kGestureTapDown) Begin(event->location());
  else if (type == ui::EventType::kGestureDoubleTap) {
    hold_timer_.Stop(); drag_ = Drag::kNone; magnifier_ = false;
    SyncMagnifier();
    if (tap_ready_) Word(event->location());
  }
  else if (type == ui::EventType::kGestureLongPress) {
    if (drag_ == Drag::kCancelled && tap_ready_) drag_ = Drag::kPending;
    Hold();
  }
  else if (type == ui::EventType::kGestureScrollBegin || type == ui::EventType::kGestureScrollUpdate) {
    tap_ready_ = false;
    Move(event->location());
  }
  else if (type == ui::EventType::kGestureTap)
    End(event->location(), event->details().tap_count());
  else if (type == ui::EventType::kGestureLongTap) {
    End(event->location(),0);
  } else if (type == ui::EventType::kGestureScrollEnd ||
           type == ui::EventType::kGestureEnd) {
    hold_timer_.Stop();
    if (drag_ != Drag::kPending) drag_ = Drag::kNone;
    magnifier_ = false; SyncMagnifier(); SchedulePaint();
  } else if (type == ui::EventType::kGestureTapCancel) {
    // TapCancel can precede a native double-tap as well as a scroll. Cancel
    // only the pending hold; a subsequent counted/native tap remains valid.
    // Actual contact cancellation, scrolling and multitouch disarm it above.
    if (drag_ == Drag::kPending) {
      hold_timer_.Stop(); drag_ = Drag::kCancelled;
    }
  }
}

gfx::Rect LocalKeyboardPreview::MenuBounds() const {
  if (edit_menu_ && parent()) {
    auto* const host = parent();
    auto point = menu_anchor_;
    views::View::ConvertPointToTarget(this,host,&point);
    const int count=text_->selection().is_empty()?2:static_cast<int>(kCommands.size());
    const auto fit=LocalKeyboardEditMenuBounds({host->width(),host->height(),rounded_},
        {bounds().x(),bounds().y(),width(),height()},point.x(),point.y(),count,vertical_menu_);
    gfx::Point local(fit.x, fit.y);
    views::View::ConvertPointToTarget(host,this,&local);
    return {local.x(),local.y(),fit.width,fit.height};
  }
  const int columns = width() >= 280 ? 5 : 3;
  return gfx::Rect(2, 2, std::max(0, width() - 4), std::clamp(height() - 4, 0, columns == 5 ? 40 : 80));
}
gfx::Rect LocalKeyboardPreview::MenuItem(int index) const {
  const auto panel = MenuBounds();
  if (edit_menu_) {
    int rank=0,count=0;
    for (int i=0;i<5;++i) {
      if (text_->selection().is_empty() && i<3) continue;
      if (i==index) rank=count;
      ++count;
    }
    if (text_->selection().is_empty() && index<3) return {};
    if (vertical_menu_) {
      const int top=panel.y()+panel.height()*rank/count;
      const int bottom=panel.y()+panel.height()*(rank+1)/count;
      return {panel.x(),top,panel.width(),bottom-top};
    }
    const int x=panel.x()+panel.width()*rank/count;
    return {x,panel.y(),panel.x()+panel.width()*(rank+1)/count-x,panel.height()};
  }
  const int columns = width() >= 280 ? 5 : 3;
  const int rows = columns == 5 ? 1 : 2;
  const int left = panel.x() + panel.width() * (index % columns) / columns;
  const int right = panel.x() + panel.width() * (index % columns + 1) / columns;
  return gfx::Rect(left, panel.y() + panel.height() * (index / columns) / rows,
      right - left, panel.height() / rows);
}
int LocalKeyboardPreview::MenuHit(gfx::Point point) const {
  for (int i = 0; i < 5; ++i) if (MenuItem(i).Contains(point)) return i;
  return -1;
}
bool LocalKeyboardPreview::MenuEnabled(int index) const {
  if (index < 0 || index >= 5 || busy_ || blocked_) return false;
  if (index == 0) return !text_->text().empty();
  if (index == 1 || index == 2) return !password_ && !text_->selection().is_empty();
  return index == 3 ? can_paste_ : can_undo_;
}
// PenChat selection menu: popup panel with a 1px border and 10px corners;
// pressed items take the border color, unavailable items are disabled text.
void LocalKeyboardPreview::DrawMenu(gfx::Canvas* canvas) {
  const auto palette = LocalKeyboardPalette(dark_);
  const auto& design = kKeyboardDesign;
  const auto panel = MenuBounds();
  cc::PaintFlags flags;
  flags.setAntiAlias(true); flags.setColor(LocalKeyboardEditMenuBackground(dark_));
  canvas->DrawRoundRect(panel, design.selection_menu_radius, flags);
  cc::PaintFlags border;
  border.setAntiAlias(true); border.setStyle(cc::PaintFlags::kStroke_Style);
  border.setStrokeWidth(design.popup_border); border.setColor(palette.outline);
  canvas->DrawRoundRect(panel, design.selection_menu_radius, border);
  const std::string font = "sans-serif, " + std::to_string(vertical_menu_ ?
      design.menu_font + 2 : design.menu_font) + "px";
  for (int i = 0; i < 5; ++i) {
    if (edit_menu_ && text_->selection().is_empty() && i<3) continue;
    const bool enabled=MenuEnabled(i);
    const bool pressed=drag_==Drag::kMenu && pressed_menu_==i && enabled;
    if (pressed) {
      auto item = MenuItem(i);
      item.Inset(design.selection_menu_gap / 2);
      flags.setColor(palette.outline);
      canvas->DrawRoundRect(item, design.selection_menu_radius - 2, flags);
    }
    canvas->DrawStringRectWithFlags((english_ ? kEnglish : kChinese)[i],
        gfx::FontList(font), enabled ? palette.foreground : palette.disabled_text,
        MenuItem(i), gfx::Canvas::TEXT_ALIGN_CENTER);
  }
}
std::unique_ptr<views::View> LocalKeyboardPreview::CreateEditMenu() {
  auto view = std::make_unique<LocalKeyboardEditMenu>(weak_factory_.GetWeakPtr());
  edit_menu_ = view->GetWeakPtr();
  return view;
}
std::unique_ptr<views::View> LocalKeyboardPreview::CreateHandle(bool end) {
  auto view=std::make_unique<LocalKeyboardHandle>(weak_factory_.GetWeakPtr(),end);
  handle_views_[end]=view->GetWeakPtr();
  return view;
}
void LocalKeyboardPreview::SyncHandles() {
  const auto selection=text_->selection();
  for (size_t i=0;i<handle_views_.size();++i) {
    auto& view=handle_views_[i];
    if (!view) continue;
    // Move() represents a drag as (fixed anchor, moving caret), even if the
    // captured View was the start handle. Keep that View under the finger.
    const bool swapped=drag_==Drag::kStart && selection.start()==anchor_;
    const size_t index=(bool(i)!=swapped)?selection.end():selection.start();
    const bool moving=drag_==(i?Drag::kEnd:Drag::kStart);
    // Do not remove the active gesture target at the zero-width crossing.
    const bool show=!blocked_ && !busy_ && IsDrawn() && parent() &&
        (moving || (handles_ && !selection.is_empty() && VisibleHandle(index)));
    if (show) {
      auto point=Handle(index);
      views::View::ConvertPointToTarget(this,parent(),&point);
      // PenChat grips keep a >=44px hit box centered on the visible grip.
      const int target=kKeyboardDesign.handle_touch;
      const auto fit=ScreenSafety{parent()->width(),parent()->height(),rounded_}.Fit(ScreenRect{
          std::clamp(point.x()-target/2,0,std::max(0,parent()->width()-target)),
          std::clamp(point.y()-target/2,0,std::max(0,parent()->height()-target)),target,target});
      view->SetBoundsRect({fit.x,fit.y,fit.width,fit.height});
      view->SetGrip(StartGrip(index),GripDiameter(index));
      view->SchedulePaint();
    }
    view->SetVisible(show);
  }
}
void LocalKeyboardPreview::SyncMenu() {
  if (!edit_menu_) return;
  const bool show = menu_ && IsDrawn() && !blocked_ && !busy_ && parent();
  if (show) {
    const auto bounds = MenuBounds();
    gfx::Point origin(bounds.x(), bounds.y());
    views::View::ConvertPointToTarget(this,parent(),&origin);
    edit_menu_->SetBoundsRect({origin.x(),origin.y(),bounds.width(),bounds.height()});
    edit_menu_->SchedulePaint();
  }
  edit_menu_->SetVisible(show);
}
std::unique_ptr<views::View> LocalKeyboardPreview::CreateMagnifier() {
  auto view = std::make_unique<LocalKeyboardMagnifier>(base::BindRepeating(
      &LocalKeyboardPreview::DrawMagnifier, weak_factory_.GetWeakPtr()));
  magnifier_view_ = view->GetWeakPtr();
  return view;
}
void LocalKeyboardPreview::SyncMagnifier() {
  if (!magnifier_view_) return;
  if (!magnifier_ || !IsDrawn() || blocked_ || busy_ || !parent()) {
    magnifier_view_->SetVisible(false); return;
  }
  auto point = point_;
  views::View::ConvertPointToTarget(this, parent(), &point);
  const auto& design = kKeyboardDesign;
  const int w = std::min(design.lens_width, parent()->width() - 4);
  const int h = std::min(design.lens_height, parent()->height() - 4);
  if (w < 20 || h < 20) { magnifier_view_->SetVisible(false); return; }
  // PenChat editor_layout: lens top sits 96px above the caret (+58px portrait).
  const bool portrait = parent()->height() > parent()->width();
  const int lift = design.lens_offset + (portrait ? design.portrait_lens_offset : 0);
  const auto fitted=ScreenSafety{parent()->width(),parent()->height(),rounded_}.Fit(ScreenRect{
      std::clamp(point.x() - w / 2, 2, std::max(2, parent()->width() - w - 2)),
      std::clamp(point.y() - lift, 2, std::max(2, parent()->height() - h - 2)), w, h});
  magnifier_view_->SetBoundsRect(gfx::Rect(fitted.x,fitted.y,fitted.width,fitted.height));
  magnifier_view_->SetVisible(true);
  magnifier_view_->SchedulePaint();
}
void LocalKeyboardPreview::DrawMagnifier(gfx::Canvas* canvas) {
  if (!magnifier_view_ || !magnifier_ || blocked_ || busy_) return;
  const int w = magnifier_view_->width(), h = magnifier_view_->height();
  if (w < 20 || h < 20) return;
  const gfx::Rect bubble(0, 0, w, h);
  const auto palette = LocalKeyboardPalette(dark_);
  const auto& design = kKeyboardDesign;
  // PenChat lens: input surface, 12px corners, 1px border, 1.75x content.
  cc::PaintFlags flags;
  flags.setAntiAlias(true); flags.setColor(palette.surface);
  canvas->DrawRoundRect(bubble, design.lens_radius, flags);
  flags.setStyle(cc::PaintFlags::kStroke_Style); flags.setStrokeWidth(design.popup_border);
  flags.setColor(palette.outline); canvas->DrawRoundRect(bubble, design.lens_radius, flags);
  auto content = bubble; content.Inset(2);
  const float scale = static_cast<float>(design.lens_scale_numerator) /
                      design.lens_scale_denominator;
  // Reuse the already shaped, scrolled preview, including selection/masking.
  // No framebuffer readback, new RenderText or deferred screenshot is involved.
  const auto caret = text_->GetUpdatedCursorBounds();
  canvas->Save(); canvas->ClipRect(content);
  canvas->Translate(gfx::Vector2d(content.CenterPoint().x() - std::lround(caret.CenterPoint().x() * scale),
      content.CenterPoint().y() - std::lround(caret.CenterPoint().y() * scale)));
  canvas->Scale(scale, scale);
  text_->Draw(canvas, false);
  auto line = caret; line.set_width(kKeyboardDesign.caret_width);
  canvas->FillRect(line, CursorColor(dark_));
  canvas->Restore();
}
BEGIN_METADATA(LocalKeyboardPreview)
END_METADATA
}  // namespace pen
