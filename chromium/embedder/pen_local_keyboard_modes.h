// Copyright 2026 ls-jl and PenChat contributors
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 以下双授权仅适用于 ls-jl 的 Pb 原创贡献。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// Only original Pb contributions by ls-jl are covered below.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
// Pb: ls-jl's original contributions only. Earlier PenChat Apache-2.0
// grants and third-party terms are unchanged. See docs/licensing/penchat-scope.md.
//
// Adapted from PenChat 0.2.16, clean HEAD:
// ad338923c5a46faf28c10a18913d2b03e0602036
// native/lvgl-app/src/editor.hpp (EditorState layout/globe/composition):
//   Git blob d01ae6ce4ddf5ed752a4b92c8e019e7422647b88
// native/lvgl-app/src/app_keyboard.cpp (shift, punctuation, preference/reset):
//   Git blob f2f5b725bacbb37a1944d058bd37736492f84c5d
// File SHA-256 values are recorded in test_local_keyboard_modes.py.

#ifndef PEN_BROWSER_LOCAL_KEYBOARD_MODES_H_
#define PEN_BROWSER_LOCAL_KEYBOARD_MODES_H_

#include <array>
#include <cstdint>
#include <string>
#include <utility>

namespace pen {

// Layouts: 0 = zh26, 1 = en26, 2 = zh9. The caller owns the active
// layout/page/raw/fixed; only inactive Chinese compositions live here.
class LocalKeyboardModes {
 public:
  LocalKeyboardModes();
  ~LocalKeyboardModes();
  int preferred_chinese = 0;
  int shift = 0;

  enum class Field { kWebText, kForceLatin, kDefault };

  // Only the alphabet/layout survives a direct transition between two text
  // fields in one visible dock. Never carry composition or key state across.
  int BeginField(Field field, bool continuing_dock, int last_layout) {
    const bool keep = continuing_dock && ordinary_field_ && field == Field::kWebText;
    ResetSession();
    ordinary_field_ = field == Field::kWebText;
    return keep ? last_layout : field == Field::kForceLatin ? 1 : preferred_chinese;
  }

  // Also use at password/session boundaries. The caller must discard its active
  // raw/fixed separately, and enforce password layout/preference policy itself.
  void ResetSession() {
    parked_ = {};
    ordinary_field_ = false;
    globe_chain_ = false;
    last_globe_ = 0;
    last_shift_ = 0;
    shift = 0;
  }

  void ContentChanged() { globe_chain_ = false; }

  bool HasParked() const {
    return !parked_[0].raw.empty() || !parked_[1].raw.empty();
  }

  // Switch must not break this chain. A manual layout selection should call
  // ContentChanged separately, as in PenChat's non-cycle editorUseLayout path.
  bool RapidGlobeActive(uint64_t now_ms) const {
    return globe_chain_ && now_ms >= last_globe_ && now_ms - last_globe_ < 2000;
  }
  int GlobeTarget(int layout, uint64_t now_ms) {
    const int next = RapidGlobeActive(now_ms) ? (layout + 1) % 3
                          : layout == 1 ? preferred_chinese : 1;
    last_globe_ = now_ms;
    globe_chain_ = true;
    return next;
  }

  void Switch(int& layout, int& page, std::string& raw, std::string& fixed,
              int next) {
    if (layout == 0 || layout == 2)
      parked_[layout == 2 ? 1 : 0] = {std::move(raw), std::move(fixed)};
    raw.clear();
    fixed.clear();
    layout = next;
    page = 0;
    if (layout == 0 || layout == 2) {
      auto& stored = parked_[layout == 2 ? 1 : 0];
      raw = std::move(stored.raw);
      fixed = std::move(stored.fixed);
      stored = {};
    }
  }

  void PressShift(uint64_t now_ms) {
    const bool rapid = now_ms >= last_shift_ && now_ms - last_shift_ < 400;
    shift = shift == 2 ? 0 : shift == 1 ? (rapid ? 2 : 0) : 1;
    last_shift_ = now_ms;
  }

  // Call only after a letter, not after punctuation or a failed commit.
  void LetterCommitted() {
    if (shift == 1) shift = 0;
  }

  // The caller persists only on true, and must not call for password input.
  bool RememberChinese(int layout) {
    if ((layout != 0 && layout != 2) || preferred_chinese == layout)
      return false;
    preferred_chinese = layout;
    return true;
  }

  static std::string Punctuation(std::string key, bool chinese) {
    if (!chinese) return key;
    static constexpr std::pair<const char*, const char*> punctuation[] = {
        {",", "\uFF0C"}, {".", "\u3002"}, {"?", "\uFF1F"}, {"!", "\uFF01"},
        {":", "\uFF1A"}, {";", "\uFF1B"}, {"(", "\uFF08"}, {")", "\uFF09"},
        {"[", "\u3010"}, {"]", "\u3011"}};
    for (const auto& entry : punctuation) {
      if (key == entry.first) return entry.second;
    }
    return key;
  }

 private:
  struct Composition {
    std::string raw;
    std::string fixed;
  };
  std::array<Composition, 2> parked_;
  bool ordinary_field_ = false;
  bool globe_chain_ = false;
  uint64_t last_globe_ = 0;
  uint64_t last_shift_ = 0;
};

}  // namespace pen

#endif  // PEN_BROWSER_LOCAL_KEYBOARD_MODES_H_
