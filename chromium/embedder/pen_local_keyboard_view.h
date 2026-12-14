// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// LocalKeyboardState
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#ifndef PEN_BROWSER_LOCAL_KEYBOARD_VIEW_H_
#define PEN_BROWSER_LOCAL_KEYBOARD_VIEW_H_

#include <cstdint>
#include <deque>
#include <optional>
#include <set>
#include <string>
#include <vector>

#include "base/functional/callback.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/weak_ptr.h"
#include "pen_browser/pen_keyboard_edit.h"
#include "pen_browser/pen_local_keyboard_layout.h"
#include "pen_browser/pen_keyboard_performance.h"
#include "ui/gfx/geometry/rect.h"
#include "ui/gfx/range/range.h"
#include "ui/views/view.h"

namespace views {
class Label;
class MdTextButton;
class ScrollView;
}

namespace pen {
struct LocalKeyboardState {
  bool dark = false;
  bool rounded_display = false;
  bool phone = false;  // In-place editing above the docked legacy keys.
  bool tall_display_ui = false;
  bool english_ui = false;
  uint64_t revision = 0;
  int layout = 0;  // zh26=0, en=1, zh9=2.
  int page = 0;    // letters=0, numbers=1, symbols=2.
  bool shift = false;
  bool shift_locked = false;
  bool parked_composition = false;
  bool password = false;
  bool can_emoji = false;
  bool busy = false;
  bool can_paste = false, can_undo = false;
  KeyboardTextSnapshot text;
  std::u16string preedit, fixed, status;
  gfx::Range selection;
  std::vector<std::u16string> candidates;
  std::vector<bool> corrected;
  std::vector<std::u16string> exact;  // Nine-key phonetic filters, in engine order.

  bool operator==(const LocalKeyboardState&) const = default;
};

class LocalKeyboardPreview;
class LocalKeyboardCandidates;

// The host sizes this last sibling to its full parent and controls visibility.
// No focus, IME, clipboard, composition, or host-lifecycle ownership lives here.
class LocalKeyboardView final : public views::View {
  METADATA_HEADER(LocalKeyboardView, views::View)

 public:
  LocalKeyboardView(base::RepeatingCallback<void(std::string)> action,
                    base::RepeatingCallback<void(gfx::Range)> select);
  ~LocalKeyboardView() override;
  void Update(const LocalKeyboardState& state);
  void SetDockTop(int top);
  void SetPerformance(KeyboardPerformance*);
  void ResetTransientUi();
  void ShowClipboard(const std::deque<std::u16string>& entries,uint64_t revision,uint64_t epoch=0);
  void CloseClipboard();
  void CancelHeldKeys();
  void SetTouchBlocked(bool blocked);
  void SetProtectedEdgeReady(bool ready);
  bool ProtectedEdgeReady() const { return protected_edge_ready_; }
  void SetEdgeTapOnly(bool enabled) { edge_tap_only_=enabled; }
  bool HandleTouch(ui::TouchEvent* event);

 protected:
  void Layout(PassKey) override;
  void AddedToWidget() override;
  bool OnMousePressed(const ui::MouseEvent&) override;
  void OnGestureEvent(ui::GestureEvent*) override;

 private:
  views::MdTextButton* AddAction(views::View* parent, std::string action,
                                std::u16string label);
  void Dispatch(std::string action);
  void DispatchKey(size_t index);
  void UpdateKeys();
  struct LayoutInputs {
    int width, height, dock_top, right_inset, layout, page;
    bool rounded, phone, password, composing, expandable, expanded, emoji, clipboard;
    bool operator==(const LayoutInputs&) const = default;
  };
  LayoutInputs GetLayoutInputs() const;
  void UpdateVisibleContent(bool preview, bool hints);
  void UpdateEnabledActions();
  void Select(gfx::Range selection);
  void SelectCandidate(uint64_t revision, size_t index);
  void SelectExact(uint64_t revision, size_t index);
  void StyleAction(views::MdTextButton* button, const std::string& action);
  void ShowPopup(LocalKeyboardPopup popup);
  void SetEmojiPage(std::optional<size_t> category);
  void RaiseLayer();

  LocalKeyboardState state_;
  std::optional<LayoutInputs> layout_inputs_;
  gfx::Rect preedit_bounds_, status_bounds_;
  bool floating_preedit_ = false;
  raw_ptr<KeyboardPerformance> performance_ = nullptr;
  int dock_top_ = 0;
  bool protected_edge_ready_ = false,edge_tap_only_ = false;
  base::RepeatingCallback<void(std::string)> action_;
  base::RepeatingCallback<void(gfx::Range)> select_;
  raw_ptr<LocalKeyboardPreview> preview_ = nullptr;
  raw_ptr<views::Label> preedit_ = nullptr, status_ = nullptr;
  raw_ptr<views::ScrollView> scroll_ = nullptr;
  raw_ptr<views::ScrollView> exact_scroll_ = nullptr;
  raw_ptr<LocalKeyboardCandidates> candidates_ = nullptr;
  raw_ptr<LocalKeyboardCandidates> exact_ = nullptr;
  raw_ptr<views::View> keys_ = nullptr;
  raw_ptr<views::MdTextButton> official_ = nullptr, clipboard_ = nullptr;
  raw_ptr<views::MdTextButton> candidate_expand_ = nullptr;
  raw_ptr<views::View> popup_ = nullptr, popup_panel_ = nullptr;
  LocalKeyboardPopup popup_kind_ = LocalKeyboardPopup::kNone;
  std::vector<raw_ptr<views::MdTextButton>> popup_buttons_;
  std::vector<std::string> popup_actions_;
  bool candidates_expanded_ = false;
  bool clipboard_open_ = false;
  raw_ptr<views::View> history_page_ = nullptr;
  std::optional<uint64_t> history_revision_;
  uint64_t history_epoch_ = 0;
  std::vector<raw_ptr<views::MdTextButton>> history_buttons_;
  std::vector<std::string> history_actions_;
  raw_ptr<views::ScrollView> history_scroll_ = nullptr;
  struct HistoryPress {
    int id, x, y, offset;
    bool dragging = false;
  };
  std::optional<HistoryPress> history_press_;
  std::optional<size_t> emoji_category_;
  bool touch_blocked_ = false;
  std::set<int> key_touch_contacts_;
  base::WeakPtr<views::View> key_touch_target_;
  std::vector<raw_ptr<views::MdTextButton>> key_buttons_;
  std::vector<std::string> key_actions_;
  LocalKeyboardRows key_rows_;
  bool key_bounds_dirty_ = true;
  std::vector<raw_ptr<views::MdTextButton>> finish_buttons_;
  base::WeakPtrFactory<LocalKeyboardView> weak_factory_{this};
};

}  // namespace pen
#endif  // PEN_BROWSER_LOCAL_KEYBOARD_VIEW_H_
