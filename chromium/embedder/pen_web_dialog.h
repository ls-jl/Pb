// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_WEB_DIALOG_H_
#define PEN_BROWSER_WEB_DIALOG_H_
#include <set>
#include "base/memory/raw_ptr.h"
#include "base/memory/weak_ptr.h"
#include "content/public/browser/global_routing_id.h"
#include "content/public/browser/javascript_dialog_manager.h"
#include "content/public/browser/web_contents_observer.h"
#include "ui/views/view.h"
namespace views { class Label; class Textfield; class ScrollView; class MdTextButton; }
namespace ui { class KeyEvent; }
namespace pen {
class Window;
class WebDialogView final : public views::View,
                            public content::JavaScriptDialogManager,
                            public content::WebContentsObserver {
  METADATA_HEADER(WebDialogView,views::View)
 public:
  explicit WebDialogView(Window*);
  ~WebDialogView() override;
  void SetContents(content::WebContents*);
  bool ShowNative(const std::u16string& title,const std::u16string& message,base::OnceCallback<void(bool)>);
  void DismissNative();
  void HandleKey(ui::KeyEvent*);
  void RunJavaScriptDialog(content::WebContents*,content::RenderFrameHost*,content::JavaScriptDialogType,
      const std::u16string&,const std::u16string&,DialogClosedCallback,bool*) override;
  void RunBeforeUnloadDialog(content::WebContents*,content::RenderFrameHost*,bool,DialogClosedCallback) override;
  bool HandleJavaScriptDialog(content::WebContents*,bool,const std::u16string*) override;
  void CancelDialogs(content::WebContents*,bool) override;
  void DidStartNavigation(content::NavigationHandle*) override;
  void DidFinishNavigation(content::NavigationHandle*) override;
  void RenderFrameDeleted(content::RenderFrameHost*) override;
  void WebContentsDestroyed() override;
  void Layout(PassKey) override;
 protected:
  bool OnMousePressed(const ui::MouseEvent&) override;
  void OnGestureEvent(ui::GestureEvent*) override;
 private:
  void Show(content::RenderFrameHost*,content::JavaScriptDialogType,const std::u16string&,
      const std::u16string&,DialogClosedCallback,bool before_unload=false,bool native=false);
  bool Complete(uint64_t,bool);
  void CloseSurface();
  base::WeakPtr<Window> window_;
  content::GlobalRenderFrameHostId frame_;
  DialogClosedCallback callback_;
  uint64_t serial_=0;
  bool prompt_kind_=false,before_unload_=false,layout_logged_=false;
  bool transitioning_=false;
  bool native_=false;
  std::set<int64_t> pending_navigation_;
  raw_ptr<views::View> card_=nullptr;
  raw_ptr<views::Label> title_=nullptr,origin_=nullptr,message_=nullptr;
  raw_ptr<views::ScrollView> scroll_=nullptr;
  raw_ptr<views::Textfield> prompt_=nullptr;
  raw_ptr<views::MdTextButton> accept_=nullptr,cancel_=nullptr;
  base::WeakPtrFactory<WebDialogView> weak_factory_{this};
};
}  // namespace pen
#endif
