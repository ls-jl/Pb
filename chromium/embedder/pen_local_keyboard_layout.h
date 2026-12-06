// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_LOCAL_KEYBOARD_LAYOUT_H_
#define PEN_BROWSER_LOCAL_KEYBOARD_LAYOUT_H_

#include <algorithm>
#include <array>
#include <cstdint>
#include <optional>
#include <string>
#include <string_view>
#include <vector>
#include "pen_keyboard_emoji.h"
#include "pen_screen_safety.h"

namespace pen {

// This header deliberately has no Views dependency: the device geometry and
// action vocabulary can be exercised without an engine or a display server.
struct LocalKeyboardRect {
  int x = 0, y = 0, width = 0, height = 0;
};

struct LocalKeyboardKey {
  std::string action;
  std::u16string label;
  int weight = 1;
};
using LocalKeyboardRows = std::array<std::vector<LocalKeyboardKey>, 4>;

// Text values may change (notably Shift); gesture roles and geometry may not.
inline bool LocalKeyboardSameTopology(const LocalKeyboardRows& a,
                                      const LocalKeyboardRows& b) {
  for (size_t row = 0; row < a.size(); ++row) {
    if (a[row].size() != b[row].size()) return false;
    for (size_t i = 0; i < a[row].size(); ++i) {
      const auto& left = a[row][i];
      const auto& right = b[row][i];
      if (left.weight != right.weight) return false;
      if (left.action != right.action &&
          !((left.action.substr(0, 5) == "text:" && right.action.substr(0, 5) == "text:") ||
            (left.action.substr(0, 6) == "emoji:" && right.action.substr(0, 6) == "emoji:")))
        return false;
    }
  }
  return true;
}

inline bool LocalKeyboardActionAllowed(std::string_view action, bool busy,
                                       bool password) {
  if (password && (action == "copy" || action == "cut" || action == "language" ||
      action == "layout" || action == "punctuation" || action == "clipboard" ||
      action == "paste" || action.substr(0,10) == "clipboard:" ||
      action.substr(0, 7) == "layout:")) return false;
  const bool choice = action.substr(0, 10) == "candidate:" ||
                      action.substr(0, 6) == "exact:";
  // Queries are coalesced by the controller; a pending query must not stop
  // subsequent input from superseding it. Only result choices need to wait.
  return !choice || (!busy && !password);
}

inline std::string LocalKeyboardChoiceAction(bool exact, uint64_t revision,
                                              std::optional<size_t> index) {
  if (!exact && !index) return {};
  return std::string(exact ? "exact:" : "candidate:") +
      std::to_string(revision) + ":" + (index ? std::to_string(*index) : "all");
}

struct LocalKeyboardChoicePress {
  std::optional<size_t> index;
  uint64_t revision = 0;

