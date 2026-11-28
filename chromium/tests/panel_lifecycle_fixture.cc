// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// Production panel methods, with Views/animation/timer boundary seams.
#include "pen_ui_model.h"
#include "pen_capsule.h"
#include <array>
#include <cassert>
#include <cstdint>
#include <functional>
#include <map>
#include <optional>
#include <string>
#include <tuple>
#include <utility>
#include <vector>
#define FROM_HERE 0
struct Log {template<class T>Log& operator<<(const T&){return *this;}};
#define LOG(level) Log()
unsigned SkColorSetARGB(int,int,int,int){return 0;}
namespace base {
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
unsigned Background(bool){return 0;}
struct Window {
  bool exiting_=false,closing_=false,pending_restart_=false,tabs_open_=false,pages_has_next_=true,dark_=false;
  bool panel_closing_=false,capsule_web_gesture_=true;
  int* editor_=nullptr;
  views::View scroll,dismiss,header;
  Pointer<views::View> tabs_scroll_{&scroll},dismiss_{&dismiss},panel_header_{&header};
  Keyboard keyboard;Keyboard* keyboard_=&keyboard;
  Panel panel_=Panel::kNone;
  std::map<Panel,int> panel_offsets_;
  std::vector<Panel> panel_stack_;
  std::vector<int> pages_{1};
  int page_offset_=99,last_offset=-1,refreshes=0,updates=0;
  uint64_t panel_epoch_=0,toolbar_visibility_epoch_=0;
  std::string status_;
  Timer toolbar_timer_,capsule_animation_,panel_close_timer_;
  CapsuleState capsule_;
  struct Factory {Window* owner;Window* GetWeakPtr(){return owner;}}weak_factory_{this};
  void RebuildPanel(int value){last_offset=value;}
  void UpdateToolbar(){++updates;keyboard.blocked=panel_closing_ || panel_!=Panel::kNone;}
  unsigned focus_requests=0;
  void RestoreContentInputFocus(){if(!closing_ && !exiting_ && !pending_restart_ && panel_==Panel::kNone && !panel_closing_)++focus_requests;}
  void AnimateCapsule(bool expanded){capsule_.SetExpanded(expanded);capsule_.SetProgress(expanded?0:1);}
  void RefreshPages(){++refreshes;}void RefreshProfiles(){}void RefreshExtensions(){}
  void ShowPanel(Panel,bool=false);void BackPanel();void ClosePanel();void CancelToolbarVisibility();
};
PRODUCTION_METHODS
}
int main() {
  using namespace pen;
  for(Panel leaf:{Panel::kHistory,Panel::kBookmarks}) {
    Window w;w.ShowPanel(Panel::kMenu);
    assert(!w.capsule_web_gesture_&&w.toolbar_visibility_epoch_==1&&w.toolbar_timer_.stops==1);
    w.ShowPanel(leaf);
    assert(w.panel_stack_==std::vector<Panel>{Panel::kMenu});
    assert(w.pages_.empty()&&w.page_offset_==0&&!w.pages_has_next_&&w.refreshes==1);
    w.pages_={5};w.page_offset_=2;w.ShowPanel(Panel::kEdit);
    assert(w.panel_stack_==std::vector<Panel>({Panel::kMenu,leaf}));
    w.BackPanel();assert(w.panel_==leaf&&w.last_offset==37&&w.pages_==std::vector<int>{5}&&w.page_offset_==2);
    w.BackPanel();assert(w.panel_==Panel::kMenu&&w.panel_stack_.empty()&&w.last_offset==37&&w.keyboard.blocked);
    w.BackPanel();assert(w.panel_==Panel::kNone&&w.keyboard.blocked&&w.panel_closing_&&!w.scroll.events&&!w.header.events);
    assert(w.focus_requests==0);
    w.panel_close_timer_.Fire();assert(!w.keyboard.blocked&&!w.panel_closing_&&!w.scroll.visible&&w.focus_requests==1);
    w.ShowPanel(leaf);w.ShowPanel(Panel::kTabs);assert(w.panel_stack_.empty());
    w.BackPanel();assert(w.panel_==Panel::kNone);
    w.ShowPanel(leaf);w.ShowPanel(Panel::kMenu);assert(w.panel_stack_.empty());
    w.BackPanel();assert(w.panel_==Panel::kNone);
    w.exiting_=true;w.ShowPanel(leaf);assert(w.panel_==Panel::kNone);
  }
  for(bool reduced:{false,true}) {
    gfx::Animation::rich=!reduced;
    Window w;w.ShowPanel(Panel::kMenu);w.ClosePanel();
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
}
