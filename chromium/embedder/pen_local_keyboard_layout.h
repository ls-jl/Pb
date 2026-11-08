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
          !(left.action.substr(0, 5) == "text:" &&
            right.action.substr(0, 5) == "text:")) return false;
    }
  }
  return true;
}

inline bool LocalKeyboardActionAllowed(std::string_view action, bool busy,
                                       bool password) {
  if (password && (action == "copy" || action == "cut" || action == "language" ||
      action == "layout" || action == "punctuation" || action.substr(0, 7) == "layout:")) return false;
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

inline std::vector<LocalKeyboardRect> LocalKeyboardCandidateCells(
    int width, const std::vector<int>& measured, bool expanded, bool exact = false) {
  std::vector<LocalKeyboardRect> cells;
  width = std::max(0, width);
  constexpr int row_step = kLocalKeyboardCandidateHeight + 4;
  int x = 0, y = 0;
  for (const int measurement : measured) {
    const int w = exact ? width : std::min(width, std::max(52, measurement + 24));
    if ((exact || expanded) && x && x + w > width) { x = 0; y += row_step; }
    cells.push_back({x, y, w, kLocalKeyboardCandidateHeight});
    if (exact) { y += row_step; x = 0; }
    else x += w + 4;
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
    LocalKeyboardPopup popup, bool english_ui = false) {
  if (popup == LocalKeyboardPopup::kLayout)
    return {{"layout:0", english_ui ? u"26-key Pinyin" : u"26\u952e\u62fc\u97f3"},
            {"layout:1", u"English"},
            {"layout:2", english_ui ? u"9-key Pinyin" : u"\u4e5d\u5bab\u683c\u62fc\u97f3"}};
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

struct LocalKeyboardPopupGeometry {
  LocalKeyboardRect panel;
  std::vector<LocalKeyboardRect> items;
};

inline LocalKeyboardPopupGeometry LocalKeyboardPopupBounds(
    LocalKeyboardRect available, LocalKeyboardRect anchor,
    LocalKeyboardPopup popup) {
  if (popup == LocalKeyboardPopup::kNone) return {};
  const bool layouts = popup == LocalKeyboardPopup::kLayout;
  const int w = std::min(available.width, layouts ? 224 : 304);
  const int wanted_height = layouts ? 152 : 156;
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
  for (int i = 0; i < (layouts ? 3 : 12); ++i)
    g.items.push_back(LocalKeyboardCell(
        LocalKeyboardCell(inner, layouts ? i : i / 4, 3, false),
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
};

inline int LocalKeyboardSafeMargin(int width, int height) {
  return width >= 240 && width < 400 && width < height ? 32 : 4;
}

inline LocalKeyboardPopupGeometry LocalKeyboardPopupBounds(
    const LocalKeyboardGeometry& g, LocalKeyboardPopup popup) {
  return LocalKeyboardPopupBounds(LocalKeyboardInset(g.overlay,
      LocalKeyboardSafeMargin(g.overlay.width, g.overlay.height)),
      popup == LocalKeyboardPopup::kLayout ? g.language : g.punctuation, popup);
}

inline bool LocalKeyboardCanExpand(int layout, int page, bool password,
                                    std::u16string_view preedit,
                                    size_t candidates) {
  return (layout == 0 || layout == 2) && page == 0 && !password &&
      !preedit.empty() && candidates > 0;
}

// Pass LocalKeyboardCanExpand's result, not simply the presence of raw text.
// The former exact/editor-expanded flags are intentionally not part of this API.
inline LocalKeyboardGeometry LocalKeyboardBounds(int width, int height,
                                                 int layout, int page,
                                                 bool can_expand = false,
                                                 bool password = false,
                                                 bool candidates_expanded = false) {
  LocalKeyboardGeometry g;
  g.overlay = {0, 0, std::max(0, width), std::max(0, height)};
  // In narrow portrait, outer keys otherwise sit inside the host's edge
  // gestures (21px top/bottom, 31px back including evdev coverage). Keep the
  // controls away from all four edges; never bypass foreground arbitration.
  const int margin = LocalKeyboardSafeMargin(width, height);
  auto inner = LocalKeyboardInset(g.overlay, margin);
  g.landscape = width > height;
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
  const int body = detail.height - footer - messages;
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
  const auto message_band = band(messages);
  // Mutually exclusive labels share one readable line; raw preedit wins.
  g.preedit = message_band;
  g.status = message_band;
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
