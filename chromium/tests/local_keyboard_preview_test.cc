// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// HandlesCrossWithFixedOppositeAnchor, ScrolledMultilineMagnifierUsesActualCaret, DestroyPreviewHidesLiveMagnifier
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Production class and methods are extracted unchanged by the Python runner.
// These named boundary fakes do not implement Chromium shaping or event routing.
#include "../embedder/pen_keyboard_performance.h"
#include "../embedder/pen_keyboard_edit.h"
template<class T> using raw_ptr = T*;
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <functional>
#include <iostream>
#include <memory>
#include <optional>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>
#include "../embedder/pen_local_keyboard_theme.h"
#include "../embedder/pen_screen_safety.h"
#include "../embedder/pen_local_keyboard_layout.h"

#define FROM_HERE 0
#define TRACE_EVENT0(category, name) ((void)(category), (void)(name))
#define METADATA_HEADER(a, b)
#define BEGIN_METADATA(...)
#define END_METADATA
struct DebugSink { template<class T> DebugSink& operator<<(const T&){return *this;} };
#define LOG(level) DebugSink()

namespace fixture {
void Check(bool condition, const char* expression, int line) {
  if (!condition)
    throw std::runtime_error("line " + std::to_string(line) + ": " + expression);
}
#define CHECK(expression) ::fixture::Check(bool(expression), #expression, __LINE__)
}  // namespace fixture

using SkColor = uint32_t;
namespace cc {
struct PaintFlags {
  enum Style { kStroke_Style };
  SkColor color=0;
  void setAntiAlias(bool) {}
  void setColor(SkColor value) { color=value; }
  void setStyle(Style) {}
  void setStrokeWidth(int) {}
};
}  // namespace cc

namespace gfx {
class Vector2d {
 public:
  Vector2d(int x = 0, int y = 0) : x_(x), y_(y) {}
  int x() const { return x_; }
  int y() const { return y_; }
  void Add(Vector2d other) { x_ += other.x_; y_ += other.y_; }
  bool operator==(const Vector2d&) const = default;
 private:
  int x_, y_;
};
class Point {
 public:
  Point(int x = 0, int y = 0) : x_(x), y_(y) {}
  int x() const { return x_; }
  int y() const { return y_; }
  void Offset(int x, int y) { x_ += x; y_ += y; }
  bool operator==(const Point&) const = default;
 private:
  int x_, y_;
};
struct Insets {
  int top, left, bottom, right;
  static Insets TLBR(int t, int l, int b, int r) { return {t, l, b, r}; }
};
class Size {
 public:
  Size(int width = 0, int height = 0) : width_(width), height_(height) {}
  int width() const { return width_; }
  int height() const { return height_; }
 private:
  int width_, height_;
};
class Rect {
 public:
  Rect(int x = 0, int y = 0, int w = 0, int h = 0)
      : x_(x), y_(y), w_(w), h_(h) {}
  int x() const { return x_; }
  int y() const { return y_; }
  int width() const { return w_; }
  int height() const { return h_; }
  int right() const { return x_ + w_; }
  int bottom() const { return y_ + h_; }
  Point CenterPoint() const { return {x_ + w_ / 2, y_ + h_ / 2}; }
  void set_width(int w) { w_ = w; }
  void Offset(int x, int y) { x_ += x; y_ += y; }
  void Inset(Insets insets) {
    x_ += insets.left; y_ += insets.top;
    w_ = std::max(0, w_ - insets.left - insets.right);
    h_ = std::max(0, h_ - insets.top - insets.bottom);
  }
  void Inset(int n) { Inset(Insets::TLBR(n, n, n, n)); }
  void Outset(int n) { Inset(-n); }
  bool Contains(Point p) const {
    return w_ > 0 && h_ > 0 && p.x() >= x_ && p.x() < right() &&
           p.y() >= y_ && p.y() < bottom();
  }
  bool Intersects(const Rect& other) const {
    return w_ > 0 && h_ > 0 && other.w_ > 0 && other.h_ > 0 &&
        x_ < other.right() && right() > other.x_ && y_ < other.bottom() && bottom() > other.y_;
  }
  bool operator==(const Rect&) const = default;
 private:
  int x_, y_, w_, h_;
};
class Range {
 public:
  explicit Range(size_t caret = 0) : start_(caret), end_(caret) {}
  Range(size_t start, size_t end) : start_(start), end_(end) {}
  static Range InvalidRange() { Range range; range.valid_ = false; return range; }
  size_t start() const { return start_; }
  size_t end() const { return end_; }
  size_t GetMax() const { return std::max(start_, end_); }
  size_t GetMin() const { return std::min(start_, end_); }
  bool IsValid() const { return valid_; }
  bool is_empty() const { return start_ == end_; }
  bool operator==(const Range&) const = default;
 private:
  size_t start_, end_;
  bool valid_ = true;
};
enum LogicalCursorDirection { CURSOR_BACKWARD, CURSOR_FORWARD };
struct SelectionModel {
  SelectionModel(size_t caret = 0, LogicalCursorDirection affinity = CURSOR_FORWARD)
      : range_(caret), affinity_(affinity) {}
  SelectionModel(Range range, LogicalCursorDirection affinity)
      : range_(range), affinity_(affinity) {}
  size_t caret_pos() const { return range_.end(); }
  const Range& selection() const { return range_; }
  LogicalCursorDirection caret_affinity() const { return affinity_; }
  bool operator==(const SelectionModel&) const = default;
 private:
  Range range_;
  LogicalCursorDirection affinity_;
};
struct FontList {
  explicit FontList(const char* value) : description(value) {}
  explicit FontList(const std::string& value) : description(value) {}
  std::string description;
};
struct Canvas {
  enum { TEXT_ALIGN_CENTER };
  struct Transform {
    double scale_x = 1, scale_y = 1, translate_x = 0, translate_y = 0;
    bool operator==(const Transform&) const = default;
  } transform;
  struct Fill { Rect rect; SkColor color; Transform transform; };
  std::vector<Rect> bubbles;
  std::vector<SkColor> bubble_colors;
  std::vector<std::u16string> labels;
  std::vector<Transform> stack;
  std::vector<Fill> fills;
  std::vector<Rect> clips;
  struct Circle { Point center; int radius; };
  std::vector<std::pair<Point, Point>> lines;
  std::vector<Circle> circles;
  void DrawLine(Point from, Point to, const cc::PaintFlags&) { lines.emplace_back(from, to); }
  void DrawCircle(Point point, int radius, const cc::PaintFlags&) { circles.push_back({point, radius}); }
  void FillRect(Rect rect, SkColor color) { fills.push_back({rect, color, transform}); }
  void DrawRoundRect(Rect rect, int, const cc::PaintFlags& flags) {
    bubbles.push_back(rect);
    bubble_colors.push_back(flags.color);
  }
  void DrawStringRectWithFlags(const char16_t* label, FontList, SkColor, Rect, int) {
    labels.emplace_back(label);
  }
  void Save() { stack.push_back(transform); }
  void ClipRect(Rect rect) { clips.push_back(rect); }
  void Scale(float x, float y) { transform.scale_x *= x; transform.scale_y *= y; }
  void Translate(int x, int y) {
    transform.translate_x += x * transform.scale_x;
    transform.translate_y += y * transform.scale_y;
  }
  void Translate(Vector2d vector) { Translate(vector.x(), vector.y()); }
  void Restore() { CHECK(!stack.empty()); transform = stack.back(); stack.pop_back(); }
};

// Explicit boundary: 10 pixels per UTF-16 code unit, fixture-supplied valid
// grapheme indices and word ranges. No Unicode algorithm is reimplemented.
enum WordWrapBehavior { WRAP_LONG_WORDS };
enum VerticalAlignment { ALIGN_TOP };
class RenderText {
 public:
  struct DrawCall {
    std::u16string visible;
    bool obscured;
    std::optional<size_t> reveal;
    size_t instance;
    Canvas::Transform transform;
  };
  static inline std::vector<DrawCall> draws;
  static inline size_t created = 0, live = 0;
  RenderText() : instance(++created) { ++live; }
  ~RenderText() { --live; }
  static std::unique_ptr<RenderText> CreateRenderText() {
    return std::make_unique<RenderText>();
  }
  void SetFontList(FontList font) { font_description = std::move(font.description); }
  void SetMultiline(bool value) { multiline = value; }
  void SetWordWrapBehavior(WordWrapBehavior value) { wrap = value; }
  void SetVerticalAlignment(VerticalAlignment value) { alignment = value; }
  void SetCursorEnabled(bool) {}
  void set_focused(bool) {}
  void set_clip_to_display_rect(bool) {}
  void SetColor(SkColor) {}
  void set_selection_color(SkColor) {}
  void set_selection_background_focused_color(SkColor) {}
  void SetText(const std::u16string& text) { ++set_text_calls; text_ = text; }
  const std::u16string& text() const { return text_; }
  void SetObscured(bool value) { obscured = value; }
  void SetObscuredRevealIndex(std::optional<size_t> value) { reveal = value; }
  void SetDisplayRect(Rect rect) { ++set_display_calls; display = rect; }
  const Rect& display_rect() const { return display; }
  Size GetStringSize() const { return string_size; }
  const Range& selection() const { return selection_; }
  const SelectionModel& selection_model() const { return selection_model_; }
  bool IsValidCursorIndex(size_t index) const {
    return index <= text_.size() &&
           std::find(graphemes.begin(), graphemes.end(), index) != graphemes.end();
  }
  void SelectRange(Range range) {
    ++select_range_calls; selection_ = range;
    // Match Chromium SelectRange's primary-selection affinity policy. This is
    // an API contract, not inferred bidi/word/line layout.
    selection_model_ = SelectionModel(range, range.is_empty() || range.start() > range.end() ?
        CURSOR_FORWARD : CURSOR_BACKWARD);
    if (selection_offset_result) offset = *selection_offset_result;
  }
  void SetSelection(SelectionModel model) {
    ++set_selection_calls; selection_model_ = model; selection_ = model.selection();
    if (selection_offset_result) offset = *selection_offset_result;
  }
  void SetCursorPosition(size_t index) {
    selection_ = Range(index); selection_model_ = SelectionModel(index, CURSOR_FORWARD);
  }
  SelectionModel FindCursorPosition(Point point) {
    hits.push_back(point);
    CHECK(!graphemes.empty());
    if (hit_override) return SelectionModel(*hit_override, hit_affinity);
    const int index = std::clamp((point.x() - 6 + 5) / 10, 0, int(text_.size()));
    const auto closest = std::min_element(graphemes.begin(), graphemes.end(),
        [index](size_t a, size_t b) {
          return std::abs(int(a) - index) < std::abs(int(b) - index);
        });
    return SelectionModel(*closest);
  }
  void SelectWord() {
    ++word_calls;
    for (const Range& word : words) {
      if (selection_.end() >= word.GetMin() && selection_.end() < word.GetMax()) {
        SelectRange(word); return;
      }
    }
  }
  Rect GetCursorBounds(SelectionModel model, bool) {
    cursor_requests.push_back(model);
    for (const auto& fact : affinity_rects) {
      if (fact.index != model.caret_pos() || fact.affinity != model.caret_affinity()) continue;
      auto rect = fact.bounds; rect.Offset(offset.x(), offset.y()); return rect;
    }
    if (!cursor_rects.empty()) {
      CHECK(model.caret_pos() < cursor_rects.size());
      auto rect = cursor_rects[model.caret_pos()]; rect.Offset(offset.x(), offset.y());
      return rect;
    }
    return {6 + int(model.caret_pos()) * 10 + offset.x(), 6 + offset.y(), 1, 18};
  }
  Rect GetUpdatedCursorBounds() { return GetCursorBounds(selection_model_, true); }
  std::vector<Rect> GetSubstringBounds(Range range) {
    if (!substring_rects.empty()) return substring_rects;
    return {{6 + int(range.GetMin()) * 10, 6, int(range.GetMax() - range.GetMin()) * 10, 18}};
  }
  Vector2d GetUpdatedDisplayOffset() { return offset; }
  void SetDisplayOffset(Vector2d value) { offset = value; }
  void Draw(Canvas* canvas, bool) {
    draws.push_back({obscured ? std::u16string(text_.size(), u'*') : text_,
        obscured, reveal, instance, canvas->transform});
  }

