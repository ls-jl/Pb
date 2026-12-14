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
"""Execute the patched offset resolver with explicit DOM/selection boundaries."""
from pathlib import Path
import os,re,subprocess,tempfile
ROOT=Path(__file__).resolve().parents[2]
SOURCE=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))
relative='third_party/blink/renderer/core/editing/ime/input_method_controller.cc'
source=subprocess.check_output(['git','-C',str(SOURCE),'show','HEAD:'+relative],text=True)
patch=(ROOT/'chromium/patches/0992-reuse-confirmed-text-control-caret.patch').read_text()
for hunk in re.split(r'^@@[^\n]*\n',patch,flags=re.M)[1:]:
 lines=hunk.splitlines()
 before='\n'.join(l[1:] for l in lines if l.startswith((' ','-')))+'\n'
 after='\n'.join(l[1:] for l in lines if l.startswith((' ','+')))+'\n'
 assert source.count(before)==1
 source=source.replace(before,after,1)
begin=source.index('EphemeralRange InputMethodController::EphemeralRangeForOffsets(')
end=source.index('\nbool InputMethodController::SetSelectionOffsets(',begin)
body=source[begin:end]
fixture=r'''
#include <cassert>
#include <cstddef>
struct Node {bool is_text=false;Node* parent=nullptr;Node* parentNode()const{return parent;}};
struct Text:Node{};
struct Element:Node{};
struct Control {Element* inner=nullptr;Element* InnerEditorElement()const{return inner;}};
struct Position {
 Node* node=nullptr;bool offset_in_anchor=true;int offset=1;Control* control=nullptr;
 Node* AnchorNode()const{return node;}bool IsOffsetInAnchor()const{return offset_in_anchor;}
 int OffsetInContainerNode()const{return offset;}
};
Control* EnclosingTextControl(const Position& p){return p.control;}
template<class T>const T* DynamicTo(const Node* n){return n&&n->is_text?static_cast<const T*>(n):nullptr;}
struct EphemeralRange {
 bool valid=false,collapsed=true;Position pos;int identity=0;
 bool IsNotNull()const{return valid;}bool IsCollapsed()const{return collapsed;}
 const Position& StartPosition()const{return pos;}
};
struct PlainTextRange {
 bool valid=true;size_t start=1,end=1;static inline int conversions=0;
 bool IsNull()const{return !valid;}size_t length()const{return end-start;}
 bool operator==(const PlainTextRange& b)const{return valid==b.valid&&start==b.start&&end==b.end;}
 EphemeralRange CreateRange(Element&)const{++conversions;return {true,true,{},2};}
};
struct VisibleSelection {Element* root=nullptr;EphemeralRange range;Element* RootEditableElement()const{return root;}};
EphemeralRange FirstEphemeralRangeOf(const VisibleSelection& s){return s.range;}
struct FrameSelection {VisibleSelection selection;VisibleSelection ComputeVisibleSelectionInDOMTree()const{return selection;}};
struct Frame {FrameSelection selection;const FrameSelection& Selection()const{return selection;}};
struct InputMethodController {
 Frame frame;bool composition=false;PlainTextRange actual;mutable int offset_queries=0;
 const Frame& GetFrame()const{return frame;}bool HasComposition()const{return composition;}
 PlainTextRange GetSelectionOffsets()const{++offset_queries;return actual;}
 EphemeralRange EphemeralRangeForOffsets(const PlainTextRange&)const;
};
BODY
int main(){
 for(unsigned mask=0;mask<512;++mask){
  Element root,other;Text text;text.is_text=!(mask&4);text.parent=mask&8?&other:&root;
  Control control{mask&16?&other:&root};InputMethodController ime;
  ime.composition=mask&1;
  auto& selection=ime.frame.selection.selection;selection.root=&root;
  selection.range={true,!(mask&2),{&text,!(mask&32),mask&64?0:1,mask&128?nullptr:&control},1};
  PlainTextRange requested;requested.start=requested.end=32700;
  ime.actual=requested;if(mask&256)ime.actual.start=ime.actual.end=32699;
  PlainTextRange::conversions=0;
  const auto result=ime.EphemeralRangeForOffsets(requested);
  assert(result.identity==(mask?2:1));
  assert(PlainTextRange::conversions==(mask?1:0));
 }
 InputMethodController ime;PlainTextRange requested;requested.valid=false;
 assert(!ime.EphemeralRangeForOffsets(requested).valid);
 requested.valid=true;assert(!ime.EphemeralRangeForOffsets(requested).valid);
 Element root;ime.frame.selection.selection.root=&root;
 PlainTextRange::conversions=0;assert(ime.EphemeralRangeForOffsets(requested).identity==2);
 assert(PlainTextRange::conversions==1);
 requested.end=2;assert(ime.EphemeralRangeForOffsets(requested).identity==2);
}
'''.replace('BODY',body)
with tempfile.TemporaryDirectory(prefix='pb-caret-reuse-') as tmp:
 path=Path(tmp)/'test.cc';binary=Path(tmp)/'test';path.write_text(fixture)
 subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
  '-fsanitize=address,undefined','-fno-pie','-no-pie',str(path),'-o',str(binary)],check=True)
 subprocess.run([str(binary)],check=True,env=dict(os.environ,
  ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Actual caret resolver: 512 guard combinations, matching offsets, composition, '
      'rich text/boundary fallback and unavailable target passed ASan/UBSan')
