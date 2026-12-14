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
// Production focus handoff with Content/Views boundary seams, not a fling model.
#include <cassert>
#include <memory>
namespace content {
struct WebContents {bool crashed=false;bool IsCrashed()const{return crashed;}};
}
struct View {
  bool visible=false;bool GetVisible()const{return visible;}
};
struct Widget {bool active=true;bool IsActive()const{return active;}};
struct Keyboard {
  bool local=false,system=false;
  bool IsLocalOpen()const{return local;}bool IsSystemOpen()const{return system;}
};
struct WebView:View {
  content::WebContents* attached=nullptr;unsigned requests=0;
  content::WebContents* GetWebContents()const{return attached;}
  void RequestFocus(){++requests;}
};
namespace pen {
struct Window {
  enum class Panel {kNone,kTabs,kSettings};
  bool closing_=false,exiting_=false,pending_restart_=false,panel_closing_=false;
  Panel panel_=Panel::kNone;
  Widget widget;Widget* widget_=&widget;
  View dialogs,capture,audio,chooser;
  View* file_chooser_=&chooser;
  View* dialogs_=&dialogs;View* capture_prompt_=&capture;View* audio_notice_=&audio;
  struct ViewRef {WebView* value;WebView* get()const{return value;}};
  WebView web,internal;
  ViewRef web_view_{&web},internal_view_{&internal};
  Keyboard keyboard;Keyboard* keyboard_=&keyboard;
  std::unique_ptr<content::WebContents> contents_=std::make_unique<content::WebContents>();
  content::WebContents internal_contents_;
  Window(){web.visible=true;web.attached=contents_.get();}
  bool InternalPageVisible()const{return internal.visible;}
  bool DisplaysScrollablePage()const{return !panel_closing_&&(panel_==Panel::kNone||panel_==Panel::kSettings);}
  content::WebContents* DisplayedContents(){return internal.visible?&internal_contents_:contents_.get();}
  void RestoreContentInputFocus();
};
PRODUCTION_METHODS
}
int main(){
  using pen::Window;
  Window w;w.RestoreContentInputFocus();assert(w.web.requests==1);
  // Every modal/lifecycle guard must leave focus alone.
  for(bool* flag:{&w.closing_,&w.exiting_,&w.pending_restart_,&w.panel_closing_,
      &w.dialogs.visible,&w.capture.visible,&w.chooser.visible,&w.keyboard.local,&w.keyboard.system,
      &w.contents_->crashed}){
    *flag=true;w.RestoreContentInputFocus();assert(w.web.requests==1);*flag=false;
  }
  w.widget.active=false;w.RestoreContentInputFocus();assert(w.web.requests==1);w.widget.active=true;
  w.widget_=nullptr;w.RestoreContentInputFocus();assert(w.web.requests==1);w.widget_=&w.widget;
  w.panel_=Window::Panel::kTabs;w.RestoreContentInputFocus();assert(w.web.requests==1);w.panel_=Window::Panel::kNone;
  w.web.visible=false;w.RestoreContentInputFocus();assert(w.web.requests==1);w.web.visible=true;
  auto old=std::move(w.contents_);w.RestoreContentInputFocus();assert(w.web.requests==1);
  w.contents_=std::make_unique<content::WebContents>();
  w.RestoreContentInputFocus();assert(w.web.requests==1); // Still attached to the old target.
  w.web.attached=w.contents_.get();w.RestoreContentInputFocus();assert(w.web.requests==2);
  // No RenderFrame-live check: Views must retain focus for initial frame attachment too.
  w.keyboard_=nullptr;w.RestoreContentInputFocus();assert(w.web.requests==3);
  w.internal.visible=true;w.internal.attached=&w.internal_contents_;w.panel_=Window::Panel::kSettings;
  w.RestoreContentInputFocus();assert(w.web.requests==3&&w.internal.requests==1);
  w.panel_=Window::Panel::kTabs;w.RestoreContentInputFocus();
  assert(w.internal.requests==1);
}
