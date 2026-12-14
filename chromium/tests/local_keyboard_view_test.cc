// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
// Production methods with explicit Views/callback/paint boundary mocks.
#include "pen_local_keyboard_layout.h"
#include "pen_local_keyboard_surface.h"
#include "pen_keyboard_emoji.h"
#include "pen_local_keyboard_theme.h"
#include "pen_keyboard_performance.h"
#include "pen_keyboard_edit.h"
#include <cassert>
#include <cstdlib>
#include <deque>
#include <functional>
#include <iostream>
#include <memory>
#include <set>
#include <utility>
#define LOG(level) std::clog

template <class T> class raw_ptr {
 public:
  raw_ptr(T* p = nullptr) : pointer_(p) {}
  T* get() const { return pointer_; }
  T* operator->() const { return pointer_; }
  operator T*() const { return pointer_; }
 private:
  T* pointer_;
};
namespace base {
template <class T> struct WeakPtr {
  T* pointer = nullptr;
  T* get() const { return pointer; }
  explicit operator bool() const { return pointer; }
  void reset() { pointer = nullptr; }
};
template <class Signature> class RepeatingCallback;
template <class... Args> class RepeatingCallback<void(Args...)> {
 public:
  RepeatingCallback() = default;
  template <class F> RepeatingCallback(F callback) : callback_(callback) {}
  void Run(Args... args) const { if (callback_) callback_(std::forward<Args>(args)...); }
  explicit operator bool() const { return !!callback_; }
 private:
  std::function<void(Args...)> callback_;
};
using RepeatingClosure = RepeatingCallback<void()>;
template <class T> struct WeakPtrFactory {
  T* pointer;
  T* GetWeakPtr() { return pointer; }
};
template <class T, class... Args, class... Bound>
RepeatingClosure BindRepeating(void (T::*method)(Args...), T* target, Bound... args) {
  return [=] { (target->*method)(args...); };
}
}
namespace gfx {
struct FontList {
  explicit FontList(const std::string& description)
      : size(std::stoi(description.substr(description.find(", ") + 2))) {}
  int size;
  int GetHeight() const { return size; }
  int GetFontSize() const { return size; }
};
int GetStringWidth(const std::u16string& text, FontList font) {
  int width = 0;
  for (auto c : text) width += c == u'W' ? font.size : font.size / 2;
  return width;
}
struct Range { size_t start = 0, end = 0; bool operator==(const Range&) const = default; };
struct Size { int w=24, h=0; int width() const { return w; } };
struct Insets { int inset=0; static Insets VH(int, int) { return {}; } };
struct Rect {
  int x = 0, y = 0, w = 0, h = 0;
  int width() const { return w; }
  int height() const { return h; }
  void set_width(int value) { w = value; }
  void set_height(int value) { h = value; }
  void Offset(int dx, int dy) { x += dx; y += dy; }
  bool operator==(const Rect&) const = default;
};
}
namespace ui { struct MouseEvent {}; struct GestureEvent {}; struct TouchEvent; }
namespace views {
struct LayoutManager { virtual ~LayoutManager() = default; };
struct FillLayout : LayoutManager {};
struct BoxLayout : LayoutManager {
  enum class Orientation { kVertical };
  enum class CrossAxisAlignment { kStretch };
  BoxLayout(Orientation, gfx::Insets, int) {}
  void set_cross_axis_alignment(CrossAxisAlignment) {}
};
struct Accessibility { void SetName(const std::u16string&) {} };
class View {
 public:
  using PassKey = int;
  enum class FocusBehavior { NEVER };
  virtual ~View() = default;
  template <class T> T* AddChildView(std::unique_ptr<T> view) {
    auto* result = view.get(); children_.push_back(std::move(view)); return result;
  }
  void RemoveAllChildViews() { ++removals; children_.clear(); }
  void SetFocusBehavior(FocusBehavior) {}
  void SetPreferredSize(gfx::Size size) { preferred = size; }
  template<class T> T* SetLayoutManager(std::unique_ptr<T> manager) {
    auto* p=manager.get(); manager_=std::move(manager); return p;
  }
  const auto& children() const { return children_; }
  gfx::Size preferred{0,0};
  void SetBackground(int) { ++backgrounds; }
  void SetBackground(std::nullptr_t) { ++backgrounds; }
  void SetBoundsRect(gfx::Rect bounds) { ++bounds_calls; bounds_ = bounds; }
  void SetBounds(int x,int y,int w,int h) { SetBoundsRect({x,y,w,h}); }
  gfx::Rect bounds() const { return bounds_; }
  gfx::Rect GetLocalBounds() const { return {0, 0, bounds_.w, bounds_.h}; }
  gfx::Rect GetContentsBounds() const { return {0, 0, std::max(0,bounds_.w-4), bounds_.h}; }
  int width() const { return bounds_.w; }
  int height() const { return bounds_.h; }
  void SetVisible(bool visible) { visible_ = visible; }
  bool GetVisible() const { return visible_; }
  void InvalidateLayout() { ++invalidations; }
  virtual void Layout(PassKey key) {
    ++layout_calls;
    for (auto& child : children_) child->Layout(key);
  }
  template<class Super,class This> void LayoutSuperclass(This* self) {
    static_cast<Super*>(self)->Super::Layout(0);
  }
  int layout_calls = 0;
  int removals = 0, backgrounds = 0, bounds_calls = 0, invalidations = 0;
 private:
  std::unique_ptr<LayoutManager> manager_;
  std::vector<std::unique_ptr<View>> children_;
  gfx::Rect bounds_;
  bool visible_ = true;
};
class MdTextButton : public View {
 public:
  using PressedCallback = base::RepeatingClosure;
  MdTextButton(PressedCallback callback, std::u16string text)
      : pressed(std::move(callback)), text_(std::move(text)) {}
  void SetText(std::u16string text) { ++text_changes; text_ = std::move(text); }
  const std::u16string& GetText() const { return text_; }
  void SetRequestFocusOnPress(bool) {}
  void SetTooltipText(const std::u16string&) {}
  Accessibility& GetViewAccessibility() { return accessible_; }
  struct TextLabel {
    int font_size = 0;
    gfx::FontList font_list() const { return gfx::FontList("sans-serif, "+std::to_string(font_size)+"px"); }
    void SetFontList(gfx::FontList font) { font_size = font.size; }
  };
  TextLabel* label() { return &label_; }
  void SetCornerRadius(int) {}
  void SetCustomPadding(gfx::Insets) {}
  void SetMinSize(gfx::Size) {}
  bool GetEnabled() const { return enabled_; }
  void SetEnabled(bool value) { ++enabled_changes; enabled_ = value; }
  PressedCallback pressed;
  int text_changes = 0, styles = 0, enabled_changes = 0;
 private:
  bool enabled_ = true;
  std::u16string text_;
  Accessibility accessible_;
  TextLabel label_;
};
class Label : public View {
 public:
  explicit Label(std::u16string initial={}) : text(std::move(initial)) {}
  gfx::Size GetPreferredSize(gfx::Size) const { ++measures; return {}; }
  mutable int measures = 0;
  void SetText(std::u16string value) { text=std::move(value); }
  std::u16string text;
  void SetEnabledColor(int) { ++color_changes; }
  int color_changes = 0;
};
class ScrollView : public View {
 public:
  enum class ScrollWithLayers { kEnabled };
  ScrollView() = default;
  explicit ScrollView(ScrollWithLayers) {}
  View* SetContents(std::unique_ptr<View> contents) { return AddChildView(std::move(contents)); }
  void SetUseContentsPreferredSize(bool) {}
  enum class ScrollBarMode { kDisabled, kHiddenButEnabled };
  void SetBackgroundColor(int) { ++background_changes; }
  struct VisibleRect {int top=0;int y() const {return top;}};
  VisibleRect GetVisibleRect() const {return {offset};}
  void ScrollToPosition(int*, int value) { ++resets;offset=value; }
  int* vertical_scroll_bar() { return nullptr; }
  int* horizontal_scroll_bar() { return nullptr; }
  void SetHorizontalScrollBarMode(ScrollBarMode) {}
  void SetVerticalScrollBarMode(ScrollBarMode) {}
  int background_changes = 0, resets = 0,offset=0;
};
int CreateSolidBackground(int color) { return color; }
int CreateRoundedRectBackground(int color,int) { return color; }
}
namespace pen {
#define METADATA_HEADER(...)
class LocalKeyboardPreview;
class LocalKeyboardCandidates;
#include "keyboard-view-declarations.inc"
#undef METADATA_HEADER
int Foreground(bool) { return 0; }
int Canvas(bool) { return 0; }
int KeyboardSurface(bool, bool = false) { return 0; }
int test_right_inset=0;
int PageToolsRightInset() { return test_right_inset; }
void StyleChromeAction(views::MdTextButton*) {}
const int* ActionIcon(const std::string& action) {
  static const int icon = 1;
  return action == "shift" || action == "backspace" || action == "language" ||
      action == "enter" ? &icon : nullptr;
}
std::u16string ActionLabel(const std::string&, std::u16string fallback,
                          const LocalKeyboardState&) { return fallback; }
gfx::Rect Rect(LocalKeyboardRect r, int inset = 0) {
  r = LocalKeyboardInset(r, inset); return {r.x, r.y, r.width, r.height};
}
class LocalKeyboardButton : public views::MdTextButton {
 public:
  LocalKeyboardButton(PressedCallback callback, const std::u16string& text, bool key,
                      base::RepeatingClosure long_press, base::RepeatingClosure repeat)
      : MdTextButton(std::move(callback), text),
        long_press(std::move(long_press)), repeat(std::move(repeat)), key_(key) { ++created; }
  ~LocalKeyboardButton() override { ++destroyed; }
  void FitText();
  void UseEmojiFont() { emoji_font_=true; }
  void CancelPendingPress() { ++cancelled; }
  void SetPopupRow(bool value) { popup_row = value; }
  bool popup_row = false;
  base::RepeatingClosure long_press, repeat;
  bool key_;
  bool emoji_font_=false;
  int cancelled = 0;
  static inline int created = 0, destroyed = 0;
};
class LocalKeyboardPopupBackdrop : public views::View {
 public:
  explicit LocalKeyboardPopupBackdrop(base::RepeatingClosure) {}
};
class LocalKeyboardPreview : public views::View {
 public:
  void Update(const LocalKeyboardState&) { ++updates; }
  void CancelInteraction() { ++cancels; }
  void SetInteractionBlocked(bool value) { blocked = value; }
  int updates = 0;
  int cancels = 0;
  bool blocked = false;
};
class LocalKeyboardCandidates : public views::View {
 public:
  explicit LocalKeyboardCandidates(bool exact = false) : exact_mode_(exact) {}
  void SetEnabled(bool) {}
  void SchedulePaint() { ++paints; }
  void SetPreferredSize(gfx::Size size) { ++measures; preferred = size; }
  views::Accessibility& GetViewAccessibility() { return accessibility; }
  views::Accessibility accessibility;
  int paints = 0, measures = 0;
#include "keyboard-candidates.inc"
};
void LocalKeyboardView::StyleAction(views::MdTextButton* button, const std::string& action) {
  ++button->styles;
  button->SetEnabled(LocalKeyboardActionAllowed(action, state_.busy, state_.password));
}
void LocalKeyboardView::RaiseLayer() {}
LocalKeyboardView::~LocalKeyboardView() = default;
LocalKeyboardView::LocalKeyboardView(base::RepeatingCallback<void(std::string)> action,
    base::RepeatingCallback<void(gfx::Range)> select)
    : action_(std::move(action)), select_(std::move(select)) {
  preview_ = AddChildView(std::make_unique<LocalKeyboardPreview>());
  preedit_ = AddChildView(std::make_unique<views::Label>());
  status_ = AddChildView(std::make_unique<views::Label>());
  scroll_ = AddChildView(std::make_unique<views::ScrollView>());
  exact_scroll_ = AddChildView(std::make_unique<views::ScrollView>());
  candidates_ = AddChildView(std::make_unique<LocalKeyboardCandidates>());
  exact_ = AddChildView(std::make_unique<LocalKeyboardCandidates>(true));
  keys_ = AddChildView(std::make_unique<views::View>());
  finish_buttons_.push_back(AddAction(this, "cancel", u"Cancel"));
  finish_buttons_.push_back(AddAction(this, "done", u"Done"));
  official_ = AddAction(this, "official", u"System keyboard");
  clipboard_ = AddAction(this, "clipboard", u"Clipboard");
  candidate_expand_ = AddAction(this, "candidates-expand", u"All");
  popup_ = AddChildView(std::make_unique<LocalKeyboardPopupBackdrop>(base::RepeatingClosure()));
  popup_->SetVisible(false);
  Update(LocalKeyboardState());
}
#include "keyboard-view-methods.inc"
}

