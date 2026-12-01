// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_KEYBOARD_GRAPHEME_H_
#define PEN_BROWSER_KEYBOARD_GRAPHEME_H_

#include <algorithm>
#include <cstddef>
#include <optional>
#include <string>

namespace pen {
struct EmojiEdit {
  size_t left, right;
  bool expand_selection;
};

// The caller must read and apply this plan on the sequence that owns the
// editable. A relative delete computed from an asynchronously cached caret
// can remove an adjacent character when two clusters have different widths.
template <class BreakIterator, class Read>
std::optional<EmojiEdit> PlanEmojiBackspace(size_t begin, size_t end,
    size_t anchor, size_t focus, Read read) {
  const size_t low=std::min(anchor,focus), high=std::max(anchor,focus);
  if (low<begin || high>end || high==begin) return std::nullopt;
  if (low==begin && high==end) return EmojiEdit{low,high,false};
  if (high-low>32768) return std::nullopt;
  constexpr size_t context=1024;
  size_t start=low-std::min(context,low-begin);
  const size_t stop=high+std::min(context,end-high);
  std::u16string text;
  if (!read(start,stop,text) || text.size()!=stop-start) return std::nullopt;
  if (start!=begin) {
    // A clipped run of regional indicators has unknown parity. Start at
    // a provable break, or use the bounded prefix for an all-emoji field.
    auto plain=[](char16_t c) { return (c>=0x20 && c<=0x7e) || (c>=0x4e00 && c<=0x9fff); };
    size_t i=1;
    for (;i<low-start;++i)
      if (text[i-1]==u'\n' || (plain(text[i-1]) && plain(text[i]))) break;
    if (i<low-start) {
      text.erase(0,i);
      start+=i;
    } else {
      if (stop-begin>32768 || !read(begin,stop,text) || text.size()!=stop-begin)
        return std::nullopt;
      start=begin;
    }
  }
  if (stop!=end && !text.empty() && text.back()>=0xd800 && text.back()<=0xdbff)
    text.pop_back();
  BreakIterator iter(text,BreakIterator::BREAK_CHARACTER);
  if (!iter.Init()) return std::nullopt;
  size_t left=start,right=start;
  while (iter.Advance()) {
    const size_t next=start+iter.pos();
    if (next<low || (next==low && low!=high)) left=next;
    if (next>=high) {right=next;break;}
  }
  if (right<high || (right==start+text.size() && stop!=end)) return std::nullopt;
  return EmojiEdit{left,right,right!=high || (low!=high && left!=low)};
}
}  // namespace pen
#endif  // PEN_BROWSER_KEYBOARD_GRAPHEME_H_
