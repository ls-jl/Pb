"""Production patch's conservative glyph-run culling, with font/canvas seams."""
from pathlib import Path
import os,subprocess,tempfile
ROOT=Path(__file__).resolve().parents[2]
patch=(ROOT/'chromium/patches/0980-cull-clipped-plain-glyph-runs.patch').read_text()
hunk=patch.split('@@ -365,6 +367,37 @@\n',1)[1]
body='\n'.join(line[1:] for line in hunk.splitlines() if line.startswith((' ','+')))
body=body.split('  SkTextBlobBuilder builder;',1)[0]+'  ++draws;\n}\n'
fixture=r'''
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <limits>
#include <span>
#include <vector>
using SkScalar=float;
struct SkPoint {float value;float y()const{return value;}};
struct SkRect {float a=0,b=100;float top()const{return a;}float bottom()const{return b;}};
struct SkFontMetrics {float fTop=-20,fBottom=8;bool known=true;bool hasBounds()const{return known;}};
namespace base {
using std::span;
struct CommandLine {
 static inline bool pen=true;
 static bool InitializedForCurrentProcess(){return true;}
 static CommandLine* ForCurrentProcess(){static CommandLine c;return &c;}
 bool HasSwitch(const char*)const{return pen;}
};
}
namespace cc {struct PaintFlags {
 enum Style{kFill_Style,kStroke_Style};Style style=kFill_Style;
 bool looper=false,image=false,path=false;
 Style getStyle()const{return style;}
 bool getLooper()const{return looper;}bool getImageFilter()const{return image;}
 bool getPathEffect()const{return path;}
};}
#define UNSAFE_TODO(...) __VA_ARGS__
struct Font {SkFontMetrics metrics;void getMetrics(SkFontMetrics* p)const{*p=metrics;}};
struct Canvas {SkRect clip;bool known=true;bool getLocalClipBounds(SkRect* r)const{*r=clip;return known;}};
struct SkiaTextRenderer {
 cc::PaintFlags flags_;Font font_;Canvas canvas;Canvas* canvas_skia_=&canvas;int draws=0;
 void DrawPosText(const SkPoint*,const uint16_t*,size_t);
};
PRODUCTION
int main(int argc,char**) {
 base::CommandLine::pen=argc==1;
 SkiaTextRenderer r;uint16_t glyph=1;
 const auto draw=[&](float y){SkPoint p{y};r.DrawPosText(&p,&glyph,1);};
 draw(-100);draw(200);
 assert(r.draws==(argc==1?0:2));
 const int start=r.draws;
 for(float y:{-8.f,0.f,50.f,100.f,120.f,121.f})draw(y);
 assert(r.draws==start+6); // Inclusive, antialiased boundary and overshoot.
 for(int effect=0;effect<4;++effect) {
  r.flags_={};
  if(effect==0)r.flags_.looper=true;
  if(effect==1)r.flags_.image=true;
  if(effect==2)r.flags_.path=true;
  if(effect==3)r.flags_.style=cc::PaintFlags::kStroke_Style;
  const int before=r.draws;draw(500);assert(r.draws==before+1);
 }
 r.flags_={};r.font_.metrics.known=false;
 int before=r.draws;draw(500);assert(r.draws==before+1);
 r.font_.metrics.known=true;r.canvas.known=false;
 before=r.draws;draw(500);assert(r.draws==before+1);
 r.canvas.known=true;
 before=r.draws;draw(std::numeric_limits<float>::quiet_NaN());assert(r.draws==before+1);
 before=r.draws;draw(std::numeric_limits<float>::infinity());assert(r.draws==before+1);
 std::vector<SkPoint> combining(32768,SkPoint{500});combining.back().value=20;
 before=r.draws;r.DrawPosText(combining.data(),&glyph,combining.size());assert(r.draws==before+1);
 // A translated local clip (scrolling) must be used, not the screen origin.
 r.canvas.clip={1000,1100};before=r.draws;draw(1050);assert(r.draws==before+1);
 return 0;
}
'''.replace('PRODUCTION',body)
with tempfile.TemporaryDirectory(prefix='pb-visible-glyphs-') as tmp:
 source=Path(tmp)/'test.cc';binary=Path(tmp)/'test';source.write_text(fixture)
 subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
  '-Wno-unused-parameter','-fsanitize=address,undefined','-fno-pie','-no-pie',str(source),'-o',str(binary)],check=True)
 for args in ([],['upstream']):subprocess.run([str(binary),*args],check=True,
  env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Production glyph culling: clipped/visible/combining bounds, effects, invalid metrics, scrolling and upstream fallback passed')
