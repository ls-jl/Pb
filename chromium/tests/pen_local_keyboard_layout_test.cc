// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_local_keyboard_layout.h"
#include "pen_local_keyboard_surface.h"

#include <cassert>
#include <cstdint>
#include <iostream>
#include <limits>
#include <map>
#include <set>
#include <utility>

namespace {
using pen::LocalKeyboardRect;
int64_t Area(LocalKeyboardRect r) { return int64_t{r.width} * r.height; }
bool Inside(LocalKeyboardRect r, LocalKeyboardRect parent) {
  return r.width >= 0 && r.height >= 0 && r.x >= parent.x && r.y >= parent.y &&
      int64_t{r.x} + r.width <= int64_t{parent.x} + parent.width &&
      int64_t{r.y} + r.height <= int64_t{parent.y} + parent.height;
}
bool Overlap(LocalKeyboardRect a, LocalKeyboardRect b) {
  if (!Area(a) || !Area(b)) return false;
  return a.x < b.x + b.width && b.x < a.x + a.width &&
         a.y < b.y + b.height && b.y < a.y + a.height;
}
void SameRect(LocalKeyboardRect a, LocalKeyboardRect b) {
  assert(a.x == b.x && a.y == b.y && a.width == b.width && a.height == b.height);
}

void StableControls(const pen::LocalKeyboardGeometry& a,
                    const pen::LocalKeyboardGeometry& b) {
  SameRect(a.keyboard, b.keyboard);
  SameRect(a.exact, b.exact);
  assert(a.keys.size() == b.keys.size());
  for (size_t i = 0; i < a.keys.size(); ++i) SameRect(a.keys[i], b.keys[i]);
  for (size_t i = 0; i < a.finish.size(); ++i) SameRect(a.finish[i], b.finish[i]);
  SameRect(a.official, b.official);
  SameRect(a.clipboard, b.clipboard);
}

void ReservedRowsAndExpansion() {
  for (const auto& size : {std::pair{936, 280}, {960, 266}, {280, 936},
                           {266, 960}, {568, 1210}, {1210, 568}}) {
    for (int layout : {0, 1, 2}) for (int page : {0, 1, 2})
      for (bool password : {false, true}) {
        const auto empty = pen::LocalKeyboardBounds(size.first, size.second, layout, page,
                                                    false, password);
        for (const std::u16string raw : {u"", u"ni", u"64426"})
          for (size_t count : {size_t{0}, size_t{1}, size_t{100}}) {
            const bool eligible = pen::LocalKeyboardCanExpand(layout, page, password, raw, count);
            assert(eligible == ((layout == 0 || layout == 2) && page == 0 &&
                                !password && !raw.empty() && count > 0));
            for (bool expanded : {false, true}) {
              const auto g = pen::LocalKeyboardBounds(size.first, size.second, layout, page,
                                                      eligible, password, expanded);
              StableControls(g, empty);
              if(g.penchat) {
                SameRect(g.preedit,empty.preedit);
                SameRect(g.status,empty.status);
                assert(g.candidate_expand.width==(eligible?(g.landscape?44:64):0));
                assert(g.preview.height==(eligible && expanded && g.landscape?0:empty.preview.height));
                continue;
              }
              const int top=size.first<400 && size.first<size.second ? 32 : 4;
              assert(g.candidates.y == top);
              assert(g.candidates.height == (eligible && expanded
                  ? empty.candidates.height + empty.preview.height - 48 : 44));
              assert(g.candidates.x == empty.preview.x);
              assert(g.candidates.width == empty.preview.width - (eligible ? 48 : 0));
              SameRect(g.candidate_expand, {empty.preview.x + empty.preview.width -
                  (eligible ? 48 : 0), top, eligible ? 48 : 0, 44});
              const int message_y = g.candidates.y + g.candidates.height;
              SameRect(g.preedit, {empty.preview.x, message_y, empty.preview.width, 24});
              SameRect(g.status, g.preedit);
              assert(g.preview.y == message_y + (g.landscape?0:24) && g.preview.height >= 48);
              assert(g.preview.y + g.preview.height == g.finish[0].y);
              assert(g.finish[0].height == 48);
              assert(g.finish[0].x + g.finish[0].width == g.official.x);
              assert(g.official.x + g.official.width == g.finish[1].x);
              assert(g.finish[1].x + g.finish[1].width == g.clipboard.x);
              assert(g.clipboard.x + g.clipboard.width == empty.preview.x + empty.preview.width);
              if (!eligible || !expanded) {
                SameRect(g.preedit, empty.preedit);
                SameRect(g.status, empty.status);
                SameRect(g.preview, empty.preview);
              }
            }
          }
        // Even a stale caller's expansion flag cannot bypass mode/privacy gates.
        if (layout == 1 || page != 0 || password) {
          const auto stale = pen::LocalKeyboardBounds(size.first, size.second, layout, page,
                                                      true, password, true);
          SameRect(stale.candidates, empty.candidates);
          SameRect(stale.preview, empty.preview);
          assert(stale.candidate_expand.width == 0);
        }
      }
  }
  for (int layout : {-1, 1, 3})
    assert(!pen::LocalKeyboardCanExpand(layout, 0, false, u"ni", 1));
  for (int page : {-1, 1, 2, 3})
    assert(!pen::LocalKeyboardCanExpand(0, page, false, u"ni", 1));
  const auto g = pen::LocalKeyboardBounds(936, 280, 0, 0);
  SameRect(g.keyboard, {0, 6, 570, 274});
  SameRect(g.candidates, {578, 6, 350, 44});
  SameRect(g.preedit, {578, 54, 350, 32});
  SameRect(g.status, g.preedit);
  SameRect(g.preview, {578, 54, 350, 168});
  SameRect(g.finish[0], {578, 228, 126, 44});
  SameRect(g.official, {708, 228, 64, 44});
  SameRect(g.finish[1], {776, 228, 104, 44});
  SameRect(g.clipboard, {884, 228, 44, 44});
  const auto full = pen::LocalKeyboardBounds(936, 280, 0, 0, true, false, true);
  SameRect(full.candidates, {578, 6, 302, 216});
  SameRect(full.candidate_expand, {884, 6, 44, 44});
  assert(full.preview.height==0);
}

void CheckPenChat(const pen::LocalKeyboardGeometry& g,int layout,int page,bool password,bool expanded) {
  assert(g.penchat && g.key_inset==0);
  std::vector<LocalKeyboardRect> fixed={g.preview,g.exact,g.finish[1]};
  if(!g.landscape)fixed.push_back(g.preedit);
  if(g.landscape || !g.candidate_expand.width) {
    fixed.push_back(g.official);fixed.push_back(g.clipboard);fixed.push_back(g.finish[0]);
  }
  fixed.push_back(g.candidate_expand);
  fixed.insert(fixed.end(),g.keys.begin(),g.keys.end());
  for(size_t i=0;i<fixed.size();++i) {
    assert(Inside(fixed[i],g.overlay));
    for(size_t j=i+1;j<fixed.size();++j) {
      if(Overlap(fixed[i],fixed[j]))std::cerr<<"Overlap "<<g.overlay.width<<"x"<<g.overlay.height<<" layout="<<layout<<" page="<<page<<" items="<<i<<","<<j<<"\n";
      assert(!Overlap(fixed[i],fixed[j]));
    }
  }
  assert(Inside(g.candidates,g.overlay));
  assert(g.preedit.height==(g.landscape?32:pen::kLocalKeyboardPortraitPreeditHeight));
  assert(g.finish[0].height==44 && g.finish[1].height==44);
  size_t index=0;
  for(const auto& row:pen::LocalKeyboardKeys(layout,page,false,password))
    for(const auto& key:row) {
      assert(index<g.keys.size() && Inside(g.keys[index],g.keyboard));
      if(key.action=="language")SameRect(g.language,g.keys[index]);
      ++index;
    }
  assert(index==g.keys.size());
  const bool nine=layout==2 && page==0 && !password;
  assert(bool(g.exact.width)==nine);
  if(g.landscape) {
    assert(g.candidates.x==g.preview.x);
    if(expanded)assert(g.preview.height==0);
  } else {
    assert(g.preview.y+g.preview.height<g.preedit.y);
    assert(g.preedit.y==g.candidate_expand.y+pen::kLocalKeyboardCandidateHeight);
    assert(g.preedit.y+g.preedit.height==g.keyboard.y-8);
    assert(g.finish[1].y>g.keys.front().y && g.language.y>g.keys.front().y);
    assert(g.keys.front().height>=78);
  }
  for(auto kind:{pen::LocalKeyboardPopup::kLayout,pen::LocalKeyboardPopup::kPunctuation}) {
    const auto popup=pen::LocalKeyboardPopupBounds(g,kind);
    assert(Inside(popup.panel,g.overlay));
    for(auto item:popup.items)assert(Inside(item,popup.panel));
    if(kind==pen::LocalKeyboardPopup::kLayout)assert(!Overlap(popup.panel,g.language));
  }
}

void Check(int width, int height, int layout, int page,
           bool can_expand = false, bool password = false,
           bool candidates_expanded = false) {
  const auto g = pen::LocalKeyboardBounds(width, height, layout, page,
                                         can_expand, password, candidates_expanded);
  if(g.penchat) {
    CheckPenChat(g,layout,page,password,can_expand && candidates_expanded && layout!=1 && page==0 && !password);
    return;
  }
  const auto inner = pen::LocalKeyboardInset(g.overlay,
      pen::LocalKeyboardSafeMargin(width,height));
  std::vector<LocalKeyboardRect> leaves = {
      g.preview, g.preedit, g.status, g.exact, g.candidates,
      g.official, g.clipboard};
  leaves.insert(leaves.end(), g.finish.begin(), g.finish.end());
  leaves.push_back(g.candidate_expand);
  leaves.insert(leaves.end(), g.keys.begin(), g.keys.end());
  constexpr size_t preedit_index = 1, status_index = 2;
  SameRect(leaves[preedit_index], leaves[status_index]);
  int64_t area = 0;
  for (size_t i = 0; i < leaves.size(); ++i) {
    assert(Inside(leaves[i], inner));
    assert(Inside(pen::LocalKeyboardInset(leaves[i], 1), leaves[i]));
    if (i != status_index && !(g.landscape && i==preedit_index)) area += Area(leaves[i]);
    for (size_t j = i + 1; j < leaves.size(); ++j) {
      if (i == preedit_index && j == status_index)
        SameRect(leaves[i], leaves[j]);
      else if (!(g.landscape && i==0 && (j==preedit_index || j==status_index)))
        assert(!Overlap(leaves[i], leaves[j]));
    }
  }
  assert(area <= Area(inner));  // Gutters and staggered letter rows are intentional.
  int64_t key_area = 0;
  for (const auto& r : g.keys) {
    assert(Inside(r, g.keyboard));
    key_area += Area(r);
  }
  assert(key_area <= Area(g.keyboard));
  size_t key_count = 0;
  for (const auto& row : pen::LocalKeyboardKeys(layout, page, false, password)) {
    for (const auto& key : row) {
      if (key.action == "language") SameRect(g.language, g.keys[key_count]);
      if (key.action == "punctuation") SameRect(g.punctuation, g.keys[key_count]);
      ++key_count;
    }
  }
  assert(key_count == g.keys.size());
  const bool nine = layout == 2 && page == 0 && !password;
  assert(g.exact.width == (nine ? std::min(88, g.keyboard.width / 4) : 0));
  if (nine) {
    assert(Inside(g.exact, g.keyboard));
    assert(g.exact.height == g.keys[0].height + g.keys[3].height + g.keys[6].height);
    for (size_t i = 0; i < 9; ++i) assert(g.keys[i].x >= g.exact.x + g.exact.width);
    assert(g.keys[9].x == g.keyboard.x);  // Bottom row spans the rail as well.
  }
  for (auto kind : {pen::LocalKeyboardPopup::kLayout, pen::LocalKeyboardPopup::kPunctuation}) {
    const auto popup = pen::LocalKeyboardPopupBounds(g, kind);
    assert(Inside(popup.panel, inner));
    if (kind == pen::LocalKeyboardPopup::kLayout) {
      assert(!Overlap(popup.panel, g.language));
      assert(popup.panel.y + popup.panel.height <= g.language.y);
      if (popup.panel.width && popup.panel.height)
        assert(popup.panel.x <= g.language.x + g.language.width / 2 &&
               popup.panel.x + popup.panel.width >= g.language.x + g.language.width / 2);
    }
    assert(popup.items.size() == pen::LocalKeyboardPopupKeys(kind).size());
    for (size_t i = 0; i < popup.items.size(); ++i) {
      assert(Inside(popup.items[i], popup.panel));
      for (size_t j = i + 1; j < popup.items.size(); ++j)
        assert(!Overlap(popup.items[i], popup.items[j]));
    }
  }
  if ((width >= 266 && height >= 900) || (width >= 900 && height >= 266)) {
    // Narrow portrait trades a few pixels of key width for a real safe gutter;
    // controls must not be painted inside the system gesture reserve.
    const bool narrow_safe = width < 400 && width < height;
    assert(g.preview.height >= 48);
    assert(g.candidates.height >= 44);
    assert(g.preedit.height == 24 && g.status.height == 24);
    if (nine) assert(g.exact.height >= 16);
    for (const auto& r : g.keys) {
      assert(r.width >= (narrow_safe ? 20 : 24));
      assert(r.height >= 48);
    }
    for (const auto& r : g.finish) assert(r.height == 48 && r.width >= (narrow_safe ? 40 : 50));
    if (g.landscape) {
      assert(g.keyboard.width >= inner.width * 60 / 100);
      assert(g.keyboard.width <= inner.width * 65 / 100);
    }
  }
}

void CandidateGeometry() {
  static_assert(pen::kLocalKeyboardCandidateHeight == 44);
  const std::vector<int> widths{18, 36, 90, 900, 10, 144, 72, 36};
  for (int width : {0, 1, 80, 266, 352, 568, 936}) {
    for (bool expanded : {false, true}) for (bool exact : {false, true}) {
      const auto cells = pen::LocalKeyboardCandidateCells(width, widths, expanded, exact);
      assert(cells.size() == widths.size());
      for (size_t i = 0; i < cells.size(); ++i) {
        assert(cells[i].height == 44 && cells[i].width <= width);
        if (expanded || exact) assert(cells[i].x + cells[i].width <= width);
        if (!expanded && !exact) assert(cells[i].y == 0);
        if (exact) assert(cells[i].x == 0 && cells[i].width == width && cells[i].y == int(i) * 48);
        for (size_t j = 0; j < i; ++j) assert(!Overlap(cells[i], cells[j]));
      }
    }
  }
  assert(pen::LocalKeyboardCandidateCells(352, {}, true).empty());
  const auto band = pen::LocalKeyboardBounds(936, 280, 0, 0, true).candidates;
  const auto strip = pen::LocalKeyboardCandidateCells(band.width, widths, false);
  for (const auto& cell : strip) {
    assert(cell.y == 0 && cell.height == band.height);
    assert(cell.y + cell.height <= band.height);
  }
  // PenChat candidateRows: each filled row/page spans the viewport exactly,
  // cells abut (separators sit on shared edges) and order is preserved.
  for (bool expanded : {false, true}) {
    const auto rows = pen::LocalKeyboardCandidateCells(352, widths, expanded);
    std::map<int, int> span;
    for (size_t i = 0; i < rows.size(); ++i) {
      const int key = expanded ? rows[i].y : rows[i].x / 352;
      span[key] += rows[i].width;
      if (i && (expanded ? rows[i].y == rows[i - 1].y : rows[i].x / 352 == rows[i - 1].x / 352))
        assert(rows[i].x == rows[i - 1].x + rows[i - 1].width);
      assert(rows[i].width >= std::min(352, 52));
    }
    for (const auto& [row, total] : span) assert(total == 352);
  }
  const auto natural = pen::LocalKeyboardCandidateCells(1000, {20, 100}, true);
  assert(natural[0].width - 52 == natural[1].width - 124);
  const auto wrapped = pen::LocalKeyboardCandidateCells(52, {18, 18}, true);
  assert(wrapped[0].height == 44 && wrapped[1].height == 44);
  assert(wrapped[1].y - (wrapped[0].y + wrapped[0].height) == 4);
  for (auto size : {std::pair{960, 266}, {936, 280}, {266, 960}, {568, 1210}}) {
    for (int layout : {0, 2}) {
      const auto compact = pen::LocalKeyboardBounds(size.first, size.second, layout, 0, true);
      const auto all = pen::LocalKeyboardBounds(size.first, size.second, layout, 0, true, false, true);
      assert(compact.candidates.height >= 44 && all.candidates.height > compact.candidates.height);
      assert(all.preview.height == (all.landscape?0:compact.preview.height) && all.candidate_expand.width > 0);
      assert(all.keyboard.x == compact.keyboard.x && all.keyboard.width == compact.keyboard.width);
      for (size_t i = 0; i < all.keys.size(); ++i) {
        assert(all.keys[i].x == compact.keys[i].x && all.keys[i].y == compact.keys[i].y);
        assert(all.keys[i].width == compact.keys[i].width && all.keys[i].height == compact.keys[i].height);
      }
    }
  }
}

void Actions() {
  for (const char* action : {"text:a", "backspace", "space", "enter", "shift",
                             "language", "layout", "numbers", "symbols", "left",
                             "right", "select_all", "copy", "paste", "cut", "clipboard",
                             "clipboard:0", "undo",
                             "cancel", "done", "punctuation", "layout:0", "layout:1", "layout:2"}) {
    assert(pen::LocalKeyboardActionAllowed(action, false, false));
    assert(pen::LocalKeyboardActionAllowed(action, true, false));
    const bool blocked_in_password = std::string_view(action) == "copy" ||
                          std::string_view(action) == "cut" ||
                          std::string_view(action) == "paste" ||
                          std::string_view(action) == "clipboard" ||
                          std::string_view(action).substr(0, 10) == "clipboard:" ||
                          std::string_view(action) == "language" ||
                          std::string_view(action) == "layout" ||
                          std::string_view(action) == "punctuation" ||
                          std::string_view(action).substr(0, 7) == "layout:";
    assert(pen::LocalKeyboardActionAllowed(action, false, true) == !blocked_in_password);
    assert(pen::LocalKeyboardActionAllowed(action, true, true) == !blocked_in_password);
  }
  for (const char* action : {"candidate:42:0", "exact:42:3", "exact:42:all"}) {
    assert(pen::LocalKeyboardActionAllowed(action, false, false));
    assert(!pen::LocalKeyboardActionAllowed(action, true, false));
    assert(!pen::LocalKeyboardActionAllowed(action, false, true));
    assert(!pen::LocalKeyboardActionAllowed(action, true, true));
  }
  assert(pen::LocalKeyboardChoiceAction(false, 42, 0) == "candidate:42:0");
  assert(pen::LocalKeyboardChoiceAction(true, 42, 3) == "exact:42:3");
  assert(pen::LocalKeyboardChoiceAction(true, 42, std::nullopt) == "exact:42:all");
  assert(pen::LocalKeyboardChoiceAction(false, 42, std::nullopt).empty());
  assert(pen::LocalKeyboardChoiceAction(false, std::numeric_limits<uint64_t>::max(), 1)
         == "candidate:18446744073709551615:1");
  pen::LocalKeyboardChoicePress press;
  assert(!press.Matches(0, 0));
  press.Begin(0, 41);
  assert(press.Matches(0, 41));
  assert(!press.Matches(0, 42));  // Same index, different query generation.
  assert(!press.Matches(1, 41));
  assert(!press.Matches(std::nullopt, 41));
  press.Cancel();
  assert(!press.Matches(0, 41));  // Busy/update/scroll/capture cancellation.
  press.Begin(std::nullopt, 42);
  assert(!press.Matches(std::nullopt, 42));
  press.Begin(1, 42);
  assert(press.Matches(1, 42));
  for (int layout = 0; layout < 3; ++layout) {
    for (int page = 0; page < 3; ++page) {
      for (bool shift : {false, true}) {
        std::set<std::string> actions;
        for (const auto& row : pen::LocalKeyboardKeys(layout, page, shift)) {
          assert(!row.empty());
          for (const auto& key : row) {
            assert(!key.label.empty() && key.weight > 0);
            assert(actions.insert(key.action).second);
            assert(key.action.find("system") == std::string::npos);
            assert(key.action.find("ocr") == std::string::npos);
            assert(pen::LocalKeyboardActionAllowed(key.action, true, false));
          }
        }
        for (const char* action : {"numbers", "language",
                                   "backspace", "space", "enter"})
          assert(actions.count(action));
        if (page == 0 && layout != 2) {
          for (char c = 'a'; c <= 'z'; ++c) {
            if (shift) assert(actions.count("text:" + std::string(1, c + 'A' - 'a')));
            else assert(actions.count("text:" + std::string(1, c)));
          }
        }
        if (page == 0 && layout == 2) {
          assert(actions.count("punctuation"));
          assert(!actions.count("shift") && !actions.count("text:1") && !actions.count("text:'"));
          for (char c = '2'; c <= '9'; ++c)
            assert(actions.count("text:" + std::string(1, c)));
        }
        if (page == 1)
          for (char c = '0'; c <= '9'; ++c)
            assert(actions.count("text:" + std::string(1, c)));
      }
    }
  }
}

void ReferenceKeys() {
  using pen::LocalKeyboardKeys;
  const auto nine = LocalKeyboardKeys(2, 0, false);
  const std::array<std::u16string, 9> groups = {
      u"1 \u6807\u70b9", u"2 ABC", u"3 DEF", u"4 GHI", u"5 JKL", u"6 MNO",
      u"7 PQRS", u"8 TUV", u"9 WXYZ"};
  for (int i = 0; i < 9; ++i) assert(nine[i / 3][i % 3].label == groups[i]);
  const std::array<std::string, 5> bottom = {"numbers", "language", "space", "backspace", "enter"};
  assert(nine[3].size() == bottom.size());
  for (size_t i = 0; i < bottom.size(); ++i) assert(nine[3][i].action == bottom[i]);

  const std::array<std::array<std::string, 3>, 2> pages = {{
      {"1234567890", "@#%&*()-+", "/=:;!?_"},
      {"[]{}<>^~|\\", "$&*_+=`\"'", "!?:;/-@"}}};
  const std::array<std::string, 6> full_bottom = {
      "numbers", "text:,", "language", "space", "text:.", "enter"};
  for (int layout = 0; layout < 3; ++layout)
    for (bool password : {false, true})
      for (int page = 0; page < 3; ++page) {
        const auto keys = LocalKeyboardKeys(layout, page, false, password);
        for (const auto& key : keys[3])
          if (key.action == "space")
            assert(key.label == (layout == 1 ? u"English" : u"\u62fc\u97f3"));
        if (page) {
          for (int row = 0; row < 3; ++row) {
            const auto& characters = pages[page - 1][row];
            assert(keys[row].size() == characters.size() + (row == 2 ? 2 : 0));
            for (size_t i = 0; i < characters.size(); ++i)
              assert(keys[row][i + (row == 2 ? 1 : 0)].action ==
                     "text:" + std::string(1, characters[i]));
          }
          assert(keys[2].front().action == "symbols");
          assert(keys[2].front().label == (page == 1 ? u"#+=" : u"123"));
          assert(keys[2].back().action == "backspace");
        }
        if (layout == 2 && page == 0 && !password) continue;
        assert(keys[3].size() == full_bottom.size());
        for (size_t i = 0; i < full_bottom.size(); ++i)
          assert(keys[3][i].action == full_bottom[i]);
        assert(keys[3][0].label == (page ? u"ABC" : u"123"));
        for (const auto& row : keys)
          for (const auto& key : row)
            if (key.action.size() == 6 && key.action.substr(0, 5) == "text:")
              assert(key.label == std::u16string(1, pen::LocalKeyboardPunctuation(
                  key.action.back(), layout != 1 && !password)));
      }
  const std::string ascii = ",.?!:;()[]";
  const std::u16string chinese = u"\uff0c\u3002\uff1f\uff01\uff1a\uff1b\uff08\uff09\u3010\u3011";
  for (size_t i = 0; i < ascii.size(); ++i) {
    assert(pen::LocalKeyboardPunctuation(ascii[i], true) == chinese[i]);
    assert(pen::LocalKeyboardPunctuation(ascii[i], false) == ascii[i]);
  }
  for (char c : std::string("'\"{}<>/@#$%&*_-+=`~|\\^"))
    assert(pen::LocalKeyboardPunctuation(c, true) == c);

  using pen::LocalKeyboardPopup;
  const auto layouts = pen::LocalKeyboardPopupKeys(LocalKeyboardPopup::kLayout);
  assert(layouts.size() == 3);
  for (size_t i = 0; i < layouts.size(); ++i)
    assert(layouts[i].action == "layout:" + std::to_string(i));
  const auto marks = pen::LocalKeyboardPopupKeys(LocalKeyboardPopup::kPunctuation);
  const std::array<std::string, 12> utf8 = {
      "\uff0c", "\u3002", "\uff1f", "\uff01", "\u3001", "\uff1a", "\uff1b",
      "\u201c", "\u201d", "\uff08", "\uff09", "'"};
  const std::u16string labels = u"\uff0c\u3002\uff1f\uff01\u3001\uff1a\uff1b\u201c\u201d\uff08\uff09'";
  assert(marks.size() == utf8.size());
  for (size_t i = 0; i < marks.size(); ++i) {
    assert(marks[i].action == "text:" + utf8[i]);
    assert(marks[i].label == std::u16string(1, labels[i]));
  }
  assert(pen::LocalKeyboardPopupKeys(LocalKeyboardPopup::kNone).empty());
  assert(pen::LocalKeyboardPopupBounds(pen::LocalKeyboardGeometry{}, LocalKeyboardPopup::kNone).items.empty());
  for (bool en : {false, true}) {
    assert(pen::LocalKeyboardStatus(u"error", true, en, 1, true, false) == u"error");
    assert(pen::LocalKeyboardStatus(u"", true, en, 1, true, false) ==
           (en ? u"Working..." : u"\u5904\u7406\u4e2d..."));
    assert(pen::LocalKeyboardStatus(u"", false, en, 1, true, false) ==
           (en ? u"Pinyin saved" : u"\u62fc\u97f3\u5df2\u6682\u5b58"));
    assert(pen::LocalKeyboardStatus(u"", false, en, 0, true, false).empty());
    assert(pen::LocalKeyboardStatus(u"", false, en, 1, false, false).empty());
    assert(pen::LocalKeyboardStatus(u"", false, en, 1, true, true).empty());
  }
}

void PresentationGeometry() {
  // Exercise the mainline's actual presentation model; the layout itself only
  // sees local dimensions. This does not simulate Views event hit testing.
  for (const auto mode:{"rotate90","rotate270"})for (bool enabled : {false, true}) {
    const auto surface = pen::LocalKeyboardPresentation(280, 936, enabled,false,false,mode);
    assert(surface.width == (enabled ? 936 : 280));
    assert(surface.height == (enabled ? 280 : 936));
    assert(surface.rotated == enabled);
    const std::array<double, 6> expected = enabled
        ? (std::string_view(mode)=="rotate90"?std::array<double,6>{0,-1,1,0,0,936}:
                                            std::array<double,6>{0,1,-1,0,280,0})
        : std::array<double, 6>{1, 0, 0, 1, 0, 0};
    assert(surface.affine == expected);
    for (int layout = 0; layout < 3; ++layout)
      for (int page = 0; page < 3; ++page) {
        Check(surface.width, surface.height, layout, page, false);
        const auto g = pen::LocalKeyboardBounds(surface.width, surface.height, layout, page);
        auto leaves = g.keys;
        leaves.push_back(g.preview);
        leaves.push_back(g.exact);
        for (auto kind : {pen::LocalKeyboardPopup::kLayout, pen::LocalKeyboardPopup::kPunctuation}) {
          const auto popup = pen::LocalKeyboardPopupBounds(g, kind);
          leaves.push_back(popup.panel);
          leaves.insert(leaves.end(), popup.items.begin(), popup.items.end());
        }
        const auto& m = surface.affine;
        for (const auto& r : leaves)
          for (int x : {r.x, r.x + r.width})
            for (int y : {r.y, r.y + r.height}) {
              const double physical_x = m[0] * x + m[2] * y + m[4];
              const double physical_y = m[1] * x + m[3] * y + m[5];
              assert(physical_x >= 0 && physical_x <= 280);
              assert(physical_y >= 0 && physical_y <= 936);
            }
      }
  }
}

void PopupAnchorsAndTopology() {
  using pen::LocalKeyboardPopup;
  // Nonzero origins catch mixing overlay and child-key coordinates. Clamp
  // against each edge without covering the triggering key or its release.
  const LocalKeyboardRect available{11, 17, 300, 260};
  for (int x : {11, 120, 291}) {
    const LocalKeyboardRect anchor{x, 229, 20, 48};
    const auto popup = pen::LocalKeyboardPopupBounds(available, anchor,
                                                    LocalKeyboardPopup::kLayout);
    assert(Inside(popup.panel, available));
    assert(popup.panel.y + popup.panel.height == anchor.y - 4);
    assert(!Overlap(popup.panel, anchor));
    assert(popup.panel.x == std::clamp(x + (20 - 224) / 2, 11, 87));
    if (x == 11) assert(popup.panel.x == available.x);
    if (x == 291) assert(popup.panel.x + popup.panel.width == 311);
  }
  for (int layout = 0; layout < 3; ++layout)
    for (int page = 0; page < 3; ++page)
      for (bool password : {false, true}) {
        const auto lower = pen::LocalKeyboardKeys(layout, page, false, password);
        const auto upper = pen::LocalKeyboardKeys(layout, page, true, password);
        assert(pen::LocalKeyboardSameTopology(lower, upper));
        auto changed = lower;
        changed[0][0].weight++;
        assert(!pen::LocalKeyboardSameTopology(lower, changed));
        changed = lower;
        changed[0][0].action = "backspace";
        assert(!pen::LocalKeyboardSameTopology(lower, changed));
        changed = lower;
        changed[0].pop_back();
        assert(!pen::LocalKeyboardSameTopology(lower, changed));
      }
  assert(pen::LocalKeyboardSameTopology(pen::LocalKeyboardKeys(0, 0, false),
                                      pen::LocalKeyboardKeys(1, 0, false)));
  assert(!pen::LocalKeyboardSameTopology(pen::LocalKeyboardKeys(0, 0, false),
                                       pen::LocalKeyboardKeys(2, 0, false)));
}
}  // namespace

