"""Production modal targeting; root fallback and coordinate conversion are fakes."""
from pathlib import Path
import os
import subprocess
import tempfile
from test_local_keyboard_press import block_end

ROOT=Path(__file__).resolve().parents[2]
text=(ROOT/'chromium/embedder/pen_local_keyboard_view.cc').read_text()
start=text.index('class KeyboardTargetDelegate final')
production=text[start:block_end(text,text.index('{',start))]+';'
fixture=r'''
#include <cassert>
#include <utility>
template<class T>using raw_ptr=T*;
namespace gfx {
struct Point{int x,y;};struct Rect{int x,y,w,h;Point CenterPoint()const{return{x+w/2,y+h/2};}};
}
namespace base {template<class T>class WeakPtr{
 T* p_;public:WeakPtr(T*p=nullptr):p_(p){}explicit operator bool()const{return p_;}
 T*get()const{return p_;}T*operator->()const{return p_;}
};}
namespace views {
struct ViewTargeterDelegate;
struct View{
 bool drawn=true,rotated=false;int x=20,y=30,w=100,h=60,calls=0;
 gfx::Point last{0,0};View*leaf=nullptr;
 ViewTargeterDelegate*targeter=nullptr;
 bool IsDrawn()const{return drawn;}bool HitTestPoint(gfx::Point p)const{return p.x>=0&&p.y>=0&&p.x<w&&p.y<h;}
 View*GetEventHandlerForPoint(gfx::Point p);
 static void ConvertPointToTarget(View*,View*target,gfx::Point*p){
  p->x-=target->x;p->y-=target->y;
  if(target->rotated){int old=p->x;p->x=p->y;p->y=target->h-old;}
 }
};
struct ViewTargeterDelegate{
 int root_fallbacks=0,child_fallbacks=0;virtual~ViewTargeterDelegate()=default;
 virtual View*TargetForRect(View*root,const gfx::Rect&){
  if(root->leaf){++child_fallbacks;return root->leaf;}
  ++root_fallbacks;return root;
 }
};
View*View::GetEventHandlerForPoint(gfx::Point p){
 ++calls;last=p;
 // Actual Views children reuse the root targeter unless they install one.
 return targeter->TargetForRect(this,{p.x,p.y,1,1});
}
}
PRODUCTION
int main(){
 views::View root,keyboard,leaf;keyboard.leaf=&leaf;
 KeyboardTargetDelegate modal{&root,base::WeakPtr<views::View>(&keyboard)};
 keyboard.targeter=&modal;
 assert(modal.TargetForRect(&root,{25,35,150,100})==&leaf);
 assert(modal.root_fallbacks==0&&modal.child_fallbacks==1&&keyboard.last.x==80&&keyboard.last.y==55);
 assert(modal.TargetForRect(&root,{200,200,1,1})==&root&&modal.root_fallbacks==1);
 keyboard.drawn=false;
 assert(modal.TargetForRect(&root,{25,35,150,100})==&root&&modal.root_fallbacks==2);
 keyboard.drawn=true;keyboard.rotated=true;
 assert(modal.TargetForRect(&root,{70,70,1,1})==&leaf);
 assert(keyboard.last.x==40&&keyboard.last.y==10&&modal.root_fallbacks==2&&modal.child_fallbacks==2);
 KeyboardTargetDelegate missing{&root,base::WeakPtr<views::View>()};
 assert(missing.TargetForRect(&root,{25,35,150,100})==&root&&missing.root_fallbacks==1);
}
'''
with tempfile.TemporaryDirectory(prefix='keyboard-targeting-') as temporary:
    root=Path(temporary);source=root/'test.cc';source.write_text(fixture.replace('PRODUCTION',production))
    binary=root/'test'
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie',str(source),'-o',str(binary)],check=True,timeout=45)
    subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Production modal targeter: large contacts stay inside keyboard, hidden/missing fallback, single coordinate conversion passed')
