"""Actual candidate press handlers; Views/hit testing are explicit host fakes."""
import os
from pathlib import Path
import re
import subprocess
import tempfile
from test_local_keyboard_press import block_end

ROOT=Path(__file__).resolve().parents[2]
source=(ROOT/'chromium/embedder/pen_local_keyboard_view.cc').read_text()
start=source.index('class LocalKeyboardCandidates final')
body=source[start:block_end(source,source.index('{',start))]
methods=[]
for name in ('OnMousePressed','OnMouseReleased','OnMouseCaptureLost','OnGestureEvent','ClearPress','Choose'):
    found=re.search(r'\b(?:bool|void) '+name+r'\(',body)
    assert found,name
    end=block_end(body,body.index('{',found.start()))
    text=body[found.start():end].replace(' override','')
    methods.append(text.replace(name+'(', 'Candidate::'+name+'(',1))
fixture=r'''
#include "pen_local_keyboard_layout.h"
#include <cassert>
#include <cstdlib>
#include <functional>
#include <iostream>
struct Log {template<class T>Log&operator<<(const T&){return *this;}};
#define LOG(level) Log()
namespace gfx {struct Point{int x=0,y=0;};}
namespace ui {
constexpr int EF_FROM_TOUCH=1,EF_IS_SYNTHESIZED=2;
enum class EventType{kGestureTapDown,kGestureTap,kGestureTapCancel,kGestureScrollBegin};
struct MouseEvent {int mask=0;bool left=true;int flags()const{return mask;}
 bool IsOnlyLeftMouseButton()const{return left;}gfx::Point location()const{return {};}};
struct GestureEvent {EventType value;bool handled=false;EventType type()const{return value;}
 gfx::Point location()const{return {};}void SetHandled(){handled=true;}};
}
struct Callback {std::function<void(uint64_t,size_t)>fn;
 explicit operator bool()const{return bool(fn);}void Run(uint64_t r,size_t i){fn(r,i);}};
struct Candidate {
 pen::LocalKeyboardChoicePress pressed_;uint64_t revision_=7;bool busy_=false;
 int calls=0;Callback choose_{[this](uint64_t r,size_t i){assert(r==7&&i==0);++calls;}};
 std::optional<size_t>Hit(gfx::Point){return busy_?std::nullopt:std::optional<size_t>(0);}
 void SchedulePaint(){}void ClearPress();void Choose(gfx::Point);
 bool OnMousePressed(const ui::MouseEvent&);void OnMouseReleased(const ui::MouseEvent&);
 void OnMouseCaptureLost();void OnGestureEvent(ui::GestureEvent*);
 void event(ui::EventType t){ui::GestureEvent e{t};OnGestureEvent(&e);}
};
PRODUCTION
int main(){
 for(int mask:{ui::EF_FROM_TOUCH,ui::EF_IS_SYNTHESIZED,ui::EF_FROM_TOUCH|ui::EF_IS_SYNTHESIZED}){
  Candidate c;c.event(ui::EventType::kGestureTapDown);
  assert(!c.OnMousePressed(ui::MouseEvent{mask}));c.OnMouseReleased(ui::MouseEvent{mask});
  assert(c.calls==0&&c.pressed_.Matches(0,7));
  c.event(ui::EventType::kGestureTap);assert(c.calls==1);
 }
 Candidate mouse;assert(mouse.OnMousePressed({}));mouse.OnMouseReleased({});assert(mouse.calls==1);
 for(auto cancel:{ui::EventType::kGestureTapCancel,ui::EventType::kGestureScrollBegin}){
  Candidate c;c.event(ui::EventType::kGestureTapDown);c.event(cancel);
  c.event(ui::EventType::kGestureTap);assert(c.calls==0);
 }
 Candidate old;old.event(ui::EventType::kGestureTapDown);++old.revision_;
 old.event(ui::EventType::kGestureTap);assert(old.calls==0);
 Candidate lost;lost.event(ui::EventType::kGestureTapDown);lost.OnMouseCaptureLost();
 lost.event(ui::EventType::kGestureTap);assert(lost.calls==0);
 Candidate busy;busy.busy_=true;busy.event(ui::EventType::kGestureTapDown);
 busy.event(ui::EventType::kGestureTap);assert(busy.calls==0);
 std::cout<<"Actual candidate handlers: touch/mouse isolation, zero-index choice, stale revision/cancel/capture/busy passed\n";
}
'''
with tempfile.TemporaryDirectory(prefix='keyboard-candidates-') as temporary:
    root=Path(temporary);test=root/'test.cc';test.write_text(fixture.replace('PRODUCTION','\n'.join(methods)))
    binary=root/'test'
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie',
        '-I'+str(ROOT/'chromium/embedder'),str(test),'-o',str(binary)],check=True,timeout=45)
    subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