  size_t IndexOfAdjacentGrapheme(size_t at,LogicalCursorDirection direction) const {
    if (direction==CURSOR_FORWARD) {
      const auto next=std::upper_bound(graphemes.begin(),graphemes.end(),at);
      return next==graphemes.end()?text().size():*next;
    }
    const auto prev=std::lower_bound(graphemes.begin(),graphemes.end(),at);
    return prev==graphemes.begin()?0:*std::prev(prev);
  }
  std::vector<size_t> graphemes;
  std::vector<Range> words;
  std::vector<Point> hits;
  std::optional<size_t> hit_override;
  LogicalCursorDirection hit_affinity = CURSOR_FORWARD;
  struct CaretFact { size_t index; LogicalCursorDirection affinity; Rect bounds; };
  std::vector<CaretFact> affinity_rects;
  std::vector<SelectionModel> cursor_requests;
  // Supplied layout facts, not a second wrapping/shaping implementation.
  std::vector<Rect> cursor_rects, substring_rects;
  size_t instance;
  int set_text_calls = 0, select_range_calls = 0, set_selection_calls = 0, set_display_calls = 0;
  // Explicit platform result: a selection change may pan to a supplied offset.
  // The fake does not compute auto-follow or Unicode/multiline layout.
  std::optional<Vector2d> selection_offset_result;
  std::string font_description;
  bool multiline = false;
  std::optional<WordWrapBehavior> wrap;
  std::optional<VerticalAlignment> alignment;
  Size string_size{160, 18};
  int word_calls = 0;
  bool obscured = false;
  // Deliberately unsafe default: production must explicitly disable reveal.
  std::optional<size_t> reveal = 0;
  Rect display;
  Vector2d offset;
 private:
  std::u16string text_;
  Range selection_;
  SelectionModel selection_model_;
};
}  // namespace gfx

namespace base {
template <typename Signature> class RepeatingCallback;
template <typename... Args> class RepeatingCallback<void(Args...)> {
 public:
  RepeatingCallback(std::function<void(Args...)> function) : function_(std::move(function)) {}
  void Run(Args... args) const { function_(std::forward<Args>(args)...); }
 private:
  std::function<void(Args...)> function_;
};
template <typename T> struct WeakPtr {
  T* pointer = nullptr;
  std::weak_ptr<int> lifetime;
  explicit operator bool() const { return !lifetime.expired(); }
  T* get() const { return *this ? pointer : nullptr; }
  T* operator->() const { CHECK(bool(*this)); return pointer; }
};
template <typename T> class WeakPtrFactory {
 public:
  explicit WeakPtrFactory(T* pointer) : pointer_(pointer) {}
  WeakPtr<T> GetWeakPtr() { return {pointer_, lifetime_}; }
 private:
  T* pointer_;
  std::shared_ptr<int> lifetime_ = std::make_shared<int>(0);
};
template <typename T> std::function<void()> BindOnce(void (T::*method)(), WeakPtr<T> weak) {
  return [weak, method] { if (!weak.lifetime.expired()) (weak.pointer->*method)(); };
}
template <typename T, typename... Args>
RepeatingCallback<void(Args...)> BindRepeating(void (T::*method)(Args...), WeakPtr<T> weak) {
  return RepeatingCallback<void(Args...)>([weak, method](Args... args) {
    if (weak) (weak.pointer->*method)(std::forward<Args>(args)...);
  });
}
struct TimeDelta { int64_t ms; };
TimeDelta Milliseconds(int64_t value) { return {value}; }
// Explicit boundary: tests advance only this deterministic one-shot clock.
class OneShotTimer {
 public:
  void Stop() { running = false; callback = {}; }
  void Start(int, TimeDelta delay, std::function<void()> task) {
    running = true; remaining = delay.ms; delay_ms = delay.ms;
    callback = std::move(task);
  }
  void Advance(int64_t ms) {
    if (!running) return;
    remaining -= ms;
    if (remaining > 0) return;
    auto task = callback;
    Stop(); task();
  }
  bool IsRunning() const { return running; }
  bool running = false;
  int64_t remaining = 0, delay_ms = 0;
  std::function<void()> callback;
};
struct RepeatingTimer {
  template <typename T> void Start(int, TimeDelta delay, T*, void (T::*)()) {
    running = true; delay_ms = delay.ms;
  }
  void Stop() { running = false; }
  bool IsRunning() const { return running; }
  bool running = false;
  int64_t delay_ms = 0;
};
}  // namespace base

namespace ui {
struct Layer {
  bool fills_bounds_opaquely = true;
  void SetFillsBoundsOpaquely(bool value) { fills_bounds_opaquely = value; }
};
constexpr int EF_FROM_TOUCH = 1 << 0;
constexpr int EF_IS_SYNTHESIZED = 1 << 1;
enum class EventType {
  kGestureBegin, kGesturePinchBegin, kGestureTapDown, kGestureLongPress,
  kGestureScrollBegin, kGestureScrollUpdate, kGestureTap, kGestureLongTap,
  kGestureScrollEnd, kGestureEnd, kGestureTapCancel, kGestureDoubleTap,
};
struct GestureEventDetails {
  int contacts = 1, taps = 1;
  int touch_points() const { return contacts; }
  int tap_count() const { return taps; }
};
class GestureEvent {
 public:
  GestureEvent(EventType type, gfx::Point point, int contacts = 1, int taps = 1)
      : type_(type), point_(point), details_{contacts, taps} {}
  EventType type() const { return type_; }
  gfx::Point location() const { return point_; }
  const GestureEventDetails& details() const { return details_; }
  void SetHandled() { handled = true; }
  bool handled = false;
 private:
  EventType type_;
  gfx::Point point_;
  GestureEventDetails details_;
};
struct MouseEvent {
  gfx::Point point;
  int event_flags = 0, taps = 1;
  bool only_left = true;
  gfx::Point location() const { return point; }
  int flags() const { return event_flags; }
  int GetClickCount() const { return taps; }
  bool IsOnlyLeftMouseButton() const { return only_left; }
};
}  // namespace ui
namespace ax::mojom { enum class Role { kStaticText }; }
namespace views {
struct Accessibility {
  void SetRole(ax::mojom::Role) {}
  void SetName(std::u16string value) { name = std::move(value); }
  std::u16string name;
};
inline int CreateRoundedRectBackground(SkColor, int) { return 0; }
// Explicit boundary: no focus, capture, event dispatch, widget, or compositor.
class View {
 public:
  enum class FocusBehavior { NEVER };
  virtual ~View() = default;
  virtual void OnPaint(gfx::Canvas*) {}
  virtual void OnBoundsChanged(const gfx::Rect&) {}
  virtual void VisibilityChanged(View*, bool) {}
  virtual bool OnMousePressed(const ui::MouseEvent&) { return false; }
  virtual bool OnMouseDragged(const ui::MouseEvent&) { return false; }
  virtual void OnMouseReleased(const ui::MouseEvent&) {}
  virtual void OnMouseCaptureLost() {}
  virtual void OnGestureEvent(ui::GestureEvent*) {}
  void SetFocusBehavior(FocusBehavior value) { focus = value; }
  void SetCanProcessEventsWithinSubtree(bool value) { process_events = value; }
  void SetPaintToLayer() { painted_to_layer = true; }
  ui::Layer* layer() { return &compositor_layer; }
  void SetVisible(bool value) { drawn = value; VisibilityChanged(this, value); }
  bool GetVisible() const { return drawn; }
  Accessibility& GetViewAccessibility() { return accessibility; }
  void SetBackground(int) {}
  void SchedulePaint() { ++paints; }
  void SchedulePaintInRect(gfx::Rect) { ++paints; }
  bool IsDrawn() const { return drawn && (!host_parent || host_parent->IsDrawn()); }
  int width() const { return w; }
  int height() const { return h; }
  gfx::Rect GetLocalBounds() const { return {0, 0, w, h}; }
  gfx::Rect bounds() const { return {x, y, w, h}; }
  View* parent() const { return host_parent; }
  void SetBoundsRect(gfx::Rect rect) {
    const auto old = bounds();
    x = rect.x(); y = rect.y(); w = rect.width(); h = rect.height();
    if (old != rect) OnBoundsChanged(old);
  }
  static void ConvertPointToTarget(const View* source, const View* target, gfx::Point* point) {
    for (auto* current = source; current; current = current->host_parent)
      point->Offset(current->x, current->y);
    for (auto* current = target; current; current = current->host_parent)
      point->Offset(-current->x, -current->y);
  }
  template <typename T> T* AddChildView(std::unique_ptr<T> child) {
    auto* raw = child.get(); raw->host_parent = this;
    children.push_back(std::move(child)); return raw;
  }
  int x = 0, y = 0, w = 320, h = 100, paints = 0;
  bool drawn = true;
  bool process_events = true, painted_to_layer = false;
  View* host_parent = nullptr;
  ui::Layer compositor_layer;
  std::vector<std::unique_ptr<View>> children;
  FocusBehavior focus = FocusBehavior::NEVER;
  Accessibility accessibility;
};
}  // namespace views
namespace pen {
struct LocalKeyboardState {
  KeyboardTextSnapshot text;
  gfx::Range selection;
  bool dark = false, english_ui = true, password = false, busy = false, rounded_display = false;
  bool tall_display_ui = false;
  bool can_paste = false, can_undo = false;
};
}  // namespace pen

// Only access control is opened for assertions; production declarations/bodies
// and class fields come from the current source, not a parallel state model.
#define private public
#define protected public
#include "keyboard-preview-class.inc"
#undef protected
#undef private
#include "keyboard-preview-production.inc"
namespace pen {
class LocalKeyboardView {
 public:
  LocalKeyboardPreview* preview_;
  bool OnMousePressed(const ui::MouseEvent&);
  void OnGestureEvent(ui::GestureEvent*);
};
}
#include "keyboard-preview-parent.inc"

