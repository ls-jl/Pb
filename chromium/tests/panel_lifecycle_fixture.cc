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
// Production panel methods, with Views/animation/timer boundary seams.
#include "pen_internal_history.h"
#include "pen_ui_model.h"
#include "pen_capsule.h"
#include "../shared/pen-orientation.h"
#include <array>
#include <cassert>
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <string>
#include <tuple>
#include <utility>
#include <vector>
#define FROM_HERE 0
struct Log {template<class T>Log& operator<<(const T&){return *this;}};
#define LOG(level) Log()
unsigned SkColorSetARGB(int,int,int,int){return 0;}
namespace extensions {
struct ExtensionRegistry {
  static ExtensionRegistry* Get(int*){return nullptr;}
  const void* GetInstalledExtension(const std::string&) const{return nullptr;}
};
}
namespace base {
struct TimeTicks {};
struct CommandLine {
  static CommandLine* ForCurrentProcess(){static CommandLine value;return &value;}
  bool HasSwitch(const char*)const{return false;}
};
template<class T>using WeakPtr=T*;
int Milliseconds(int value){return value;}
template<class F,class... Args>auto BindOnce(F fn,Args... args) {
  return [fn,bound=std::make_tuple(args...)]{return std::apply(fn,bound);};
}
}
namespace gfx {struct Animation {static bool rich;static bool ShouldRenderRichAnimation(){return rich;}};bool Animation::rich=true;}
namespace views {
void* CreateSolidBackground(unsigned){return nullptr;}
struct Layer {float opacity=1;void SetOpacity(float value){opacity=value;}};
struct View {
  bool visible=false,events=true;Layer paint;
  struct Rect{int y()const{return 37;}};
  Rect GetVisibleRect(){return {};}
  bool GetVisible()const{return visible;}
  void SetVisible(bool value){visible=value;}
  void SetBackground(void*){}
  void InvalidateLayout(){}
  void SetCanProcessEventsWithinSubtree(bool value){events=value;}
  Layer* layer(){return &paint;}
};
}
void FadePanelView(views::View* view,float value,int){view->layer()->SetOpacity(value);}
template<class T>struct Pointer {
  T* value;T* get()const{return value;}T* operator->()const{return value;}
  operator T*()const{return value;}
};
struct Keyboard {bool blocked=false;void ClearEditor(){}void SetWebInputBlocked(bool value){blocked=value;}};
struct Timer {
  int stops=0,duration=0;std::function<void()> callback;
  void Stop(){++stops;callback={};}
  template<class F>void Start(int,int ms,F fn){duration=ms;callback=std::move(fn);}
  void Fire(){auto fn=std::move(callback);callback={};if(fn)fn();}
};
namespace pen {
struct NativePanelRoute {
  Panel panel=Panel::kNone;
  bool is_valid()const{return panel==Panel::kSettings;}
  bool operator==(const NativePanelRoute&)const=default;
};
NativePanelRoute InternalRoute(Panel panel,const std::string&,const std::string&){return {panel};}
struct InternalPage {
  static InternalPage* FromWebContents(int*){static InternalPage page;return &page;}
  void SetInteractive(bool value){interactive=value;}
  bool interactive=true;
};
struct Window {
  struct OrientationBoundary {
    pen_orientation_state value{};
    const pen_orientation_state* state()const{return &value;}
    void Request(pen_orientation_action){}
  };
  OrientationBoundary* orientation_=nullptr;
  bool exiting_=false,closing_=false,pending_restart_=false,tabs_open_=false,pages_has_next_=true,dark_=false;
  bool panel_closing_=false,capsule_web_gesture_=true;
  CapsuleHorizontalSwipe capsule_direct_swipe_;
  bool capsule_direct_block_=false;
  std::unique_ptr<int> proxy_test_;
  bool fullscreen_=false,recovery_needed_=false;
  int* editor_=nullptr;
  views::View scroll,dismiss,header;
  Pointer<views::View> tabs_scroll_{&scroll},dismiss_{&dismiss},panel_header_{&header};
  Keyboard keyboard;Keyboard* keyboard_=&keyboard;
  Panel panel_=Panel::kNone;
  std::map<Panel,int> panel_offsets_;
  std::vector<Panel> panel_stack_;
  std::vector<int> pages_{1};
  InternalHistory internal_history_;
  std::unique_ptr<int> internal_contents_=std::make_unique<int>(0);
  std::unique_ptr<int> context_=std::make_unique<int>(0);
  struct Page {
    struct Controller {
      int back=0,forward=0;
      bool CanGoBack()const{return true;}
      bool CanGoForward()const{return true;}
      void GoBack(){++back;}
      void GoForward(){++forward;}
    } controller;
    bool IsCrashed()const{return false;}
    Controller& GetController(){return controller;}
  } web_page;
  Page* contents_=&web_page;
  NativePanelRoute internal_route_;
  std::string choice_key_,selected_extension_;
  std::vector<int> extension_entries_;
  bool choice_global_=false;
  int page_offset_=99,page_limit_=7,last_offset=-1,refreshes=0,updates=0;
  bool page_loading_=true;
  uint64_t panel_epoch_=0,toolbar_visibility_epoch_=0;
  std::string status_;
  Timer toolbar_timer_,capsule_animation_,panel_close_timer_;
  CapsuleState capsule_;
  PageHeadPull page_head_pull_;
  bool page_head_at_down_=false;
  bool capsule_controls_held_=false;
  base::TimeTicks capsule_scroll_begin_,capsule_scroll_sent_,capsule_scroll_ack_,capsule_release_;
  const void* capsule_scroll_widget_=nullptr;
  views::View layout;views::View* root_=&layout;
  struct Factory {Window* owner;Window* GetWeakPtr(){return owner;}}weak_factory_{this};
  void RebuildPanel(int value){
    last_offset=value;
    if(panel_==Panel::kSettings)internal_route_={panel_};
  }
  void UpdateToolbar(){++updates;keyboard.blocked=panel_closing_ || panel_!=Panel::kNone;}
  unsigned focus_requests=0;
  unsigned address_updates=0;
  void UpdateCapsuleAddress(){++address_updates;}
  unsigned extension_install_cancels=0;
  void CancelLocalExtensionInstall(){++extension_install_cancels;}
  void RestoreContentInputFocus(){if(!closing_ && !exiting_ && !pending_restart_ && panel_==Panel::kNone && !panel_closing_)++focus_requests;}
  void AnimateCapsule(bool expanded){capsule_.SetExpanded(expanded);capsule_.SetProgress(expanded?0:1);}
  void RefreshPages(){++refreshes;}void RefreshProfiles(){}void RefreshExtensions(){}
  bool InternalPageVisible()const{return internal_route_.is_valid();}
  bool DisplaysScrollablePage()const{return !panel_closing_&&
      (panel_==Panel::kNone||(InternalPageVisible()&&panel_==Panel::kSettings));}
  Page* DisplayedContents()const{return contents_;}
  bool CanToggleToolbar()const{return !pending_restart_&&!closing_&&!exiting_;}
  void ClosePageToolsAudio(){}void ClearInternalPage(){internal_route_={};}
  void SaveInternalEntry(Panel panel,bool returning){
    if (!returning) internal_history_.Push({panel,{}, {},false});
  }
  void RefreshToolbarInputWidgets(){}
  void ShowPanel(Panel,bool=false);void BackPanel();void ClosePanel();void CancelToolbarVisibility();
  void DismissPanel();bool CanNavigateChrome(bool)const;void NavigateChrome(bool);bool CanSwipeBack()const;
};
bool InternalModal(Panel panel){return panel==Panel::kConfirm||panel==Panel::kEdit;}
PRODUCTION_METHODS
}
int main() {
  {
    pen::InternalHistory history;
    for (int i = 0; i < 40; ++i)
      history.Push({pen::Panel::kChoice, std::to_string(i), {}, false});
    const auto last = history.current()->key;
    history.Push({pen::Panel::kChoice, "39", {}, false});
    assert(history.current()->key == last);
    for (int i = 0; i < 32; ++i) history.Step(false);
    assert(!history.current() && history.CanForward());
    history.Step(true);
    assert(history.current()->choice == "8");
    history.Push({pen::Panel::kAppearance, {}, {}, false});
    assert(!history.CanForward() && history.current()->key > last);
    history.Clear();
    assert(history.empty() && !history.current());
  }
  using namespace pen;
  for(Panel leaf:{Panel::kHistory,Panel::kBookmarks}) {
    Window w;w.ShowPanel(Panel::kMenu);
    assert(!w.capsule_web_gesture_&&w.toolbar_visibility_epoch_==1&&w.toolbar_timer_.stops==1);
    w.ShowPanel(leaf);
    assert(w.panel_stack_==std::vector<Panel>{Panel::kMenu});
    assert(w.pages_.empty()&&w.page_offset_==0&&!w.pages_has_next_&&w.refreshes==1);
    // A new list starts with a fresh scroll window.
    assert(w.page_limit_==40&&!w.page_loading_);
    w.pages_={5};w.page_offset_=2;w.ShowPanel(Panel::kEdit);
    assert(w.panel_stack_==std::vector<Panel>({Panel::kMenu,leaf}));
    w.BackPanel();assert(w.panel_==leaf&&w.last_offset==37&&w.pages_.empty()&&w.page_offset_==0);
    w.BackPanel();assert(w.panel_==Panel::kMenu&&w.panel_stack_.empty()&&w.last_offset==37&&w.keyboard.blocked);
    w.BackPanel();assert(w.panel_==Panel::kNone&&w.keyboard.blocked&&w.panel_closing_&&!w.scroll.events&&!w.header.events);
    assert(w.focus_requests==0 && w.address_updates==0);
    w.panel_close_timer_.Fire();assert(!w.keyboard.blocked&&!w.panel_closing_&&!w.scroll.visible&&w.focus_requests==1);
    assert(w.address_updates==1);
    w.ShowPanel(leaf);w.ShowPanel(Panel::kTabs);assert(w.panel_stack_.empty());
    w.BackPanel();assert(w.panel_==Panel::kNone);
    w.ShowPanel(leaf);w.ShowPanel(Panel::kMenu);assert(w.panel_stack_.empty());
    w.BackPanel();assert(w.panel_==Panel::kNone);
    w.exiting_=true;w.ShowPanel(leaf);assert(w.panel_==Panel::kNone);
  }
  for(bool reduced:{false,true}) {
    gfx::Animation::rich=!reduced;
    Window w;w.ShowPanel(Panel::kMenu);w.ClosePanel();
    assert(w.extension_install_cancels==1);
    assert(w.panel_close_timer_.duration==(reduced?60:120));
    auto late=w.panel_close_timer_.callback;
    w.ShowPanel(Panel::kTabs);late();
    assert(w.panel_==Panel::kTabs&&w.scroll.visible&&w.scroll.events&&w.keyboard.blocked&&!w.panel_closing_);
    assert(w.focus_requests==0);
    w.ClosePanel();auto first=w.panel_close_timer_.callback;
    w.ClosePanel();first();assert(w.scroll.visible&&w.keyboard.blocked);
    w.panel_close_timer_.Fire();assert(!w.scroll.visible&&!w.keyboard.blocked&&w.focus_requests==1);
    w.ShowPanel(Panel::kMenu);w.ClosePanel();late=w.panel_close_timer_.callback;
    const int updates=w.updates;w.closing_=true;late();assert(w.updates==updates&&w.focus_requests==1);
  }
  {
    Window w;w.ShowPanel(Panel::kSettings);
    assert(w.InternalPageVisible()&&!w.scroll.visible);
    w.ShowPanel(Panel::kConfirm);
    assert(w.InternalPageVisible()&&w.scroll.visible&&w.dismiss.visible);
    assert(!InternalPage::FromWebContents(w.internal_contents_.get())->interactive);
    assert(!w.CanSwipeBack());
    w.last_offset=99;w.NavigateChrome(false);
    assert(w.InternalPageVisible()&&!w.scroll.visible&&w.last_offset==99);
    assert(w.CanSwipeBack());
    w.NavigateChrome(false);
    assert(!w.InternalPageVisible()&&!w.internal_history_.current()&&w.web_page.controller.back==0);
    assert(w.CanNavigateChrome(true));
    w.NavigateChrome(true);
    assert(w.InternalPageVisible()&&w.web_page.controller.forward==0);
  }
}
