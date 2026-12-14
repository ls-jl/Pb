# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute coalesced production layout callbacks; Aura/widgets are test doubles."""
from pathlib import Path
import os
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

project=Path(__file__).resolve().parents[2]
source=(project/'chromium/embedder/pen_window.cc').read_text()
fixture=r'''
#include <cassert>
#include <functional>
#include <string>
#include <vector>
#define FROM_HERE 0
namespace base {
template<class T> using WeakPtr=T*;
template<class F,class W> auto BindOnce(F f,W w){return [=]{f(w);};}
struct SingleThreadTaskRunner {
  std::vector<std::function<void()>> tasks;
  static SingleThreadTaskRunner* GetCurrentDefault(){static SingleThreadTaskRunner runner;return &runner;}
  void PostTask(int,std::function<void()> task){tasks.push_back(task);}
  void Run(){auto pending=std::move(tasks);tasks.clear();for(auto& task:pending)task();}
};
}
namespace gfx {struct Size {int x,y;Size(int w,int h):x(w),y(h){}int height()const{return y;}};
struct Rect {int w=0;int width()const{return w;}};}
struct Root {int width=960,height=266;void InvalidateLayout(){}};
namespace views {
struct Widget {Root* root;int width=960,height=266;
  void LayoutRootViewIfNecessary(){root->width=width;root->height=height;}};
}
struct Keyboard {bool landscape=false;unsigned geometry=0;
  void SetLocalLandscape(bool value){landscape=value;}void GeometryChanged(){++geometry;}};
enum class Panel {kNone,kMenu,kTabs,kPageTools,kRotation,kEdit,kConfirm};
struct Route {bool valid;bool is_valid()const{return valid;}};
Route InternalRoute(Panel panel,const std::string&,const std::string&){return {panel==Panel::kRotation};}
struct List {int width=960,height=100;void SetPreferredSize(gfx::Size size){width=size.x;height=size.y;}
  gfx::Size GetPreferredSize(){return {width,height};}void InvalidateLayout(){}};
struct Scroll {Root* root;List list;List* contents(){return &list;}
  gfx::Rect GetContentsBounds(){return {root->width};}void InvalidateLayout(){}};
struct Window {
  bool closing_=false,exiting_=false,geometry_layout_pending_=false;
  Root* root_;views::Widget* widget_;Keyboard* keyboard_;int* page_canvas_;
  Scroll* tabs_scroll_;std::string choice_key_,selected_extension_,confirmation_;
  struct Factory {Window* owner;base::WeakPtr<Window> GetWeakPtr(){return owner;}} weak_factory_{this};
  Panel panel_=Panel::kMenu;unsigned rebuilt=0,toolbar=0;int cached_width=960,cached_height=266;
  void OnWidgetBoundsChanged(views::Widget*,const gfx::Rect&);
  void ScheduleGeometryLayout();
  void RelayoutOpenPanel();
  bool KeyboardLandscapeInPortrait(){return root_->width>root_->height;}
  void RebuildPanel(){++rebuilt;cached_width=root_->width;cached_height=root_->height;}
  void UpdateToolbar(){++toolbar;}void PublishGesturePolicy(){}
};
BOUNDS
SCHEDULE
PANEL
int main(){
  Root root;views::Widget widget{&root};Keyboard keyboard;int canvas=1;
  Window w;w.root_=&root;w.widget_=&widget;w.keyboard_=&keyboard;w.page_canvas_=&canvas;
  Scroll scroll{&root,{}};w.tabs_scroll_=&scroll;
  auto* runner=base::SingleThreadTaskRunner::GetCurrentDefault();
  for(auto panel:{Panel::kMenu,Panel::kTabs,Panel::kPageTools,Panel::kRotation}) {
    w.panel_=panel;const auto before=w.rebuilt;
    widget.width=280;widget.height=936;
    for(int i=0;i<10;++i)w.OnWidgetBoundsChanged(&widget,{});
    assert(runner->tasks.size()==1 && w.rebuilt==before);
    runner->Run();assert(w.rebuilt==before+1 && w.cached_width==280 && w.cached_height==936);
    assert(!keyboard.landscape && !w.geometry_layout_pending_);
    widget.width=960;widget.height=266;w.OnWidgetBoundsChanged(&widget,{});
    runner->Run();assert(w.cached_width==960 && w.cached_height==266 && keyboard.landscape);
  }
  w.panel_=Panel::kNone;auto before=w.rebuilt;
  widget.width=568;widget.height=1210;w.OnWidgetBoundsChanged(&widget,{});runner->Run();
  assert(w.rebuilt==before && root.height==1210);
  for(auto panel:{Panel::kEdit,Panel::kConfirm}) {
    w.panel_=panel;widget.width=280;widget.height=936;w.OnWidgetBoundsChanged(&widget,{});runner->Run();
    assert(w.rebuilt==before && scroll.list.width==280);
  }
  w.confirmation_="clear_run_logs";
  widget.width=568;widget.height=1210;w.OnWidgetBoundsChanged(&widget,{});runner->Run();
  assert(w.rebuilt==before+1 && w.cached_width==568);
  before=w.rebuilt;
  w.panel_=Panel::kMenu;w.OnWidgetBoundsChanged(&widget,{});w.closing_=true;runner->Run();
  assert(w.rebuilt==before && !w.geometry_layout_pending_);
}
'''
fixture=fixture.replace('BOUNDS',method(source,'void Window::OnWidgetBoundsChanged('))
fixture=fixture.replace('SCHEDULE',method(source,'void Window::ScheduleGeometryLayout('))
fixture=fixture.replace('PANEL',method((project/'chromium/embedder/pen_window_menus.cc').read_text(),'void Window::RelayoutOpenPanel('))
with tempfile.TemporaryDirectory(prefix='pen-orientation-layout-') as temporary:
    path=Path(temporary);(path/'test.cc').write_text(fixture)
    subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie',str(path/'test.cc'),'-o',str(path/'test')],check=True)
    subprocess.run([str(path/'test')],check=True,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1'))
print('Production orientation layout: coalesced final-size menus/tabs/tools, keyboard, fullscreen and closing passed')
