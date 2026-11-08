// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_CAPTURE_PROMPT_H_
#define PEN_BROWSER_CAPTURE_PROMPT_H_

#include "base/functional/callback.h"
#include "base/memory/raw_ptr.h"
#include "base/memory/weak_ptr.h"
#include "base/timer/timer.h"
#include "content/public/browser/weak_document_ptr.h"
#include "content/public/browser/web_contents_observer.h"
#include "ui/views/view.h"

namespace views { class Label; class ScrollView; class MdTextButton; }
namespace ui { class KeyEvent; }
namespace pen {
class Window;
// Separate from JavaScriptDialogManager: webpage dialog handlers cannot accept
// a native capture permission, including during a nested JS dialog callback.
class CapturePrompt final : public views::View,
                            public content::WebContentsObserver {
  METADATA_HEADER(CapturePrompt, views::View)
 public:
  explicit CapturePrompt(Window*);
  ~CapturePrompt() override;
  void SetContents(content::WebContents*);
  void Show(content::RenderFrameHost*, bool audio, bool video,
      base::OnceCallback<void(bool)>);
  void Cancel();
  void HandleKey(ui::KeyEvent*);
  void DidStartNavigation(content::NavigationHandle*) override;
  void RenderFrameDeleted(content::RenderFrameHost*) override;
  void OnVisibilityChanged(content::Visibility) override;
  void WebContentsDestroyed() override;
  void Layout(PassKey) override;
 protected:
  bool OnMousePressed(const ui::MouseEvent&) override;
  void OnGestureEvent(ui::GestureEvent*) override;
 private:
  void Complete(uint64_t, bool);
  void Deny(uint64_t);
  void CloseSurface();
  base::WeakPtr<Window> window_;
  content::WeakDocumentPtr document_;
  base::OnceCallback<void(bool)> callback_;
  uint64_t serial_ = 0;
  unsigned requested_mask_ = 0;
  bool transitioning_ = false;
  bool layout_logged_ = false;
  base::OneShotTimer timeout_;
  raw_ptr<views::View> card_ = nullptr;
  raw_ptr<views::Label> title_ = nullptr, origin_ = nullptr, message_ = nullptr;
  raw_ptr<views::ScrollView> scroll_ = nullptr;
  raw_ptr<views::MdTextButton> accept_ = nullptr, cancel_ = nullptr;
  base::WeakPtrFactory<CapturePrompt> weak_factory_{this};
};
}  // namespace pen
#endif
