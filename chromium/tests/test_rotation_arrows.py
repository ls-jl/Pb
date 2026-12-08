"""Run the actual circular-arrow source against a recording Canvas boundary."""
from pathlib import Path
import subprocess
import tempfile
from test_local_keyboard_press import block_end

root=Path(__file__).resolve().parents[2]
source=(root/'chromium/embedder/pen_window_menus.cc').read_text()
start=source.index('class RotationArrowSource final')
actual=source[start:block_end(source,source.index('{',start))]+';'
fixture=r'''
#include <cassert>
using SkColor=unsigned;
namespace vector_icons {constexpr int kRefreshIcon=1;}
namespace gfx {
struct Size {int w,h;Size(int x,int y):w(x),h(y){}int width()const{return w;}};
struct Vector2d {int x,y;Vector2d(int a,int b):x(a),y(b){}};
struct Canvas {int translate=0,scale=1,draws=0,width=0;SkColor color=0;
 void Translate(Vector2d v){assert(v.y==0);translate+=v.x;}
 void Scale(int x,int y){assert(y==1);scale*=x;}};
struct CanvasImageSource {Size size_;explicit CanvasImageSource(Size s):size_(s){}
 virtual ~CanvasImageSource()=default;virtual void Draw(Canvas*)=0;const Size& size()const{return size_;}};
void PaintVectorIcon(Canvas* c,int icon,int width,SkColor color){assert(icon==vector_icons::kRefreshIcon);++c->draws;c->width=width;c->color=color;}
}
ACTUAL
int main(){for(bool clockwise:{false,true})for(SkColor color:{0xff112233u,0xffddeeffu}){
 RotationArrowSource icon(clockwise,color);gfx::Canvas canvas;icon.Draw(&canvas);
 assert(canvas.draws==1&&canvas.width==22&&canvas.color==color);
 assert(canvas.scale==(clockwise?1:-1)&&canvas.translate==(clockwise?0:22));
}}
'''.replace('ACTUAL',actual).replace('#include <cassert>','#include <cassert>\n#include <initializer_list>')
with tempfile.TemporaryDirectory(prefix='pb-rotation-arrows-') as temporary:
    path=Path(temporary);(path/'test.cc').write_text(fixture)
    subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
        '-fno-pie','-no-pie',str(path/'test.cc'),'-o',str(path/'test')],check=True,timeout=30)
    subprocess.run([str(path/'test')],check=True,timeout=5)
assert 'rotation_layout,u"90' not in source
print('Production circular arrows: shared vector icon, mirrored counterclockwise, full-opacity theme colors and no numeric button labels passed')
