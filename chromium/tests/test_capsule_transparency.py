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
paint = method(source, 'void Paint(gfx::Canvas* canvas, views::View* view) const override')
paint = paint.replace(' const override', ' const')
style = method(source, 'void StyleCapsuleSurface(')
fixture = r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <functional>
#include <memory>
#include <utility>
using SkColor=uint32_t;
constexpr SkColor SK_ColorTRANSPARENT=0;
SkColor SkColorSetARGB(unsigned a,unsigned r,unsigned g,unsigned b){return a<<24|r<<16|g<<8|b;}
enum class SkBlendMode{kSrc};
namespace base{using RepeatingClosure=std::function<void()>;}
namespace cc{struct PaintFlags{
  enum Style{kStroke_Style};SkColor color=0;
  void setAntiAlias(bool){}void setColor(SkColor c){color=c;}
  void setStyle(Style){}void setStrokeWidth(float){}
};}
namespace gfx{
struct RectF{RectF(int){}void Inset(float){}};
struct FontList{explicit FontList(const char*){}};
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
  SkColor background=0xff000000;
  void SetBackgroundColor(SkColor c){background=c;}
  void SetFontList(gfx::FontList){}
};}
class CapsuleBackground{
 public:explicit CapsuleBackground(bool dark):dark_(dark){}
  PRODUCTION_PAINT
 private:bool dark_;
};
class CapsuleAddressField:public views::Textfield{
 public:explicit CapsuleAddressField(base::RepeatingClosure);
 private:base::RepeatingClosure expand_;
};
PRODUCTION_CONSTRUCTOR
PRODUCTION_STYLE
int main(){
  CapsuleAddressField field([]{});
  assert(field.layer()&&!field.layer()->opaque&&field.background==0);
  for(bool dark:{false,true,false}){
    views::View view;StyleCapsuleSurface(&view,dark,true);
    assert(view.layer()&&!view.layer()->opaque&&view.layer()->masks&&view.layer()->blur==14);
    CapsuleBackground background(dark);gfx::Canvas canvas;
    for(int i=0;i<20;++i){canvas.clear_before_draw=false;background.Paint(&canvas,&view);}
    assert(canvas.clears==20&&canvas.draws==40);
  }
}
'''.replace('PRODUCTION_PAINT', paint).replace('PRODUCTION_CONSTRUCTOR', constructor).replace('PRODUCTION_STYLE', style)
with tempfile.TemporaryDirectory(prefix='pen-capsule-layer-') as temporary:
    directory = Path(temporary)
    cc = directory/'test.cc'
    cc.write_text(fixture)
    binary = directory/'test'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie', str(cc), '-o', str(binary)], check=True, timeout=30)
    subprocess.run([binary], check=True, timeout=10)
print('Actual capsule constructor/background: transparent first layer and clearing every repaint pass (ASan/UBSan)')
