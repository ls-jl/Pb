// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// LocalHandoff
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#ifndef PEN_BROWSER_NATIVE_KEYBOARD_H_
#define PEN_BROWSER_NATIVE_KEYBOARD_H_

#include <memory>
#include <optional>
#include <string>
#include <set>
#include "base/files/file_path.h"
#include "base/functional/callback.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/weak_ptr.h"
#include "base/task/sequenced_task_runner.h"
#include "base/threading/sequence_bound.h"
#include "base/time/time.h"
#include "base/timer/timer.h"
#include "content/public/browser/frame_tree_node_id.h"
#include "content/public/browser/global_routing_id.h"
#include "content/public/browser/web_contents_observer.h"
#include "components/viz/common/surfaces/local_surface_id.h"
#include "pen_browser/pen_keyboard_mailbox.h"
#include "pen_browser/pen_keyboard_queue.h"
#include "pen_browser/pen_keyboard_edit.h"
#include "pen_browser/pen_keyboard_edge_contacts.h"
#include "pen_browser/pen_local_keyboard_modes.h"
#include "pen_browser/pen_keyboard_performance.h"
#include "ui/base/ime/input_method_observer.h"
#include "ui/base/clipboard/clipboard_sequence_number_token.h"
#include "ui/events/event_handler.h"
#include "ui/gfx/geometry/point.h"
#include "ui/gfx/range/range.h"
#include "ui/views/widget/widget_observer.h"
#include "pen_browser/input_method/pen_pinyin_engine.h"

