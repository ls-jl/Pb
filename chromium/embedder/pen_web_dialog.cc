// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
// 仅限下列位置的 Pb 原创增量，原 BSD 声明及上游代码许可不变。
// Only original Pb changes at the following locations; upstream BSD terms remain unchanged:
// WebDialogView::Complete, WebDialogView::CloseSurface
// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#include "pen_browser/pen_web_dialog.h"
#include "pen_browser/pen_web_dialog_state.h"
#include "pen_browser/pen_capture_prompt.h"
#include "pen_browser/pen_window.h"
#include "pen_browser/pen_native_keyboard.h"
#include "pen_browser/pen_chrome_controls.h"
#include "pen_browser/pen_local_keyboard_theme.h"
#include "base/command_line.h"
#include "base/functional/bind.h"
#include "base/logging.h"
#include "base/strings/utf_string_conversions.h"
#include "content/public/browser/navigation_handle.h"
#include "content/public/browser/render_frame_host.h"
#include "ui/base/metadata/metadata_impl_macros.h"
#include "ui/compositor/layer.h"
#include "ui/events/event.h"
#include "ui/views/background.h"
#include "ui/views/border.h"
#include "ui/views/controls/button/md_text_button.h"
#include "ui/views/controls/label.h"
#include "ui/views/controls/scroll_view.h"
#include "ui/views/controls/textfield/textfield.h"
#include "ui/views/controls/webview/webview.h"
#include "ui/views/focus/focus_manager.h"
#include "ui/views/widget/widget.h"
#include <vector>