namespace fixture {
using Drag = pen::LocalKeyboardPreview::Drag;
using ui::EventType;

struct Harness {
  std::vector<gfx::Range> selections;
  std::vector<std::string> actions;
  std::function<void(gfx::Range)> on_selection;
  pen::LocalKeyboardState state;
  views::View host;
  views::View* magnifier = nullptr;
  pen::LocalKeyboardPreview preview{
      base::RepeatingCallback<void(gfx::Range)>([this](gfx::Range r) {
        selections.push_back(r);
        if (on_selection) on_selection(r);
      }),
      base::RepeatingCallback<void(std::string)>([this](std::string a) { actions.push_back(a); })};
  Harness() {
    host.h = 400;
    preview.host_parent = &host;
    magnifier = host.AddChildView(preview.CreateMagnifier());
    state.text.Update(u"alpha beta gamma");
    state.selection = gfx::Range(state.text.value().size());
    for (size_t i = 0; i <= state.text.value().size(); ++i) preview.text_->graphemes.push_back(i);
    preview.text_->words = {gfx::Range(0, 5), gfx::Range(6, 10), gfx::Range(11, 16)};
    preview.Update(state);
    preview.OnBoundsChanged({});
  }
  gfx::Point At(size_t index) const { return {6 + int(index) * 10, 14}; }
  void Range(size_t start, size_t end) {
    // This helper represents an authoritative external state, after the bounded
    // optimistic selection window. Stale-poll regressions call Update directly.
    preview.selection_timer_.Advance(350);
    state.selection = gfx::Range(start, end);
    preview.Update(state);
  }
  void Paint(gfx::Canvas* canvas) {
    preview.OnPaint(canvas);
    if (magnifier->GetVisible()) magnifier->OnPaint(canvas);
  }
  void LongContent() {
    std::u16string lines;
    for (int line = 0; line < 20; ++line) lines += u"line\n";
    state.text.Update(std::move(lines));
    state.selection = gfx::Range(0);
    preview.text_->graphemes.clear();
    for (size_t i = 0; i <= state.text.value().size(); ++i) preview.text_->graphemes.push_back(i);
    preview.text_->string_size = gfx::Size(120, 360);
    preview.Update(state);
  }
  void Gesture(EventType type, gfx::Point point, int contacts = 1, int taps = 1) {
    ui::GestureEvent event(type, point, contacts, taps);
    preview.OnGestureEvent(&event);
    CHECK(event.handled);
  }
  void DoubleTap(size_t index) {
    Gesture(EventType::kGestureTapDown, At(index));
    Gesture(EventType::kGestureTap, At(index), 1, 2);
  }
  void Selection(size_t start, size_t end) const {
    CHECK(preview.text_->selection() == gfx::Range(start, end));
    CHECK(!selections.empty() && selections.back() == gfx::Range(start, end));
  }
  void OpenMenu() {
    Range(0, 10);
    preview.handles_ = true;
    const auto before = selections.size();
    preview.Begin(At(7));
    CHECK(preview.drag_ == Drag::kPending);
    preview.hold_timer_.Advance(450);
    CHECK(!preview.menu_ && preview.drag_ == Drag::kHoldSelection);
    CHECK(preview.text_->selection() == gfx::Range(0, 10));
    CHECK(selections.size() == before);
    preview.End(At(7), 1);
    CHECK(preview.menu_ && !preview.magnifier_);
  }
};

void PendingHoldAndCaretDrag() {
  Harness h;
  h.preview.Begin(h.At(3));
  CHECK(h.preview.drag_ == Drag::kPending && h.preview.hold_timer_.delay_ms == 450);
  CHECK(h.selections.empty() && !h.preview.magnifier_ && !h.preview.handles_);
  h.preview.hold_timer_.Advance(449);
  CHECK(h.selections.empty() && h.preview.drag_ == Drag::kPending);
  h.preview.hold_timer_.Advance(1);
  h.Selection(3, 3);
  CHECK(h.preview.drag_ == Drag::kCaret && h.preview.magnifier_ && !h.preview.handles_);
  CHECK(h.preview.text_->word_calls == 0 && !h.preview.menu_);
  h.preview.Move(h.At(12));
  h.Selection(12, 12);
  h.preview.Move(h.At(1));
  h.Selection(1, 1);
  h.preview.End(h.At(1), 1);
  CHECK(h.preview.drag_ == Drag::kNone && !h.preview.magnifier_ && !h.preview.menu_);
  CHECK(!h.preview.hold_timer_.running && h.actions.empty());
  const auto calls = h.selections.size();
  h.preview.Hold();
  h.preview.End(h.At(9), 2);
  CHECK(h.selections.size() == calls);
}

void TapDoubleTapAndWordRange() {
  Harness h;
  h.preview.Begin(h.At(2));
  h.preview.End(h.At(2), 1);
  h.Selection(2, 2);
  CHECK(!h.preview.handles_ && !h.preview.menu_ && !h.preview.hold_timer_.running);
  h.DoubleTap(8);
  h.Selection(6, 10);
  CHECK(h.preview.handles_ && !h.preview.menu_ && !h.preview.magnifier_);
  CHECK(h.preview.text_->word_calls == 1);
  h.preview.Begin(h.At(14));
  h.preview.End(h.At(14), 1);
  h.Selection(14, 14);
  CHECK(!h.preview.handles_ && !h.preview.menu_);
}

void HandlesCrossWithFixedOppositeAnchor() {
  for (bool reverse : {false, true}) {
    for (bool start : {false, true}) {
      Harness h;
      const size_t first = reverse ? 10 : 3, last = reverse ? 3 : 10;
      h.Range(first, last);
      h.preview.handles_ = true;
      // Native preedit commit/selection refresh arrives inside Select's callback.
      h.on_selection = [&](gfx::Range range) {
        CHECK(h.preview.selecting_);
        h.state.selection = range;
        h.preview.Update(h.state);
      };
      const size_t anchor = start ? last : first;
      h.preview.Begin(h.preview.Handle(start ? first : last));
      CHECK(h.preview.drag_ == (start ? Drag::kStart : Drag::kEnd));
      CHECK(h.preview.anchor_ == anchor && !h.preview.hold_timer_.running);
      for (size_t target : {size_t(1), size_t(14), anchor, size_t(7), size_t(0), size_t(16)}) {
        auto point = h.At(target); point.Offset(0, 8);
        h.preview.Move(point);
        h.Selection(anchor, target);
        CHECK(h.preview.anchor_ == anchor && h.preview.magnifier_);
        CHECK(h.preview.text_->hits.back() == h.At(target));
        CHECK(h.preview.handles_ == (target != anchor));
        CHECK(!h.preview.selecting_);
      }
      h.preview.End(h.At(16), 1);
      CHECK(!h.preview.magnifier_ && h.preview.drag_ == Drag::kNone);
    }
  }
}

void SynchronousPreeditRefreshPreservesDrag() {
  for (bool handle : {false, true}) {
    Harness h;
    if (handle) {
      h.Range(3, 10); h.preview.handles_ = true;
      h.preview.Begin(h.preview.Handle(3));
    } else {
      h.preview.Begin(h.At(3));
    }
    const Drag expected = handle ? Drag::kStart : Drag::kCaret;
    int refreshes = 0;
    h.on_selection = [&](gfx::Range range) {
      CHECK(h.preview.selecting_);
      CHECK(h.preview.drag_ == expected);
      // Same-length committed text isolates the cancellation guard from shaping.
      h.state.text.Update((++refreshes % 2) ? u"ALPHA beta gamma" : u"alpha beta gamma");
      h.state.selection = range;
      h.preview.Update(h.state);
      CHECK(h.preview.selecting_ && h.preview.drag_ == expected);
      CHECK(h.preview.magnifier_);
    };
    if (!handle) h.preview.hold_timer_.Advance(450);
    for (size_t target : {size_t(5), size_t(10), size_t(14), size_t(1)}) {
      auto point = h.At(target);
      if (handle) point.Offset(0, 8);
      h.preview.Move(point);
      h.Selection(handle ? 10 : target, target);
      CHECK(h.preview.drag_ == expected && !h.preview.selecting_);
      CHECK(h.preview.handles_ == (handle && target != 10));
    }
    CHECK(refreshes == (handle ? 4 : 5));
    h.preview.End(h.At(1), 1);
    CHECK(h.preview.drag_ == Drag::kNone && !h.preview.magnifier_);
    // Later external text changes must still cancel; selecting_ cannot stick.
    h.preview.Begin(h.At(4));
    h.state.text.Update(u"other beta gamma"); h.preview.Update(h.state);
    CHECK(h.preview.drag_ == Drag::kNone && !h.preview.hold_timer_.running);
  }
  Harness password;
  password.preview.Begin(password.At(3));
  password.on_selection = [&](gfx::Range range) {
    password.state.selection = range;
    password.state.password = true;
    password.preview.Update(password.state);
  };
  password.preview.hold_timer_.Advance(450);
  CHECK(password.preview.drag_ == Drag::kNone && !password.preview.magnifier_);
  CHECK(password.preview.password_ && !password.preview.selecting_);
}

void SelectedHoldPreservesRangeThenMenu() {
  Harness h;
  h.OpenMenu();
  CHECK(h.actions.empty());
  h.preview.Begin(h.preview.MenuItem(1).CenterPoint());
  CHECK(h.preview.drag_ == Drag::kMenu);
  h.preview.End(h.preview.MenuItem(1).CenterPoint(), 1);
  CHECK(h.actions == std::vector<std::string>{"copy"});
  CHECK(!h.preview.menu_ && h.preview.text_->selection() == gfx::Range(0, 10));
  h.preview.End(h.preview.MenuItem(1).CenterPoint(), 1);
  CHECK(h.actions.size() == 1);
}

void CommandEnabledMatrixAndDispatch() {
  const std::array<std::string, 5> commands = {"select_all", "copy", "cut", "paste", "undo"};
  for (bool password : {false, true}) {
    for (bool selection : {false, true}) {
      for (bool paste : {false, true}) {
        for (bool undo : {false, true}) {
          Harness h;
          h.state.password = password;
          h.state.can_paste = paste; h.state.can_undo = undo;
          h.Range(2, selection ? 10 : 2);
          const std::array<bool, 5> expected = {true, !password && selection,
              !password && selection, paste, undo};
          CHECK(!h.preview.MenuEnabled(-1) && !h.preview.MenuEnabled(5));
          for (int command = 0; command < 5; ++command) {
            CHECK(h.preview.MenuEnabled(command) == expected[command]);
            h.preview.menu_ = true;
            const auto point = h.preview.MenuItem(command).CenterPoint();
            h.preview.Begin(point);
            const auto calls = h.actions.size();
            h.preview.End(point, 1);
            CHECK(h.actions.size() == calls + expected[command]);
            if (expected[command]) CHECK(h.actions.back() == commands[command]);
          }
          h.state.busy = true; h.preview.Update(h.state);
          for (int command = 0; command < 5; ++command) CHECK(!h.preview.MenuEnabled(command));
          h.state.busy = false; h.preview.Update(h.state);
          h.preview.SetInteractionBlocked(true);
          for (int command = 0; command < 5; ++command) CHECK(!h.preview.MenuEnabled(command));
        }
      }
    }
  }
  Harness empty;
  empty.state.text.clear(); empty.Range(0, 0);
  CHECK(!empty.preview.MenuEnabled(0));
}

void MenuReleaseAndMovementGuards() {
  Harness h;
  h.OpenMenu();
  const auto copy = h.preview.MenuItem(1).CenterPoint();
  h.preview.Begin(copy);
  h.preview.End(h.preview.MenuItem(2).CenterPoint(), 1);
  CHECK(h.actions.empty());
  h.preview.Begin(copy);
  auto moved = copy; moved.Offset(9, 0);
  h.preview.Move(moved);
  h.preview.End(copy, 1);
  CHECK(h.actions.empty());
  h.preview.Begin(copy);
  h.state.password = true; h.preview.Update(h.state);
  h.preview.End(copy, 1);
  CHECK(h.actions.empty());
  // Recheck permissions at release, not just at menu press.
  h.preview.menu_ = true;
  h.state.can_paste = true; h.preview.Update(h.state);
  h.preview.menu_ = true;
  const auto paste = h.preview.MenuItem(3).CenterPoint();
  h.preview.Begin(paste);
  h.state.can_paste = false; h.preview.Update(h.state);
  h.preview.End(paste, 1);
  CHECK(h.actions.empty());
}

void MovementBeforeHoldCancels() {
  for (gfx::Point delta : {gfx::Point(9, 0), gfx::Point(0, -9), gfx::Point(-9, 0)}) {
    Harness h;
    h.preview.Begin(h.At(3));
    auto edge = h.At(3); edge.Offset(8, 8);
    h.preview.Move(edge);
    CHECK(h.preview.drag_ == Drag::kPending && h.preview.hold_timer_.running);
    auto outside = h.At(3); outside.Offset(delta.x(), delta.y());
    h.preview.Move(outside);
    CHECK(h.preview.drag_ == Drag::kCancelled && !h.preview.hold_timer_.running);
    h.preview.hold_timer_.Advance(1000);
    h.preview.Hold(); h.preview.End(outside, 2);
    CHECK(h.selections.empty() && h.actions.empty() && !h.preview.magnifier_);
    h.preview.Begin(h.At(4)); h.preview.End(h.At(4), 1);
    h.Selection(4, 4);
  }
}

void TallDisplayMenuUsesSeparateRows() {
  Harness h;
  h.host.w=568;h.host.h=1210;
  h.host.AddChildView(h.preview.CreateEditMenu());
  h.state.tall_display_ui=true;
  h.state.rounded_display=true;
  h.Range(0,5);
  const auto panel=h.preview.MenuBounds();
  int top=panel.y();
  for(int i=0;i<5;++i) {
    const auto row=h.preview.MenuItem(i);
    CHECK(row.x()==panel.x() && row.y()==top && row.width()==panel.width());
    CHECK(row.height()==52 && h.preview.MenuHit(row.CenterPoint())==i);
    top=row.bottom();
  }
  CHECK(top==panel.bottom());
  for(bool dark : {false,true}) {
    h.state.dark=dark;h.preview.Update(h.state);
    gfx::Canvas canvas;h.preview.DrawMenu(&canvas);
    CHECK((canvas.labels==std::vector<std::u16string>{u"All",u"Copy",u"Cut",u"Paste",u"Undo"}));
    // PenChat popup fill plus its 1px border, distinct from the keyboard canvas.
    CHECK(canvas.bubble_colors.size()>=2);
    CHECK(canvas.bubble_colors[0]==pen::LocalKeyboardEditMenuBackground(dark));
    CHECK(canvas.bubble_colors[1]==pen::LocalKeyboardPalette(dark).outline);
    CHECK(canvas.bubble_colors[0]!=pen::LocalKeyboardPalette(dark).canvas);
    CHECK(canvas.bubbles[0]==panel && canvas.bubbles[1]==panel);
  }
}

void SiblingMenuKeepsAnchorDuringCommand() {
  constexpr std::array<const char*,5> commands={"select_all","copy","cut","paste","undo"};
  for (int i=0;i<5;++i) {
    Harness h;
    h.host.w=936;h.host.h=280;
    h.preview.SetBoundsRect({578,54,350,166});
    h.host.AddChildView(h.preview.CreateEditMenu());
    h.state.can_paste=h.state.can_undo=true;
    h.OpenMenu();
    const auto menu=h.preview.MenuBounds();
    const auto hit=h.preview.MenuItem(i).CenterPoint();
    h.preview.Begin(hit);
    CHECK(h.preview.MenuBounds()==menu && h.preview.pressed_menu_==i);
    h.preview.End(hit,1);
    CHECK(h.actions==std::vector<std::string>{commands[i]});
  }
}

void SplitPenMenuFitsBesidePreview() {
  for (const auto& [w,hgt]:{std::pair{936,280},std::pair{960,266}}) {
    for (int action=0;action<5;++action) {
      Harness h;h.host.w=w;h.host.h=hgt;
      auto g=pen::LocalKeyboardBounds(w,hgt,0,0);
      const auto r=pen::LocalKeyboardInset(g.preview,1);
      h.preview.SetBoundsRect({r.x,r.y,r.width,r.height});
      h.host.AddChildView(h.preview.CreateEditMenu());
      h.state.can_paste=h.state.can_undo=true;
      h.OpenMenu();
      auto menu=h.preview.MenuBounds();menu.Offset(r.x,r.y);
      CHECK(menu.height()>=44 && menu.width()>=5*44 && h.host.GetLocalBounds().Contains(menu.CenterPoint()));
      CHECK(!menu.Intersects(h.preview.bounds()));
      const auto hit=h.preview.MenuItem(action).CenterPoint();
      CHECK(h.preview.MenuHit(hit)==action);
      h.preview.Begin(hit);h.preview.End(hit,1);
      CHECK(h.actions.size()==1 && h.actions.back()==pen::kCommands[action]);
    }
  }
}

void MenuAndHandleBounds() {
  Harness h;
  for (int width : {0, 1, 4, 19, 160, 279, 280, 320, 640}) {
    for (int height : {0, 1, 4, 19, 40, 79, 80, 100}) {
      h.preview.w = width; h.preview.h = height;
      h.preview.OnBoundsChanged({});
      const auto panel = h.preview.MenuBounds();
      CHECK(panel.width() >= 0 && panel.height() >= 0);
      CHECK(panel == gfx::Rect(2, 2, std::max(0, width - 4),
            std::clamp(height - 4, 0, width >= 280 ? 40 : 80)));
      CHECK(h.preview.MenuHit({-1, -1}) == -1);
      CHECK(h.preview.MenuHit({panel.right(), panel.bottom()}) == -1);
      for (int item = 0; item < 5; ++item) {
        const auto rect = h.preview.MenuItem(item);
        CHECK(rect.x() >= panel.x() && rect.y() >= panel.y());
        CHECK(rect.right() <= panel.right() && rect.bottom() <= panel.bottom());
        if (rect.width() && rect.height()) CHECK(h.preview.MenuHit(rect.CenterPoint()) == item);
      }
      if (width >= 14 && height >= 14) {
        for (size_t index : {size_t(0), size_t(16)}) {
          const auto handle = h.preview.Handle(index);
          CHECK(handle.x() >= 7 && handle.x() <= width - 7);
          CHECK(handle.y() >= 7 && handle.y() <= height - 7);
        }
      }
      for (gfx::Point point : {gfx::Point(-100, -100), gfx::Point(1000, 1000)}) {
        gfx::Canvas canvas;
        h.host.w = width; h.host.h = height;
        h.preview.point_ = point;
        h.preview.magnifier_ = true; h.preview.SyncMagnifier();
        if (h.magnifier->GetVisible()) h.magnifier->OnPaint(&canvas);
        if (width < 24 || height < 24) {
          CHECK(canvas.bubbles.empty());
        } else {
          CHECK(canvas.bubbles.size() == 2);  // Fill plus outline, same bounds.
          const auto bounds = h.magnifier->bounds();
          CHECK(bounds.x() >= 2 && bounds.y() >= 2);
          CHECK(bounds.right() <= width - 2 && bounds.bottom() <= height - 2);
          for (const auto& bubble : canvas.bubbles) {
            CHECK(bubble == gfx::Rect(0, 0, bounds.width(), bounds.height()));
          }
        }
      }
    }
  }
  h.preview.w = 320; h.preview.h = 100;
  h.preview.Point({-1000, -1000}); h.Selection(0, 0);
  h.preview.Point({10000, 10000}); h.Selection(16, 16);
  h.preview.Begin(h.At(3));
  h.preview.OnBoundsChanged({});
  CHECK(h.preview.drag_ == Drag::kNone && !h.preview.hold_timer_.running);
  CHECK(h.preview.text_->display == gfx::Rect(6, 6, 308, 88));
}

void ActiveSiblingHandleSurvivesCrossing() {
  Harness h;
  auto* first=h.host.AddChildView(h.preview.CreateHandle(false));
  auto* last=h.host.AddChildView(h.preview.CreateHandle(true));
  h.Range(3,7);
  h.preview.handles_=true;
  h.preview.SyncHandles();
  CHECK(first->GetVisible() && last->GetVisible());
  // PenChat grips: >=44px targets; start grip left of its caret, end grip right,
  // both below the caret foot with a one-line (18..40px) diameter.
  CHECK(first->bounds().width()==44 && first->bounds().height()==44);
  CHECK(h.preview.StartGrip(3) && !h.preview.StartGrip(7));
  CHECK(h.preview.Handle(3).x()<h.preview.Caret(3).x());
  CHECK(h.preview.Handle(7).x()>h.preview.Caret(7).x());
  CHECK(h.preview.Handle(3).y()>h.preview.Caret(3).bottom());
  CHECK(h.preview.GripDiameter(3)>=18 && h.preview.GripDiameter(3)<=40);
  h.preview.drag_=Drag::kStart;
  h.preview.anchor_=7;
  h.preview.Select(gfx::Range(7));
  CHECK(first->GetVisible() && !last->GetVisible());
  h.preview.Select(gfx::Range(7,9));
  CHECK(first->GetVisible() && last->GetVisible());
  CHECK(first->bounds().CenterPoint()==h.preview.Handle(9));
  CHECK(last->bounds().CenterPoint()==h.preview.Handle(7));
  h.preview.SetInteractionBlocked(true);
  CHECK(!first->GetVisible() && !last->GetVisible());
}

void CapturedGripKeepsFingerOffset() {
  for (bool end:{false,true}) for (bool reversed:{false,true}) {
    Harness h;
    views::View* handles[]={h.host.AddChildView(h.preview.CreateHandle(false)),
                            h.host.AddChildView(h.preview.CreateHandle(true))};
    h.Range(reversed?10:3,reversed?3:10);
    h.preview.handles_=true;h.preview.SyncHandles();
    auto* captured=handles[end];
    const auto original=h.preview.text_->selection();
    const auto caret=h.preview.Caret(end?original.end():original.start());
    const auto finger=captured->bounds().CenterPoint();
    auto send=[&](EventType type,int dx,int dy) {
      auto local=finger;
      local.Offset(10+dx-captured->bounds().x(),9+dy-captured->bounds().y());
      ui::GestureEvent event(type,local);captured->OnGestureEvent(&event);
    };
    send(EventType::kGestureTapDown,0,0);
    for (int dx:{0,30,-20,0}) {
      send(EventType::kGestureScrollUpdate,dx,0);
      CHECK(h.preview.text_->hits.back()==gfx::Point(caret.x()+dx,caret.CenterPoint().y()));
      CHECK(!h.preview.menu_);
    }
    send(EventType::kGestureEnd,0,0);
    CHECK(h.actions.empty() && !h.preview.menu_ && !h.preview.magnifier_);
  }
}

void GraphemeValidationUsesRenderTextBoundary() {
  Harness h;
  h.state.text.Update(u"Ae\u0301\U0001f600Z");
  h.preview.text_->graphemes = {0, 1, 3, 5, 6};
  h.preview.text_->words = {gfx::Range(1, 5)};
  h.Range(6, 6);
  for (size_t invalid : {size_t(2), size_t(4), size_t(7)}) {
    const auto before = h.selections.size();
    h.preview.Select(gfx::Range(0, invalid));
    h.preview.Select(gfx::Range(invalid, 5));
    CHECK(h.selections.size() == before);
    CHECK(h.preview.text_->selection() == gfx::Range(6));
    h.Range(0, invalid);
    CHECK(h.preview.text_->selection() == gfx::Range(6));
  }
  h.state.selection = gfx::Range::InvalidRange(); h.preview.Update(h.state);
  CHECK(h.preview.text_->selection() == gfx::Range(6));
  h.preview.Point(h.At(4));
  CHECK(h.preview.text_->IsValidCursorIndex(h.preview.text_->selection().end()));
  h.preview.Word(h.At(3)); h.Selection(3, 5);
  h.preview.text_->hit_override = 2;
  const auto calls = h.selections.size();
  h.preview.Point(h.At(2));
  CHECK(h.selections.size() == calls && h.preview.text_->selection() == gfx::Range(3, 5));
}

void PasswordNeverSelectsWordOrPaintsPlaintext() {
  Harness h;
  h.state.password = true; h.Range(16, 16);
  h.DoubleTap(7); h.Selection(7, 7);
  CHECK(h.preview.text_->word_calls == 0 && !h.preview.handles_);
  h.preview.Begin(h.At(4)); h.preview.hold_timer_.Advance(450);
  h.Selection(4, 4);
  CHECK(h.preview.magnifier_ && !h.preview.MenuEnabled(1) && !h.preview.MenuEnabled(2));
  gfx::RenderText::draws.clear();
  gfx::Canvas canvas;
  h.Paint(&canvas);
  CHECK(gfx::RenderText::draws.size() == 2);  // Preview plus magnifier.
  for (const auto& draw : gfx::RenderText::draws) {
    CHECK(draw.obscured && !draw.reveal.has_value());
    CHECK(draw.visible == std::u16string(h.state.text.value().size(), u'*'));
    CHECK(draw.visible.find(u"alpha") == std::u16string::npos);
  }
  CHECK(h.preview.accessibility.name == u"Text preview");
  h.preview.End(h.At(4), 1);
  h.OpenMenu();
  for (int command : {1, 2}) {
    const auto point = h.preview.MenuItem(command).CenterPoint();
    h.preview.Begin(point); h.preview.End(point, 1);
  }
  CHECK(h.actions.empty());
  h.state.password = false; h.preview.Update(h.state);
  gfx::RenderText::draws.clear(); h.preview.OnPaint(&canvas);
  CHECK(gfx::RenderText::draws.size() == 1);
  CHECK(!gfx::RenderText::draws[0].obscured);
  CHECK(gfx::RenderText::draws[0].visible == h.state.text.value());
}

void GestureCancellationAndBlockedRecovery() {
  for (auto cancel : {EventType::kGesturePinchBegin, EventType::kGestureBegin,
                      EventType::kGestureTapCancel}) {
    Harness h;
    h.Gesture(EventType::kGestureTapDown, h.At(3));
    h.Gesture(cancel, h.At(3), 2);
    CHECK(h.preview.drag_ == Drag::kNone && !h.preview.hold_timer_.running);
    h.Gesture(EventType::kGestureLongPress, h.At(3));
    h.Gesture(EventType::kGestureTap, h.At(3));
    CHECK(h.selections.empty() && h.actions.empty());
    h.DoubleTap(8); h.Selection(6, 10);
  }
  for (bool busy : {false, true}) {
    Harness h;
    h.preview.Begin(h.At(3));
    if (busy) { h.state.busy = true; h.preview.Update(h.state); }
    else h.preview.SetInteractionBlocked(true);
    h.preview.hold_timer_.Advance(450);
    h.preview.Hold();
    h.Gesture(EventType::kGestureTapDown, h.At(7));
    h.Gesture(EventType::kGestureTap, h.At(7), 1, 2);
    h.preview.End(h.At(7), 2);
    CHECK(h.selections.empty() && h.actions.empty() && !h.preview.magnifier_);
    h.state.busy = false; h.preview.Update(h.state);
    h.preview.SetInteractionBlocked(false);
    h.preview.Begin(h.At(2)); h.preview.End(h.At(2), 1); h.Selection(2, 2);
  }
  Harness drag;
  drag.Gesture(EventType::kGestureTapDown, drag.At(3));
  drag.Gesture(EventType::kGestureLongPress, drag.At(3));
  drag.Gesture(EventType::kGestureTapCancel, drag.At(3));
  CHECK(drag.preview.drag_ == Drag::kCaret);  // TapCancel must not kill established drag.
  drag.Gesture(EventType::kGestureScrollBegin, drag.At(4));
  drag.Gesture(EventType::kGestureScrollUpdate, drag.At(8)); drag.Selection(8, 8);
  drag.Gesture(EventType::kGestureScrollEnd, drag.At(8));
  CHECK(drag.preview.drag_ == Drag::kNone && !drag.preview.magnifier_);
}

void GestureSelectedHoldAndTerminalEvents() {
  for (auto terminal : {EventType::kGestureLongTap}) {
    Harness h;
    h.Range(0, 10); h.preview.handles_ = true;
    h.Gesture(EventType::kGestureTapDown, h.At(7));
    h.Gesture(EventType::kGestureLongPress, h.At(7));
    CHECK(!h.preview.menu_ && h.selections.empty());
    h.preview.hold_timer_.Advance(450);  // Late timer cannot repeat the gesture hold.
    CHECK(!h.preview.menu_ && h.selections.empty());
    h.Gesture(terminal, h.At(7));
    CHECK(h.preview.menu_ && h.preview.drag_ == Drag::kNone && !h.preview.magnifier_);
    const auto point = h.preview.MenuItem(1).CenterPoint();
    h.Gesture(EventType::kGestureTapDown, point);
    h.Gesture(EventType::kGestureTap, point);
    CHECK(h.actions == std::vector<std::string>{"copy"});
  }
}

void ActiveDragAndMenuCancellation() {
  for (int mode = 0; mode < 3; ++mode) {
    for (int cause = 0; cause < 6; ++cause) {
      Harness h;
      gfx::Point release = h.At(4);
      if (mode == 0) {
        h.preview.Begin(h.At(3)); h.preview.hold_timer_.Advance(450);
        CHECK(h.preview.magnifier_ && h.preview.drag_ == Drag::kCaret);
      } else if (mode == 1) {
        h.Range(3, 10); h.preview.handles_ = true;
        h.preview.Begin(h.preview.Handle(3));
        auto point = h.At(5); point.Offset(0, 8);
        h.preview.Move(point);
        CHECK(h.preview.magnifier_ && h.preview.drag_ == Drag::kStart);
      } else {
        h.OpenMenu(); release = h.preview.MenuItem(1).CenterPoint();
        h.preview.Begin(release);
        CHECK(h.preview.drag_ == Drag::kMenu);
      }
      const auto calls = h.selections.size();
      if (cause == 0) h.preview.SetInteractionBlocked(true);
      if (cause == 1) h.Gesture(EventType::kGesturePinchBegin, release, 2);
      if (cause == 2) h.Gesture(EventType::kGestureBegin, release, 2);
      if (cause == 3) h.preview.OnMouseCaptureLost();
      if (cause == 4) h.preview.VisibilityChanged(&h.preview, false);
      if (cause == 5) h.preview.CancelInteraction();  // Parent CancelHeldKeys boundary.
      CHECK(h.preview.drag_ == Drag::kNone && !h.preview.hold_timer_.running);
      CHECK(!h.preview.menu_ && !h.preview.magnifier_);
      h.preview.Move(release); h.preview.End(release, 1); h.preview.Hold();
      CHECK(h.selections.size() == calls && h.actions.empty());
      h.preview.SetInteractionBlocked(false);
      h.preview.Begin(h.At(15)); h.preview.End(h.At(15), 1); h.Selection(15, 15);
    }
  }
}

void BusyRefreshStopsActiveMouseDragEffects() {
  for (bool handle : {false, true}) {
    Harness h;
    if (handle) {
      h.Range(3, 10); h.preview.handles_ = true;
      h.preview.OnMousePressed(ui::MouseEvent{h.preview.Handle(3)});
    } else {
      h.preview.OnMousePressed(ui::MouseEvent{h.At(3)});
      h.preview.hold_timer_.Advance(450);
    }
    CHECK(h.preview.drag_ == (handle ? Drag::kStart : Drag::kCaret));
    h.state.selection = h.preview.text_->selection();
    h.state.busy = true; h.preview.Update(h.state);
    const auto calls = h.selections.size();
    auto point = h.At(14);
    if (handle) point.Offset(0, 8);
    h.preview.OnMouseDragged(ui::MouseEvent{point});
    h.preview.OnMouseReleased(ui::MouseEvent{point});
    CHECK(h.selections.size() == calls && h.actions.empty());
    h.state.busy = false; h.preview.Update(h.state);
    h.preview.OnMousePressed(ui::MouseEvent{h.At(15)});
    h.preview.OnMouseReleased(ui::MouseEvent{h.At(15)});
    h.Selection(15, 15);
  }
}

void SyntheticMouseDoesNotDuplicateGesture() {
  for (int flags : {ui::EF_FROM_TOUCH,ui::EF_IS_SYNTHESIZED,
                    ui::EF_FROM_TOUCH|ui::EF_IS_SYNTHESIZED}) {
  Harness h;
  h.Gesture(EventType::kGestureTapDown, h.At(8));
  const ui::MouseEvent synthetic{h.At(2), flags, 2};
  CHECK(!h.preview.OnMousePressed(synthetic));
  CHECK(h.preview.OnMouseDragged(synthetic));
  h.preview.OnMouseReleased(synthetic);
  CHECK(h.selections.empty() && h.preview.down_ == h.At(8));
  h.Gesture(EventType::kGestureTap, h.At(8), 1, 2); h.Selection(6, 10);
  const auto calls = h.selections.size();
  CHECK(!h.preview.OnMousePressed(synthetic));
  h.preview.OnMouseDragged(synthetic); h.preview.OnMouseReleased(synthetic);
  CHECK(h.selections.size() == calls && h.preview.text_->word_calls == 1);
  CHECK(!h.preview.OnMousePressed(ui::MouseEvent{h.At(2), 0, 1, false}));
  h.preview.OnMousePressed(ui::MouseEvent{h.At(14)});
  h.preview.OnMouseReleased(ui::MouseEvent{h.At(14)}); h.Selection(14, 14);
  h.preview.OnMousePressed(ui::MouseEvent{h.At(3), 0, 2});
  h.preview.OnMouseReleased(ui::MouseEvent{h.At(3), 0, 2}); h.Selection(0, 5);
  }
}

void CancelHideCaptureAndSourceChanges() {
  for (int cause = 0; cause < 6; ++cause) {
    Harness h;
    h.preview.Begin(h.At(3));
    const auto stale_hold = h.preview.hold_timer_.callback;
    if (cause == 0) h.preview.CancelInteraction();
    if (cause == 1) h.preview.OnMouseCaptureLost();
    if (cause == 2) h.preview.VisibilityChanged(&h.preview, false);
    if (cause == 3) h.preview.OnBoundsChanged({});
    if (cause == 4) { h.state.text.Update(u"alpha beta delta"); h.preview.Update(h.state); }
    if (cause == 5) { h.state.password = true; h.preview.Update(h.state); }
    CHECK(h.preview.drag_ == Drag::kNone && !h.preview.hold_timer_.running);
    stale_hold();
    h.preview.End(h.At(3), 2);
    CHECK(h.selections.empty() && !h.preview.menu_ && !h.preview.magnifier_);
    h.preview.Begin(h.At(1)); h.preview.End(h.At(1), 1); h.Selection(1, 1);
  }
  Harness h;
  h.OpenMenu(); h.preview.magnifier_ = true;
  h.preview.CancelInteraction();
  CHECK(!h.preview.menu_ && !h.preview.magnifier_ && h.preview.pressed_menu_ == -1);
  CHECK(h.preview.text_->selection() == gfx::Range(0, 10));
  h.preview.VisibilityChanged(&h.preview, false);
  CHECK(!h.preview.handles_);
}

void NativeDoubleTapWithoutSecondDown() {
  Harness h;
  h.Gesture(EventType::kGestureTapDown, h.At(7));
  h.Gesture(EventType::kGestureTap, h.At(7));
  h.Gesture(EventType::kGestureEnd, h.At(7));
  h.Gesture(EventType::kGestureDoubleTap, h.At(7));
  h.Selection(6, 10);
  CHECK(h.preview.handles_ && !h.preview.hold_timer_.running);
  h.Gesture(EventType::kGestureEnd, h.At(7));
  h.Selection(6, 10);
}

void EndBeforeCountedTapAndStaleCancellation() {
  Harness h;
  h.Gesture(EventType::kGestureTapDown,h.At(7));
  h.Gesture(EventType::kGestureEnd,h.At(7));
  CHECK(!h.preview.hold_timer_.running);
  h.Gesture(EventType::kGestureTap,h.At(7),1,2);
  h.Selection(6,10);
  h.preview.CancelInteraction();
  h.selections.clear();
  h.Gesture(EventType::kGestureTap,h.At(7),1,2);
  h.Gesture(EventType::kGestureDoubleTap,h.At(7));
  CHECK(h.selections.empty());
}

void TapCancelPromotesOnlyNativeDoubleTap() {
  for(bool counted:{false,true}){
    Harness h;
    h.Gesture(EventType::kGestureTapDown,h.At(7));
    h.Gesture(EventType::kGestureTapCancel,h.At(7));
    CHECK(!h.preview.hold_timer_.running);
    h.Gesture(counted?EventType::kGestureTap:EventType::kGestureDoubleTap,h.At(7),1,2);
    h.Selection(6,10);
  }
  Harness scroll;
  scroll.Gesture(EventType::kGestureTapDown,scroll.At(7));
  scroll.Gesture(EventType::kGestureTapCancel,scroll.At(7));
  scroll.Gesture(EventType::kGestureScrollBegin,scroll.At(12));
  scroll.Gesture(EventType::kGestureDoubleTap,scroll.At(12));
  CHECK(scroll.selections.empty());
}

void ParentDoesNotCancelChildGestureLifecycle() {
  Harness h;
  pen::LocalKeyboardView parent{&h.preview};
  h.preview.Begin(h.At(7));
  ui::GestureEvent begin(EventType::kGestureBegin,h.At(7));
  parent.OnGestureEvent(&begin);
  ui::GestureEvent end(EventType::kGestureEnd,h.At(7));
  parent.OnGestureEvent(&end);
  CHECK(h.preview.drag_==Drag::kPending&&h.preview.tap_ready_);
  parent.OnMousePressed(ui::MouseEvent{h.At(7),ui::EF_FROM_TOUCH});
  CHECK(h.preview.tap_ready_);
  h.preview.End(h.At(7),2);h.Selection(6,10);
  h.preview.menu_=true;
  ui::GestureEvent outside(EventType::kGestureTap,{500,500});
  parent.OnGestureEvent(&outside);
  CHECK(!h.preview.menu_&&!h.preview.tap_ready_);
}

void CallbackDestructionAndWeakHoldLifetime() {
  std::unique_ptr<pen::LocalKeyboardPreview> preview;
  int selections = 0, actions = 0;
  auto create = [&] {
    preview = std::make_unique<pen::LocalKeyboardPreview>(
        base::RepeatingCallback<void(gfx::Range)>([&](gfx::Range) { ++selections; preview.reset(); }),
        base::RepeatingCallback<void(std::string)>([&](std::string) { ++actions; preview.reset(); }));
    preview->text_->SetText(u"a"); preview->text_->graphemes = {0, 1};
  };
  create(); preview->Begin({6, 14}); preview->End({6, 14}, 1);
  CHECK(!preview && selections == 1);
  create(); preview->menu_ = true;
  const auto point = preview->MenuItem(0).CenterPoint();
  preview->Begin(point); preview->End(point, 1);
  CHECK(!preview && actions == 1);
  create(); preview->Begin({6, 14});
  auto stale = preview->hold_timer_.callback;
  preview.reset(); stale();
  CHECK(selections == 1 && actions == 1);
}
void SelectionUsesSeparateLineRects() {
  for (bool start : {false, true}) {
    Harness h;
    h.preview.text_->cursor_rects.clear();
    for (size_t i = 0; i <= 16; ++i)
      h.preview.text_->cursor_rects.push_back(i <= 8 ?
          gfx::Rect(6 + int(i) * 10, 6, 1, 18) : gfx::Rect(6 + int(i - 9) * 10, 34, 1, 18));
    h.preview.text_->substring_rects = {{36, 6, 50, 18}, {6, 34, 50, 18}};
    h.Range(3, 14); h.preview.handles_ = true;
    CHECK(h.preview.InSelection({40, 14})); CHECK(h.preview.InSelection({10, 42}));
    CHECK(!h.preview.InSelection({90, 30})); CHECK(!h.preview.InSelection({70, 31}));
    h.preview.Begin(h.preview.Handle(start ? 3 : 14));
    CHECK(h.preview.drag_ == (start ? Drag::kStart : Drag::kEnd));
    const size_t anchor = start ? 14 : 3;
    for (size_t target : {size_t(2), size_t(12), size_t(16), size_t(0)}) {
      h.preview.text_->hit_override = target;
      const auto rect = h.preview.text_->cursor_rects[target];
      const gfx::Point hit(rect.x(), rect.y() + 8);
      auto point = hit; point.Offset(0, 8);
      h.preview.Move(point); h.Selection(anchor, target);
      CHECK(h.preview.text_->hits.back() == hit);
      CHECK(h.preview.anchor_ == anchor);
    }
  }
}
void MultilineConfigurationAndScrollWithoutSelection() {
  for (bool mouse : {false, true}) {
    Harness h; h.LongContent();
    CHECK(h.preview.text_->multiline);
    CHECK(h.preview.text_->wrap == gfx::WRAP_LONG_WORDS);
    CHECK(h.preview.text_->alignment == gfx::ALIGN_TOP);
    CHECK(h.preview.text_->font_description == "sans-serif, 18px");
    h.preview.text_->SetDisplayOffset({0, -40});
    const auto selection = h.preview.text_->selection();
    const auto select_calls = h.preview.text_->select_range_calls;
    const gfx::Point down(100, 70), moved(100, 50), end(100, 20);
    if (mouse) h.preview.OnMousePressed(ui::MouseEvent{down});
    else h.Gesture(EventType::kGestureTapDown, down);
    const auto stale_hold = h.preview.hold_timer_.callback;
    if (mouse) h.preview.OnMouseDragged(ui::MouseEvent{moved});
    else h.Gesture(EventType::kGestureScrollBegin, moved);
    CHECK(h.preview.drag_ == Drag::kScroll && !h.preview.hold_timer_.running);
    CHECK(h.preview.text_->offset == gfx::Vector2d(0, -60));
    stale_hold();
    if (mouse) h.preview.OnMouseDragged(ui::MouseEvent{end});
    else h.Gesture(EventType::kGestureScrollUpdate, end);
    CHECK(h.preview.text_->offset == gfx::Vector2d(0, -90));
    if (mouse) h.preview.OnMouseReleased(ui::MouseEvent{end});
    else h.Gesture(EventType::kGestureScrollEnd, end);
    CHECK(h.preview.drag_ == Drag::kNone && !h.preview.tap_ready_);
    CHECK(h.preview.text_->selection() == selection);
    CHECK(h.preview.text_->select_range_calls == select_calls);
    CHECK(h.selections.empty() && h.actions.empty() && h.preview.text_->hits.empty());
    CHECK(!h.preview.magnifier_ && !h.magnifier->GetVisible());
  }
}
void PreviewOnlySetsChangedText() {
  for (size_t units : {8, 4096, 16384, 32768}) {
    Harness h;
    std::u16string value(units, u'a');
    auto& text = *h.preview.text_;
    text.graphemes = {0, 1, units};
    h.state.text.Update(value);
    h.state.selection = gfx::Range(units);
    h.preview.Update(h.state);
    const auto writes = text.set_text_calls;
    for (int i = 0; i < 100; ++i) {
      h.state.selection = i % 2 ? gfx::Range(1) : gfx::Range(units, 0);
      h.state.can_undo = !h.state.can_undo;
      h.state.dark = !h.state.dark;
      h.preview.Update(h.state);
      CHECK(text.selection() == h.state.selection);
    }
    CHECK(!h.state.text.Update(value));
    h.preview.Update(h.state);
    CHECK(text.set_text_calls == writes);
    value[units / 2] = u'b';
    CHECK(h.state.text.Update(value));
    h.preview.Update(h.state);
    CHECK(text.set_text_calls == writes + 1 && text.text() == value);
  }
}
void SameValuePollAndPaintPreserveManualScroll() {
  Harness h; h.LongContent();
  h.preview.text_->SetDisplayOffset({0, -90});
  h.preview.text_->selection_offset_result = gfx::Vector2d(0, -220);
  const auto select_calls = h.preview.text_->select_range_calls;
  const auto set_text_calls = h.preview.text_->set_text_calls;
  const auto display_calls = h.preview.text_->set_display_calls;
  const auto created = gfx::RenderText::created;
  for (int poll = 0; poll < 20; ++poll) {
    h.state.dark = poll % 2; h.state.can_paste = poll % 2;
    h.preview.Update(h.state);
    gfx::Canvas canvas; h.Paint(&canvas);
    CHECK(h.preview.text_->offset == gfx::Vector2d(0, -90));
  }
  CHECK(h.preview.text_->select_range_calls == select_calls);
  CHECK(h.preview.text_->set_text_calls == set_text_calls);
  CHECK(h.preview.text_->set_display_calls == display_calls);
  CHECK(gfx::RenderText::created == created);
  // Only the changed native caret requests selection/autofollow again.
  h.state.selection = gfx::Range(7); h.preview.Update(h.state);
  CHECK(h.preview.text_->select_range_calls == select_calls + 1);
  CHECK(h.preview.text_->offset == gfx::Vector2d(0, -220));
}
void StaleSelectionPollPreservesOptimisticDrag() {
  for (bool handle : {false, true}) {
    Harness h;
    if (handle) { h.Range(3, 10); h.preview.handles_ = true; }
    const auto native_range = h.state.selection;
    h.on_selection = [&](gfx::Range requested) {
      CHECK(h.preview.selecting_);
      CHECK(h.state.selection == native_range);
      h.preview.Update(h.state);  // Synchronous callback still has old selection.
      CHECK(h.preview.text_->selection() == requested);
      CHECK(h.preview.pending_selection_ == requested);
    };
    if (handle) h.preview.Begin(h.preview.Handle(3));
    else { h.preview.Begin(h.At(3)); h.preview.hold_timer_.Advance(450); }
    for (size_t target : {size_t(8), size_t(14), size_t(1)}) {
      auto point = h.At(target); if (handle) point.Offset(0, 8);
      h.preview.Move(point); h.Selection(handle ? 10 : target, target);
      h.preview.selection_timer_.Advance(349);
      h.preview.Update(h.state);
      CHECK(h.preview.text_->selection() == h.selections.back());
      CHECK(h.preview.magnifier_ && h.magnifier->GetVisible());
    }
    h.on_selection = {};
    h.state.selection = h.selections.back(); h.preview.Update(h.state);
    CHECK(!h.preview.pending_selection_ && !h.preview.selection_timer_.running);
    h.preview.End(h.At(1), 1);
    h.state.selection = gfx::Range(6); h.preview.Update(h.state);
    CHECK(h.preview.text_->selection() == gfx::Range(6));
  }
}
void OptimisticSelectionTimeoutAfterRelease() {
  Harness h;
  h.preview.Begin(h.At(4)); h.preview.End(h.At(4), 1); h.Selection(4, 4);
  h.preview.selection_timer_.Advance(349); h.preview.Update(h.state);
  CHECK(h.preview.text_->selection() == gfx::Range(4));
  const auto paints = h.preview.paints;
  h.preview.selection_timer_.Advance(1);
  CHECK(!h.preview.pending_selection_);
  CHECK(h.preview.text_->selection() == h.state.selection);
  CHECK(h.preview.paints > paints);
}
void ActiveDragStalePollAfterTimeoutDoesNotJump() {
  for (int mode = 0; mode < 3; ++mode) {
    Harness h;
    if (mode == 0) {
      h.preview.Begin(h.At(4)); h.preview.hold_timer_.Advance(450);
    } else {
      h.Range(3, 10); h.preview.handles_ = true;
      h.preview.Begin(h.preview.Handle(mode == 1 ? 3 : 10));
    }
    auto point = h.At(9); if (mode != 0) point.Offset(0, 8);
    h.preview.Move(point);
    const gfx::Range expected = mode == 0 ? gfx::Range(9) : gfx::Range(mode == 1 ? 10 : 3, 9);
    h.Selection(expected.start(), expected.end());
    const Drag drag = mode == 0 ? Drag::kCaret : mode == 1 ? Drag::kStart : Drag::kEnd;
    for (int timeout = 0; timeout < 2; ++timeout) {
      h.preview.selection_timer_.Advance(350);
      CHECK(h.preview.drag_ == drag && h.preview.selection_timer_.running);
      CHECK(h.preview.selection_timer_.delay_ms == 350);
      h.preview.Update(h.state);  // Native acknowledgement is still delayed.
      CHECK(h.preview.text_->selection() == expected);
      CHECK(h.preview.pending_selection_ == expected);
      CHECK(h.preview.magnifier_ && h.magnifier->GetVisible());
    }
    h.preview.End(point, 1);
    h.preview.selection_timer_.Advance(349); CHECK(h.preview.pending_selection_ == expected);
    h.preview.selection_timer_.Advance(1); CHECK(!h.preview.pending_selection_);
    CHECK(!h.preview.selection_timer_.running);
    CHECK(h.preview.text_->selection() == h.state.selection);
  }
}
void TimeoutReconcilesLatestNativeWithoutAnotherPoll() {
  for (const auto native : {gfx::Range(2), gfx::Range(2, 7), gfx::Range(7, 2)}) {
    Harness h;
    h.preview.Select(gfx::Range(3, 10)); h.Selection(3, 10);
    h.preview.handles_ = h.preview.menu_ = true;
    h.state.selection = native; h.preview.Update(h.state);
    CHECK(h.preview.native_selection_ == native);
    CHECK(h.preview.text_->selection() == gfx::Range(3, 10));
    const auto callbacks = h.selections.size();
    const auto text_calls = h.preview.text_->set_text_calls;
    const auto created = gfx::RenderText::created;
    h.preview.selection_timer_.Advance(349);
    CHECK(h.preview.text_->selection() == gfx::Range(3, 10));
    const auto paints = h.preview.paints;
    h.preview.selection_timer_.Advance(1);
    // Parent dedup sends no further Update: the timer itself must reconcile.
    CHECK(h.preview.text_->selection() == native);
    CHECK(!h.preview.pending_selection_ && !h.preview.selection_timer_.running);
    CHECK(h.preview.paints > paints && h.selections.size() == callbacks);
    CHECK(h.preview.blink_timer_.running == native.is_empty());
    if (native.is_empty()) CHECK(!h.preview.handles_ && !h.preview.menu_);
    CHECK(h.preview.text_->set_text_calls == text_calls);
    CHECK(gfx::RenderText::created == created);
  }
}
void CancelReconcilesPendingWithoutAnotherPoll() {
  for (int cause = 0; cause < 3; ++cause) {
    Harness h;
    h.preview.Select(gfx::Range(3, 10));
    h.state.selection = gfx::Range(5); h.preview.Update(h.state);
    const auto callbacks = h.selections.size();
    if (cause == 0) h.preview.CancelInteraction();
    if (cause == 1) h.preview.OnMouseCaptureLost();
    if (cause == 2) h.preview.SetInteractionBlocked(true);
    CHECK(h.preview.text_->selection() == gfx::Range(5));
    CHECK(!h.preview.pending_selection_ && !h.preview.selection_timer_.running);
    CHECK(h.selections.size() == callbacks);
    h.preview.selection_timer_.Advance(1000);
    CHECK(h.preview.text_->selection() == gfx::Range(5));
  }
}
void SoftWrapFacts(Harness& h) {
  // The same logical index can belong to the previous or next visual line.
  // These are supplied platform facts, not a wrapping/bidi implementation.
  h.preview.text_->affinity_rects = {
      {8, gfx::CURSOR_BACKWARD, {86, 6, 1, 18}},
      {8, gfx::CURSOR_FORWARD, {6, 34, 1, 18}}};
}
void SoftWrapPointAndCaretDragPreserveAffinity() {
  for (const auto affinity : {gfx::CURSOR_BACKWARD, gfx::CURSOR_FORWARD}) {
    for (bool drag : {false, true}) {
      Harness h; SoftWrapFacts(h);
      if (drag) { h.preview.Begin(h.At(2)); h.preview.hold_timer_.Advance(450); }
      h.preview.text_->hit_override = 8; h.preview.text_->hit_affinity = affinity;
      const gfx::Point hit = affinity == gfx::CURSOR_BACKWARD ? gfx::Point(86, 14) : gfx::Point(6, 42);
      if (drag) h.preview.Move(hit); else h.preview.Point(hit);
      h.Selection(8, 8);
      const auto model = h.preview.text_->selection_model();
      CHECK(model == gfx::SelectionModel(gfx::Range(8), affinity));
      const auto rect = h.preview.Caret(8);
      CHECK(rect == (affinity == gfx::CURSOR_BACKWARD ? gfx::Rect(86, 6, 2, 18) : gfx::Rect(6, 34, 2, 18)));
      CHECK(h.preview.text_->cursor_requests.back() == model);
      h.state.selection = gfx::Range(8); h.preview.Update(h.state);
      CHECK(!h.preview.pending_selection_ && !h.preview.selection_timer_.running);
      for (int poll = 0; poll < 5; ++poll) h.preview.Update(h.state);
      CHECK(h.preview.text_->selection_model() == model);
      h.preview.selection_timer_.Advance(1000);
      CHECK(h.preview.text_->selection_model() == model);
    }
  }
}
void SoftWrapHandleDragAndAnchorAffinities() {
  for (const auto affinity : {gfx::CURSOR_BACKWARD, gfx::CURSOR_FORWARD}) {
    for (bool start : {false, true}) {
      Harness h; SoftWrapFacts(h); h.Range(3, 10); h.preview.handles_ = true;
      h.preview.Begin(h.preview.Handle(start ? 3 : 10));
      CHECK(h.preview.drag_ == (start ? Drag::kStart : Drag::kEnd));
      h.preview.text_->hit_override = 8; h.preview.text_->hit_affinity = affinity;
      h.preview.Move(affinity == gfx::CURSOR_BACKWARD ? gfx::Point(86, 22) : gfx::Point(6, 50));
      const auto range = gfx::Range(start ? 10 : 3, 8);
      h.Selection(range.start(), range.end());
      CHECK(h.preview.text_->selection_model() == gfx::SelectionModel(range, affinity));
      CHECK(h.preview.Caret(8).y() == (affinity == gfx::CURSOR_BACKWARD ? 6 : 34));
    }
  }
  for (bool start_anchor : {false, true}) {
    Harness h; SoftWrapFacts(h);
    const auto range = start_anchor ? gfx::Range(8, 14) : gfx::Range(8, 3);
    h.preview.Select(range, gfx::CURSOR_BACKWARD);
    CHECK(h.preview.Caret(8).y() == (start_anchor ? 34 : 6));
    CHECK(h.preview.text_->cursor_requests.back().caret_affinity() ==
          (start_anchor ? gfx::CURSOR_FORWARD : gfx::CURSOR_BACKWARD));
  }
}
void SoftWrapWordUsesResultModelAffinity() {
  for (bool reversed : {false, true}) {
    Harness h; SoftWrapFacts(h);
    const auto range = reversed ? gfx::Range(10, 8) : gfx::Range(6, 8);
    const auto affinity = reversed ? gfx::CURSOR_FORWARD : gfx::CURSOR_BACKWARD;
    h.preview.text_->words = {range}; h.preview.text_->hit_override = reversed ? 9 : 7;
    h.preview.text_->hit_affinity = reversed ? gfx::CURSOR_BACKWARD : gfx::CURSOR_FORWARD;
    h.preview.Word(h.At(reversed ? 9 : 7));
    h.Selection(range.start(), range.end());
    CHECK(h.preview.text_->selection_model() == gfx::SelectionModel(range, affinity));
    CHECK(h.preview.Caret(8).y() == (reversed ? 34 : 6));
  }
}
void OffscreenHandlesDoNotPaintOrCapture() {
  for (bool reversed : {false, true}) {
    for (bool hidden_start : {false, true}) {
      for (int top : {-50, -12, 94, 120}) {
        Harness h;
        const auto range = reversed ? gfx::Range(10, 3) : gfx::Range(3, 10);
        const auto hidden = hidden_start ? range.start() : range.end();
        const auto visible = hidden_start ? range.end() : range.start();
        h.preview.text_->cursor_rects.assign(17, {6, 6, 1, 18});
        h.preview.text_->cursor_rects[hidden] = {206, top, 1, 18};
        h.preview.text_->cursor_rects[visible] = {36, 24, 1, 18};
        h.Range(range.start(), range.end()); h.preview.handles_ = true;
        CHECK(!h.preview.VisibleHandle(hidden) && h.preview.VisibleHandle(visible));
        gfx::Canvas hidden_draw; h.preview.DrawHandle(&hidden_draw, hidden);
        CHECK(hidden_draw.lines.empty() && hidden_draw.circles.empty());
        gfx::Canvas preview_draw; h.preview.OnPaint(&preview_draw);
        // PenChat grip: a filled 2px stem (FillRect) plus one round grip.
        CHECK(preview_draw.lines.empty() && preview_draw.circles.size() == 1);
        CHECK(preview_draw.circles.front().center == h.preview.Handle(visible));
        const auto selections = h.selections.size();
        h.preview.Begin(h.preview.Handle(hidden));
        CHECK(h.preview.drag_ == Drag::kPending && h.preview.hold_timer_.running);
        CHECK(h.selections.size() == selections);
        h.preview.CancelInteraction();
        h.preview.Begin(h.preview.Handle(visible));
        CHECK(h.preview.drag_ == (hidden_start ? Drag::kEnd : Drag::kStart));
        CHECK(h.preview.anchor_ == hidden);
      }
    }
  }
}
void PartiallyVisibleHandleIntersectionEdges() {
  for (int top : {-12, -11, 93, 94}) {
    Harness h;
    h.preview.text_->cursor_rects.assign(17, {6, 6, 1, 18});
    h.preview.text_->cursor_rects[3] = {206, top, 1, 18};
    h.preview.text_->cursor_rects[10] = {36, 24, 1, 18};
    h.Range(3, 10); h.preview.handles_ = true;
    const bool visible = top == -11 || top == 93;
    CHECK(h.preview.VisibleHandle(3) == visible);
    gfx::Canvas canvas; h.preview.DrawHandle(&canvas, 3);
    CHECK(canvas.circles.size() == size_t(visible));
    h.preview.Begin(h.preview.Handle(3));
    CHECK(h.preview.drag_ == (visible ? Drag::kStart : Drag::kPending));
  }
}
void SiblingMagnifierCoordinatesAndSharedShaping() {
  Harness h;
  h.host.w = 500; h.host.h = 500;
  h.preview.SetBoundsRect({40, 200, 320, 100});
  CHECK(h.magnifier->parent() == h.preview.parent());
  CHECK(h.magnifier->parent() != &h.preview);
  CHECK(!h.magnifier->process_events && h.magnifier->painted_to_layer);
  CHECK(!h.magnifier->layer()->fills_bounds_opaquely);
  const auto created = gfx::RenderText::created;
  h.preview.Begin(h.At(4)); h.preview.hold_timer_.Advance(450);
  CHECK(h.magnifier->GetVisible());
  const auto bounds = h.magnifier->bounds();
  const gfx::Point finger(40 + h.At(4).x(), 200 + h.At(4).y());
  // PenChat lens: 180x58, top 96px above the caret in landscape.
  // Centered on the caret, clamped 2px inside the host's left edge.
  CHECK(bounds == gfx::Rect(std::max(2, finger.x() - 90), finger.y() - 96, 180, 58));
  CHECK(bounds.bottom() < h.preview.bounds().y());
  const auto text_instance = h.preview.text_->instance;
  for (int frame = 0; frame < 100; ++frame) {
    gfx::RenderText::draws.clear(); gfx::Canvas canvas;
    h.Paint(&canvas);
    CHECK(gfx::RenderText::draws.size() == 2);
    const auto& normal = gfx::RenderText::draws[0];
    const auto& zoom = gfx::RenderText::draws[1];
    CHECK(normal.instance == text_instance && zoom.instance == text_instance);
    CHECK(normal.transform == gfx::Canvas::Transform{});
    CHECK(zoom.transform.scale_x == 1.75 && zoom.transform.scale_y == 1.75);
    const auto caret = h.preview.text_->GetUpdatedCursorBounds().CenterPoint();
    CHECK(std::abs(caret.x() * 1.75 + zoom.transform.translate_x - 90) <= 0.5);
    CHECK(std::abs(caret.y() * 1.75 + zoom.transform.translate_y - 29) <= 0.5);
    CHECK(canvas.stack.empty() && canvas.transform == gfx::Canvas::Transform{});
    CHECK(canvas.clips.back() == gfx::Rect(2, 2, 176, 54));
    CHECK(gfx::RenderText::created == created);
  }
}
void ScrolledMultilineMagnifierUsesActualCaret() {
  Harness h; h.LongContent();
  h.host.w = 500; h.host.h = 500; h.preview.SetBoundsRect({40, 200, 320, 100});
  h.preview.text_->cursor_rects.assign(h.state.text.value().size() + 1, {6, 6, 1, 18});
  h.preview.text_->cursor_rects[12] = {86, 126, 1, 18};
  h.preview.text_->hit_override = 12;
  h.preview.text_->SetDisplayOffset({0, -70});
  h.preview.Begin({210, 50}); h.preview.hold_timer_.Advance(450); h.Selection(12, 12);
  CHECK(h.magnifier->bounds() == gfx::Rect(160, 154, 180, 58));
  const auto created = gfx::RenderText::created;
  gfx::RenderText::draws.clear(); gfx::Canvas canvas; h.Paint(&canvas);
  CHECK(gfx::RenderText::draws.size() == 2);
  const auto& zoom = gfx::RenderText::draws.back();
  CHECK(zoom.instance == h.preview.text_->instance);
  CHECK(zoom.transform.scale_x == 1.75 && zoom.transform.scale_y == 1.75);
  CHECK(std::abs(86 * 1.75 + zoom.transform.translate_x - 90) <= 0.5);
  CHECK(std::abs(65 * 1.75 + zoom.transform.translate_y - 29) <= 0.5);
  CHECK(h.preview.text_->offset == gfx::Vector2d(0, -70));
  CHECK(gfx::RenderText::created == created);
}

void RoundedMagnifierFitsMask() {
  Harness h;h.host.w=568;h.host.h=1210;
  h.preview.SetBoundsRect({24,46,520,500});
  h.state.rounded_display=true;h.preview.Update(h.state);
  h.preview.Begin(h.At(1));h.preview.hold_timer_.Advance(450);
  CHECK(h.magnifier->GetVisible());
  const auto r=h.magnifier->bounds();
  const pen::ScreenSafety safety{568,1210,true};
  CHECK(r.x()>=safety.side_inset(r.y(),r.height()));
  CHECK(r.right()<=568-safety.side_inset(r.y(),r.height()));
  h.preview.CancelInteraction();CHECK(!h.magnifier->GetVisible());
}
void MagnifierHidePrivacyAndClose() {
  for (int cause = 0; cause < 7; ++cause) {
    Harness h;
    h.preview.Begin(h.At(4)); h.preview.hold_timer_.Advance(450);
    CHECK(h.magnifier->GetVisible());
    if (cause == 0) h.preview.CancelInteraction();
    if (cause == 1) h.preview.SetInteractionBlocked(true);
    if (cause == 2) { h.state.busy = true; h.preview.Update(h.state); }
    if (cause == 3) { h.state.password = true; h.preview.Update(h.state); }
    if (cause == 4) h.preview.SetVisible(false);
    if (cause == 5) h.preview.OnMouseCaptureLost();
    if (cause == 6) h.preview.End(h.At(4), 1);
    CHECK(!h.magnifier->GetVisible());
    gfx::RenderText::draws.clear(); gfx::Canvas stale_paint;
    h.magnifier->OnPaint(&stale_paint);
    CHECK(gfx::RenderText::draws.empty());
    CHECK(stale_paint.bubbles.empty());
  }
}
void MagnifierAndPreviewIndependentDestruction() {
  {
    Harness h;
    h.preview.Begin(h.At(4)); h.preview.hold_timer_.Advance(450);
    h.host.children.clear(); CHECK(!h.preview.magnifier_view_);
    h.preview.SyncMagnifier(); h.preview.CancelInteraction();
    gfx::Canvas canvas; h.preview.OnPaint(&canvas);
    h.magnifier = h.host.AddChildView(h.preview.CreateMagnifier());
    h.preview.Begin(h.At(5)); h.preview.hold_timer_.Advance(450);
    CHECK(h.magnifier->GetVisible());
  }
  std::unique_ptr<pen::LocalKeyboardPreview> preview = std::make_unique<pen::LocalKeyboardPreview>(
      base::RepeatingCallback<void(gfx::Range)>([](gfx::Range) {}),
      base::RepeatingCallback<void(std::string)>([](std::string) {}));
  auto magnifier = preview->CreateMagnifier();
  preview->Begin({20, 20}); const auto stale_hold = preview->hold_timer_.callback;
  preview.reset(); stale_hold();
  gfx::RenderText::draws.clear(); gfx::Canvas stale_paint;
  magnifier->OnPaint(&stale_paint);
  CHECK(gfx::RenderText::draws.empty() && stale_paint.bubbles.empty());
}
void DestroyPreviewHidesLiveMagnifier() {
  views::View host; host.h = 500;
  auto preview = std::make_unique<pen::LocalKeyboardPreview>(
      base::RepeatingCallback<void(gfx::Range)>([](gfx::Range) {}),
      base::RepeatingCallback<void(std::string)>([](std::string) {}));
  preview->host_parent = &host;
  preview->SetBoundsRect({0, 200, 320, 100});
  auto* magnifier = host.AddChildView(preview->CreateMagnifier());
  pen::LocalKeyboardState state; state.text.Update(u"secret"); state.selection = gfx::Range(6);
  preview->text_->graphemes = {0, 1, 2, 3, 4, 5, 6}; preview->Update(state);
  preview->Begin({36, 14}); preview->hold_timer_.Advance(450);
  CHECK(magnifier->GetVisible());
  gfx::Canvas painted; magnifier->OnPaint(&painted); CHECK(!painted.bubbles.empty());
  preview.reset();
  // The sibling has its own composited layer; an expired paint callback alone
  // cannot establish that an already-visible cached layer has been hidden.
  CHECK(!magnifier->GetVisible());
}
}  // namespace fixture