  void Begin(std::optional<size_t> value, uint64_t tag) {
    index = value;
    revision = tag;
  }
  void Cancel() { index.reset(); }
  bool Matches(std::optional<size_t> released, uint64_t tag) const {
    return index && index == released && revision == tag;
  }
};

// Measurements come from the same native font used for painting. Compact
// candidates form one horizontal strip; expanded candidates wrap into rows.
inline constexpr int kLocalKeyboardCandidateHeight = 44;
inline constexpr int kLocalKeyboardPortraitPreeditHeight = 24;

inline int LocalKeyboardContentRightInset(int width,int height,bool docked,
                                          bool protected_edge_ready,int system_inset) {
  return docked && height>width && protected_edge_ready ? 0 : system_inset;
}

// PenChat candidateRows: keep order and measured widths, fill each row/page,
// then share leftover width as caption padding so rows have no trailing gap.
// `measured` is caption width plus any correction mark allowance; the natural
// cell adds PenChat's 24px text padding and 52px natural minimum.
inline std::vector<LocalKeyboardRect> LocalKeyboardCandidateCells(
    int width, const std::vector<int>& measured, bool expanded, bool exact = false) {
  std::vector<LocalKeyboardRect> cells;
  width = std::max(0, width);
  constexpr int row_step = kLocalKeyboardCandidateHeight + 4;
  if (exact) {
    for (size_t i = 0; i < measured.size(); ++i)
      cells.push_back({0, static_cast<int>(i) * row_step, width, kLocalKeyboardCandidateHeight});
    return cells;
  }
  if (!width) {
    for (size_t i = 0; i < measured.size(); ++i) cells.push_back({0, 0, 0, kLocalKeyboardCandidateHeight});
    return cells;
  }
  const auto natural = [width](int m) {
    return std::min(width, std::max(44, std::max(52, m + 24)));
  };
  size_t begin = 0;
  int row = 0;
  while (begin < measured.size()) {
    size_t end = begin;
    int used = 0;
    while (end < measured.size()) {
      const int w = natural(measured[end]);
      if (end > begin && w > width - used) break;
      used += w;
      ++end;
    }
    const int count = static_cast<int>(end - begin), extra = width - used;
    int x = expanded ? 0 : row * width;
    for (size_t i = begin; i < end; ++i) {
      const int w = natural(measured[i]) + extra / count +
          (static_cast<int>(i - begin) < extra % count ? 1 : 0);
      cells.push_back({x, expanded ? row * row_step : 0, w, kLocalKeyboardCandidateHeight});
      x += w;
    }
    begin = end;
    ++row;
  }
  return cells;
}

// Keycaps follow PenChat 0.2.16's keyboardPunctuation; actions stay ASCII so
// the native editor performs the conversion exactly once.
inline char16_t LocalKeyboardPunctuation(char c, bool chinese) {
  if (chinese) {
    switch (c) {
      case ',': return u'\uff0c';
      case '.': return u'\u3002';
      case '?': return u'\uff1f';
      case '!': return u'\uff01';
      case ':': return u'\uff1a';
      case ';': return u'\uff1b';
      case '(': return u'\uff08';
      case ')': return u'\uff09';
      case '[': return u'\u3010';
      case ']': return u'\u3011';
    }
  }
  return static_cast<unsigned char>(c);
}

inline std::u16string LocalKeyboardStatus(std::u16string status, bool busy,
                                          bool english_ui, int layout,
                                          bool parked, bool password) {
  if (!status.empty()) return status;
  if (busy) return english_ui ? u"Working..." : u"\u5904\u7406\u4e2d...";
  if (layout == 1 && parked && !password)
    return english_ui ? u"Pinyin saved" : u"\u62fc\u97f3\u5df2\u6682\u5b58";
  return {};
}

enum class LocalKeyboardPopup { kNone, kLayout, kPunctuation };

inline std::vector<LocalKeyboardKey> LocalKeyboardPopupKeys(
    LocalKeyboardPopup popup, bool english_ui = false, bool emoji = false) {
  if (popup == LocalKeyboardPopup::kLayout) {
    std::vector<LocalKeyboardKey> keys={{"layout:0", english_ui ? u"26-key Pinyin" : u"26\u952e\u62fc\u97f3"},
            {"layout:1", u"English"},
            {"layout:2", english_ui ? u"9-key Pinyin" : u"9\u952e\u62fc\u97f3"}};
    if (emoji) keys.push_back({"emoji-open",english_ui?u"Emoji":u"\u8868\u60c5"});
    return keys;
  }
  if (popup != LocalKeyboardPopup::kPunctuation) return {};
  // Same order as PenChat's twelve-mark popup. Native commits raw + mark.
  return {{"text:\uff0c", u"\uff0c"}, {"text:\u3002", u"\u3002"},
          {"text:\uff1f", u"\uff1f"}, {"text:\uff01", u"\uff01"},
          {"text:\u3001", u"\u3001"}, {"text:\uff1a", u"\uff1a"},
          {"text:\uff1b", u"\uff1b"}, {"text:\u201c", u"\u201c"},
          {"text:\u201d", u"\u201d"}, {"text:\uff08", u"\uff08"},
          {"text:\uff09", u"\uff09"}, {"text:'", u"'"}};
}

inline LocalKeyboardRows LocalKeyboardKeys(int layout, int page, bool shift,
                                           bool password = false) {
  LocalKeyboardRows rows;
  const bool chinese = layout != 1 && !password;
  const std::u16string space_label = layout == 1 ? u"English" : u"\u62fc\u97f3";
  auto letters = [shift, chinese](std::string text) {
    std::vector<LocalKeyboardKey> keys;
    for (char c : text) {
      if (shift && c >= 'a' && c <= 'z') c += 'A' - 'a';
      keys.push_back({"text:" + std::string(1, c),
                      std::u16string(1, LocalKeyboardPunctuation(c, chinese))});
    }
    return keys;
  };
  if (page == 1 || page == 2) {
    rows[0] = letters(page == 1 ? "1234567890" : "[]{}<>^~|\\");
    rows[1] = letters(page == 1 ? "@#%&*()-+" : "$&*_+=`\"'");
    rows[2] = letters(page == 1 ? "/=:;!?_" : "!?:;/-@");
    rows[2].insert(rows[2].begin(), {"symbols", page == 1 ? u"#+=" : u"123"});
    rows[2].push_back({"backspace", u"Backspace", 2});
  } else if (layout == 2 && !password) {
    // T9 groups emit the standard digit, not the letters painted on the key.
    // The parent IME owns digit-to-pinyin interpretation and disambiguation.
    rows[0] = {{"punctuation", u"1 \u6807\u70b9"}, {"text:2", u"2 ABC"}, {"text:3", u"3 DEF"}};
    rows[1] = {{"text:4", u"4 GHI"}, {"text:5", u"5 JKL"}, {"text:6", u"6 MNO"}};
    rows[2] = {{"text:7", u"7 PQRS"}, {"text:8", u"8 TUV"}, {"text:9", u"9 WXYZ"}};
    rows[3] = {{"numbers", u"123", 68}, {"language", u"Language", 64},
               {"space", space_label, 212}, {"backspace", u"Backspace", 88},
               {"enter", u"Enter", 104}};
    return rows;
  } else {
    rows[0] = letters("qwertyuiop");
    rows[1] = letters("asdfghjkl");
    rows[2] = letters("zxcvbnm");
    rows[2].insert(rows[2].begin(), {"shift", u"Shift"});
    rows[2].push_back({"backspace", u"Backspace", 2});
  }
  rows[3] = {{"numbers", page ? u"ABC" : u"123", 3},
             {"text:,", std::u16string(1, LocalKeyboardPunctuation(',', chinese)), 3},
             {"language", u"Language", 3}, {"space", space_label, 8},
             {"text:.", std::u16string(1, LocalKeyboardPunctuation('.', chinese)), 3},
             {"enter", u"Enter", 4}};
  return rows;
}

inline std::optional<size_t> LocalKeyboardEmojiCategory(std::string_view action) {
  constexpr std::string_view prefix="emoji-category:";
  if (action.substr(0,prefix.size())!=prefix || action.size()!=prefix.size()+1 ||
      action.back()<'0') return std::nullopt;
  const size_t category=action.back()-'0';
  return category<kKeyboardEmoji.size()?std::optional<size_t>(category):std::nullopt;
}

inline LocalKeyboardRows LocalKeyboardEmojiKeys(size_t category,bool english_ui) {
  LocalKeyboardRows rows;
  const auto& entries=kKeyboardEmoji[category];
  const size_t columns=(entries.size()+rows.size()-2)/(rows.size()-1);
  for (size_t i=0;i<entries.size();++i)
    rows[i/columns].push_back({"emoji:"+std::to_string(category*entries.size()+i),
                        std::u16string(entries[i])});
  constexpr std::array<const char16_t*,4> english={u"Faces",u"People",u"Things",u"Nature"};
  constexpr std::array<const char16_t*,4> chinese={
      u"\u7b11\u8138",u"\u4eba\u7269",u"\u7269\u4ef6",u"\u81ea\u7136"};
  rows.back().push_back({"emoji-back",u""});
  for (size_t i=0;i<kKeyboardEmoji.size();++i)
    rows.back().push_back({"emoji-category:"+std::to_string(i),(english_ui?english:chinese)[i]});
  rows.back().push_back({"emoji-delete",u""});
  return rows;
}

// Integer partitions cover the available area exactly, including odd sizes.
inline LocalKeyboardRect LocalKeyboardCell(LocalKeyboardRect r, int index,
                                            int count, bool horizontal) {
  if (count <= 0 || index < 0 || index >= count) return {};
  const int extent = horizontal ? r.width : r.height;
  const int begin = static_cast<int>(int64_t{extent} * index / count);
  const int end = static_cast<int>(int64_t{extent} * (index + 1) / count);
  return horizontal ? LocalKeyboardRect{r.x + begin, r.y, end - begin, r.height}
                    : LocalKeyboardRect{r.x, r.y + begin, r.width, end - begin};
}

inline LocalKeyboardRect LocalKeyboardInset(LocalKeyboardRect r, int inset) {
  const int x = std::min(inset, r.width / 2);
  const int y = std::min(inset, r.height / 2);
  return {r.x + x, r.y + y, r.width - 2 * x, r.height - 2 * y};
}

inline LocalKeyboardRect LocalKeyboardEditMenuBounds(ScreenSafety host,LocalKeyboardRect preview,
    int anchor_x,int anchor_y,int commands,bool vertical) {
  // PenChat selection buttons are at least 88px wide with 4px gaps.
  const int w=std::clamp(host.width-16,0,vertical?200:commands*88+(commands-1)*4);
  const int h=vertical?commands*52:48;
  if (host.height<h+8 || w<=0) return {};
  const int x=std::clamp(anchor_x-w/2,8,std::max(8,host.width-w-8));
  const int above=preview.y-8-h,below=preview.y+preview.height+8;
  if (above>=4 || below+h<=host.height-4) {
    const auto box=host.Fit(LocalKeyboardRect{x,above>=4?above:below,w,h});
    if (box.y+box.height<=preview.y || box.y>=preview.y+preview.height) return box;
  }
  // A short split screen can have no room above or below the editor.
  // Use the key bank instead, keeping the protruding selection grips clear.
  constexpr int grip_gap=24;
  const int left=preview.x-grip_gap;
  const int right=preview.x+preview.width+grip_gap;
  const bool use_left=left>=host.width-right;
  const int side_w=std::min(w,(use_left?left:host.width-right)-8);
  if (side_w<(vertical?80:44*commands)) return {};
  const auto box=host.Fit(LocalKeyboardRect{use_left?left-side_w:right,
      std::clamp(anchor_y-h/2,4,host.height-h-4),side_w,h});
  return (use_left?box.x+box.width<=left:box.x>=right)?box:LocalKeyboardRect{};
}

struct LocalKeyboardPopupGeometry {
  LocalKeyboardRect panel;
  std::vector<LocalKeyboardRect> items;
};

inline LocalKeyboardPopupGeometry LocalKeyboardPopupBounds(
    LocalKeyboardRect available, LocalKeyboardRect anchor,
    LocalKeyboardPopup popup, bool emoji = false) {
  if (popup == LocalKeyboardPopup::kNone) return {};
  const bool layouts = popup == LocalKeyboardPopup::kLayout;
  const int w = std::min(available.width, layouts ? 224 : 304);
  const int rows = layouts && emoji?4:3;
  const int wanted_height = layouts ? (emoji?200:152) : 156;
  const int above = std::clamp(anchor.y - available.y - 4, 0, available.height);
  const int below_start = std::clamp(anchor.y + anchor.height + 4,
      available.y, available.y + available.height);
  const int below = available.y + available.height - below_start;
  // The globe menu stays above its key, leaving its release target untouched.
  // Punctuation lives in the first row and may need to open below instead.
  const bool open_above = layouts || above >= wanted_height || above >= below;
  const int h = std::min(wanted_height, open_above ? above : below);
  LocalKeyboardPopupGeometry g;
  g.panel = {std::clamp(anchor.x + (anchor.width - w) / 2,
                        available.x, available.x + available.width - w),
             open_above ? available.y + above - h : below_start, w, h};
  const auto inner = LocalKeyboardInset(g.panel, 4);
  for (int i = 0; i < (layouts ? rows : 12); ++i)
    g.items.push_back(LocalKeyboardCell(
        LocalKeyboardCell(inner, layouts ? i : i / 4, rows, false),
        layouts ? 0 : i % 4, layouts ? 1 : 4, true));
  return g;
}

struct LocalKeyboardGeometry {
  LocalKeyboardRect overlay, keyboard, preview, preedit, status, exact, candidates;
  std::vector<LocalKeyboardRect> keys;
  std::array<LocalKeyboardRect, 2> finish;
  LocalKeyboardRect official, clipboard, candidate_expand;
  LocalKeyboardRect language, punctuation;
  bool landscape = false;
  bool penchat = false;
  bool wide_dock = false;
  bool shared_candidate_actions = false;
  int key_inset = 2;
  ScreenSafety safety;