using pen::LocalKeyboardView;
size_t Index(const LocalKeyboardView& view, const std::string& action) {
  const auto found = std::find(view.key_actions_.begin(), view.key_actions_.end(), action);
  assert(found != view.key_actions_.end()); return found - view.key_actions_.begin();
}
int Styles(const LocalKeyboardView& view) {
  int result = 0;
  for (auto button : view.key_buttons_) result += button->styles;
  return result;
}
int BoundsCalls(const LocalKeyboardView& view) {
  int result = 0;
  for (auto button : view.key_buttons_) result += button->bounds_calls;
  return result;
}
void ReuseShiftAndCallbacks() {
  std::string dispatched;
  LocalKeyboardView view([&](std::string action) { dispatched = std::move(action); }, {});
  view.SetBoundsRect({0, 0, 936, 280}); view.Layout(0);
  const int created = pen::LocalKeyboardButton::created;
  const int destroyed = pen::LocalKeyboardButton::destroyed;
  const auto keys = view.key_buttons_;
  const int invalidations = view.invalidations;
  auto state = view.state_;
  const auto letter = Index(view, "text:q");
  for (int i = 0; i < 100; ++i) {
    state.shift = !state.shift;
    state.shift_locked = state.shift;
    view.Update(state); view.Layout(0);
    assert(pen::LocalKeyboardButton::created == created);
    assert(pen::LocalKeyboardButton::destroyed == destroyed);
    assert(view.invalidations == invalidations);
    for (size_t j = 0; j < keys.size(); ++j) assert(keys[j].get() == view.key_buttons_[j].get());
    keys[letter]->pressed.Run();
    assert(dispatched == (state.shift ? "text:Q" : "text:q"));
    assert(keys[letter]->GetText() == (state.shift ? u"Q" : u"q"));
  }
  view.DispatchKey(view.key_actions_.size());
  assert(dispatched == "text:q");
  const int styles = Styles(view);
  state.shift_locked = true;
  view.Update(state); view.Layout(0);
  assert(Styles(view) == styles + 1);
  assert(pen::LocalKeyboardButton::created == created &&
         pen::LocalKeyboardButton::destroyed == destroyed);
  std::cout << "PASS Shift/locked reuse and current action (100 toggles)\n";
}
void CandidatesDoNotRebuildOrRestyle() {
  LocalKeyboardView view({}, {});
  view.SetBoundsRect({0, 0, 280, 936}); view.Layout(0);
  auto state = view.state_;
  const int created = pen::LocalKeyboardButton::created;
  const int styles = Styles(view), bounds = BoundsCalls(view);
  const int backgrounds = view.scroll_->background_changes;
  const int invalidations = view.invalidations;
  // Even forced parent layout must not visit unchanged key bounds/styles.
  for (int i = 0; i < 100; ++i) {
    state.revision++;
    state.candidates = i % 2 ? std::vector<std::u16string>{u"one", u"two"}
                             : std::vector<std::u16string>{};
    state.status = i % 2 ? u"status" : u"";
    state.busy = !state.busy;
    view.Update(state); view.Layout(0);
    assert(pen::LocalKeyboardButton::created == created);
    assert(Styles(view) == styles && BoundsCalls(view) == bounds);
    assert(view.invalidations == invalidations);
    assert(view.scroll_->background_changes == backgrounds);
  }
  state.preedit = u"ni"; state.candidates = {u"one"};
  view.Update(state); view.Layout(0);
  assert(view.invalidations == invalidations + 1);
  assert(Styles(view) == styles && BoundsCalls(view) == bounds);
  for (int i = 0; i < 100; ++i) {
    state.revision++;
    state.preedit = i % 2 ? u"ni" : u"hao";
    state.candidates = i % 2 ? std::vector<std::u16string>{u"one", u"two"}
                             : std::vector<std::u16string>{u"three"};
    view.Update(state); view.Layout(0);
    assert(view.invalidations == invalidations + 1);
    assert(Styles(view) == styles && BoundsCalls(view) == bounds);
  }
  view.candidates_expanded_ = true; view.Layout(0);
  assert(Styles(view) == styles && BoundsCalls(view) == bounds);
  state.candidates.clear(); view.Update(state); view.Layout(0);
  assert(!view.candidates_expanded_ && view.invalidations == invalidations + 2);
  assert(Styles(view) == styles && BoundsCalls(view) == bounds);
  std::cout << "PASS candidates/busy isolation, eligibility and expanded collapse\n";
}
void VisibleWorkOnly() {
  for (size_t units : {8, 4096, 16384, 32768}) {
    LocalKeyboardView view({}, {});
    view.SetBoundsRect({0, 0, 936, 280});
    auto state = view.state_;
    state.text.Update(std::u16string(units, u'a'));
    view.Update(state); view.Layout(0);
    assert(!view.preedit_->GetVisible() && !view.preedit_->measures);
    assert(!view.candidates_->measures && !view.exact_->measures);
    state.layout = 2;
    state.preedit = u"64";
    state.candidates = {u"one", u"two"};
    state.exact = {u"ni"};
    view.Update(state); view.Layout(0);
    assert(&view.state_.text.value() == &state.text.value());
    assert(view.candidates_->measures == 1 && view.exact_->measures == 1);
    const int keys = BoundsCalls(view), bounds = view.scroll_->bounds_calls;
    const int resets = view.scroll_->resets, exact_resets = view.exact_scroll_->resets;
    const int hints = view.preedit_->measures;
    for (int i = 0; i < 100; ++i) {
      for (auto* row : {view.candidates_.get(), view.exact_.get()})
        row->pressed_.Begin(0, state.revision);
      state.selection = {units - i % 3, 1};
      view.Update(state); view.Layout(0);
      assert(!view.candidates_->pressed_.index && !view.exact_->pressed_.index);
    }
    assert(view.preedit_->measures == hints);
    view.candidates_->pressed_.Begin(0, state.revision);
    state.text.Update(std::u16string(units, u'b'));
    view.Update(state); view.Layout(0);
    assert(!view.candidates_->pressed_.index);
    assert(view.scroll_->resets == resets && view.exact_scroll_->resets == exact_resets);
    state.dark = !state.dark;
    state.busy = true;
    view.Update(state); view.Layout(0);
    assert(view.candidates_->measures == 1 && view.exact_->measures == 1);
    state.candidates[1] = u"longer";
    view.Update(state); view.Layout(0);
    assert(view.candidates_->measures == 2 && view.exact_->measures == 1);
    assert(view.scroll_->bounds_calls == bounds && BoundsCalls(view) == keys);
    view.ShowClipboard({}, 1, 1);
    view.Layout(0);
    const auto previews = view.preview_->updates;
    const auto prior_hints = view.preedit_->measures;
    state.candidates[1] = u"latest";
    state.exact = {u"mi"};
    state.text.Update(std::u16string(units, u'c'));
    view.Update(state); view.Layout(0);
    assert(view.candidates_->measures == 2 && view.exact_->measures == 1);
    assert(view.preview_->updates == previews && view.preedit_->measures == prior_hints);
    view.CloseClipboard(); view.Layout(0);
    assert(view.candidates_->values_ == state.candidates && view.exact_->values_.back() == u"mi");
    assert(view.preview_->updates == previews + 1);
    state.busy = false; view.Update(state);
    view.Dispatch("candidates-expand"); view.Layout(0);
    assert(!view.preview_->GetVisible());
    const int before = view.preview_->updates;
    state.text.Update(std::u16string(units, u'd'));
    view.Update(state); view.Layout(0);
    assert(view.preview_->updates == before);
    view.Dispatch("candidates-expand"); view.Layout(0);
    assert(view.preview_->GetVisible() && view.preview_->updates == before + 1);
    // Commit can run synchronously in the middle of a preview selection.
    state.text.Update(std::u16string(units, u'e'));
    state.preedit.clear();
    state.candidates.clear();
    view.Update(state);
    assert(view.preview_->updates == before + 2);
    view.Layout(0);
    state.password = true;
    state.text.clear();
    state.exact.clear();
    view.Update(state);
    assert(view.exact_->values_.empty() && view.candidates_->values_.empty());
    assert(view.candidates_->preedit_.empty() && view.preedit_->text.empty());
    view.Layout(0);
  }
  std::cout << "PASS shared text through 32K, candidate press/measurement, hidden and restored content\n";
}
void TopologyThemeResizeAndPopup() {
  std::string dispatched;
  LocalKeyboardView view([&](std::string action) { dispatched = std::move(action); }, {});
  view.SetBoundsRect({0, 0, 936, 280}); view.Layout(0);
  const int created = pen::LocalKeyboardButton::created;
  auto state = view.state_;
  state.layout = 1; state.english_ui = true; state.dark = true;
  view.Update(state); view.Layout(0);
  assert(pen::LocalKeyboardButton::created == created);
  const auto globe = Index(view, "language");
  auto* language = static_cast<pen::LocalKeyboardButton*>(view.key_buttons_[globe].get());
  language->pressed.Run(); assert(dispatched == "language");
  language->long_press.Run(); view.Layout(0);
  assert(view.popup_kind_ == pen::LocalKeyboardPopup::kLayout);
  const auto geometry = pen::LocalKeyboardBounds(936, 280, state.layout, state.page);
  assert(view.popup_panel_->bounds() == pen::Rect(pen::LocalKeyboardPopupBounds(
      geometry, pen::LocalKeyboardPopup::kLayout).panel));
  view.popup_buttons_[2]->pressed.Run(); assert(dispatched == "layout:2");
  assert(!view.popup_->GetVisible());
  state.layout = 2; view.Update(state); view.Layout(0);
  assert(view.key_buttons_.size() == 14 && !view.popup_->GetVisible());
  assert(view.exact_scroll_->GetVisible());
  const int before_resize = Styles(view);
  view.SetBoundsRect({0, 0, 280, 936}); view.Layout(0);
  assert(Styles(view) > before_resize);
  const int after_resize = Styles(view); view.Layout(0);
  assert(Styles(view) == after_resize);
  state.password = true; view.Update(state); view.Layout(0);
  assert(view.key_buttons_.size() == 34 && !view.exact_scroll_->GetVisible());
  std::cout << "PASS topology/theme/resize and real AddAction popup bindings\n";
}
void BlockingResetAndLanguageChoices() {
  std::string dispatched;
  LocalKeyboardView view([&](std::string action) { dispatched = std::move(action); }, {});
  view.SetBoundsRect({0, 0, 936, 280}); view.Layout(0);
  const int created = pen::LocalKeyboardButton::created;
  for (size_t i = 0; i < 3; ++i) {
    auto* globe = static_cast<pen::LocalKeyboardButton*>(view.key_buttons_[Index(view, "language")].get());
    globe->long_press.Run(); view.Layout(0);
    assert(view.popup_kind_ == pen::LocalKeyboardPopup::kLayout);
    const int styles = Styles(view); view.Layout(0);
    assert(Styles(view) == styles);
    view.popup_buttons_[i]->pressed.Run();
    assert(dispatched == "layout:" + std::to_string(i));
    assert(!view.popup_->GetVisible());
  }
  auto* globe = static_cast<pen::LocalKeyboardButton*>(view.key_buttons_[Index(view, "language")].get());
  view.SetTouchBlocked(true);
  assert(view.touch_blocked_ && view.preview_->blocked && globe->cancelled == 1);
  globe->pressed.Run(); globe->long_press.Run();
  assert(dispatched == "layout:2" && !view.popup_->GetVisible());
  view.ResetTransientUi();
  assert(!view.touch_blocked_ && !view.preview_->blocked);
  globe->pressed.Run(); assert(dispatched == "language");
  assert(pen::LocalKeyboardButton::created == created + 9);
  auto state = view.state_; state.password = true;
  view.Update(state); globe->long_press.Run(); globe->pressed.Run();
  assert(dispatched == "language" && !view.popup_->GetVisible());
  std::cout << "PASS actual dispatch: three choices, touch block/reset and password gate\n";
}
void ReusedCaptionFits() {
  LocalKeyboardView view({}, {});
  view.SetBoundsRect({0, 0, 280, 936}); view.Layout(0);
  auto state = view.state_;
  auto* w = static_cast<pen::LocalKeyboardButton*>(view.key_buttons_[Index(view, "text:w")].get());
  w->FitText(); assert(w->label()->font_size == pen::kKeyboardDesign.character_font);
  assert(view.layout_calls>0 && w->layout_calls>0);
  state.shift = true; view.Update(state);
  assert(w->GetText() == u"W" && w->label()->font_size < pen::kKeyboardDesign.character_font);
  assert(gfx::GetStringWidth(w->GetText(),gfx::FontList("sans-serif, "+
      std::to_string(w->label()->font_size)+"px")) <= w->GetContentsBounds().width());
  state.shift = false; view.Update(state);
  assert(w->GetText() == u"w" && w->label()->font_size == pen::kKeyboardDesign.character_font);
  auto* space_view=view.key_buttons_[Index(view,"space")].get();
  const auto space_bounds=space_view->bounds();
  const auto old_layouts=space_view->layout_calls;
  state.layout=1;view.Update(state);view.Layout(0);
  assert(space_view->bounds()==space_bounds && space_view->layout_calls>old_layouts);
  std::cout << "PASS actual FitText refits reused captions (mock font metrics)\n";
  pen::LocalKeyboardButton space({}, u"English", true, {}, {});
  space.SetBoundsRect({0,0,46,30});space.FitText();
  gfx::FontList font("sans-serif, "+std::to_string(space.label()->font_size)+"px");
  assert(gfx::GetStringWidth(space.GetText(),font)<=space.GetContentsBounds().width());
  assert(space.label()->font_size<14);
  space.SetBoundsRect({0,0,200,15});space.FitText();
  assert(space.label()->font_size<=15);  // Wide controls can still clip descenders vertically.
}
void AllLayoutsKeepCurrentSlotActions() {
  std::string dispatched;
  LocalKeyboardView view([&](std::string action) { dispatched = std::move(action); }, {});
  for (auto size : {std::pair{936, 280}, std::pair{280, 936}})
    for (int layout = 0; layout < 3; ++layout)
      for (int page = 0; page < 3; ++page)
        for (bool password : {false, true})
          for (bool shift : {false, true}) {
            auto state = view.state_;
            state.layout = layout; state.page = page;
            state.password = password; state.shift = shift;
            view.SetBoundsRect({0, 0, size.first, size.second});
            view.Update(state); view.Layout(0);
            const auto geometry = pen::LocalKeyboardBounds(size.first, size.second,
                layout, page, false, password);
            assert(geometry.keys.size() == view.key_buttons_.size());
            size_t index = 0;
            for (const auto& row : pen::LocalKeyboardKeys(layout, page, shift, password)) {
              for (const auto& key : row) {
                auto bounds = pen::Rect(geometry.keys[index], geometry.key_inset);
                bounds.Offset(-geometry.keyboard.x, -geometry.keyboard.y);
                assert(view.key_buttons_[index]->bounds() == bounds);
                assert(view.key_actions_[index] == key.action);
                dispatched.clear();
                view.key_buttons_[index]->pressed.Run();
                if (key.action == "punctuation") {
                  assert(view.popup_kind_ == pen::LocalKeyboardPopup::kPunctuation);
                  view.ShowPopup(pen::LocalKeyboardPopup::kNone);
                } else {
                  assert(dispatched == (pen::LocalKeyboardActionAllowed(key.action,
                      state.busy, password) ? key.action : ""));
                }
                ++index;
              }
            }
          }
  std::cout << "PASS 72 layout/page/password/shift/viewport combinations and slot actions\n";
}
void BusyRefreshesEnabledWithoutRestyling() {
  LocalKeyboardView view({}, {});
  view.SetBoundsRect({0, 0, 936, 280}); view.Layout(0);
  view.ShowPopup(pen::LocalKeyboardPopup::kLayout); view.Layout(0);
  // AddAction is generic; exercise actual busy-dependent actions as well as
  // the current layout popup entries, whose policy is deliberately busy-safe.
  for (const auto& action : {"candidate:1:0", "exact:1:0"}) {
    view.popup_buttons_.push_back(view.AddAction(view.popup_panel_, action, u"Choice"));
    view.popup_actions_.push_back(action);
  }
  const int created = pen::LocalKeyboardButton::created;
  const int key_styles = Styles(view);
  const int key_bounds = BoundsCalls(view);
  const int invalidations = view.invalidations;
  std::vector<std::pair<views::MdTextButton*, std::string>> actions;
  for (size_t i = 0; i < view.key_buttons_.size(); ++i)
    actions.emplace_back(view.key_buttons_[i].get(), view.key_actions_[i]);
  actions.emplace_back(view.finish_buttons_[0].get(), "cancel");
  actions.emplace_back(view.finish_buttons_[1].get(), "done");
  actions.emplace_back(view.official_.get(), "official");
  actions.emplace_back(view.clipboard_.get(), "paste");
  actions.emplace_back(view.candidate_expand_.get(), "candidates-expand");
  for (size_t i = 0; i < view.popup_buttons_.size(); ++i)
    actions.emplace_back(view.popup_buttons_[i].get(), view.popup_actions_[i]);
  auto state = view.state_;
  for (bool busy : {true, false, true, false}) {
    std::vector<int> styles;
    // Poison each enabled value to ensure every action group is synchronized,
    // not merely those currently affected by the production busy policy.
    for (const auto& [button, action] : actions) {
      styles.push_back(button->styles);
      button->SetEnabled(!pen::LocalKeyboardActionAllowed(action, busy, state.password));
    }
    state.busy = busy; view.Update(state);
    for (size_t i = 0; i < actions.size(); ++i) {
      const auto& [button, action] = actions[i];
      assert(button->GetEnabled() == pen::LocalKeyboardActionAllowed(action, busy, state.password));
      assert(button->styles == styles[i]);
    }
    assert(view.finish_buttons_[1]->GetEnabled() && view.clipboard_->GetEnabled());
    assert(pen::LocalKeyboardButton::created == created);
    assert(Styles(view) == key_styles && BoundsCalls(view) == key_bounds);
    assert(view.invalidations == invalidations);
    std::vector<int> changes;
    for (const auto& [button, action] : actions) {
      (void)action; changes.push_back(button->enabled_changes);
    }
    view.UpdateEnabledActions();
    for (size_t i = 0; i < actions.size(); ++i)
      assert(actions[i].first->enabled_changes == changes[i]);
  }
  state.password = true; view.Update(state);
  assert(!view.key_buttons_[Index(view, "language")]->GetEnabled());
  state.password = false; view.Update(state);
  assert(view.key_buttons_[Index(view, "language")]->GetEnabled());
  std::cout << "PASS busy enabled-only refresh/recovery, all action groups and password gate\n";
}
void PenChatPortraitSharedStripAndExpansion() {
  LocalKeyboardView view({},{});
  view.SetBoundsRect({0,0,568,1210});view.Layout(0);
  auto state=view.state_;
  assert(view.finish_buttons_[0]->GetVisible() && view.official_->GetVisible());
  assert(!view.scroll_->GetVisible());
  const auto done=view.finish_buttons_[1]->bounds();
  const auto globe=view.key_buttons_[Index(view,"language")]->bounds();
  const int created=pen::LocalKeyboardButton::created;
  state.preedit=u"n";state.candidates.clear();
  const int before=view.invalidations;view.Update(state);
  assert(view.invalidations>before);view.Layout(0);
  assert(!view.finish_buttons_[0]->GetVisible() && !view.official_->GetVisible());
  assert(view.scroll_->GetVisible() && !view.candidate_expand_->GetVisible());
  state.preedit=u"ni";state.candidates={u"\u4f60"};view.Update(state);view.Layout(0);
  view.Dispatch("candidates-expand");view.Layout(0);
  assert(view.scroll_->GetVisible() && !view.key_buttons_[Index(view,"text:q")]->GetVisible());
  assert(view.key_buttons_[Index(view,"language")]->GetVisible());
  assert(view.finish_buttons_[1]->GetVisible() && view.finish_buttons_[1]->bounds()==done);
  assert(view.key_buttons_[Index(view,"language")]->bounds()==globe);
  const auto hidden_key = view.key_buttons_[Index(view,"text:q")].get();
  const auto hidden_bounds = hidden_key->bounds_calls;
  view.SetBoundsRect({0,0,580,1210}); view.Layout(0);
  assert(hidden_key->bounds_calls == hidden_bounds);
  state.preedit.clear();state.candidates.clear();view.Update(state);view.Layout(0);
  assert(hidden_key->bounds_calls > hidden_bounds);
  view.SetBoundsRect({0,0,568,1210}); view.Layout(0);
  assert(view.finish_buttons_[0]->GetVisible() && view.official_->GetVisible());
  assert(!view.scroll_->GetVisible() && view.key_buttons_[Index(view,"text:q")]->GetVisible());
  assert(pen::LocalKeyboardButton::created==created);
  state.rounded_display=true;view.Update(state);view.Layout(0);
  const auto geometry=pen::LocalKeyboardBounds(568,1210,0,0,false,false,false,true);
  assert(view.preview_->bounds()==pen::Rect(geometry.preview,1));
  std::cout<<"PASS PenChat portrait strip, no-candidate composition, expanded keys and mask transitions\n";
}
void FloatingPreeditAndEmojiPages() {
  std::string dispatched;
  LocalKeyboardView view([&](std::string action){dispatched=std::move(action);},{});
  struct Host { int width,height; bool docked; };
  for (const auto [w,h,docked]:std::array<Host,7>{{
      {960,266,false},{640,260,false},{280,936,false},{568,1210,false},
      {280,936,true},{568,1210,true},{1210,568,true}}}) {
    const bool rounded=w==568 || h==568;
    const auto surface=pen::LocalKeyboardPresentation(w,h,false,docked,rounded);
    view.SetBoundsRect({0,surface.y,surface.width,surface.height});
    auto state=view.state_;
    state.rounded_display=rounded;
    state.phone=docked;
    view.SetDockTop(surface.y);
    state.can_emoji=true;
    state.preedit.clear();
    view.Update(state);view.Layout(0);
    const auto preview=view.preview_->bounds();
    state.preedit=u"ni";
    state.candidates={u"\u4f60"};
    view.Update(state);view.Layout(0);
    assert(view.preview_->bounds()==preview);
    assert(view.preedit_->GetVisible());
    const auto strip=view.scroll_->bounds(),keys=view.keys_->bounds();
    state.status=u"Field limit";view.Update(state);view.Layout(0);
    assert(view.preedit_->GetVisible() && view.preedit_->text==state.status &&
           view.scroll_->GetVisible() && view.scroll_->bounds()==strip && view.keys_->bounds()==keys);
    state.status.clear();view.Update(state);view.Layout(0);
    assert(view.preedit_->text==state.preedit);
    if (docked) {
      assert(!view.preview_->GetVisible() && view.scroll_->bounds().y==1);
      assert(view.preedit_->bounds().y>=0 && view.finish_buttons_[0]->bounds().y>=0);
      const auto legacy=pen::LocalKeyboardBounds(w,h,0,0,true,false,false,rounded,surface.y);
      assert(surface.y==legacy.candidates.y && surface.y>0 && surface.y+surface.height==h);
      auto expected_candidates=pen::Rect(legacy.candidates,1);
      expected_candidates.Offset(0,-surface.y);
      auto expected_preedit=pen::Rect(legacy.preedit);
      expected_preedit.Offset(0,-surface.y);
      assert(view.scroll_->bounds()==expected_candidates);
      assert(view.preedit_->bounds()==expected_preedit);
      if(h>w) {
        assert(view.preedit_->bounds().y==pen::kLocalKeyboardCandidateHeight);
        assert(view.preedit_->height()==pen::kLocalKeyboardPortraitPreeditHeight);
        assert(view.preedit_->bounds().y+view.preedit_->height()<=keys.y);
      }
      size_t i=0;
      for (auto key:legacy.keys) {
        auto bounds=pen::Rect(key,legacy.key_inset);
        bounds.Offset(-legacy.keyboard.x,-legacy.keyboard.y);
        assert(view.key_buttons_[i++]->bounds()==bounds);
      }
      if (w>h) {
        const auto keyboard=view.keys_->bounds();
        assert(keyboard.w==legacy.overlay.width && keyboard.y>0);
        const auto globe=Index(view,"language");
        assert(view.key_buttons_[globe]->bounds().y==view.key_buttons_.back()->bounds().y);
        for (auto* control : {view.finish_buttons_[0].get(),view.official_.get(),
             view.clipboard_.get(),view.finish_buttons_[1].get()}) {
          assert(control->GetVisible() && control->bounds().y+control->height()<=keyboard.y);
        }
        view.official_->pressed.Run();assert(dispatched=="official");
        view.clipboard_->pressed.Run();assert(dispatched=="clipboard");
        view.Dispatch("candidates-expand");view.Layout(0);
        assert(view.scroll_->bounds().y>=keyboard.y && !view.key_buttons_[globe]->GetVisible());
        assert(view.clipboard_->GetVisible() && view.finish_buttons_[1]->GetVisible());
        view.Dispatch("candidates-expand");view.Layout(0);
        assert(view.key_buttons_[globe]->GetVisible() && view.keys_->bounds()==keyboard);
      }
    }
    if (w>h && !docked) assert(view.preedit_->bounds().y>=preview.y &&
                    view.preedit_->bounds().y<preview.y+preview.h);
    view.Dispatch("layout");view.Layout(0);
    assert(view.popup_actions_.size()==4 && view.popup_actions_.back()=="emoji-open");
    view.Dispatch("emoji-open");view.Layout(0);
    assert(!view.popup_->GetVisible() && view.emoji_category_==0);
    assert(view.key_actions_.size()==18 && view.key_actions_.front()=="emoji:0");
    assert(!view.exact_scroll_->GetVisible() && !view.candidate_expand_->GetVisible());
    for (size_t i=0;i<12;++i) {
      const auto* item=static_cast<pen::LocalKeyboardButton*>(view.key_buttons_[i].get());
      const auto bounds=item->bounds();
      assert(item->emoji_font_ && bounds.w>0 && bounds.h>0);
      assert(bounds.y+bounds.h<=view.key_buttons_[Index(view,"emoji-category:0")]->bounds().y);
    }
    const auto footer=view.key_buttons_[Index(view,"emoji-back")]->bounds();
    for (size_t i=12;i<view.key_buttons_.size();++i) {
      const auto bounds=view.key_buttons_[i]->bounds();
      assert(bounds.y==footer.y && bounds.h==footer.h);
      assert(bounds.x+bounds.w<=view.keys_->width() && bounds.y+bounds.h<=view.keys_->height());
      if (docked && h>w) {
        const int bottom=view.keys_->bounds().y+bounds.y+bounds.h;
        assert(bottom<=view.finish_buttons_[1]->bounds().y);
      }
    }
    const int created=pen::LocalKeyboardButton::created;
    view.key_buttons_[Index(view,"emoji-category:3")]->pressed.Run();view.Layout(0);
    assert(view.key_actions_.front()=="emoji:36" && pen::LocalKeyboardButton::created==created);
    assert(view.key_buttons_[Index(view,"emoji-back")]->bounds()==footer);
    auto flag=view.key_buttons_[Index(view,"emoji:42")].get();
    assert(flag->GetText()==pen::KeyboardEmoji(42));
    flag->pressed.Run();
    assert(dispatched=="emoji:42" && view.emoji_category_==3);
    view.SetTouchBlocked(true);
    flag->pressed.Run();
    assert(!view.popup_->GetVisible() && view.emoji_category_==3);
    view.SetTouchBlocked(false);
    view.Dispatch("emoji-category:9");
    assert(view.emoji_category_==3);
    view.Dispatch("emoji-back");view.Layout(0);
    assert(!view.emoji_category_ && view.key_actions_.front()=="text:q");
    assert(view.preview_->bounds()==preview);
    // A normal target update leaves the emoji page active, but a privacy/type
    // change must restore the previous keys and deny stale emoji actions.
    state.layout=2; state.page=1; view.Update(state);view.Layout(0);
    view.Dispatch("layout");view.Dispatch("emoji-open");view.Layout(0);
    assert(view.emoji_category_==0 && view.state_.layout==2 && view.state_.page==1);
    state.text.Update(u"abcd");view.Update(state);
    assert(view.emoji_category_==0);
    view.Dispatch("emoji-back");view.Layout(0);
    assert(!view.emoji_category_ && view.key_actions_.front()=="text:1");
    view.Dispatch("layout");view.Dispatch("emoji-open");
    state.can_emoji=false;
    view.Update(state);view.Layout(0);
    assert(!view.emoji_category_ && view.key_actions_.front()=="text:1");
    dispatched.clear();view.Dispatch("emoji:42");assert(dispatched.empty());
    view.Dispatch("layout");view.Layout(0);
    assert(view.popup_actions_.size()==3);
    view.Dispatch("popup-close");
    state.layout=0;state.page=0;view.Update(state);view.Layout(0);
  }
  std::cout<<"PASS floating preedit and lazily built protected emoji pages\n";
}
void HistoryHasReadableRows() {
  for (const auto& [w,h] : {std::pair{936,280},std::pair{568,1210},std::pair{1210,568},std::pair{280,936}}) {
    LocalKeyboardView view({}, {});
    auto surface=pen::LocalKeyboardPresentation(w,h,false,h>w,h>w);
    view.SetDockTop(surface.y);
    view.SetBounds(0,surface.y,w,h-surface.y);
    auto state=view.state_;state.phone=h>w || pen::LocalKeyboardUsesWideDock(w,h);
    state.preedit=u"ni";state.candidates={u"\u4f60"};view.Update(state);
    for (const auto& entries : {std::deque<std::u16string>{},
                                std::deque<std::u16string>{u"new",u"older"}}) {
      view.ShowClipboard(entries,entries.empty()?8:9,10);
      view.Layout(0);
      auto* panel=view.history_page_.get();
      const auto& list=panel->children().at(0)->children().at(0);
      assert(panel->width()>100 && list->preferred.w==panel->width());
      assert(list->children().size()==std::max(size_t{1},entries.size()));
      for (const auto& row : list->children()) {
        assert(row->preferred.w==panel->width()-8 && row->preferred.h==44);
      }
      view.history_press_ = LocalKeyboardView::HistoryPress{1,10,20,0};
      view.history_scroll_->offset=30;
      auto* same=view.history_scroll_.get();
      view.ShowClipboard(entries,entries.empty()?8:9,10);
      assert(view.history_scroll_.get()==same && same->offset==30);
      assert(!view.popup_->GetVisible() && !view.preview_->GetVisible() && !view.scroll_->GetVisible());
      const bool split=w>h && !pen::LocalKeyboardUsesWideDock(w,h);
      assert(view.keys_->GetVisible()==split);
      assert(view.finish_buttons_[1]->GetVisible()==!split);
      assert(view.clipboard_->GetVisible() && view.official_->GetVisible() && view.finish_buttons_[0]->GetVisible());
      view.CloseClipboard();view.Layout(0);
      assert(!view.history_press_ && !view.history_page_->GetVisible() && view.keys_->GetVisible());
      assert(view.preedit_->GetVisible() && view.state_.preedit==u"ni");
    }
  }
}

