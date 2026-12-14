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
// Production PageCanvasView; Views, timing and native surfaces are test seams.
#include "pen_page_canvas.h"
#include <cassert>
#include <functional>
#include <iostream>
#include <memory>
#include <utility>
#include <vector>
template<class T> using raw_ptr=T*;
namespace gfx {
struct Point {
  int x_=0,y_=0;
  Point()=default;Point(int x,int y):x_(x),y_(y){}
  int x()const{return x_;}int y()const{return y_;}
};
struct Rect {
  int x_=0,y_=0,w_=0,h_=0;
  int x()const{return x_;}int y()const{return y_;}
  int width()const{return w_;}int height()const{return h_;}
  int bottom()const{return y_+h_;}
  bool Contains(Point p)const{return p.x()>=x_ && p.x()<x_+w_ && p.y()>=y_ && p.y()<bottom();}
};
struct Animation {static bool ShouldRenderRichAnimation(){return true;}};
struct AnimationDelegate {
  virtual ~AnimationDelegate()=default;
  virtual void AnimationProgressed(const Animation*)=0;
  virtual void AnimationEnded(const Animation*)=0;
};
struct SlideAnimation:Animation {
  AnimationDelegate* delegate;
  double value=0,target=0;bool running=false;
  explicit SlideAnimation(AnimationDelegate* d):delegate(d){}
  void SetSlideDuration(int){}
  void Reset(double v){value=target=v;running=false;}
  bool is_animating()const{return running;}
  double GetCurrentValue()const{return value;}
  void Show(){target=1;running=true;}void Hide(){target=0;running=true;}
  void Step(double v,bool finish=false){value=v;if(finish){running=false;delegate->AnimationEnded(this);}else delegate->AnimationProgressed(this);}
};
}
namespace base {
inline int Milliseconds(int v){return v;}
template<class T> T* Unretained(T* pointer){return pointer;}
template<class Signature> struct RepeatingCallback;
template<class R,class... Args> struct RepeatingCallback<R(Args...)> {
  std::function<R(Args...)> function;
  template<class F> RepeatingCallback(F f):function(std::move(f)){}
  R Run(Args... args)const{return function(std::forward<Args>(args)...);}
};
template<class T,class... A> auto BindRepeating(void(T::*member)(A...),T* object){
  return [member,object](A... args){(object->*member)(std::forward<A>(args)...);};
}
struct CommandLine {
  static inline bool rounded=false;
  static CommandLine* ForCurrentProcess(){static CommandLine c;return &c;}
  bool HasSwitch(const char*)const{return rounded;}
};
}
namespace content {struct BrowserContext {};}
namespace views {
inline bool selection_active=false;
bool IsPenSelectionHandleActive(){return selection_active;}
struct Layer {void SetFillsBoundsOpaquely(bool){}void SetOpacity(float){}};
class View {
 public:
  struct PassKey {};
  virtual ~View()=default;
  virtual void Layout(PassKey){}
  template<class T> T* AddChildView(std::unique_ptr<T> child){
    T* result=child.get();result->parent=this;children.push_back(std::move(child));return result;
  }
  void SetBounds(int x,int y,int w,int h){if(w!=rect.w_ || h!=rect.h_)++resizes;rect={x,y,w,h};}
  void SetPosition(gfx::Point p){rect.x_=p.x();rect.y_=p.y();}
  int width()const{return rect.w_;}int height()const{return rect.h_;}
  int x()const{return rect.x_;}int y()const{return rect.y_;}
  const gfx::Rect& bounds()const{return rect;}
  gfx::Rect GetBoundsInScreen()const{auto r=rect;if(parent){auto p=parent->GetBoundsInScreen();r.x_+=p.x();r.y_+=p.y();}return r;}
  static void ConvertPointToTarget(const View* from,const View* to,gfx::Point* p){
    auto a=from->GetBoundsInScreen(),b=to->GetBoundsInScreen();*p={p->x()+a.x()-b.x(),p->y()+a.y()-b.y()};
  }
  void SetVisible(bool v){visible=v;}bool GetVisible()const{return visible;}
  void SetEnabled(bool){}void SetCanProcessEventsWithinSubtree(bool){}
  void SetBackground(int){}void SetPaintToLayer(){}Layer* layer(){return &layer_;}
  void InvalidateLayout(){++invalidations;}
  int resizes=0,invalidations=0;
 private:
  View* parent=nullptr;
  std::vector<std::unique_ptr<View>> children;
  gfx::Rect rect;
  bool visible=true;
  Layer layer_;
};
struct WebView:View {explicit WebView(content::BrowserContext*){}};
int CreateRoundedRectBackground(unsigned,int){return 1;}
}
template<class T> void LayoutSuperclass(views::View*){}
namespace pen {
int right_inset=0;
int PageToolsRightInset(){return right_inset;}
struct PageCanvasRail:views::View {
  int viewport=0,maximum=0,pan=0;
  explicit PageCanvasRail(base::RepeatingCallback<void(int)>){}
  void EndDrag(){}void SetPresentation(bool,const std::u16string&){}
  void Update(int h,int max,int p){viewport=h;maximum=max;pan=p;}
};
#define METADATA_HEADER(...)
#define protected public
#define private public
#include "actual-canvas.inc"
#undef private
#undef protected
}
int main(){
  int cases=0;
  constexpr std::array<std::array<int,2>,8> screens={{{960,266},{266,960},
      {936,280},{280,936},{568,1210},{1210,568},{640,260},{2048,600}}};
  for(auto [width,height]:screens)for(bool rounded:{false,true})
  for(int ratio:{0,1,2,3})for(bool fit:{false,true}) {
    const bool portrait=height>width;
    base::CommandLine::rounded=rounded;
    pen::right_inset=portrait?21:0;
    const auto chrome=pen::CapsuleBounds(width,height,0,150,230,40,true,true,rounded,false,
                                       pen::UsesLargeNavigation(width,height,rounded),0,-1,portrait);
    const int top=chrome.panel_top;
    int notifications=0;
    pen::PageCanvasView canvas(nullptr,[&](const gfx::Rect&){++notifications;},portrait);
    canvas.SetBounds(0,0,width,height);
    canvas.SetCanvasLayout(ratio,fit);
    canvas.SetCapsuleClearance(top);
    canvas.Layout({});
    auto* web=canvas.web();
    assert(canvas.viewport_top()==(portrait?top:0));
    assert(canvas.clip_->y()==(portrait?top:0));
    const int original_width=web->width(),original_height=web->height();
    const int before=web->resizes;
    canvas.SetHeadRevealed(true,true);
    if(!portrait){
      assert(canvas.top_clearance_.running);
      for(double frame:{.2,.5,.8}){
        canvas.top_clearance_.Step(frame);
        assert(web->resizes==before && canvas.viewport_top()==0);
        assert(web->y()==canvas.canvas_origin_y_+static_cast<int>(std::lround(top*frame)));
      }
      canvas.top_clearance_.Step(1,true);
      canvas.Layout({});
      assert(web->resizes<=before+1);
      assert(canvas.viewport_top()==(ratio?top:0));
    }else{
      assert(web->resizes==before && canvas.viewport_top()==top);
    }
    const int available=height-canvas.viewport_top();
    if(ratio && fit){
      const auto box=web->GetBoundsInScreen();
      assert(box.y()>=top && box.bottom()<=height);
      assert(!canvas.rail_->GetVisible());
    }
    const auto point=web->GetBoundsInScreen();
    const int hit_y=std::max(canvas.clip_->y(),point.y());
    assert(canvas.ContainsWebPoint({point.x()+web->width()/2,hit_y+1}));
    if(point.y()>0)assert(!canvas.ContainsWebPoint({point.x()+web->width()/2,point.y()-1}));
    const int fixed_size=web->resizes;
    for(int pan:{canvas.rail_->maximum/2,canvas.rail_->maximum}){
      canvas.SetPan(pan);
      assert(web->resizes==fixed_size);
      if(canvas.rail_->maximum){
        assert(!canvas.at_top());
        assert(canvas.rail_->viewport==available);
      }
    }
    if(canvas.rail_->maximum)assert(web->GetBoundsInScreen().bottom()==height);
    canvas.SetPan(0);assert(canvas.at_top());
    if(!portrait){
      // A selected handle pins both the native origin and committed viewport.
      views::selection_active=true;
      const int pinned_y=web->y(),pinned_top=canvas.viewport_top();
      canvas.SetHeadRevealed(false,false);canvas.Layout({});
      assert(web->y()==pinned_y && canvas.viewport_top()==pinned_top);
      views::selection_active=false;canvas.Layout({});
      assert(canvas.viewport_top()==0);
      assert(web->width()==original_width && web->height()==original_height);
      canvas.SetHeadRevealed(true,false);canvas.Layout({});
      const int resized=web->resizes;
      canvas.SetHeadRevealed(false,true);
      for(double frame:{.8,.5,.2}){
        canvas.top_clearance_.Step(frame);assert(web->resizes==resized);
      }
      canvas.top_clearance_.Step(0,true);canvas.Layout({});
      assert(web->width()==original_width && web->height()==original_height);
    }
    canvas.SetCapsuleClearance(0);canvas.Layout({});
    assert(canvas.viewport_top()==0 && canvas.clip_->y()==0);
    canvas.SetCapsuleClearance(top);canvas.Layout({});
    assert(canvas.viewport_top()==(portrait?top:0));
    canvas.SetKeyboardDocked(true);
    canvas.SetHeadRevealed(true,true);canvas.Layout({});
    assert(!canvas.top_clearance_.running);
    assert(notifications>0);
    ++cases;
  }
  std::cout<<"Actual PageCanvasView: "<<cases<<" orientation/ratio/fit/rounded scenarios passed\n";
}
