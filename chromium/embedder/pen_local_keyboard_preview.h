// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_LOCAL_KEYBOARD_PREVIEW_H_
#define PEN_BROWSER_LOCAL_KEYBOARD_PREVIEW_H_

#include <array>
#include <memory>
#include <optional>
#include <string>
#include "pen_browser/pen_keyboard_performance.h"
#include "base/functional/callback.h"
#include "base/memory/weak_ptr.h"
#include "base/memory/raw_ptr.h"
#include "base/timer/timer.h"
#include "ui/gfx/range/range.h"
#include "ui/gfx/selection_model.h"
#include "ui/gfx/geometry/vector2d.h"
#include "ui/views/view.h"

namespace gfx { class RenderText; }
namespace pen {
struct LocalKeyboardState;
class LocalKeyboardMagnifier;
class LocalKeyboardEditMenu;
class LocalKeyboardHandle;

// An unfocused mirror of the actual TextInputClient, never a second editor.
class LocalKeyboardPreview final : public views::View {
  METADATA_HEADER(LocalKeyboardPreview, views::View)
 public:
  LocalKeyboardPreview(base::RepeatingCallback<void(gfx::Range)> select,
                       base::RepeatingCallback<void(std::string)> action);
  ~LocalKeyboardPreview() override;
  void Update(const LocalKeyboardState& state);
  void SetPerformance(KeyboardPerformance* value) { performance_=value; }
  void CancelInteraction();
  void SetInteractionBlocked(bool blocked);
  std::unique_ptr<views::View> CreateMagnifier();
  std::unique_ptr<views::View> CreateEditMenu();
  std::unique_ptr<views::View> CreateHandle(bool end);

 protected:
  void OnPaint(gfx::Canvas*) override;
  void OnBoundsChanged(const gfx::Rect&) override;
  void VisibilityChanged(views::View*, bool visible) override;
  bool OnMousePressed(const ui::MouseEvent&) override;
  bool OnMouseDragged(const ui::MouseEvent&) override;
  void OnMouseReleased(const ui::MouseEvent&) override;
  void OnMouseCaptureLost() override;
  void OnGestureEvent(ui::GestureEvent*) override;

 private:
  friend class LocalKeyboardEditMenu;
  friend class LocalKeyboardHandle;
  enum class Drag { kNone, kPending, kCaret, kStart, kEnd, kMenu, kCancelled, kScroll, kHoldSelection };
  void Begin(gfx::Point point);
  void Move(gfx::Point point);
  void End(gfx::Point point, int taps);
  void Hold();
  void Point(gfx::Point point);
  void Word(gfx::Point point);
  void Select(gfx::Range range, gfx::LogicalCursorDirection affinity = gfx::CURSOR_FORWARD);
  void ReconcileSelection();
  void UpdateDisplayRect();
  void SyncMagnifier();
  void SelectionTimeout();
  void Scroll(gfx::Point point);
  void UpdateBlink();
  void Blink();
  gfx::Rect Caret(size_t index);
  bool VisibleHandle(size_t index);
  gfx::Point Handle(size_t index);
  int GripDiameter(size_t index);
  bool StartGrip(size_t index);
  bool InSelection(gfx::Point point);
  void DrawHandle(gfx::Canvas*, size_t index);
  void DrawMagnifier(gfx::Canvas*);
  void DrawMenu(gfx::Canvas*);
  void SyncMenu();
  void SyncHandles();
  gfx::Rect MenuBounds() const;
  gfx::Rect MenuItem(int index) const;
  int MenuHit(gfx::Point point) const;
  bool MenuEnabled(int index) const;

  base::RepeatingCallback<void(gfx::Range)> select_;
  base::RepeatingCallback<void(std::string)> action_;
  std::unique_ptr<gfx::RenderText> text_;
  uint64_t text_revision_ = 0;
  raw_ptr<KeyboardPerformance> performance_ = nullptr;
  Drag drag_ = Drag::kNone;
  gfx::Point down_, point_, menu_anchor_;
  gfx::Vector2d scroll_origin_;
  gfx::Vector2d handle_to_text_{0,-8};
  std::optional<gfx::Range> pending_selection_;
  gfx::Range native_selection_ = gfx::Range::InvalidRange();
  base::WeakPtr<LocalKeyboardMagnifier> magnifier_view_;
  base::WeakPtr<LocalKeyboardEditMenu> edit_menu_;
  std::array<base::WeakPtr<LocalKeyboardHandle>,2> handle_views_;
  size_t anchor_ = 0;
  int pressed_menu_ = -1;
  bool dark_ = false, english_ = false, password_ = false;
  bool rounded_ = false;
  bool vertical_menu_ = false;
  bool styled_ = false;
  bool busy_ = false, blocked_ = false, caret_visible_ = true, selecting_ = false;
  bool handles_ = false, menu_ = false, magnifier_ = false;
  bool caret_dragged_ = false;
  bool can_paste_ = false, can_undo_ = false;
  bool tap_ready_ = false, trace_ = false;
  base::OneShotTimer hold_timer_;
  base::OneShotTimer selection_timer_;
  base::RepeatingTimer blink_timer_;
  base::WeakPtrFactory<LocalKeyboardPreview> weak_factory_{this};
};
}  // namespace pen
#endif
