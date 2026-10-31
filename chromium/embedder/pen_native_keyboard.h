// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license that can be
// found in the LICENSE file.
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
#include "base/time/time.h"
#include "base/timer/timer.h"
#include "content/public/browser/global_routing_id.h"
#include "content/public/browser/web_contents_observer.h"
#include "pen_browser/pen_keyboard_mailbox.h"
#include "pen_browser/pen_keyboard_queue.h"
#include "pen_browser/pen_keyboard_edit.h"
#include "ui/base/ime/input_method_observer.h"
#include "ui/events/event_handler.h"
#include "ui/gfx/geometry/point.h"

namespace ui { class InputMethod; class TextInputClient; }
namespace views { class Textfield; class Widget; }
namespace pen {
class NativeKeyboard final : public ui::InputMethodObserver,
                             public ui::EventHandler,
                             public content::WebContentsObserver {
 public:
  NativeKeyboard(views::Widget*, views::Textfield*, content::WebContents*,
                 const base::FilePath&, base::RepeatingCallback<void(std::u16string)>);
  ~NativeKeyboard() override;
  void SetWebInputBlocked(bool);
  void RegisterEditor(views::Textfield*, std::string kind,
                      base::RepeatingCallback<void(std::u16string)> confirm);
  void ClearEditor();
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
  void Activate(gfx::Point point);
  void CompleteTap();
  void CancelTap();
  void TryOpen();
  bool CurrentTarget() const;
  bool ReadText(std::u16string*) const;
  void OnOpened(std::string id, bool successful);
  void Poll();
  void OnReply(std::string id, KeyboardMailbox::Reply);
  void ApplyNext();
  void Verify();
  void Finish(const char* status, const char* detail);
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
  KeyboardQueue queue_;
  std::optional<KeyboardQueue::Edit> applying_;
  std::u16string expected_;
  base::TimeTicks activated_;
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
  base::OneShotTimer activation_timer_;
  base::RepeatingTimer poll_timer_;
  base::RepeatingTimer verify_timer_;
  base::WeakPtrFactory<NativeKeyboard> weak_factory_{this};
};
}  // namespace pen
#endif
