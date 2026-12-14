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
#ifndef PEN_BROWSER_PEN_KEYBOARD_EDIT_H_
#define PEN_BROWSER_PEN_KEYBOARD_EDIT_H_

#include <algorithm>
#include <cstdint>
#include <memory>
#include <string>
#include <string_view>
#include <utility>

namespace pen {
// One writer per keyboard lifetime. Copies pin the observed UTF-16 value;
// candidate queries have a separate revision and never own the document.
class KeyboardTextSnapshot {
 public:
  KeyboardTextSnapshot();
  KeyboardTextSnapshot(const KeyboardTextSnapshot&);
  KeyboardTextSnapshot& operator=(const KeyboardTextSnapshot&);
  ~KeyboardTextSnapshot();

  const std::u16string& value() const { return *value_; }
  uint64_t revision() const { return revision_; }
  bool operator==(const KeyboardTextSnapshot& other) const {
    return value_ == other.value_;
  }
  bool Update(std::u16string text);
  void clear() { Update({}); }

 private:
  std::shared_ptr<const std::u16string> value_;
  uint64_t revision_ = 0;
};

struct KeyboardEdit {
  size_t start;
  size_t end;
  std::u16string text;
};

enum class KeyboardApplyResult { kUnchanged, kApplied, kSuperseded, kSelectionUnsupported };

inline bool KeyboardUtf16Boundary(std::u16string_view value, size_t index) {
  return index <= value.size() && !(index && index < value.size() &&
      value[index-1] >= 0xd800 && value[index-1] <= 0xdbff &&
      value[index] >= 0xdc00 && value[index] <= 0xdfff);
}

// Native selection/edit methods may synchronously notify observers. Never
// continue with a target or request invalidated by one of those notifications.
template <typename Current, typename Select, typename Replace>
KeyboardApplyResult ApplyKeyboardEdit(const KeyboardEdit& edit, bool changed,
    Current current, Select select, Replace replace) {
  if (!current()) return KeyboardApplyResult::kSuperseded;
  if (!changed) return KeyboardApplyResult::kUnchanged;
  const bool selected = select(edit.start, edit.end);
  if (!current()) return KeyboardApplyResult::kSuperseded;
  if (!selected) return KeyboardApplyResult::kSelectionUnsupported;
  replace(edit.text);
  return current() ? KeyboardApplyResult::kApplied : KeyboardApplyResult::kSuperseded;
}

// External whole-text editors must not truncate a script-provided initial
// value merely on focus. Chromium still enforces the real limit on edits.
inline int KeyboardMaximumHint(int maximum, size_t initial_units) {
  return maximum > 0 && initial_units <= static_cast<size_t>(maximum) ? maximum : -1;
}

// Keep unchanged native text/markup instead of selecting the entire document.
// TextInputClient ranges count UTF-16 units; never split a surrogate pair.
inline KeyboardEdit KeyboardTextEdit(std::u16string_view before,
                                     std::u16string_view after,
                                     int max_length = -1) {
  size_t start = 0;
  while (start < std::min(before.size(), after.size()) && before[start] == after[start]) ++start;
  if (!KeyboardUtf16Boundary(before, start) || !KeyboardUtf16Boundary(after, start)) --start;
  size_t suffix = 0;
  while (before.size()-suffix > start && after.size()-suffix > start &&
         before[before.size()-suffix-1] == after[after.size()-suffix-1]) ++suffix;
  if (!KeyboardUtf16Boundary(before, before.size()-suffix) || !KeyboardUtf16Boundary(after, after.size()-suffix)) --suffix;
  KeyboardEdit edit{start, before.size()-suffix,
                    std::u16string(after.substr(start, after.size()-suffix-start))};
  if (max_length >= 0) {
    const size_t retained = before.size() - (edit.end-edit.start);
    const size_t room = retained < static_cast<size_t>(max_length) ? max_length-retained : 0;
    size_t accepted = std::min(room, edit.text.size());
    if (!KeyboardUtf16Boundary(edit.text, accepted)) --accepted;
    edit.text.resize(accepted);
  }
  return edit;
}

// A complete external state may arrive again as a terminal response. Remember
// only verified projections: repeating a truncated UTF-16 state must not edit
// it a second time or fill a leftover surrogate-sized gap differently.
class KeyboardTextProjector {
 public:
  KeyboardEdit Prepare(std::u16string_view current, std::u16string_view requested,
                       int maximum) const {
    if (verified_ && current == accepted_ && requested == requested_ && maximum == maximum_)
      return KeyboardTextEdit(current, accepted_);
    return KeyboardTextEdit(current, requested, maximum);
  }
  void Commit(std::u16string requested, int maximum, std::u16string accepted) {
    requested_ = std::move(requested);
    accepted_ = std::move(accepted);
    maximum_ = maximum;
    verified_ = true;
  }
 private:
  std::u16string requested_;
  std::u16string accepted_;
  int maximum_ = -1;
  bool verified_ = false;
};
}  // namespace pen
#endif  // PEN_BROWSER_PEN_KEYBOARD_EDIT_H_
