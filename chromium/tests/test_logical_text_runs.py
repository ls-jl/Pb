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
"""Actual patched lookup/Add/Reset bodies; equivalent ranges, logarithmic work."""
from pathlib import Path
import os,re,subprocess,tempfile
ROOT=Path(__file__).resolve().parents[2]
patch=(ROOT/'chromium/patches/0990-index-logical-text-runs.patch').read_text()
hunks=[]
for block in re.split(r'^@@.*@@\n',patch,flags=re.M)[1:]:
 lines=[]
 for line in block.splitlines():
  if line.startswith('diff --git'):break
  if line.startswith((' ','+')) and not line.startswith('+++'):lines.append(line[1:])
 hunks.append('\n'.join(lines))
add=hunks[0];add=add[add.index('  void Add('):add.index('  // Reset')]
reset=hunks[2];reset=reset[reset.index('void TextRunList::Reset()'):]
lookup=hunks[3]
fixture=r'''
#include <algorithm>
#include <cassert>
#include <cstddef>
#include <memory>
#include <random>
#include <vector>
struct Range {
 size_t a,b;static inline size_t reads=0;
 size_t start()const{++reads;return a;}size_t end()const{++reads;return b;}
 bool is_reversed()const{return a>b;}
};
struct TextRunHarfBuzz{Range range;};
struct TextRunList {
 std::vector<std::unique_ptr<TextRunHarfBuzz>> runs_;
 bool ranges_ordered_=true;float width_=0;
 ADD
 void Reset();size_t GetRunIndexAt(size_t)const;
};
RESET
LOOKUP
size_t linear(const TextRunList& list,size_t p) {
 for(size_t i=0;i<list.runs_.size();++i)if(list.runs_[i]->range.a<=p && list.runs_[i]->range.b>p)return i;
 return list.runs_.size();
}
void add(TextRunList& list,size_t a,size_t b){list.Add(std::make_unique<TextRunHarfBuzz>(Range{a,b}));}
int main(){
 TextRunList list;assert(list.GetRunIndexAt(0)==0);
 std::mt19937 random(9);size_t end=0;
 for(int i=0;i<4096;++i){size_t begin=end+random()%3;end=begin+random()%5;add(list,begin,end);}
 assert(list.ranges_ordered_);
 Range::reads=0;
 for(size_t p=0;p<=end+2;++p)assert(list.GetRunIndexAt(p)==linear(list,p));
 assert(Range::reads<(end+3)*16); // Includes match check; no per-word full scan.
 list.Reset();assert(list.ranges_ordered_ && list.runs_.empty());
 add(list,10,15);add(list,0,12);add(list,20,25);
 assert(!list.ranges_ordered_);
 for(size_t p=0;p<30;++p)assert(list.GetRunIndexAt(p)==linear(list,p));
 list.Reset();add(list,5,1);assert(!list.ranges_ordered_);
 for(size_t p=0;p<10;++p)assert(list.GetRunIndexAt(p)==linear(list,p));
 list.Reset();add(list,0,2);add(list,2,4);add(list,4,15);
 for(size_t p:{0,1,2,3,4,5,6,7,14,15,16})assert(list.GetRunIndexAt(p)==linear(list,p));
}
'''.replace('ADD',add).replace('RESET',reset).replace('LOOKUP',lookup)
with tempfile.TemporaryDirectory(prefix='pb-logical-runs-') as tmp:
 source=Path(tmp)/'test.cc';binary=Path(tmp)/'test';source.write_text(fixture)
 subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
  '-fsanitize=address,undefined','-fno-pie','-no-pie',str(source),'-o',str(binary)],check=True)
 subprocess.run([str(binary)],check=True,env=dict(os.environ,
  ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Actual logical-run indexing: ordered, gapped, empty, UTF16-sized, overlapping, reversed and reset semantics passed')
