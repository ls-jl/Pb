// SPDX-License-Identifier: BSD-3-Clause
// Test the production renderer receiver with explicit WebFrame/IME boundaries.
// The real ICU build of the enclosing harness also exercises mixed-width text.
#include <limits>

namespace renderer_test {
using pen::PlanEmojiBackspace;
namespace blink {
enum { kWebTextInputTypeNone, kWebTextInputTypeText, kWebTextInputTypePassword,
       kWebTextInputTypeNumber, kWebTextInputTypeTelephone };
enum { kWebTextInputModeDefault, kWebTextInputModeNumeric, kWebTextInputModeDecimal, kWebTextInputModeTel };
enum { kWebTextInputFlagHasBeenPasswordField=1, kWebTextInputFlagHasBeenCustomPassword=2,
       kWebTextInputFlagPenOneTimeCode=4 };
}
struct Value {
  std::u16string text;
  size_t length() const {return text.size();}
  Value Substring(size_t first,size_t count) const {return {text.substr(first,count)};}
  std::u16string Utf16() const {return text;}
};
struct Info {
  Value value{u"LabcR"};
  int node_id=12, type=blink::kWebTextInputTypeText, flags=0;
  int input_mode=blink::kWebTextInputModeDefault, composition_start=-1;
  int selection_start=4, selection_end=4;
  int64_t pen_focus_time_us=123;
};
struct Field {
  int id=12;
  bool editable=true;
  bool IsNull() const {return id==0;}
  bool IsEditable() const {return editable;}
  int GetDomNodeId() const {return id;}
};
struct Frame {
  Info state;
  Field field;
  bool active=true,focused=true,current_ime=true;
  std::function<void()> on_read;
  int edits=0;
  Frame* GetWebFrame(){return this;}
  Frame* View(){return this;}
  Frame* FocusedFrame(){return active?this:nullptr;}
  Frame* LocalRoot(){return this;}
  Frame* FrameWidget(){return this;}
  bool HasFocus() const {return focused;}
  Frame* GetActiveWebInputMethodController(){return current_ime?this:nullptr;}
  Frame* GetInputMethodController(){return this;}
  Frame& GetDocument(){return *this;}
  Field FocusedElement(){return field;}
  Info TextInputInfo() const {if (on_read) on_read();return state;}
  bool IsSelectionAnchorFirst() const {return state.selection_start<=state.selection_end;}
  void SetEditableSelectionOffsets(int a,int b){state.selection_start=a;state.selection_end=b;}
  void ExtendSelectionAndDelete(int before,int after){
    const int low=std::min(state.selection_start,state.selection_end)-before;
    const int high=std::max(state.selection_start,state.selection_end)+after;
    assert(low>=0 && size_t(high)<=state.value.length());
    state.value.text.erase(low,high-low);
    SetEditableSelectionOffsets(low,low);
    ++edits;
  }
};
struct Interface {virtual void DeleteEmoji(int32_t,int64_t)=0;};
struct Receiver : Interface {
  struct Weak { bool alive=true;struct Ptr{bool* p;explicit operator bool()const{return *p;}};
                Ptr GetWeakPtr(){return {&alive};} } weak_;
  Frame frame;
  Frame* render_frame(){return &frame;}
  #include "renderer-delete-emoji.inc"
};
inline void LiveEmojiBackspace() {
  Receiver receiver;
  auto& frame=receiver.frame;
  for (int fault=0;fault<12;++fault) {
    frame=Frame();receiver.weak_.alive=true;
    if (fault==0) frame.active=false;
    if (fault==1) frame.focused=false;
    if (fault==2) frame.current_ime=false;
    if (fault==3) frame.field.id=13;
    if (fault==4) frame.state.node_id=13;
    if (fault==5) ++frame.state.pen_focus_time_us;
    if (fault==6) frame.state.flags=blink::kWebTextInputFlagHasBeenPasswordField;
    if (fault==7) frame.state.input_mode=blink::kWebTextInputModeNumeric;
    if (fault==8) frame.state.flags=blink::kWebTextInputFlagPenOneTimeCode;
    if (fault==9) frame.state.composition_start=1;
    if (fault==10) frame.on_read=[&]{receiver.weak_.alive=false;};
    if (fault==11) frame.on_read=[&]{frame.active=false;};
    receiver.DeleteEmoji(12,123);
    assert(frame.edits==0 && frame.state.value.text==u"LabcR");
  }
  frame=Frame();receiver.weak_.alive=true;
#ifdef PEN_TEST_REAL_ICU
  frame.state.value.text=u"L";
  for(size_t i : {0,13,42,20})frame.state.value.text+=pen::KeyboardEmoji(i);
  frame.state.value.text+=u"R";
  frame.SetEditableSelectionOffsets(frame.state.value.length()-1,frame.state.value.length()-1);
  for(size_t remaining : {12,8,4,2}) {
    receiver.DeleteEmoji(12,123);
    assert(frame.state.value.length()==remaining && frame.state.value.text.front()==u'L' &&
           frame.state.value.text.back()==u'R' && size_t(frame.state.selection_end)==remaining-1);
  }
#else
  for(int n=0;n<3;++n)receiver.DeleteEmoji(12,123);
#endif
  assert(frame.state.value.text==u"LR");
}
}  // namespace renderer_test
