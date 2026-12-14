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
"""Execute the patched scroll-restoration block; DOM/layout effects are fakes."""
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

PROJECT = Path(__file__).resolve().parents[2]
PATCHES = PROJECT / 'chromium/patches'
added = '\n'.join(line[1:] for line in
    (PATCHES / '0820-native-internal-page-presentation.patch').read_text().splitlines()
    if line.startswith('+') and not line.startswith('+++'))
production = method(added, 'bool PresentPenInternalPage(')
fixture = r'''
#include <algorithm>
#include <cassert>
#include <cstdint>
#include <map>
#include <string>
#include <vector>
struct List {};
struct Scroller {
  double value=0,maximum=1000;
  double scrollTop()const{return value;}
  void setScrollTop(double offset){value=std::clamp(offset,0.,maximum);}
};
struct Rect {double y;double top()const{return y;}};
struct Element {
  List* parent;Scroller* scroller;double absolute_top,layout_anchor_delta=0;
  Rect rect{};
  List* parentNode(){return parent;}
  Rect* GetBoundingClientRect(){
    scroller->setScrollTop(scroller->scrollTop()+layout_anchor_delta);
    layout_anchor_delta=0;rect.y=absolute_top-scroller->scrollTop();return &rect;
  }
};
struct Document {
  std::map<std::string,Element*> nodes;
  Element* getElementById(const std::string& id){auto it=nodes.find(id);return it==nodes.end()?nullptr:it->second;}
};
struct Position {std::string id;double top;};
void Restore(Document& doc,List* list,Scroller* scrolling,double scroll,
             const std::vector<Position>& previous,size_t anchor,bool found=true){
  PRODUCTION_RESTORE
}
int main(){
  List list,foreign;
  for(double automatic:{0.,28.}) {
    Scroller scroll{240};Element row{&list,&scroll,280,automatic};Document doc{{{"a",&row}}};
    Restore(doc,&list,&scroll,240,{{"a",12}},0);
    assert(scroll.value==268 && row.GetBoundingClientRect()->top()==12);
  }
  { // A transient layout clamp must not be added to the old offset twice.
    Scroller scroll{0};Element row{&list,&scroll,252};Document doc{{{"a",&row}}};
    Restore(doc,&list,&scroll,240,{{"a",12}},0);assert(scroll.value==240);
  }
  { // Deleted anchor: preserve the nearest surviving row's screen position.
    Scroller scroll{240};Element row{&list,&scroll,320,20};Document doc{{{"b",&row}}};
    Restore(doc,&list,&scroll,240,{{"a",-20},{"b",28},{"c",76}},0);
    assert(scroll.value==292 && row.GetBoundingClientRect()->top()==28);
  }
  { // New content cannot preserve a position beyond its real scroll extent.
    Scroller scroll{80,80};Element row{&list,&scroll,76};Document doc{{{"a",&row}}};
    Restore(doc,&list,&scroll,240,{{"a",-4}},0);assert(scroll.value==80);
  }
  {
    Scroller scroll{0};Document doc;
    Restore(doc,&list,&scroll,240,{{"gone",12}},0);assert(scroll.value==240);
    scroll.maximum=100;Restore(doc,&list,&scroll,240,{{"gone",12}},0);assert(scroll.value==100);
    Restore(doc,&list,&scroll,0,{{"gone",12}},0);assert(scroll.value==0);
  }
  {
    Scroller scroll{0};Element row{&foreign,&scroll,900};Document doc{{{"a",&row}}};
    Restore(doc,&list,&scroll,240,{{"a",12}},0);assert(scroll.value==240);
  }
}
'''
with tempfile.TemporaryDirectory(prefix='internal-page-scroll-') as name:
    root = Path(name)
    source = root / 'third_party/blink/renderer/core/exported/web_element.cc'
    source.parent.mkdir(parents=True)
    source.write_text(production)
    subprocess.run(['git', 'apply', str(PATCHES / '0870-preserve-internal-page-scroll-position.patch')],
                   cwd=root, check=True, timeout=15)
    restore = method(source.read_text(), 'if (scrolling)')
    path, binary = root / 'test.cc', root / 'test'
    path.write_text(fixture.replace('PRODUCTION_RESTORE', restore))
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie', str(path), '-o', str(binary)],
                   check=True, timeout=60)
    subprocess.run([str(binary)], check=True, timeout=15, env=dict(os.environ,
                   ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Production internal scroll restore: anchored/unanchored layout, transient clamp, '
      'removed rows, shorter documents and page-top retention passed; DOM boundary mocked')
