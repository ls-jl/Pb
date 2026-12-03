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
with tempfile.TemporaryDirectory(prefix='pb-selection-expansion-') as name:
    root=Path(name)
    path=root/TARGET;path.parent.mkdir(parents=True)
    revision=json.loads((PROJECT/'chromium/sources.json').read_text())['chromium']['revision']
    path.write_bytes(subprocess.check_output(['git','-C',str(SOURCE),'show',revision+':'+TARGET],
        env=dict(os.environ,GIT_NO_LAZY_FETCH='1'),timeout=20))
    for entry in (PROJECT/'chromium/patches/series').read_text().splitlines():
        subprocess.run(['git','apply','--include='+TARGET,str(PROJECT/'chromium/patches'/entry)],
                       cwd=root,check=True,timeout=20)
    source=path.read_text()
    methods=[]
    for signature in ('void TouchSelectionMenuViews::EllipsisPressed(',
                      'void TouchSelectionMenuViews::ButtonPressed('):
        start=source.index(signature)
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
 static bool IsPenHandleActive(){return dragging;}
};
void RecordTouchSelectionMenuEllipsisAction(){}
void RecordTouchSelectionMenuCommandAction(int){}
struct Client {int contexts=0,commands=0,last=-1;
 void RunContextMenu(){++contexts;}
 void ExecuteCommand(int command,int flags){assert(flags==42);++commands;last=command;}
};
}
namespace gfx {struct Rect {int width()const;int origin()const{return 0;}};}
namespace display {
static int width=936;
struct Display {gfx::Rect work_area()const{return {};}};
struct Screen {static Screen* Get(){static Screen s;return &s;}
 Display GetDisplayNearestPoint(int){return {};}};
}
int gfx::Rect::width()const{return display::width;}
namespace views {
struct BoxLayout {
 enum class Orientation{kVertical,kHorizontal};enum class CrossAxisAlignment{kStretch};
 explicit BoxLayout(Orientation o):orientation(o){}
 void set_cross_axis_alignment(CrossAxisAlignment){}
 Orientation orientation;
};
struct TouchSelectionMenuViews {
 void* owner_=this;std::shared_ptr<ui::Client> client_=std::make_shared<ui::Client>();
 bool expanded_=false,vertical_=false,fits=true;gfx::Rect menu_anchor_rect_;
 int close=0,remove=0,create=0,size=0,fit=0,anchor=0;
 std::unique_ptr<BoxLayout> layout;
 void SetLayoutManager(std::unique_ptr<BoxLayout> l){layout=std::move(l);}
 void RemoveAllChildViews(){++remove;}
 void CreateButtons(){++create;assert(expanded_);}
 void UpdateAnchorRect(){++anchor;}
 void SizeToContents(){++size;}
 bool FitMenuToWorkArea(){++fit;if(!fits)CloseMenu();return fits;}
 void CloseMenu(){++close;owner_=nullptr;client_.reset();}
 void EllipsisPressed(const ui::Event&);
 void ButtonPressed(int,const ui::Event&);
};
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
}
''')
    binary=root/'test'
    subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror','-O1','-g',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(root),str(root/'test.cc'),
        '-o',str(binary)],check=True,timeout=30)
    subprocess.run([binary],check=True,timeout=10,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Patched selection menu: one widget, no nested context menu, stale commands and drag guards passed; Views mocked')