  LocalKeyboardRect FitControl(LocalKeyboardRect rect) const {
    rect=safety.Fit(rect);
    rect.width=std::min(rect.width,overlay.width);
    rect.x=std::clamp(rect.x,0,overlay.width-rect.width);
    return rect;
  }
};

inline int LocalKeyboardSafeMargin(int width, int height) {
  return width >= 240 && width < 400 && width < height ? 32 : 4;
}

inline bool LocalKeyboardStripPanel(int width,int height) {
  const int short_side=std::min(width,height),long_side=std::max(width,height);
  return short_side>=240 && int64_t{long_side}*100>int64_t{short_side}*274;
}

inline bool LocalKeyboardLandscapePreference(int width,int height,std::string_view saved) {
  if(saved=="0")return false;
  if(saved=="1")return true;
  return LocalKeyboardStripPanel(width,height);
}

inline LocalKeyboardRect LocalKeyboardClipboardBounds(const LocalKeyboardGeometry& g,int dock_top) {
  const auto a=g.clipboard;
  const int w=std::clamp(g.overlay.width-16,0,336);
  const int above=std::max(0,a.y-dock_top-12);
  const int below=std::max(0,g.overlay.height-a.y-a.height-12);
  const bool open_below=dock_top>0 && above<240 && above<below;
  const int h=std::min(240,open_below?below:above);
  return g.FitControl({std::clamp(a.x+a.width-w,8,std::max(8,g.overlay.width-w-8)),
      open_below?a.y+a.height+4:a.y-h-4,w,h});
}

inline std::vector<LocalKeyboardRect> LocalKeyboardEmojiKeyBounds(const LocalKeyboardGeometry& g) {
  auto area=g.keyboard;
  if (g.penchat) {
    const int side=!g.landscape && g.overlay.width<400?0:
        LocalKeyboardSafeMargin(g.overlay.width,g.overlay.height);
    const int bottom=g.landscape?6:std::max(side,g.safety.corner_inset());
    area.x+=std::min(side,area.width/2);
    area.width=std::max(0,area.width-2*side);
    area.height=std::max(0,area.height-bottom);
    // The docked portrait hide button remains a live sibling of the emoji
    // page. Keep the entire picker (including Delete) above its hit region.
    if (!g.landscape && g.finish[1].height>0)
      area.height=std::clamp(g.finish[1].y-4-area.y,0,area.height);
  }
  const int footer_height=std::min(48,area.height/4);
  const LocalKeyboardRect grid={area.x,area.y,area.width,area.height-footer_height};
  const auto footer=g.FitControl(LocalKeyboardRect{
      area.x,area.y+grid.height,area.width,footer_height});
  const int columns=area.width<420?4:6;
  const int count=static_cast<int>(kKeyboardEmoji.front().size());
  const int rows=(count+columns-1)/columns;
  std::vector<LocalKeyboardRect> bounds;
  for (int row=0;row<rows;++row) {
    const auto line=g.FitControl(LocalKeyboardCell(grid,row,rows,false));
    for (int column=0;column<columns && row*columns+column<count;++column)
      bounds.push_back(LocalKeyboardCell(line,column,columns,true));
  }
  const int controls=static_cast<int>(kKeyboardEmoji.size())+2;
  for (int i=0;i<controls;++i)
    bounds.push_back(LocalKeyboardCell(footer,i,controls,true));
  return bounds;
}

inline LocalKeyboardPopupGeometry LocalKeyboardPopupBounds(
    const LocalKeyboardGeometry& g, LocalKeyboardPopup popup, bool emoji = false) {
  const int rows=popup==LocalKeyboardPopup::kLayout && emoji?4:3;
  auto result = LocalKeyboardPopupBounds(LocalKeyboardInset(g.overlay,
      LocalKeyboardSafeMargin(g.overlay.width, g.overlay.height)),
      popup == LocalKeyboardPopup::kLayout ? g.language : g.punctuation, popup,emoji);
  if(g.penchat && !g.landscape && popup==LocalKeyboardPopup::kLayout) {
    const auto area=LocalKeyboardInset(g.overlay,LocalKeyboardSafeMargin(g.overlay.width,g.overlay.height));
    const int w=std::min(320,area.width);
    const int h=std::min(208,std::max(0,g.language.y-area.y-12));
    result.panel={std::clamp(g.language.x+(g.language.width-w)/2,area.x,area.x+area.width-w),g.language.y-12-h,w,h};
    result.items.clear();
    const auto inner=LocalKeyboardInset(result.panel,8);
    for(int i=0;i<rows;++i)result.items.push_back(LocalKeyboardCell(inner,i,rows,false));
  }
  const auto safe=g.FitControl(result.panel);
  if (safe.x!=result.panel.x || safe.y!=result.panel.y || safe.width!=result.panel.width || safe.height!=result.panel.height) {
    result.panel=safe;
    const auto inner=LocalKeyboardInset(safe,g.penchat && !g.landscape && popup==LocalKeyboardPopup::kLayout?8:4);
    result.items.clear();
    for(int i=0;i<(popup==LocalKeyboardPopup::kLayout?rows:12);++i)
      result.items.push_back(LocalKeyboardCell(LocalKeyboardCell(inner,
          popup==LocalKeyboardPopup::kLayout?i:i/4,rows,false),
          popup==LocalKeyboardPopup::kLayout?0:i%4,popup==LocalKeyboardPopup::kLayout?1:4,true));
  }
  return result;
}

inline bool LocalKeyboardHasComposition(int layout,int page,bool password,
                                        std::u16string_view preedit) {
  return (layout == 0 || layout == 2) && page == 0 && !password &&
      !preedit.empty();
}
inline bool LocalKeyboardCanExpand(int layout, int page, bool password,
                                    std::u16string_view preedit,
                                    size_t candidates) {
  return LocalKeyboardHasComposition(layout,page,password,preedit) && candidates>0;
}

inline bool LocalKeyboardUsesPenChat(int width, int height) {
  if(width<240 || height<200)return false;
  if(height>width) {
    const int row=std::clamp(static_cast<int>(width*.12),52,72);
    const int bottom=std::clamp(static_cast<int>(width*.10),44,60);
    const int lift=std::max(width<400?48:0,static_cast<int>(std::lround(bottom/10.))*10);
    const int side=std::max(width<400?32:24,static_cast<int>(std::ceil(width*.08)));
    // Short portrait hosts retain the compact layout rather than squeezing
    // the editor/IME strip above a negative key origin.
    return height>=std::lround((3*row+18+bottom)*1.5)+lift+2*side+4+48+36+52+8;
  }
  return width>=720 && int64_t{width}>=int64_t{height}*3;
}
// Landscape midpoint between the Y02 (936:280) and Y07 (1210:568) panels.
inline bool LocalKeyboardUsesWideDock(int width,int height) {
  return height>=240 && width>height && int64_t{width}*100<=int64_t{height}*274;
}

// Geometry adapted from PenChat 409c23e EditorLayout / keyboardKeys under
// Apache-2.0; see licenses/PenChat-UI-NOTICE. Native IME ownership is unchanged.
inline LocalKeyboardGeometry LocalKeyboardPenChatBounds(int width,int height,
    int layout,int page,bool can_expand,bool password,bool expanded,bool rounded,
    int landscape_top=0,int right_inset=0) {
  LocalKeyboardGeometry g;
  const int usable=width-right_inset;
  g.wide_dock=landscape_top>0 && LocalKeyboardUsesWideDock(width,height);
  g.overlay={0,0,usable,height};g.landscape=width>=height;
  g.penchat=true;g.key_inset=0;g.shared_candidate_actions=!g.landscape;
  g.safety={width,height,rounded};
  const bool nine=layout==2 && page==0 && !password;
  const auto rows=LocalKeyboardKeys(layout,page,false,password);
  const int safe_side=width<400 && !g.landscape?32:24;
  const int top=std::max(safe_side,g.safety.corner_inset());
  const int bottom=std::max(safe_side+4,g.safety.corner_inset());
  const int split=g.landscape && !g.wide_dock?width-std::max(352,static_cast<int>(width*.4)-8):usable;
  int key_top=6,row_height=0,bottom_height=44,bottom_y=height-50;
  int detail_x=split+8,detail_width=width-detail_x-8,actions_y=height-52;
  if(g.wide_dock) {
    // Use the landscape key rows across the dock. The editor above it remains
    // the text target; tools and candidates share a row, not a hit rectangle.
    actions_y=landscape_top;
    const int gap=4;
    const int side=std::max(gap,g.safety.side_inset(actions_y,44));
    const int strip=usable-2*side;
    const int cancel=std::min(84,strip/6),system=std::min(128,strip/5);
    const int icon=std::min(48,strip/8);
    g.finish[0]={side,actions_y,cancel,44};
    g.finish[1]={usable-side-icon,actions_y,icon,44};
    g.clipboard={g.finish[1].x-gap-icon,actions_y,icon,44};
    g.official={g.clipboard.x-gap-system,actions_y,system,44};
    detail_x=side+cancel+gap;
    detail_width=g.official.x-gap-detail_x;
    g.preedit={detail_x,actions_y,std::min(112,detail_width/3),44};
    detail_x+=g.preedit.width;
    detail_width-=g.preedit.width;
    g.candidates={detail_x,actions_y,detail_width,44};
    key_top=actions_y+52;
    const int key_space=height-std::max(6,g.safety.margin())-key_top;
    bottom_height=std::clamp((key_space-18)/4,24,44);
    row_height=std::max(1,(key_space-bottom_height-18)/3);
    bottom_y=key_top+3*(row_height+6);
  } else if(g.landscape) {
    key_top=std::max(key_top,landscape_top);
    row_height=(bottom_y-key_top-18)/3;
    g.preview={detail_x,key_top+48,detail_width,actions_y-key_top-54};
    g.candidates={detail_x,key_top,detail_width,44};
    g.preedit={detail_x,key_top+48,detail_width,32};
    const int done_x=detail_x+detail_width-44-4-104;
    g.finish[0]={detail_x,actions_y,detail_width-44-104-64-12,44};
    g.official={done_x-68,actions_y,64,44};
    g.finish[1]={done_x,actions_y,104,44};
    g.clipboard={detail_x+detail_width-44,actions_y,44,44};
  } else {
    const int base_row=std::clamp(static_cast<int>(width*.12),52,72);
    const int base_bottom=std::clamp(static_cast<int>(width*.10),44,60);
    const int lift=std::max(width<400?48:0,static_cast<int>(std::lround(base_bottom/10.))*10);
    const int key_height=std::lround((3*base_row+18+base_bottom)*1.5);
    bottom_height=std::lround(base_bottom*1.5);
    row_height=std::lround((key_height-bottom_height-18)/3.);
    bottom_y=height-bottom-lift-bottom_height;
    key_top=bottom_y-3*(row_height+6);
    detail_x=width<400?0:safe_side;detail_width=usable-2*detail_x;
    // Lift the candidate row, not the keys; phonetic text gets a full-width
    // compact row underneath instead of consuming candidate-strip width.
    actions_y=key_top-52-kLocalKeyboardPortraitPreeditHeight;
    g.preedit={detail_x,actions_y+kLocalKeyboardCandidateHeight,
               detail_width,kLocalKeyboardPortraitPreeditHeight};
    g.preview={detail_x,top,detail_width,std::max(0,actions_y-top-8)};
    g.candidates={detail_x,actions_y,detail_width,44};
    const int cancel=std::min(84,detail_width/4),official=std::min(64,detail_width/3);
    g.finish[0]={detail_x,actions_y,cancel,44};
    g.official={detail_x+(detail_width-official)/2,actions_y,official,44};
    g.clipboard={detail_x+detail_width-44,actions_y,44,44};
  }
  g.status=g.preedit;
  g.keyboard={0,key_top,split,height-key_top};
  const int margin=!g.landscape && width<400?0:4;
  const double equal=(split-2*margin-36)/10.;
  const int rail=nine?std::min(88,(split-2*margin)/4):0;
  g.exact={margin,key_top,rail,nine?3*row_height+12:0};
  auto save=[&](const LocalKeyboardKey& key,LocalKeyboardRect rect) {
    rect=g.FitControl(rect);g.keys.push_back(rect);
    if(key.action=="language")g.language=rect;
    if(key.action=="punctuation")g.punctuation=rect;
  };
  for(int row=0;row<3;++row) {
    const int y=key_top+row*(row_height+6);
    const int left=std::max(margin,g.safety.side_inset(y,row_height));
    const int right=split-left;
    const double unit=nine?(right-left-rail-12)/3.:(right-left-36)/10.;
    double x=nine?left+rail+4:row==1?(split-(rows[row].size()*unit+(rows[row].size()-1)*4))/2.:left;
    for(const auto& key:rows[row]) {
      const int start=std::lround(x);
      const int amount=nine?static_cast<int>(std::lround(unit)):
          key.action=="backspace"?right-start:
          (key.action=="shift" || key.action=="symbols")?static_cast<int>(std::lround(unit+2)):
          static_cast<int>(std::lround(unit));
      save(key,{start,y,std::clamp(amount,0,std::max(0,right-start)),row_height});
      x+=(key.action=="shift" || key.action=="symbols"?amount:unit)+4;
    }
  }
  const int left=std::max(margin,g.safety.side_inset(bottom_y,bottom_height));
  const int available=split-2*left;
  std::vector<int> widths;int fixed=0,visible=0;
  for(const auto& key:rows[3]) {
    int amount=key.action=="space"?0:
        !g.landscape && key.action=="language"?-1:
        nine?(key.action=="numbers"?68:key.action=="language"?64:key.action=="backspace"?88:104):
        key.action=="numbers"?static_cast<int>(std::lround(equal+14)):
        key.action=="enter"?static_cast<int>(std::lround(2*equal-4)):static_cast<int>(std::lround(equal+10));
    if(amount>=0) {++visible;fixed+=amount;}
    widths.push_back(amount);
  }
  const int budget=std::max(0,available-(visible-1)*4-std::min(44,available/4));
  if(fixed>budget && fixed) {
    const int total=fixed;
    fixed=0;
    // Recompute proportional controls without scaling glyphs or the surface.
    for(auto& amount:widths)if(amount>0){amount=static_cast<int>(int64_t{amount}*budget/total);fixed+=amount;}
  }
  int x=left;
  LocalKeyboardRect globe;
  if(!g.landscape) {
    const int center=8+std::lround(equal+14)+static_cast<int>(std::lround(equal+10))/2;
    globe=g.safety.Fit(LocalKeyboardRect{center-38,(bottom_y+bottom_height-1+height-1)/2-27,48,48});
    globe.x=std::clamp(globe.x,margin,usable-margin-globe.width);
    globe.y=std::min(globe.y,height-LocalKeyboardSafeMargin(width,height)-globe.height);
    g.finish[1]=g.safety.Fit(LocalKeyboardRect{usable-globe.x-56,globe.y+2,64,44});
    g.finish[1].x=std::clamp(g.finish[1].x,margin,usable-margin-g.finish[1].width);
  }
  for(size_t i=0;i<rows[3].size();++i) {
    if(widths[i]<0){save(rows[3][i],globe);continue;}
    const int amount=rows[3][i].action=="space"?available-fixed-(visible-1)*4:widths[i];
    save(rows[3][i],{x,bottom_y,std::max(0,amount),bottom_height});x+=amount+4;
  }
  const int expand=can_expand?std::min(g.landscape?44:64,std::max(0,detail_width-8)):0;
  g.candidate_expand={detail_x+detail_width-expand,g.candidates.y,expand,44};
  g.candidates.width-=expand?expand+4:0;
  if(can_expand && expanded) {
    if(g.landscape && !g.wide_dock) {
      g.candidates.height=g.preview.y+g.preview.height-g.candidates.y;
      g.preview.height=0;
    }
    else g.candidates={margin,key_top,usable-2*margin,bottom_y+bottom_height-key_top};
  }
  g.preview=g.FitControl(g.preview);
  g.exact=g.FitControl(g.exact);
  g.candidates=g.FitControl(g.candidates);
  g.candidate_expand=g.FitControl(g.candidate_expand);
  return g;
}

// Pass LocalKeyboardCanExpand's result, not simply the presence of raw text.
// The former exact/editor-expanded flags are intentionally not part of this API.
inline LocalKeyboardGeometry LocalKeyboardBounds(int width, int height,
                                                 int layout, int page,
                                                 bool can_expand = false,
                                                 bool password = false,
                                                 bool candidates_expanded = false,
                                                 bool rounded = false,
                                                 int landscape_top = 0,
                                                 int right_inset = 0) {
  // Select the variant using the physical size, not the narrowed hit area.
  const bool uses_dock=landscape_top>0 && LocalKeyboardUsesWideDock(width,height);
  right_inset=width<height || uses_dock?std::clamp(right_inset,0,std::max(0,width/3)):0;
  if(LocalKeyboardUsesPenChat(width,height) || uses_dock)
    return LocalKeyboardPenChatBounds(width,height,layout,page,
        can_expand && (layout==0 || layout==2) && page==0 && !password,
        password,candidates_expanded,rounded,landscape_top,right_inset);
  LocalKeyboardGeometry g;
  g.overlay = {0, 0, std::max(0, width-right_inset), std::max(0, height)};
  g.safety={std::max(0,width),g.overlay.height,rounded};
  // In narrow portrait, outer keys otherwise sit inside the host's edge
  // gestures (21px top/bottom, 31px back including evdev coverage). Keep the
  // controls away from all four edges; never bypass foreground arbitration.
  const int margin = std::max(LocalKeyboardSafeMargin(width, height),g.safety.corner_inset());
  auto inner = LocalKeyboardInset(g.overlay, margin);
  g.landscape = width > height;
  if (g.landscape) {
    const int reserve=std::clamp(landscape_top-inner.y,0,inner.height);
    inner.y+=reserve;
    inner.height-=reserve;
  }
  LocalKeyboardRect detail = inner;
  if (g.landscape) {
    const int left = static_cast<int>(int64_t{inner.width} * 61 / 100);
    g.keyboard = {inner.x, inner.y, left, inner.height};
    const int gap = std::min(8, inner.width - left);
    detail = {inner.x + left + gap, inner.y, inner.width - left - gap, inner.height};
  } else {
    const int key_height = static_cast<int>(
        std::min<int64_t>(320, int64_t{inner.height} * 42 / 100));
    g.keyboard = {inner.x, inner.y + inner.height - key_height,
                  inner.width, key_height};
    detail.height -= key_height;
  }

  // Reserve the compact rows even when empty, so composition never moves the
  // preview or footer. Small diagnostic hosts degrade without negative bounds.
  const int footer = std::min(48, detail.height);
  const int compact = std::min(kLocalKeyboardCandidateHeight, detail.height - footer);
  const int messages = std::min(24, detail.height - footer - compact);
  const int body = detail.height - footer - (g.landscape ? 0 : messages);
  can_expand = can_expand && (layout == 0 || layout == 2) && page == 0 && !password;
  const int choices = can_expand && candidates_expanded
      ? std::max(compact, body - 48) : compact;
  int y = detail.y;
  auto band = [&](int h) {
    LocalKeyboardRect r{detail.x, y, detail.width, h};
    y += h;
    return r;
  };
  g.candidates = band(choices);
  const int toggle_width = can_expand ? std::min(48, detail.width) : 0;
  g.candidate_expand = {detail.x + detail.width - toggle_width, detail.y,
                        toggle_width, compact};
  g.candidates.width -= toggle_width;
  g.preedit = {detail.x, y, detail.width, messages};
  g.status = g.preedit;
  if (!g.landscape) y += messages;
  g.preview = band(body - choices);
  const auto finish = band(footer);
  // Preserve the old footer partitions, merging layout and numbers into Official.
  auto footer_cell = [&](int begin, int end) {
    const int x = static_cast<int>(int64_t{finish.width} * begin / 61);
    const int right = static_cast<int>(int64_t{finish.width} * end / 61);
    return LocalKeyboardRect{finish.x + x, finish.y, right - x, finish.height};
  };
  g.finish[0] = footer_cell(0, 13);
  g.official = footer_cell(13, 34);
  g.finish[1] = footer_cell(34, 53);
  g.clipboard = footer_cell(53, 61);

  const auto rows = LocalKeyboardKeys(layout, page, false, password);
  const int bottom = std::min(48, g.keyboard.height / 4);
  const LocalKeyboardRect letters{g.keyboard.x, g.keyboard.y,
      g.keyboard.width, g.keyboard.height - bottom};
  const bool nine = layout == 2 && page == 0 && !password;
  // Keep the All/filter rail even before the first query. Shrink it on narrow
  // screens rather than letting a fixed 88px push the three key columns out.
  g.exact = {letters.x, letters.y,
             nine ? std::min(88, letters.width / 4) : 0, nine ? letters.height : 0};
  const int rail = nine ? g.exact.width + std::min(4, letters.width - g.exact.width) : 0;
  for (int row = 0; row < 4; ++row) {
    auto r = row < 3 ? LocalKeyboardCell(letters, row, 3, false)
        : LocalKeyboardRect{g.keyboard.x, g.keyboard.y + letters.height,
                            g.keyboard.width, bottom};
    if (nine && row < 3) {
      r.x += rail;
      r.width -= rail;
    }
    if (!nine && row == 1) {
      const int indent = r.width / 20;
      r.x += indent;
      r.width -= 2 * indent;
    }
    int total = 0, start = 0;
    auto weight = [&](const LocalKeyboardKey& key) {
      // PenChat keeps the four nine-key utility buttons fixed and gives the
      // extra width to Space. Narrow portrait hosts retain bounded proportions.
      if (nine && row == 3 && r.width >= 400)
        return key.action == "space" ? r.width - 340 : key.weight + 4;
      return key.weight;
    };
    for (const auto& key : rows[row]) total += weight(key);
    for (const auto& key : rows[row]) {
      const int x = static_cast<int>(int64_t{r.width} * start / total);
      start += weight(key);
      const int end = static_cast<int>(int64_t{r.width} * start / total);
      g.keys.push_back({r.x + x, r.y, end - x, r.height});
      if (key.action == "language") g.language = g.keys.back();
      if (key.action == "punctuation") g.punctuation = g.keys.back();
    }
  }
  return g;
}

}  // namespace pen
#endif  // PEN_BROWSER_LOCAL_KEYBOARD_LAYOUT_H_
