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
"""Execute the patched expansion/command state machine; Views APIs are fakes."""
from pathlib import Path
import json
import os
import subprocess
import tempfile

from test_local_keyboard_contacts import block_end

PROJECT=Path(__file__).resolve().parents[2]
SOURCE=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))
TARGET='ui/views/touchui/touch_selection_menu_views.cc'
RUNNER='ui/views/touchui/touch_selection_menu_runner_views.cc'
with tempfile.TemporaryDirectory(prefix='pb-selection-expansion-') as name:
    root=Path(name)
    revision=json.loads((PROJECT/'chromium/sources.json').read_text())['chromium']['revision']
    for name in (TARGET,RUNNER):
        path=root/name;path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(subprocess.check_output(['git','-C',str(SOURCE),'show',revision+':'+name],
            env=dict(os.environ,GIT_NO_LAZY_FETCH='1'),timeout=20))
    for entry in (PROJECT/'chromium/patches/series').read_text().splitlines():
        subprocess.run(['git','apply','--include='+TARGET,'--include='+RUNNER,str(PROJECT/'chromium/patches'/entry)],
                       cwd=root,check=True,timeout=20)
    source=(root/TARGET).read_text()
    methods=[]
    for signature in ('void TouchSelectionMenuViews::EllipsisPressed(',
                      'void TouchSelectionMenuViews::ButtonPressed('):
        start=source.index(signature)
        methods.append(source[start:block_end(source,source.index('{',start))])
    source=(root/RUNNER).read_text()
    start=source.index('bool TouchSelectionMenuRunnerViews::IsPointInRunningMenu(')
    methods.append(source[start:block_end(source,source.index('{',start))])
    (root/'actual.inc').write_text('\n'.join(methods))
    (root/'test.cc').write_text(r'''
#include <cassert>
#include <memory>
#include <string_view>
namespace base {
struct CommandLine {
 static inline bool pen=true;
 static CommandLine* ForCurrentProcess(){static CommandLine c;return &c;}
 bool HasSwitch(std::string_view name)const{return pen&&name=="pen-runtime";}
};
}
namespace ui {
struct Event {int flags()const{return 42;}};
struct TouchSelectionMenuRunner {
 static inline bool dragging=false;
 static inline void* instance=nullptr;
 static void* GetInstance(){return instance;}
 static bool IsPenHandleActive(){return dragging;}
};
void RecordTouchSelectionMenuEllipsisAction(){}
void RecordTouchSelectionMenuCommandAction(int){}
struct Client {int contexts=0,commands=0,last=-1;
 void RunContextMenu(){++contexts;}
 void ExecuteCommand(int command,int flags){assert(flags==42);++commands;last=command;}
};
}
namespace gfx {
struct Point {int x,y;};
struct Rect {int width()const;int origin()const{return 0;}
 bool Contains(Point p)const{return p.x>=100&&p.x<300&&p.y>=200&&p.y<280;}};
}
namespace display {
static int width=936;
struct Display {gfx::Rect work_area()const{return {};}};
struct Screen {static Screen* Get(){static Screen s;return &s;}
 Display GetDisplayNearestPoint(int){return {};}};
}
int gfx::Rect::width()const{return display::width;}
namespace views {
struct Widget {
 bool closed=false,visible=true;
 bool IsClosed()const{return closed;}bool IsVisible()const{return visible;}
 gfx::Rect GetWindowBoundsInScreen()const{return {};}
};
struct BoxLayout {
 enum class Orientation{kVertical,kHorizontal};enum class CrossAxisAlignment{kStretch};
 explicit BoxLayout(Orientation o):orientation(o){}
 void set_cross_axis_alignment(CrossAxisAlignment){}
 Orientation orientation;
};
struct TouchSelectionMenuViews {
 void* owner_=this;std::shared_ptr<ui::Client> client_=std::make_shared<ui::Client>();
 bool expanded_=false,vertical_=false,fits=true;gfx::Rect menu_anchor_rect_;
 Widget widget;bool have_widget=true;
 Widget* GetWidget(){return have_widget?&widget:nullptr;}
 int close=0,remove=0,create=0,size=0,fit=0,anchor=0;
 std::unique_ptr<BoxLayout> layout;
 void SetLayoutManager(std::unique_ptr<BoxLayout> l){layout=std::move(l);}
 void RemoveAllChildViews(){++remove;}
 void CreateButtons(){++create;assert(expanded_);}
 void UpdateAnchorRect(){++anchor;}
 void SizeToContents(){++size;}
 bool FitMenuToWorkArea(){++fit;if(!fits)CloseMenu();return fits;}
 void CloseMenu(){++close;owner_=nullptr;client_.reset();widget.closed=true;}
 void EllipsisPressed(const ui::Event&);
 void ButtonPressed(int,const ui::Event&);
};
struct TouchSelectionMenuRunnerViews {
 TouchSelectionMenuViews* menu_=nullptr;
 static bool IsPointInRunningMenu(const gfx::Point&);
};
static TouchSelectionMenuRunnerViews* g_running_views_runner=nullptr;
#include "actual.inc"
}
int main(){
 for(int width:{280,568,936}) {
  display::width=width;views::TouchSelectionMenuViews menu;
  auto client=menu.client_;menu.EllipsisPressed({});
  assert(menu.expanded_&&menu.owner_&&menu.client_==client&&client->contexts==0);
  assert(menu.vertical_==(width<480));
  assert(menu.remove==1&&menu.create==1&&menu.size==1&&menu.fit==1&&menu.anchor==1&&!menu.close);
  menu.EllipsisPressed({});assert(menu.create==1);
  menu.ButtonPressed(7,{});assert(client->commands==1&&client->last==7&&menu.close==1);
  menu.ButtonPressed(8,{});assert(client->commands==1);
 }
 for(bool missing_owner:{false,true}) {
  views::TouchSelectionMenuViews menu;auto client=menu.client_;
  if(missing_owner)menu.owner_=nullptr;else ui::TouchSelectionMenuRunner::dragging=true;
  menu.EllipsisPressed({});menu.ButtonPressed(1,{});
  assert(!menu.expanded_&&!menu.create&&!client->contexts&&!client->commands);
  ui::TouchSelectionMenuRunner::dragging=false;
 }
 views::TouchSelectionMenuViews no_space;no_space.fits=false;auto client=no_space.client_;
 no_space.EllipsisPressed({});assert(no_space.close==1&&!client->contexts&&!client->commands);
 base::CommandLine::pen=false;views::TouchSelectionMenuViews upstream;client=upstream.client_;
 upstream.EllipsisPressed({});assert(upstream.close==1&&client->contexts==1&&!upstream.create);
 views::TouchSelectionMenuViews active;views::TouchSelectionMenuRunnerViews runner;
 using Runner=views::TouchSelectionMenuRunnerViews;
 assert(!Runner::IsPointInRunningMenu({110,220}));
 views::g_running_views_runner=&runner;ui::TouchSelectionMenuRunner::instance=&runner;
 assert(!Runner::IsPointInRunningMenu({110,220}));
 runner.menu_=&active;assert(Runner::IsPointInRunningMenu({110,220}));
 assert(!Runner::IsPointInRunningMenu({500,220}));
 active.widget.visible=false;assert(!Runner::IsPointInRunningMenu({110,220}));
 active.widget.visible=true;active.widget.closed=true;assert(!Runner::IsPointInRunningMenu({110,220}));
 active.widget.closed=false;active.have_widget=false;assert(!Runner::IsPointInRunningMenu({110,220}));
 active.have_widget=true;ui::TouchSelectionMenuRunner::instance=nullptr;
 assert(!Runner::IsPointInRunningMenu({110,220}));
}
''')
    binary=root/'test'
    subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror','-O1','-g',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(root),str(root/'test.cc'),
        '-o',str(binary)],check=True,timeout=30)
    subprocess.run([binary],check=True,timeout=10,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Patched selection menu: one widget, no nested context menu, stale commands and drag guards passed; Views mocked')
