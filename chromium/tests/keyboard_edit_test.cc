// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
#include "pen_keyboard_edit.h"

#include <cassert>
#include <memory>
#include <random>
#include <string>
#include <vector>

namespace {
void Check(const std::u16string& before, const std::u16string& after,
           size_t start, size_t end, const std::u16string& replacement) {
  auto edit = pen::KeyboardTextEdit(before, after);
  assert(edit.start == start && edit.end == end && edit.text == replacement);
  auto result = before;
  result.replace(edit.start, edit.end - edit.start, edit.text);
  assert(result == after);
}
bool SplitsPair(const std::u16string& text, size_t index) {
  return index && index < text.size() && text[index-1] >= 0xd800 &&
      text[index-1] <= 0xdbff && text[index] >= 0xdc00 && text[index] <= 0xdfff;
}
}  // namespace

int main() {
  {
    const std::u16string text=u"A\U0001f600\u4e2dZ";
    for(size_t index=0;index<=text.size();++index)
      assert(pen::KeyboardUtf16Boundary(text,index)==!SplitsPair(text,index));
    assert(!pen::KeyboardUtf16Boundary(text,text.size()+1));
    assert(!pen::KeyboardUtf16Boundary(text,static_cast<size_t>(-1)));
    assert(pen::KeyboardUtf16Boundary(u"",0));
  }
  {
    using Result=pen::KeyboardApplyResult;
    // Exercise the production dispatch helper, including destruction and a
    // replacement session inside native callbacks, not a second state model.
    const auto edit=pen::KeyboardTextEdit(u"abc",u"abcq");
    for (int mode=0;mode<8;++mode) {
      auto owner=std::make_shared<int>(1);
      std::weak_ptr<int> weak=owner;
      std::string request="old";
      bool target=true;
      int selections=0,replacements=0;
      const auto result=pen::ApplyKeyboardEdit(edit,true,
          [&]{return !weak.expired() && request=="old" && target;},
          [&](size_t start,size_t end){
            assert(start==3 && end==3);++selections;
            if(mode==1)request="new";
            if(mode==2)owner.reset();
            if(mode==3)target=false;
            return mode!=4;
          },
          [&](const std::u16string& text){
            assert(!weak.expired() && target && request=="old" && text==u"q");
            ++replacements;
            if(mode==5)owner.reset();
            if(mode==6)request="new";
            if(mode==7)target=false;
          });
      assert(selections==1);
      assert(replacements==((mode==0 || mode>=5)?1:0));
      assert(result==(mode==0?Result::kApplied:mode==4?Result::kSelectionUnsupported:Result::kSuperseded));
    }
    for (bool active : {false,true}) {
      int callbacks=0;
      const auto result=pen::ApplyKeyboardEdit(edit,false,[&]{return active;},
          [&](size_t,size_t){++callbacks;return true;},
          [&](const std::u16string&){++callbacks;});
      assert(callbacks==0);
      assert(result==(active?Result::kUnchanged:Result::kSuperseded));
    }
    {
      int callbacks=0;
      const auto result=pen::ApplyKeyboardEdit(edit,true,[]{return false;},
          [&](size_t,size_t){++callbacks;return true;},[&](const std::u16string&){++callbacks;});
      assert(callbacks==0 && result==Result::kSuperseded);
    }
  }
  assert(pen::KeyboardMaximumHint(4,3)==4);
  assert(pen::KeyboardMaximumHint(4,4)==4);
  assert(pen::KeyboardMaximumHint(4,5)==-1);
  assert(pen::KeyboardMaximumHint(0,0)==-1);
  assert(pen::KeyboardMaximumHint(-1,12)==-1);
  assert(pen::KeyboardMaximumHint(11,10)==11);
  Check(u"first second", u"first secondq", 12, 12, u"q");
  Check(u"alpha", u"aQha", 1, 3, u"Q");
  Check(u"abcxyz", u"abxyz", 2, 3, u"");
  Check(u"abc", u"", 0, 3, u"");
  Check(u"", u"\u4e2d\u6587", 0, 0, u"\u4e2d\u6587");
  Check(u"same", u"same", 4, 4, u"");
  Check(u"one\ntwo", u"one\nTWO", 4, 7, u"TWO");
  Check(u"a\U0001f600b", u"a\U0001f601b", 1, 3, u"\U0001f601");
  // These pairs share a low surrogate, not a high surrogate.
  Check(u"a\U0001f600b", u"a\U0001fa00b", 1, 3, u"\U0001fa00");
  Check(u"a\U0001f600b", u"ab", 1, 3, u"");
  Check(u"ab", u"a\U0001f600b", 1, 1, u"\U0001f600");
  auto constrained = [](std::u16string before, const std::u16string& after, int maximum) {
    auto edit = pen::KeyboardTextEdit(before, after, maximum);
    before.replace(edit.start, edit.end-edit.start, edit.text);
    return before;
  };
  assert(constrained(u"abc",u"abcqq",4)==u"abcq");
  assert(constrained(u"abcxyz",u"abcQxyz",6)==u"abcxyz");  // Do not lose the unchanged tail.
  assert(constrained(u"abcxyz",u"abQQxyz",6)==u"abQxyz");
  assert(constrained(u"abcdef",u"abcde",4)==u"abcde");  // Delete over-limit initial text.
  assert(constrained(u"abc",u"abcQ",0)==u"abc");
  assert(constrained(u"abc",u"",0).empty());
  assert(constrained(u"a",u"a\U0001f600",2)==u"a");
  assert(constrained(u"a",u"a\U0001f600",3)==u"a\U0001f600");
  assert(constrained(u"1234",u"12345",-1)==u"12345");
  {
    const std::u16string original=u"\U0001f600";
    const std::u16string requested=u"a\U0001f600\U0001f600x\U0001f600";
    pen::KeyboardTextProjector projector;
    auto apply=[](std::u16string text,const pen::KeyboardEdit& edit){
      text.replace(edit.start,edit.end-edit.start,edit.text);return text;
    };
    auto accepted=apply(original,projector.Prepare(original,requested,6));
    assert(accepted==u"a\U0001f600\U0001f600");
    projector.Commit(requested,6,accepted);
    assert(apply(accepted,projector.Prepare(accepted,requested,6))==accepted);
    assert(apply(accepted,projector.Prepare(accepted,requested,8))==requested);
    const std::u16string changed=u"z";
    assert(apply(changed,projector.Prepare(changed,requested,6))!=accepted);
  }
  std::mt19937 random(731);
  const std::vector<std::u16string> alphabet = {u"a",u"b",u"\n",u"\u4e2d",u"\U0001f600",u"\U0001f601",u"\U0001fa00"};
  for (int trial = 0; trial < 5000; ++trial) {
    std::u16string before, after;
    for (unsigned i = 0, n = random()%20; i < n; ++i) before += alphabet[random()%alphabet.size()];
    for (unsigned i = 0, n = random()%20; i < n; ++i) after += alphabet[random()%alphabet.size()];
    auto edit = pen::KeyboardTextEdit(before, after);
    assert(edit.start <= edit.end && edit.end <= before.size());
    assert(!SplitsPair(before, edit.start) && !SplitsPair(before, edit.end));
    assert(!SplitsPair(after, edit.start) && !SplitsPair(after, edit.start + edit.text.size()));
    auto result = before;
    result.replace(edit.start, edit.end-edit.start, edit.text);
    assert(result == after);
    const int maximum = static_cast<int>(random()%24);
    pen::KeyboardTextProjector projector;
    auto limited = projector.Prepare(before, after, maximum);
    assert(limited.start <= limited.end && limited.end <= before.size());
    assert(!SplitsPair(before, limited.start) && !SplitsPair(before, limited.end));
    const size_t retained = before.size()-(limited.end-limited.start);
    assert(limited.text.size() <= (retained < static_cast<size_t>(maximum) ? maximum-retained : 0));
    auto normalized = before;
    normalized.replace(limited.start, limited.end-limited.start, limited.text);
    assert(normalized.substr(0,limited.start)==before.substr(0,limited.start));
    assert(normalized.substr(limited.start+limited.text.size())==before.substr(limited.end));
    assert(normalized.size() <= std::max(before.size(),static_cast<size_t>(maximum)));
    projector.Commit(after,maximum,normalized);
    auto repeated = projector.Prepare(normalized,after,maximum);
    auto twice = normalized;
    twice.replace(repeated.start,repeated.end-repeated.start,repeated.text);
    assert(twice == normalized);
  }
}