void ProtectedPortraitWidth() {
  for(int w:{266,280}) {
    const int h=w==266?960:936;
    pen::test_right_inset=21;
    pen::LocalKeyboardView view({},{});
    const auto surface=pen::LocalKeyboardPresentation(w,h,false,true,false);
    view.SetDockTop(surface.y);view.SetBoundsRect({0,surface.y,w,surface.height});
    auto state=view.state_;state.phone=true;state.preedit=u"ni";state.candidates={u"\u4f60"};
    view.Update(state);view.Layout(0);
    assert(view.keys_->width()==w-21);
    const int key_top=view.keys_->bounds().y;
    view.SetProtectedEdgeReady(true);view.Layout(0);
    assert(view.keys_->width()==w && view.keys_->bounds().y==key_top);
    assert(view.scroll_->bounds().x==1 && view.preedit_->bounds().x==0);
    const auto g=pen::LocalKeyboardBounds(w,h,0,0,true,false,false,false,surface.y,0);
    auto expected=pen::Rect(g.candidates,1);expected.Offset(0,-surface.y);
    assert(view.scroll_->bounds()==expected);
    view.SetProtectedEdgeReady(false);view.Layout(0);
    assert(view.keys_->width()==w-21 && view.keys_->bounds().y==key_top);
  }
  pen::test_right_inset=0;
  std::cout<<"PASS portrait full-width readiness/failure fallback and unchanged key origin\n";
}

int main() {
  VisibleWorkOnly();
  ProtectedPortraitWidth();
  HistoryHasReadableRows();
  ReuseShiftAndCallbacks();
  CandidatesDoNotRebuildOrRestyle();
  TopologyThemeResizeAndPopup();
  ReusedCaptionFits();
  BlockingResetAndLanguageChoices();
  AllLayoutsKeepCurrentSlotActions();
  BusyRefreshesEnabledWithoutRestyling();
  PenChatPortraitSharedStripAndExpansion();
  FloatingPreeditAndEmojiPages();
  assert(pen::LocalKeyboardButton::created == pen::LocalKeyboardButton::destroyed);
}
