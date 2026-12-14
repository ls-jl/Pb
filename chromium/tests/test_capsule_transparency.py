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
"""Execute real layer initialization/background painting with bounded Views seams.

Not a compositor/pixel/device acceptance test.
"""
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

root = Path(__file__).resolve().parents[2]
source = (root/'chromium/embedder/pen_chrome_controls.cc').read_text()
constructor = method(source, 'CapsuleAddressField::CapsuleAddressField(')
address_font = method(source, 'gfx::FontList AddressFont(')
paint = method(source, 'void Paint(gfx::Canvas* canvas, views::View* view) const override')
paint = paint.replace(' const override', ' const')
style = method(source, 'void StyleCapsuleSurface(')
address_input = '\n'.join(method(source, f'{result} CapsuleAddressField::{name}(')
    for result, name in (('void', 'SetPresentation'), ('bool', 'OnMousePressed'),
        ('bool', 'OnMouseDragged'), ('void', 'OnMouseReleased'), ('void', 'OnMouseCaptureLost'),
        ('void', 'OnGestureEvent'), ('void', 'OnFocus')))
fixture = r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <utility>
#include "pen_capsule.h"
using pen::CapsuleFillAlpha;
using SkColor=uint32_t;
constexpr SkColor SK_ColorTRANSPARENT=0;
SkColor SkColorSetARGB(unsigned a,unsigned r,unsigned g,unsigned b){return a<<24|r<<16|g<<8|b;}
enum class SkBlendMode{kSrc};
namespace base{struct RepeatingClosure{
  template<typename Callback> RepeatingClosure(Callback run):callback(std::move(run)){}
  void Run(){callback();}
  std::function<void()> callback;
};}
namespace ui{
enum class EventType{kGestureTapDown,kGestureTap,kGestureEnd,kGestureLongPress};
constexpr int EF_LEFT_MOUSE_BUTTON=1;
struct MouseEvent{int flags=1;int where=0;int changed_button_flags()const{return flags;}
  int location()const{return where;}};
struct GestureEvent{EventType kind;bool handled=false;EventType type()const{return kind;}
  void SetHandled(){handled=true;}};
}
namespace cc{struct PaintFlags{
  enum Style{kStroke_Style};SkColor color=0;
  void setAntiAlias(bool){}void setColor(SkColor c){color=c;}
  void setStyle(Style){}void setStrokeWidth(float){}
};}
namespace gfx{
struct RectF{RectF(int){}void Inset(float){}};
struct FontList{explicit FontList(const std::string&){}};
struct Canvas{
  unsigned clears=0,draws=0;bool clear_before_draw=false;
  void DrawColor(SkColor c,SkBlendMode m){assert(c==0&&m==SkBlendMode::kSrc);++clears;clear_before_draw=true;}
  void DrawRoundRect(RectF,float,const cc::PaintFlags&){assert(clear_before_draw);++draws;}
};}
struct Layer{
  bool opaque=true,masks=false;int blur=0;
  void SetFillsBoundsOpaquely(bool v){opaque=v;}
  void SetBackgroundBlur(int v){blur=v;}void SetMasksToBounds(bool v){masks=v;}
};
class CapsuleBackground;
namespace views{
struct View{
  Layer backing;bool layered=false;
  void SetPaintToLayer(){layered=true;}Layer* layer(){return layered?&backing:nullptr;}
  void SetBackground(std::unique_ptr<CapsuleBackground>){}
  int height()const{return 26;}int GetLocalBounds()const{return 0;}
};
struct Textfield:View{
  enum class FocusBehavior{NEVER,ALWAYS};
  SkColor background=0xff000000;
  FocusBehavior focus=FocusBehavior::ALWAYS;
  int presses=0,drags=0,releases=0,gestures=0,focuses=0;
  void SetBackgroundColor(SkColor c){background=c;}
  void SetFontList(gfx::FontList){}
  void SetFocusBehavior(FocusBehavior v){focus=v;}
  int repaints=0;
  void SchedulePaint(){++repaints;}
  bool HitTestPoint(int where){return where==0;}
  bool OnMousePressed(const ui::MouseEvent&){++presses;return true;}
  bool OnMouseDragged(const ui::MouseEvent&){++drags;return true;}
  void OnMouseReleased(const ui::MouseEvent&){++releases;}
  void OnMouseCaptureLost(){}
  void OnGestureEvent(ui::GestureEvent*){++gestures;}
  void OnFocus(){++focuses;}
};}
class CapsuleBackground{
 public:explicit CapsuleBackground(bool dark):dark_(dark){}
  PRODUCTION_PAINT
 private:bool dark_;
};
class CapsuleAddressField:public views::Textfield{
 public:
  explicit CapsuleAddressField(base::RepeatingClosure,int navigation_height=40);
  void SetPresentation(bool,double,double,bool,bool);
  bool OnMousePressed(const ui::MouseEvent&);
  bool OnMouseDragged(const ui::MouseEvent&);
  void OnMouseReleased(const ui::MouseEvent&);
  void OnMouseCaptureLost();
  void OnGestureEvent(ui::GestureEvent*);
  void OnFocus();
 private:base::RepeatingClosure expand_;
  const int navigation_height_;
  bool dark_=false,scheme_allowed_=true,editable_=false;
  bool mouse_expand_only_=false,gesture_expand_only_=false;
  double progress_=1,optional_=0;
};
PRODUCTION_FONT
PRODUCTION_CONSTRUCTOR
PRODUCTION_ADDRESS_INPUT
PRODUCTION_STYLE
int main(){
  int opens=0;
  CapsuleAddressField field([&]{++opens;});
  assert(field.layer()&&!field.layer()->opaque&&field.background==0);
  using T=ui::EventType;
  using F=views::Textfield::FocusBehavior;
  auto gesture=[&](T type){ui::GestureEvent event{type};field.OnGestureEvent(&event);return event.handled;};
  field.OnFocus();
  assert(field.focus==F::NEVER && field.focuses==0);
  assert(gesture(T::kGestureTapDown) && gesture(T::kGestureTap));
  assert(opens==1 && field.gestures==0);
  field.SetPresentation(false,.4,.6,true,false);
  const int paints=field.repaints;
  field.SetPresentation(false,.4,.6,true,false);
  assert(field.repaints==paints);
  assert(gesture(T::kGestureTapDown));
  field.SetPresentation(false,0,1,true,true);
  assert(gesture(T::kGestureTap));
  assert(opens==2 && field.gestures==0);
  assert(!gesture(T::kGestureTapDown) && !gesture(T::kGestureTap));
  assert(field.focus==F::ALWAYS && field.gestures==2);
  field.OnFocus();assert(field.focuses==1);
  field.SetPresentation(false,1,0,false,false);
  assert(gesture(T::kGestureTapDown)&&gesture(T::kGestureLongPress)&&gesture(T::kGestureEnd));
  assert(opens==2);
  field.OnMousePressed({});
  field.SetPresentation(false,0,1,true,true);
  field.OnMouseDragged({});field.OnMouseReleased({});
  assert(opens==3 && !field.presses && !field.drags && !field.releases);
  field.OnMousePressed({});field.OnMouseReleased({});
  assert(opens==3 && field.presses==1 && field.releases==1);
  for(bool dark:{false,true,false}){
    views::View view;StyleCapsuleSurface(&view,dark,true);
    assert(view.layer()&&!view.layer()->opaque&&view.layer()->masks&&view.layer()->blur==14);
    CapsuleBackground background(dark);gfx::Canvas canvas;
    for(int i=0;i<20;++i){canvas.clear_before_draw=false;background.Paint(&canvas,&view);}
    assert(canvas.clears==20&&canvas.draws==40);
  }
}
'''.replace('PRODUCTION_PAINT', paint).replace('PRODUCTION_CONSTRUCTOR', constructor).replace(
    'PRODUCTION_FONT', address_font).replace(
    'PRODUCTION_STYLE', style).replace('PRODUCTION_ADDRESS_INPUT', address_input)
with tempfile.TemporaryDirectory(prefix='pen-capsule-layer-') as temporary:
    directory = Path(temporary)
    cc = directory/'test.cc'
    cc.write_text(fixture)
    binary = directory/'test'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
        '-I'+str(Path(__file__).resolve().parents[1]/'embedder'),
        str(cc), '-o', str(binary)], check=True, timeout=30)
    subprocess.run([binary], check=True, timeout=10)
print('Actual capsule: first-layer transparency and activation latched until release (ASan/UBSan)')
