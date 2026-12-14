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
"""Compare the actual pinned and patched range walker under ASan/UBSan.

The boundary fakes model iterator runs, not DOM/layout. Device text/selection
tests and the real Blink compile remain separate gates.
"""
from pathlib import Path
import os
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(os.environ.get('CHROMIUM_SOURCE',
    '/srv/Pb-build/research/chromium/chromium-150'))
relative = 'third_party/blink/renderer/core/editing/plain_text_range.cc'
original = subprocess.check_output(['git', '-C', str(SOURCE), 'show',
    'HEAD:' + relative], text=True)
patch = (ROOT / 'chromium/patches/0991-defer-plain-text-run-positions.patch').read_text()
patched = original
for hunk in re.split(r'^@@[^\n]*\n', patch, flags=re.M)[1:]:
    lines = hunk.splitlines()
    before = '\n'.join(line[1:] for line in lines if line.startswith((' ', '-'))) + '\n'
    after = '\n'.join(line[1:] for line in lines if line.startswith((' ', '+'))) + '\n'
    assert patched.count(before) == 1
    patched = patched.replace(before, after, 1)
begin = original.index('static Position CreatePositionInTextRun(')
end = original.index('\nPlainTextRange PlainTextRange::Create(', begin)
old_body = original[begin:end].replace('CreatePositionInTextRun', 'OldPositionInTextRun')
old_body = old_body.replace('PlainTextRange::CreateRangeFor', 'PlainTextRange::OldRangeFor')
new_body = patched[patched.index('static Position CreatePositionInTextRun('):]
new_body = new_body[:new_body.index('\nPlainTextRange PlainTextRange::Create(')]
fixture = r'''
#include <cassert>
#include <cstddef>
#include <random>
#include <vector>
using wtf_size_t = size_t;
#define DCHECK assert
struct Node { bool text; bool IsTextNode()const{return text;} };
struct Position {
 Node* node=nullptr; int offset=0;
 static inline size_t reads=0;
 Position()=default; Position(Node* n,int o):node(n),offset(o){}
 Node* ComputeContainerNode()const{return node;}
 int OffsetInContainerNode()const{return offset;}
 Position ToOffsetInAnchor()const{++reads;return *this;}
 bool IsNotNull()const{return node;}
 bool operator==(const Position&)const=default;
};
struct Run { int length; char character; bool atomic; Position start,end; };
struct ContainerNode:Node {
 mutable Node document{false}; std::vector<Run> runs;
 Node& GetDocument()const{return document;}
};
struct TextIteratorBehavior{};
struct EphemeralRange {
 Position start,end; const ContainerNode* scope=nullptr;
 EphemeralRange()=default;
 explicit EphemeralRange(Position p):start(p),end(p){}
 EphemeralRange(Position a,Position b):start(a),end(b){}
 static EphemeralRange RangeOfContents(const ContainerNode& n){EphemeralRange r;r.scope=&n;return r;}
 bool operator==(const EphemeralRange& r)const{return start==r.start&&end==r.end;}
};
struct TextIterator {
 const ContainerNode& scope; size_t index=0;
 TextIterator(EphemeralRange r,const TextIteratorBehavior&):scope(*r.scope){}
 bool AtEnd()const{return index>=scope.runs.size();}
 void Advance(){++index;}
 int length()const{return scope.runs[index].length;}
 char CharacterAt(int)const{return scope.runs[index].character;}
 bool IsInsideAtomicInlineElement()const{return scope.runs[index].atomic;}
 Node* CurrentContainer()const{return const_cast<ContainerNode*>(&scope);}
 Position StartPositionInCurrentContainer()const{++Position::reads;return scope.runs[index].start;}
 Position EndPositionInCurrentContainer()const{++Position::reads;return scope.runs[index].end;}
};
struct VisiblePosition { Position p; Position DeepEquivalent()const{return p;} };
VisiblePosition CreateVisiblePosition(Position p){return {p};}
VisiblePosition NextPositionOf(VisiblePosition p){++p.p.offset;return p;}
struct PlainTextRange {
 size_t a,b; size_t Start()const{return a;}size_t End()const{return b;}
 size_t length()const{return b-a;}bool IsNotNull()const{return true;}
 EphemeralRange CreateRangeFor(const ContainerNode&,const TextIteratorBehavior&)const;
 EphemeralRange OldRangeFor(const ContainerNode&,const TextIteratorBehavior&)const;
};
OLD_BODY
NEW_BODY
int main(){
 std::mt19937 random(71);Node text{true},nontext{false};TextIteratorBehavior behavior;
 for(int scenario=0;scenario<200;++scenario){
  ContainerNode scope;scope.text=false;size_t length=0;
  for(unsigned run=0;run<random()%35;++run){
   int len=random()%6;char ch="x\n\t"[random()%3];Node* node=random()%2?&text:&nontext;
   bool atomic=random()%3==0;int start=int(run*9);
   scope.runs.push_back({len,ch,atomic,{node,start},{node,start+len}});length+=len;
  }
  for(size_t a=0;a<length+5;++a)for(size_t b=a;b<length+5;++b){
   PlainTextRange range{a,b};
   assert(range.CreateRangeFor(scope,behavior)==range.OldRangeFor(scope,behavior));
  }
 }
 ContainerNode many;many.text=false;
 for(int i=0;i<4096;++i)many.runs.push_back({1,'x',false,{&text,i},{&text,i+1}});
 PlainTextRange caret{4095,4095};Position::reads=0;
 auto old=caret.OldRangeFor(many,behavior);size_t old_reads=Position::reads;
 Position::reads=0;assert(caret.CreateRangeFor(many,behavior)==old);
 assert(Position::reads<=8&&old_reads>=16000);
 PlainTextRange missing{4100,4105};Position::reads=0;
 assert(missing.CreateRangeFor(many,behavior)==missing.OldRangeFor(many,behavior));
}
'''.replace('OLD_BODY', old_body).replace('NEW_BODY', new_body)
with tempfile.TemporaryDirectory(prefix='pb-text-run-positions-') as temporary:
    source = Path(temporary) / 'test.cc'
    binary = Path(temporary) / 'test'
    source.write_text(fixture)
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie', str(source), '-o', str(binary)], check=True)
    subprocess.run([str(binary)], check=True, env=dict(os.environ,
        ASAN_OPTIONS='detect_leaks=1:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Actual range walker: random runs, zero-length runs, newline/tab/atomic endings, '
      'out-of-range ends and caret equality passed; skipped runs do not resolve positions')
