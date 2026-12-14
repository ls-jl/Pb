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
"""Execute the production fast path; preserve the general Unicode/style path."""
from pathlib import Path
import os
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
patch = (ROOT / 'chromium/patches/1030-uniform-ascii-layout.patch').read_text()
added = '\n'.join(line[1:] for line in patch.splitlines()
                  if line.startswith('+') and not line.startswith('+++'))
assert '1030-uniform-ascii-layout.patch' in (ROOT / 'chromium/patches/series').read_text().splitlines()
fixture = r'''
#include <algorithm>
#include <array>
#include <cassert>
#include <cstddef>
#include <random>
#include <string>
#include <utility>
#include <vector>
#define TRACE_EVENT0(category,name) ++traces
constexpr char16_t kEllipsisCodepoint=0x2026;
struct List {
  std::vector<std::pair<size_t,int>> values{{0,7}};
  size_t maximum=0;
  const auto& breaks()const{return values;}
};
struct Range {bool valid=false;bool IsValid()const{return valid;}};
struct Index {size_t text,display;bool operator==(const Index&)const=default;};
struct Text {
  std::u16string text_,layout_text_;
  std::vector<Index> text_to_display_indices_;
  bool obscured_=false,multiline_=true,layout_text_up_to_date_=false,fallback=false;
  Range composition_range_;
  size_t truncate_length_=10000,traces=0;
  List elidings_,colors_,baselines_,font_size_overrides_,resolved_typefaces_,
       fill_styles_,stroke_widths_,weights_;
  List layout_colors_,layout_baselines_,layout_font_size_overrides_,
       layout_resolved_typefaces_,layout_fill_styles_,layout_stroke_widths_,layout_weights_;
  std::array<List,4> styles_,layout_styles_;
  Text(){elidings_.values.front().second=0;}
  void UpdateLayoutStyleLengths(size_t n){
    for(auto* l:{&layout_colors_,&layout_baselines_,&layout_font_size_overrides_,
        &layout_resolved_typefaces_,&layout_fill_styles_,&layout_stroke_widths_,&layout_weights_})l->maximum=n;
    for(auto& l:layout_styles_)l.maximum=n;
  }
  void Update(){
    layout_text_.clear();text_to_display_indices_.clear();
    PRODUCTION
    fallback=true;
  }
};
void check(Text t){
  const auto input=t.text_;t.Update();
  assert(!t.fallback && t.layout_text_up_to_date_ && t.traces==1);
  std::u16string expected;std::vector<Index> mapping;
  // The existing per-grapheme algorithm specialized to its ASCII domain.
  for(size_t i=0;i<input.size();++i){
    mapping.push_back({i,expected.size()});
    const bool truncated=t.truncate_length_ &&
        (i+1>t.truncate_length_ || (i+1==t.truncate_length_ && i+1<input.size()));
    expected.push_back(truncated?kEllipsisCodepoint:input[i]);
    if(truncated)break;
  }
  assert(t.text_==input && t.layout_text_==expected && t.text_to_display_indices_==mapping);
  const std::array<std::pair<const List*,const List*>,7> lists{{
    {&t.colors_,&t.layout_colors_},{&t.baselines_,&t.layout_baselines_},
    {&t.font_size_overrides_,&t.layout_font_size_overrides_},
    {&t.resolved_typefaces_,&t.layout_resolved_typefaces_},
    {&t.fill_styles_,&t.layout_fill_styles_},{&t.stroke_widths_,&t.layout_stroke_widths_},
    {&t.weights_,&t.layout_weights_}}};
  for(const auto& [before,after]:lists){
    assert(before->values==after->values && after->maximum==expected.size());
  }
  for(size_t i=0;i<t.styles_.size();++i)
    assert(t.styles_[i].values==t.layout_styles_[i].values && t.layout_styles_[i].maximum==expected.size());
}
void general(Text t){t.Update();assert(t.fallback && !t.layout_text_up_to_date_ && !t.traces);}
int main(){
  std::mt19937 random(1030);
  for(size_t length:std::array<size_t,9>{1,2,27,4000,9999,10000,10001,16000,32768}){
    Text t;t.text_.resize(length);
    for(auto& c:t.text_)c=(random()%15==0)?u'\n':char16_t(32+random()%95);
    for(size_t limit:std::array<size_t,7>{0,1,2,31,9999,10000,32768}){
      t.truncate_length_=limit;check(t);
    }
    std::replace(t.text_.begin(),t.text_.end(),u'\n',u' ');
    t.multiline_=false;check(t);
  }
  for(int n=0;n<1000;++n){
    Text t;t.text_.assign(1+random()%1024,u'a');t.truncate_length_=random()%1200;
    t.colors_.values.front().second=n;
    for(auto& style:t.styles_)style.values.front().second=random()%8;
    check(t);
  }
  Text plain;plain.text_=u"ASCII\nparagraph";check(plain);
  auto t=plain;t.multiline_=false;general(t);
  for(const auto& s:{u"",u"\r\n",u"tab\t",u"\x7f",u"\u4e2d\u6587",u"e\u0301",u"\u05d0\u05d1",
      u"\U0001f44d\U0001f3fd",u"\U0001f468\u200d\U0001f469\u200d\U0001f467"}){
    t=plain;t.text_=s;general(t);
  }
  t=plain;t.text_+=char16_t(0xd800);general(t);
  t=plain;t.obscured_=true;general(t);
  t=plain;t.composition_range_.valid=true;general(t);
  t=plain;t.elidings_.values.front().second=1;general(t);
  for(size_t i=0;i<12;++i){
    t=plain;
    const std::array<List*,12> all{{&t.elidings_,&t.colors_,&t.baselines_,&t.font_size_overrides_,
      &t.resolved_typefaces_,&t.fill_styles_,&t.stroke_widths_,&t.weights_,
      &t.styles_[0],&t.styles_[1],&t.styles_[2],&t.styles_[3]}};
    all[i]->values.push_back({3,9});general(t);
  }
}
'''.replace('PRODUCTION', added)
with tempfile.TemporaryDirectory(prefix='pb-uniform-layout-') as temporary:
    source = Path(temporary) / 'test.cc'
    binary = Path(temporary) / 'test'
    source.write_text(fixture)
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                    str(source), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, env=dict(os.environ,
                   ASAN_OPTIONS='detect_leaks=1:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Production ASCII layout: mappings, truncation, styles and Unicode/control/password fallbacks passed ASan/UBSan')