namespace ui { class InputMethod; class TextInputClient; }
namespace views { class Textfield; class Widget; }
namespace content { class RenderWidgetHostViewBase; }
namespace pen {
class LocalKeyboardView;
struct LocalKeyboardState;
class NativeKeyboard final : public ui::InputMethodObserver,
                             public ui::EventHandler,
                             public views::WidgetObserver,
                             public content::WebContentsObserver {
 public:
  NativeKeyboard(views::Widget*, views::Textfield*, content::WebContents*,
                 const base::FilePath&, base::RepeatingCallback<void(std::u16string)>);
  ~NativeKeyboard() override;
  void SetWebInputBlocked(bool);
  void RegisterEditor(views::Textfield*, std::string kind,
                      base::RepeatingCallback<void(std::u16string)> confirm);
  void ClearEditor();
  bool IsLocalOpen() const;
  bool IsDockedOpen() const { return phone_ && local_open_; }
  gfx::Rect DockedInputBounds() const;
  void SetProtectedEdgeReady(bool);
  void UpdateDockedInsets(const gfx::Rect& page_bounds);
  void OnViewportPresented(const viz::LocalSurfaceId&,int top_inset);
  void CancelPendingCenter() { center_on_present_=false; }
  void GeometryChanged();
  bool IsSystemOpen() const { return !system_id_.empty(); }
  bool IsAddressEditing() const { return !id_.empty() && address_target_; }
  void SetLocalUi(bool dark, base::RepeatingClosure changed);
  void SetLocalChinesePreference(int layout, base::RepeatingCallback<void(int)> remember);
  void SetLocalLandscape(bool enabled);
  void OnKeyEvent(ui::KeyEvent*) override;
  void OnWidgetBoundsChanged(views::Widget*, const gfx::Rect&) override;
  void OnFocus() override;
  void OnBlur() override;
  void OnCaretBoundsChanged(const ui::TextInputClient*) override;
  void OnTextInputStateChanged(const ui::TextInputClient*) override;
  void OnInputMethodDestroyed(const ui::InputMethod*) override;
  void OnTouchEvent(ui::TouchEvent*) override;
  void OnMouseEvent(ui::MouseEvent*) override;
  void OnFocusChangedInPage(const content::FocusedNodeDetails&) override;
  void DidStartNavigation(content::NavigationHandle*) override;
  void RenderFrameDeleted(content::RenderFrameHost*) override;
  void PrimaryMainFrameRenderProcessGone(base::TerminationStatus) override;
 private:
  void Activate(gfx::Point point, base::TimeTicks event_time);
  void CompleteTap(base::TimeTicks release);
  void CancelTap();
  void RetireTapFrame(content::FrameTreeNodeId);
  void TryOpen();
  void SchedulePhoneFocusCheck();
  void CheckPhoneFocus();
  bool CurrentTarget() const;
  bool ReadText(std::u16string*) const;
  bool CanInsertLocalWhole(size_t units) const;
  void OpenSystem();
  void EndSystem(const char* status, const char* detail, bool resume_local);
  void SuspendLocal();
  void ResumeLocal();
  bool LocalSnapshotCurrent() const;
  void OnOpened(std::string id, bool successful);
  void Poll();
  void OnReply(std::string id, KeyboardMailbox::Reply);
  void ApplyNext();
  void Verify();
  void Finish(const char* status, const char* detail);
  void OpenLocal(bool latin, bool numeric,bool replacing);
  void CloseLocal(const char* status, const char* detail);
  void RefreshLocal();
  void ReportLocalPerformance();
  void ScheduleLocalRefresh(bool read_text = true);
  void FlushLocalRefresh();
  void PollLocal();
  void RefreshLocalState(bool read_text);
  bool RefreshLocalPrivacy();
  void LocalAction(std::string action);
  void LocalSelect(gfx::Range selection);
  void UpdateLocalComposition();
  void QueryLocal();
  void RunLocalQuery();
  void LocalQueryReady(uint64_t job, std::string request, uint64_t revision,
                       PinyinEngine::Result result);
  void InsertLocal(std::u16string text);
  void CommitLocalCandidate(size_t index);
  void LocalKey(int key, int flags = 0);
  void DoneLocal();
  void AcceptLocalDefault();
  void DeleteLocalEmoji();
  void DeleteWebEmoji();
  bool ConsumeLocalDefault(uint64_t revision);
  void SwitchLocalLayout(int layout, bool globe);
  void RememberLocalChinese();
  void LayoutLocal();
  void AnimateLocalIn();
  void ProbeLocalClipboard(bool force);
  void ReadLocalClipboard(bool show_history);
  bool PasteLocalText(std::u16string text);
  bool WriteLocalClipboard(const std::u16string& text);
  void ApplyPhoneInsets(bool visible);
  raw_ptr<views::Widget> widget_;
  raw_ptr<views::Textfield> address_;
  raw_ptr<ui::InputMethod> input_method_ = nullptr;
  base::WeakPtr<ui::TextInputClient> target_;
  content::GlobalRenderFrameHostId frame_;
  std::shared_ptr<KeyboardMailbox> mailbox_;
  scoped_refptr<base::SequencedTaskRunner> io_;
  base::RepeatingCallback<void(std::u16string)> address_confirm_;
  base::WeakPtr<ui::TextInputClient> editor_;
  std::string editor_kind_;
  base::RepeatingCallback<void(std::u16string)> editor_confirm_;
  std::string session_;
  std::string id_;
  // The local session survives a one-shot official keyboard request. Mailbox
  // callbacks must use this separate UUID, never the retained local id_.
  std::string system_id_;
  KeyboardQueue queue_;
  std::optional<KeyboardQueue::Edit> applying_;
  std::u16string expected_;
  base::TimeTicks activated_;
  int64_t activation_release_us_ = 0;
  int evidence_retries_ = 0;
  int64_t activation_event_time_us_ = 0;
  base::TimeTicks expires_;
  base::TimeTicks verify_deadline_;
  base::TimeTicks verified_since_;
  uint64_t activation_ = 0;
  uint64_t consumed_activation_ = 0;
  bool address_target_ = false;
  bool editor_target_ = false;
  bool poll_inflight_ = false;
  bool opening_ = false;
  bool web_input_blocked_ = false;
  bool rejected_session_logged_ = false;
  int web_node_id_ = 0;
  bool limited_ = false;
  int applying_maximum_ = -1;
  KeyboardTextProjector projector_;
  gfx::Point activation_point_;
  bool activation_pending_ = false;
  std::set<int> activation_contacts_;
  KeyboardEdgeContacts edge_contacts_;
  std::set<int> menu_contacts_;
  bool menu_mouse_contact_ = false;
  std::set<content::FrameTreeNodeId> retired_tap_frames_;
  base::OneShotTimer activation_timer_;
  base::RepeatingTimer poll_timer_;
  base::RepeatingTimer verify_timer_;
  raw_ptr<LocalKeyboardView> local_view_ = nullptr;
  bool local_open_ = false;
  bool phone_ = false;
  bool key_contact_phone_ = false;
  bool center_on_present_ = false;
  viz::LocalSurfaceId phone_inset_surface_;
  base::WeakPtr<content::RenderWidgetHostViewBase> phone_inset_view_;
  int phone_bottom_inset_ = 0;
  uint64_t clipboard_read_epoch_ = 0;
  uint64_t clipboard_page_epoch_ = 0;
  bool clipboard_page_open_ = false;
  std::optional<ui::ClipboardSequenceNumberToken> clipboard_formats_sequence_;
  uint64_t local_default_revision_ = 0;
  gfx::Range local_default_selection_ = gfx::Range::InvalidRange();
  bool clipboard_has_text_ = false;
  base::OneShotTimer phone_focus_timer_;
  struct LocalHandoff {
    std::u16string text;
    gfx::Range selection;
    gfx::Range composition = gfx::Range::InvalidRange();
    int input_type = 0;
    int input_flags = 0;
  };
  std::optional<LocalHandoff> local_handoff_;
  std::u16string system_text_;
  bool system_clearing_composition_ = false;
  bool local_composing_ = false;
  bool local_dark_ = false;
  bool local_landscape_in_portrait_ = false;
  bool local_password_ = false;
  bool local_learning_ = false;
  LocalKeyboardModes local_modes_;
  base::RepeatingCallback<void(int)> local_remember_chinese_;
  bool local_query_busy_ = false;
  bool local_query_pending_ = false;
  bool local_refreshing_ = false;
  bool local_text_dirty_ = true;
  bool local_candidates_dirty_ = true;
  std::shared_ptr<LocalKeyboardState> local_state_;
  base::TimeTicks local_text_read_at_;
  int local_recheck_ms_ = 500;
  int local_layout_ = 0;
  int local_page_ = 0;
  uint64_t local_revision_ = 0;
  uint64_t local_query_job_ = 0;
  std::string local_preedit_;
  std::string local_fixed_;
  KeyboardTextSnapshot local_text_;
  std::u16string local_status_;
  PinyinEngine::Result local_candidates_;
  std::vector<PinyinEngine::Candidate> local_learned_;
  base::RepeatingClosure local_changed_;
  scoped_refptr<base::SequencedTaskRunner> pinyin_runner_;
  base::SequenceBound<PinyinEngine> pinyin_;
  base::RepeatingTimer local_timer_;
  base::OneShotTimer local_refresh_timer_;
  base::OneShotTimer local_query_timer_;
  std::unique_ptr<KeyboardPerformance> performance_;
  uint64_t performance_report_at_ = 0,query_started_us_ = 0;
  base::WeakPtrFactory<NativeKeyboard> weak_factory_{this};
};
}  // namespace pen
#endif