int main(int argc, char** argv) {
  struct Case { const char* name; void (*run)(); };
  const Case cases[] = {
      {"450ms-pending-hold-caret-drag-not-selection", fixture::PendingHoldAndCaretDrag},
      {"tap-doubletap-word-range", fixture::TapDoubleTapAndWordRange},
      {"native-double-tap-without-second-down", fixture::NativeDoubleTapWithoutSecondDown},
      {"end-before-counted-tap-and-stale-cancellation", fixture::EndBeforeCountedTapAndStaleCancellation},
      {"tap-cancel-promotes-only-native-double-tap", fixture::TapCancelPromotesOnlyNativeDoubleTap},
      {"parent-preserves-child-gesture-lifecycle", fixture::ParentDoesNotCancelChildGestureLifecycle},
      {"both-handles-cross-with-fixed-anchor-including-reversed-range", fixture::HandlesCrossWithFixedOppositeAnchor},
      {"synchronous-preedit-refresh-preserves-drag-and-clears-selecting", fixture::SynchronousPreeditRefreshPreservesDrag},
      {"selected-longpress-preserves-selection-then-menu", fixture::SelectedHoldPreservesRangeThenMenu},
      {"command-enabled-matrix-and-exact-dispatch", fixture::CommandEnabledMatrixAndDispatch},
      {"menu-movement-release-and-permission-change-guards", fixture::MenuReleaseAndMovementGuards},
      {"movement-before-hold-cancels-and-recovers", fixture::MovementBeforeHoldCancels},
      {"responsive-menu-hit-handle-and-resize-bounds", fixture::MenuAndHandleBounds},
      {"tall-display-edit-menu-uses-direct-rows", fixture::TallDisplayMenuUsesSeparateRows},
      {"explicit-rendertext-grapheme-and-word-boundaries", fixture::GraphemeValidationUsesRenderTextBoundary},
      {"sibling-handle-survives-zero-width-crossing", fixture::ActiveSiblingHandleSurvivesCrossing},
      {"captured-grip-keeps-finger-offset", fixture::CapturedGripKeepsFingerOffset},
      {"sibling-menu-keeps-anchor-during-command", fixture::SiblingMenuKeepsAnchorDuringCommand},
      {"split-pen-menu-fits-beside-preview",fixture::SplitPenMenuFitsBesidePreview},
      {"password-no-word-copy-cut-or-plaintext-preview-magnifier", fixture::PasswordNeverSelectsWordOrPaintsPlaintext},
      {"gesture-multitouch-cancel-blocked-busy-and-recovery", fixture::GestureCancellationAndBlockedRecovery},
      {"gesture-selected-hold-terminal-events-and-menu", fixture::GestureSelectedHoldAndTerminalEvents},
      {"active-caret-handle-menu-cancel-and-parent-block-recovery", fixture::ActiveDragAndMenuCancellation},
      {"busy-refresh-stops-active-mouse-drag-effects", fixture::BusyRefreshStopsActiveMouseDragEffects},
      {"synthetic-mouse-no-duplicate-and-physical-mouse", fixture::SyntheticMouseDoesNotDuplicateGesture},
      {"cancel-hide-capture-resize-and-source-changes", fixture::CancelHideCaptureAndSourceChanges},
      {"callback-destruction-and-weak-hold-lifetime", fixture::CallbackDestructionAndWeakHoldLifetime},
      {"multiline-selection-rects-and-fixed-handle-anchor", fixture::SelectionUsesSeparateLineRects},
      {"multiline-scroll-mouse-and-gesture-without-selection", fixture::MultilineConfigurationAndScrollWithoutSelection},
      {"same-value-poll-paint-preserves-manual-scroll", fixture::SameValuePollAndPaintPreserveManualScroll},
      {"preview-only-sets-changed-text-through-32k", fixture::PreviewOnlySetsChangedText},
      {"stale-selection-poll-preserves-optimistic-drag", fixture::StaleSelectionPollPreservesOptimisticDrag},
      {"optimistic-selection-timeout-after-release", fixture::OptimisticSelectionTimeoutAfterRelease},
      {"active-drag-stale-poll-after-timeout-no-jump", fixture::ActiveDragStalePollAfterTimeoutDoesNotJump},
      {"timeout-reconciles-latest-native-without-another-poll", fixture::TimeoutReconcilesLatestNativeWithoutAnotherPoll},
      {"cancel-reconciles-pending-without-another-poll", fixture::CancelReconcilesPendingWithoutAnotherPoll},
      {"soft-wrap-point-caret-drag-retain-hit-affinity", fixture::SoftWrapPointAndCaretDragPreserveAffinity},
      {"soft-wrap-handle-drag-anchor-affinities", fixture::SoftWrapHandleDragAndAnchorAffinities},
      {"soft-wrap-word-uses-result-model-affinity", fixture::SoftWrapWordUsesResultModelAffinity},
      {"offscreen-handles-do-not-paint-or-capture", fixture::OffscreenHandlesDoNotPaintOrCapture},
      {"partially-visible-handle-intersection-edges", fixture::PartiallyVisibleHandleIntersectionEdges},
      {"sibling-magnifier-coordinates-scale-and-zero-new-shaping", fixture::SiblingMagnifierCoordinatesAndSharedShaping},
      {"scrolled-multiline-magnifier-centers-real-caret-not-finger", fixture::ScrolledMultilineMagnifierUsesActualCaret},
      {"rounded-mask-magnifier-with-native-preview", fixture::RoundedMagnifierFitsMask},
      {"magnifier-hide-privacy-and-close", fixture::MagnifierHidePrivacyAndClose},
      {"magnifier-preview-independent-destruction", fixture::MagnifierAndPreviewIndependentDestruction},
      {"destroy-preview-hides-live-magnifier", fixture::DestroyPreviewHidesLiveMagnifier},
  };
  if (argc == 2 && std::string_view(argv[1]) == "--list") {
    for (const auto& test : cases) std::cout << test.name << '\n';
    return 0;
  }
  int failures = 0;
  bool matched = false;
  for (const auto& test : cases) {
    if (argc == 2 && std::string_view(argv[1]) != test.name) continue;
    matched = true;
    try {
      test.run();
      std::cout << "PASS " << test.name << '\n';
    } catch (const std::exception& error) {
      ++failures;
      std::cerr << "FAIL " << test.name << ": " << error.what() << '\n';
    }
  }
  return !matched ? 2 : failures ? 1 : 0;
}
