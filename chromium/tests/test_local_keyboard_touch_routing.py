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
"""Production raw-key routing; Views geometry/weak targets/events are fakes."""
import os
from pathlib import Path
import subprocess
import tempfile
from test_local_keyboard_press import block_end

ROOT = Path(__file__).resolve().parents[2]
text = (ROOT/'chromium/embedder/pen_local_keyboard_view.cc').read_text()
start = text.index('bool LocalKeyboardView::HandleTouch(')
production = text[start:block_end(text, text.index('{', start))]
fixture = r'''
#include <cassert>
#include <algorithm>
#include <cstdlib>
#include <memory>
#include <optional>
#include <set>
namespace gfx {
struct Point { int px=0,py=0;int x()const{return px;}int y()const{return py;}
 Point operator+(Point b)const{return{px+b.px,py+b.py};} };
}
namespace base {
template<class T>struct WeakPtr {
 T* p=nullptr;std::weak_ptr<int> token;
 T*get()const{return token.expired()?nullptr:p;}
 explicit operator bool()const{return get();}void reset(){p=nullptr;token.reset();}
};
}
namespace ui {
enum class EventType{kTouchPressed,kTouchMoved,kTouchReleased,kTouchCancelled};
struct TouchEvent{
 EventType kind;struct Pointer{int id;}pointer;gfx::Point root,local;
 EventType type()const{return kind;}const Pointer&pointer_details()const{return pointer;}
 gfx::Point root_location()const{return root;}void set_location(gfx::Point p){local=p;}
};
}
namespace views{
struct Bounds{gfx::Point OffsetFromOrigin()const{return{100,200};}};
struct Widget{Bounds GetWindowBoundsInScreen(){return{};}};
struct View{
 virtual~View()=default;View*up=nullptr;std::shared_ptr<int>token=std::make_shared<int>(0);
 View*parent(){return up;}base::WeakPtr<View>AsWeakPtr(){return{this,token};}
 bool Contains(View* view){for(;view;view=view->up)if(view==this)return true;return false;}
 static void ConvertPointFromScreen(View*,gfx::Point*p){
  // Recorded rotated keyboard: screen -> widget -> inverse presentation.
  int x=p->px-100,y=p->py-200;p->px=y;p->py=80-x;
 }
 static void ConvertPointToTarget(View*,View*,gfx::Point*p){p->px-=10;p->py-=20;}
};
struct ScrollView:View{
 int offset=0;
 gfx::Point GetVisibleRect(){return{0,offset};}
 int*vertical_scroll_bar(){return &offset;}
 void ScrollToPosition(int*,int value){offset=std::clamp(value,0,300);}
};
template<class T>T*AsViewClass(View*v){return dynamic_cast<T*>(v);}
}
namespace pen{
struct LocalKeyboardButton:views::View{
 base::WeakPtr<views::View>GetWeakPtr(){return AsWeakPtr();}
 int calls=0,cancels=0;gfx::Point last;
 void CancelPendingPress(){++cancels;}
 void HandleTouch(ui::TouchEvent*e,bool=false){++calls;last=e->local;}
};
struct LocalKeyboardView:views::View{
 bool HandleTouch(ui::TouchEvent*);
 bool clipboard_open_=false;views::View* popup_panel_=nullptr;
 views::ScrollView*history_scroll_=nullptr;
 struct HistoryPress{int id,x,y,offset;bool dragging=false;};
 std::optional<HistoryPress> history_press_;
 bool touch_blocked_=false,edge_tap_only_=false;std::set<int>key_touch_contacts_;
 base::WeakPtr<views::View>key_touch_target_;views::Widget widget;
 views::View*hit=nullptr;gfx::Point queried;
 views::Widget*GetWidget(){return&widget;}
 views::View*GetEventHandlerForPoint(gfx::Point p){queried=p;return hit;}
};
PRODUCTION
}
int main(){
 using ui::EventType;pen::LocalKeyboardView keyboard;pen::LocalKeyboardButton key;
 views::View label;label.up=&key;key.up=&keyboard;keyboard.hit=&label;
 ui::TouchEvent down{EventType::kTouchPressed,{1},{40,30},{}};
 assert(keyboard.HandleTouch(&down));
 assert(key.calls==1&&keyboard.queried.x()==30&&keyboard.queried.y()==40);
 assert(key.last.x()==20&&key.last.y()==20);
 keyboard.hit=&keyboard; // Moving off the hit target keeps the same weak owner.
 auto move=down;move.kind=EventType::kTouchMoved;move.root={45,35};
 assert(keyboard.HandleTouch(&move)&&key.calls==2&&key.last.x()==25&&key.last.y()==15);
 auto up=move;up.kind=EventType::kTouchReleased;
 assert(keyboard.HandleTouch(&up)&&key.calls==3&&!keyboard.key_touch_target_);
 assert(!keyboard.HandleTouch(&up)); // Duplicate terminal cannot dispatch.
 keyboard.hit=&label;keyboard.HandleTouch(&down);key.token.reset();
 assert(keyboard.HandleTouch(&up)&&key.calls==4); // Destroyed target, no dereference.
 keyboard.hit=&keyboard;assert(!keyboard.HandleTouch(&down)); // Preview owns gestures.
 key.token=std::make_shared<int>(0);keyboard.hit=&label;keyboard.HandleTouch(&down);
 keyboard.touch_blocked_=true;keyboard.key_touch_target_.reset();
 auto second=down;second.pointer.id=2;keyboard.HandleTouch(&second);
 auto second_up=second;second_up.kind=EventType::kTouchReleased;
 keyboard.HandleTouch(&up);keyboard.touch_blocked_=false;keyboard.HandleTouch(&second_up);
 assert(key.calls==5&&keyboard.key_touch_contacts_.empty());
 views::ScrollView history;history.up=&keyboard;key.up=&history;keyboard.history_scroll_=&history;
 history.offset=40;keyboard.hit=&key;
 assert(keyboard.HandleTouch(&down));assert(key.calls==6);
 move.root={70,30};assert(keyboard.HandleTouch(&move));
 assert(history.offset==70&&key.calls==6&&key.cancels==1);
 up.root=down.root;assert(keyboard.HandleTouch(&up));
 assert(history.offset==40&&key.calls==6&&!keyboard.history_press_); // reverse, not Paste
 assert(keyboard.HandleTouch(&down)&&keyboard.HandleTouch(&up)&&key.calls==8);
 keyboard.hit=&history; // A drag may also start in the padding between rows.
 assert(keyboard.HandleTouch(&down)&&keyboard.HandleTouch(&move)&&history.offset==70);
 up.kind=EventType::kTouchCancelled;
 assert(keyboard.HandleTouch(&up)&&!keyboard.history_press_&&key.calls==8);
 keyboard.hit=&key;
 assert(keyboard.HandleTouch(&down));
 up=down;up.kind=EventType::kTouchReleased;up.root.py+=25;
 assert(keyboard.HandleTouch(&up)&&key.calls==9&&history.offset==70);
 assert(!keyboard.HandleTouch(&up)); // Horizontal slip at release is not a tap.
}
'''
with tempfile.TemporaryDirectory(prefix='keyboard-routing-') as temporary:
    root = Path(temporary)
    source = root/'test.cc'
    source.write_text(fixture.replace('PRODUCTION', production))
    binary = root/'test'
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie',str(source),'-o',str(binary)],
        check=True,timeout=45)
    subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Production raw-key routing: capture, stale UP, cancellation and clipboard drag versus tap passed; Views boundary mocked')
