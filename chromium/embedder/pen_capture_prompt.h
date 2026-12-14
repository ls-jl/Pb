// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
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