int main() {
  PopupAnchorsAndTopology();
  for (const auto& [width, height] : {
           std::pair{266, 960}, {280, 936}, {568, 1210}, {960, 266},
           {936, 280}, {1210, 568}}) {
    for (int layout = 0; layout < 3; ++layout)
      for (int page = 0; page < 3; ++page)
        for (bool can_expand : {false, true})
          for (bool password : {false, true})
            for (bool candidates_expanded : {false, true})
              Check(width, height, layout, page, can_expand, password, candidates_expanded);
  }
  for (int width = 0; width < 320; width += 7)
    for (int height = 0; height < 320; height += 11)
      for (int layout = 0; layout < 3; ++layout)
        for (int page = 0; page < 3; ++page)
          for (bool expanded : {false, true})
            Check(width, height, layout, page, true, false, expanded);
  for (int layout = 0; layout < 3; ++layout)
    for (int page = 0; page < 3; ++page) {
      for (bool expanded : {false, true}) {
        Check(-10, -30, layout, page, true, false, expanded);
        Check(std::numeric_limits<int>::max(), 0, layout, page, true, false, expanded);
        Check(0, std::numeric_limits<int>::max(), layout, page, true, false, expanded);
      }
    }
  Actions();
  ReferenceKeys();
  CandidateGeometry();
  ReservedRowsAndExpansion();
  PresentationGeometry();
  const auto reference = pen::LocalKeyboardBounds(936, 280, 0, 0);
  assert(pen::LocalKeyboardKeys(0, 0, false).size() == 4);
  assert(reference.keyboard.width == 570 && reference.preview.x == 578);
  assert(reference.preview.height == 168 && reference.candidates.height == 44);
  assert(reference.finish[1].width == 104 && reference.finish[0].width >= 84);
  const auto t9 = pen::LocalKeyboardBounds(936, 280, 2, 0);
  assert(t9.exact.width == 88 && t9.preview.x == reference.preview.x);
  assert(t9.preview.height == reference.preview.height);
  const auto narrow = pen::LocalKeyboardBounds(280, 936, 2, 0);
  assert(narrow.exact.width == 70);
  for (auto size : {std::pair{266,960},std::pair{280,936}}) {
    for(int inset : {0,21,31}) {
      const auto g=pen::LocalKeyboardBounds(size.first,size.second,1,0,
          false,false,false,false,0,inset);
      assert(g.keys.front().x==0 && g.keys[9].x+g.keys[9].width==size.first-inset);
      for (const auto& r : g.keys) {
        assert(r.x>=0 && r.y>=32);
        assert(r.x+r.width<=size.first-inset && r.y+r.height<=size.second-32);
      }
      assert(g.candidates.x==0 && g.candidates.y>=32);
    }
  }
  std::cout << "Local keyboard geometry, PenChat keys/popups/status and revision guards passed\n";
}