namespace pen {
namespace {
gfx::Rect Rect(UiRect r){return {r.x,r.y,r.width,r.height};}
}
WebDialogView::WebDialogView(Window* window):window_(window->weak_factory_.GetWeakPtr()) {
  SetPaintToLayer();layer()->SetFillsBoundsOpaquely(true);
  SetVisible(false);
}
WebDialogView::~WebDialogView(){SetContents(nullptr);}
void WebDialogView::SetContents(content::WebContents* contents) {
  auto weak=weak_factory_.GetWeakPtr();transitioning_=true;
  if(callback_)Complete(serial_,false);
  if(!weak)return;
  Observe(contents);
  pending_navigation_.clear();
  transitioning_=false;
}
void WebDialogView::RunJavaScriptDialog(content::WebContents* source,content::RenderFrameHost* frame,
    content::JavaScriptDialogType type,const std::u16string& message,const std::u16string& initial,
    DialogClosedCallback callback,bool* suppressed) {
  *suppressed=transitioning_||!pending_navigation_.empty()||!window_||window_->closing_||window_->exiting_||window_->pending_restart_||window_->capture_prompt_->GetVisible()||callback_||source!=web_contents()||
      window_->root_->width()<200||window_->root_->height()<180||initial.size()>32768;
  if(*suppressed)return;
  Show(frame,type,message,initial,std::move(callback));
}
void WebDialogView::RunBeforeUnloadDialog(content::WebContents* source,content::RenderFrameHost* frame,
    bool,DialogClosedCallback callback) {
  if(!window_||window_->closing_||window_->exiting_){std::move(callback).Run(true,{});return;}
  if(callback_||window_->capture_prompt_->GetVisible()||source!=web_contents()){std::move(callback).Run(false,{});return;}
  Show(frame,content::JAVASCRIPT_DIALOG_TYPE_CONFIRM,window_->Text("dialog_unsaved"),{},std::move(callback),true);
}
bool WebDialogView::ShowNative(const std::u16string& title,const std::u16string& message,base::OnceCallback<void(bool)> done) {
  if(!window_ || window_->closing_ || window_->exiting_ || callback_ || transitioning_ ||
      window_->capture_prompt_->GetVisible() || !web_contents() || !window_->widget_->IsActive()) {
    std::move(done).Run(false);return false;
  }
  auto* owner=window_->DisplayedContents();
  if(!owner){std::move(done).Run(false);return false;}
  Observe(owner);pending_navigation_.clear();
  Show(owner->GetPrimaryMainFrame(),content::JAVASCRIPT_DIALOG_TYPE_CONFIRM,message,{},
       base::BindOnce([](base::OnceCallback<void(bool)> done,bool accept,const std::u16string&){std::move(done).Run(accept);},std::move(done)),false,true);
  if(title_)title_->SetText(title);
  if(origin_)origin_->SetText(u"Pb");
  return true;
}
void WebDialogView::DismissNative(){if(native_ && callback_)Complete(serial_,false);}
void WebDialogView::Show(content::RenderFrameHost* frame,content::JavaScriptDialogType type,
    const std::u16string& message,const std::u16string& initial,DialogClosedCallback callback,bool before,bool native) {
  auto window=window_;
  if(!native)window->ClosePanel();
  native_=native;window->toolbar_timer_.Stop();
  before_unload_=before;prompt_kind_=type==content::JAVASCRIPT_DIALOG_TYPE_PROMPT;
  frame_=frame->GetGlobalId();callback_=std::move(callback);++serial_;layout_logged_=false;
  const auto serial=serial_;
  bool dark=window->dark_;
  // Chrome palette and Pen UI scale, like the internal confirm page: a card
  // on the page color, bold title, muted origin, main button and a quiet
  // cancel. Geometry: WebDialogBounds at the same scale (Layout).
  const double scale=UiScale(window->navigation_height_,window->root_->width(),window->root_->height());
  const auto palette=ChromePalette(dark);
  const SkColor background=palette.page,foreground=palette.text;
  SetBackground(views::CreateSolidBackground(background));
  card_=AddChildView(std::make_unique<views::View>());
  card_->SetBackground(views::CreateRoundedRectBackground(palette.card,UiDp(20,scale)));
  card_->SetBorder(views::CreateRoundedRectBorder(1,UiDp(20,scale),ChromeOutlineColor(dark)));
  const char* key=before?"dialog_leave":prompt_kind_?"dialog_prompt":type==content::JAVASCRIPT_DIALOG_TYPE_ALERT?"dialog_alert":"dialog_confirm";
  title_=AddChildView(std::make_unique<views::Label>(window->Text(key)));
  title_->SetEnabledColor(foreground);title_->SetHorizontalAlignment(gfx::ALIGN_LEFT);
  title_->SetFontList(ChromeFont(scale,16,true));
  auto origin=frame->GetLastCommittedOrigin();
  origin_=AddChildView(std::make_unique<views::Label>(origin.opaque()?window->Text("dialog_local"):base::UTF8ToUTF16(origin.Serialize())));
  origin_->SetEnabledColor(palette.muted);origin_->SetHorizontalAlignment(gfx::ALIGN_LEFT);origin_->SetElideBehavior(gfx::ELIDE_MIDDLE);
  origin_->SetFontList(ChromeFont(scale,13));
  scroll_=AddChildView(std::make_unique<views::ScrollView>(views::ScrollView::ScrollWithLayers::kEnabled));
  scroll_->SetBackgroundColor(palette.card);
  scroll_->SetHorizontalScrollBarMode(views::ScrollView::ScrollBarMode::kDisabled);
  scroll_->SetVerticalScrollBarMode(views::ScrollView::ScrollBarMode::kHiddenButEnabled);
  auto label=std::make_unique<views::Label>(WebDialogMessage(message));message_=label.get();
  label->SetEnabledColor(foreground);label->SetFontList(ChromeFont(scale,16));label->SetMultiLine(true);label->SetAllowCharacterBreak(true);label->SetHorizontalAlignment(gfx::ALIGN_LEFT);
  scroll_->SetContents(std::move(label));
  if(prompt_kind_) {
    prompt_=AddChildView(std::make_unique<views::Textfield>());prompt_->SetText(initial);
    StyleChromeTextfield(prompt_,dark);
    StyleChromeEditor(prompt_,dark,scale);
    prompt_->SetAccessibleName(window->Text("dialog_prompt"));
    if(window->keyboard_)window->keyboard_->RegisterEditor(prompt_,"web_prompt",base::BindRepeating(
        [](base::WeakPtr<WebDialogView> view,uint64_t id,std::u16string){
          if(view&&view->serial_==id&&view->prompt_)view->prompt_->RequestFocus();
        },weak_factory_.GetWeakPtr(),serial));
  }
  accept_=AddChildView(std::make_unique<views::MdTextButton>(base::BindRepeating(
      [](base::WeakPtr<WebDialogView> view,uint64_t id){if(view)view->Complete(id,true);},weak_factory_.GetWeakPtr(),serial),window->Text("confirm")));
  if(type!=content::JAVASCRIPT_DIALOG_TYPE_ALERT)cancel_=AddChildView(std::make_unique<views::MdTextButton>(base::BindRepeating(
      [](base::WeakPtr<WebDialogView> view,uint64_t id){if(view)view->Complete(id,false);},weak_factory_.GetWeakPtr(),serial),window->Text("cancel")));
  StyleChromeAction(accept_);
  if(cancel_)StyleChromeAction(cancel_);
  // Leaving a page with unsaved input is the destructive choice.
  StyleChromeButton(accept_,dark,scale,before?ChromeButtonRole::kDanger:ChromeButtonRole::kPrimary);
  if(cancel_)StyleChromeButton(cancel_,dark,scale,ChromeButtonRole::kQuiet);
  for(views::MdTextButton* button:{accept_.get(),cancel_.get()})
    if(button)button->SetMinSize(gfx::Size());
  if(window->keyboard_)window->keyboard_->SetWebInputBlocked(true);
  SetVisible(true);
  window->UpdateToolbar();
  window->root_->InvalidateLayout();window->widget_->LayoutRootViewIfNecessary();
  (prompt_?static_cast<views::View*>(prompt_.get()):accept_.get())->RequestFocus();
  LOG(INFO)<<"Pen web dialog open id="<<serial_<<" type="<<static_cast<int>(type)<<" before_unload="<<before;
}
void WebDialogView::Layout(PassKey) {
  LayoutSuperclass<views::View>(this);
  if(!callback_)return;
  const double scale=window_?UiScale(window_->navigation_height_,window_->root_->width(),window_->root_->height()):1;
  auto g=WebDialogBounds(width(),height(),prompt_kind_,cancel_!=nullptr,scale);
  card_->SetBoundsRect(Rect(g.card));title_->SetBoundsRect(Rect(g.title));origin_->SetBoundsRect(Rect(g.origin));
  scroll_->SetBoundsRect(Rect(g.message));message_->SizeToFit(g.message.width);
  if(prompt_)prompt_->SetBoundsRect(Rect(g.prompt));
  accept_->SetBoundsRect(Rect(g.accept));if(cancel_)cancel_->SetBoundsRect(Rect(g.cancel));
  if(!layout_logged_&&base::CommandLine::ForCurrentProcess()->HasSwitch("pen-diagnostics")) {
    layout_logged_=true;
    LOG(INFO)<<"Pen web dialog layout id="<<serial_<<" ok="<<g.accept.x<<","<<g.accept.y<<","<<g.accept.width<<","<<g.accept.height
        <<" cancel="<<g.cancel.x<<","<<g.cancel.y<<","<<g.cancel.width<<","<<g.cancel.height
        <<" prompt="<<g.prompt.x<<","<<g.prompt.y<<","<<g.prompt.width<<","<<g.prompt.height;
  }
}
bool WebDialogView::Complete(uint64_t id,bool accepted) {
  if(id!=serial_||!callback_)return false;
  std::u16string value=accepted&&prompt_?std::u16string(prompt_->GetText()):std::u16string();
  return CompleteWebDialog(id,serial_,callback_,[this]{CloseSurface();},
      [accepted,value=std::move(value)](DialogClosedCallback callback){std::move(callback).Run(accepted,value);});
}
void WebDialogView::CloseSurface() {
  LOG(INFO)<<"Pen web dialog closed id="<<serial_;
  if(window_&&window_->keyboard_)window_->keyboard_->ClearEditor();
  prompt_=nullptr;accept_=cancel_=nullptr;message_=origin_=title_=nullptr;scroll_=nullptr;card_=nullptr;
  SetVisible(false);RemoveAllChildViews();
  if(native_) {
    Observe(window_?window_->contents_.get():nullptr);
    pending_navigation_.clear();
  }
  native_=false;
  if(window_&&!window_->closing_&&!window_->exiting_) {
    window_->UpdateToolbar();
    window_->RestoreContentInputFocus();
  }
}
bool WebDialogView::HandleJavaScriptDialog(content::WebContents* source,bool accept,const std::u16string* text) {
  if(native_||source!=web_contents()||!callback_)return false;
  if(text&&prompt_){if(text->size()>32768)return false;prompt_->SetText(*text);}
  return Complete(serial_,accept);
}
void WebDialogView::CancelDialogs(content::WebContents* source,bool) {
  if(source==web_contents()&&callback_)Complete(serial_,before_unload_&&window_&&(window_->closing_||window_->exiting_));
}
void WebDialogView::DidStartNavigation(content::NavigationHandle* navigation) {
  auto* frame=content::RenderFrameHost::FromID(frame_);
  if(callback_&&!navigation->IsSameDocument()&&(navigation->IsInPrimaryMainFrame()||
       (frame&&navigation->GetFrameTreeNodeId()==frame->GetFrameTreeNodeId()))) {
    pending_navigation_.insert(navigation->GetNavigationId());Complete(serial_,false);
  }
}
void WebDialogView::DidFinishNavigation(content::NavigationHandle* navigation){pending_navigation_.erase(navigation->GetNavigationId());}
void WebDialogView::RenderFrameDeleted(content::RenderFrameHost* frame){if(callback_&&frame->GetGlobalId()==frame_)Complete(serial_,false);}
void WebDialogView::WebContentsDestroyed(){if(callback_)Complete(serial_,false);Observe(nullptr);}
bool WebDialogView::OnMousePressed(const ui::MouseEvent&){return true;}
void WebDialogView::OnGestureEvent(ui::GestureEvent* event){event->SetHandled();}
void WebDialogView::HandleKey(ui::KeyEvent* event) {
  if(!callback_)return;
  if(event->key_code()==ui::VKEY_F9){event->StopPropagation();return;}
  if(event->type()!=ui::EventType::kKeyPressed)return;
  if(event->key_code()==ui::VKEY_ESCAPE){event->StopPropagation();Complete(serial_,false);return;}
  if(event->key_code()==ui::VKEY_TAB){
    event->StopPropagation();
    auto* focus=GetFocusManager()->GetFocusedView();
    std::vector<views::View*> order;if(prompt_)order.push_back(prompt_);if(cancel_)order.push_back(cancel_);order.push_back(accept_);
    auto found=std::find(order.begin(),order.end(),focus);int index=found==order.end()?0:static_cast<int>(found-order.begin());
    int count=static_cast<int>(order.size());index=(index+(event->IsShiftDown()?-1:1)+count)%count;order[index]->RequestFocus();
    return;
  }
  if(event->key_code()==ui::VKEY_RETURN){
    if(prompt_&&prompt_->IsIMEComposing())return;
    event->StopPropagation();Complete(serial_,GetFocusManager()->GetFocusedView()!=cancel_);return;
  }
  auto* focused=GetFocusManager()->GetFocusedView();
  if(!focused||!Contains(focused))event->StopPropagation();
}
BEGIN_METADATA(WebDialogView)
END_METADATA
}  // namespace pen
