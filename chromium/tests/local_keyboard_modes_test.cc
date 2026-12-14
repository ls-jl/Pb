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
// Pb tests for the PenChat mode adaptation in pen_local_keyboard_modes.h.
#include "pen_local_keyboard_modes.h"

#include <cassert>
#include <cstdint>
#include <iostream>
#include <limits>
#include <string>

namespace {
using pen::LocalKeyboardModes;
constexpr uint64_t kMax = std::numeric_limits<uint64_t>::max();

void GlobeThresholds() {
  for (int preferred : {0, 2}) {
    for (int layout : {0, 1, 2}) {
      for (uint64_t elapsed : {uint64_t{0}, uint64_t{1999}, uint64_t{2000},
                               uint64_t{2001}}) {
        LocalKeyboardModes modes;
        modes.preferred_chinese = preferred;
        assert(modes.GlobeTarget(layout, 0) == (layout == 1 ? preferred : 1));
        const int next = elapsed < 2000 ? (layout + 1) % 3
                                       : layout == 1 ? preferred : 1;
        assert(modes.GlobeTarget(layout, elapsed) == next);
        assert(modes.preferred_chinese == preferred);
      }
    }
  }

  LocalKeyboardModes modes;
  int layout = 0, page = 2;
  std::string raw = "ni", fixed = "ni3";
  for (int expected : {1, 2, 0, 1, 2, 0}) {
    modes.Switch(layout, page, raw, fixed, modes.GlobeTarget(layout, 100));
    assert(layout == expected && page == 0);
  }
  assert(raw == "ni" && fixed == "ni3");
  modes.ContentChanged();
  assert(modes.GlobeTarget(1, 101) == 0);
  // ContentChanged affects neither the preferred layout nor shift state.
  modes.preferred_chinese = 2;
  modes.PressShift(101);
  modes.ContentChanged();
  assert(modes.GlobeTarget(1, 102) == 2 && modes.shift == 1);
}

void GlobeClockRollback() {
  LocalKeyboardModes modes;
  assert(modes.GlobeTarget(0, 5000) == 1);
  assert(modes.GlobeTarget(1, 4999) == 0);
  assert(modes.GlobeTarget(1, 4999) == 2);
  modes.ResetSession();
  assert(modes.GlobeTarget(0, kMax - 1) == 1);
  assert(modes.GlobeTarget(1, kMax) == 2);
  // Wraparound is a clock rollback, not a rapid press.
  assert(modes.GlobeTarget(1, 0) == 0);
  assert(modes.GlobeTarget(1, 1) == 2);
}

void ExplicitSwitchAndInputBreakChain() {
  LocalKeyboardModes modes;
  int layout = 0, page = 2;
  std::string raw, fixed;
  modes.Switch(layout, page, raw, fixed, modes.GlobeTarget(layout, 1000));
  assert(layout == 1);
  // Switch alone retains the chain, even on a same-layout selection.
  modes.Switch(layout, page, raw, fixed, 1);
  assert(modes.GlobeTarget(layout, 1001) == 2);
  // Main's explicit-layout path breaks the chain separately.
  modes.Switch(layout, page, raw, fixed, 1);
  modes.ContentChanged();
  modes.Switch(layout, page, raw, fixed, modes.GlobeTarget(layout, 1002));
  assert(layout == 0);
  modes.Switch(layout, page, raw, fixed, modes.GlobeTarget(layout, 1003));
  assert(layout == 1);
  raw = "input";
  modes.ContentChanged();
  modes.Switch(layout, page, raw, fixed, modes.GlobeTarget(layout, 1004));
  assert(layout == 0 && raw.empty());
  // A real input event breaks an otherwise rapid chain at both boundaries.
  for (uint64_t elapsed : {uint64_t{1999}, uint64_t{2000}}) {
    modes.ResetSession();
    modes.GlobeTarget(0, 0);
    modes.ContentChanged();
    assert(modes.GlobeTarget(1, elapsed) == 0);
  }
}

void ParkingAndRestoration() {
  LocalKeyboardModes modes;
  int layout = 0, page = 2;
  std::string raw = "nihao", fixed = "ni'hao";
  const auto& read_only = modes;
  assert(!read_only.HasParked());
  modes.PressShift(0);
  modes.Switch(layout, page, raw, fixed, 1);
  assert(layout == 1 && page == 0 && raw.empty() && fixed.empty());
  assert(read_only.HasParked());
  modes.ContentChanged();
  assert(read_only.HasParked());
  assert(modes.preferred_chinese == 0 && modes.shift == 1);
  modes.Switch(layout, page, raw, fixed, 2);
  assert(layout == 2 && raw.empty() && fixed.empty());
  raw = "64426";
  fixed = "64";
  page = 1;
  modes.Switch(layout, page, raw, fixed, 1);
  assert(page == 0 && raw.empty() && fixed.empty());
  // English data is discarded, never stored in a Chinese slot.
  raw = "english";
  fixed = "discard";
  modes.Switch(layout, page, raw, fixed, 0);
  assert(raw == "nihao" && fixed == "ni'hao");
  modes.Switch(layout, page, raw, fixed, 2);
  assert(raw == "64426" && fixed == "64");
  modes.Switch(layout, page, raw, fixed, 0);
  assert(raw == "nihao" && fixed == "ni'hao");
  // A same-layout switch still resets page and round-trips composition.
  page = 2;
  modes.Switch(layout, page, raw, fixed, 0);
  assert(page == 0 && raw == "nihao" && fixed == "ni'hao");
  // A restored slot was consumed: committing/clearing cannot revive old data.
  raw.clear();
  fixed.clear();
  modes.Switch(layout, page, raw, fixed, 1);
  modes.Switch(layout, page, raw, fixed, 0);
  assert(raw.empty() && fixed.empty());
  assert(read_only.HasParked());  // Only the zh9 slot is populated.
  modes.Switch(layout, page, raw, fixed, 2);
  assert(raw == "64426" && fixed == "64");
  raw.clear();
  fixed.clear();
  modes.Switch(layout, page, raw, fixed, 1);
  modes.Switch(layout, page, raw, fixed, 2);
  assert(raw.empty() && fixed.empty());
  assert(!read_only.HasParked());
  // Fixed data is independent of whether raw is empty (no implicit filtering).
  fixed = "fixed-only";
  modes.Switch(layout, page, raw, fixed, 0);
  assert(!read_only.HasParked());  // Fixed-only slots do not count as parked.
  raw = std::string(16384, 'a');
  fixed = std::string(8192, 'b');
  modes.Switch(layout, page, raw, fixed, 2);
  assert(raw.empty() && fixed == "fixed-only");
  modes.Switch(layout, page, raw, fixed, 0);
  assert(raw == std::string(16384, 'a') && fixed == std::string(8192, 'b'));
}

void SessionAndPasswordReset() {
  LocalKeyboardModes modes;
  assert(modes.RememberChinese(2));
  int layout = 0, page = 2;
  std::string raw = "old-zh26", fixed = "old-fixed26";
  modes.Switch(layout, page, raw, fixed, 2);
  raw = "old-zh9";
  fixed = "old-fixed9";
  modes.Switch(layout, page, raw, fixed, 1);
  assert(modes.HasParked());
  modes.GlobeTarget(layout, 9000);
  modes.PressShift(9000);
  modes.PressShift(9001);
  assert(modes.shift == 2);
  modes.ResetSession();
  assert(modes.preferred_chinese == 2 && modes.shift == 0 && !modes.HasParked());
  // Caller starts a password session in English with empty active composition.
  layout = 1;
  page = 0;
  raw.clear();
  fixed.clear();
  for (int next : {0, 2, 1}) {
    modes.Switch(layout, page, raw, fixed, next);
    assert(raw.empty() && fixed.empty());
  }
  assert(modes.GlobeTarget(1, 9002) == 2);
  modes.ResetSession();
  modes.PressShift(0);
  assert(modes.shift == 1);
  modes.PressShift(399);
  assert(modes.shift == 2);
  // Reset leaves caller-owned active state untouched, with no hidden copy.
  layout = 2;
  page = 2;
  raw = "active";
  fixed = "caller-owned";
  modes.ResetSession();
  assert(layout == 2 && page == 2 && raw == "active" && fixed == "caller-owned");
  modes.ResetSession();
  assert(modes.preferred_chinese == 2 && modes.shift == 0);
  raw.clear();
  fixed = "fixed-only-before-password";
  modes.Switch(layout, page, raw, fixed, 1);
  assert(!modes.HasParked());
  modes.ResetSession();
  modes.Switch(layout, page, raw, fixed, 2);
  assert(raw.empty() && fixed.empty());
}

void ShiftThresholds() {
  for (uint64_t elapsed : {uint64_t{0}, uint64_t{399}, uint64_t{400},
                           uint64_t{401}}) {
    LocalKeyboardModes modes;
    modes.PressShift(0);
    assert(modes.shift == 1);
    modes.PressShift(elapsed);
    assert(modes.shift == (elapsed < 400 ? 2 : 0));
    if (modes.shift == 2) {
      modes.LetterCommitted();
      assert(modes.shift == 2);
      modes.PressShift(elapsed);
      assert(modes.shift == 0);
    }
  }
  LocalKeyboardModes modes;
  modes.PressShift(5000);
  modes.PressShift(4999);
  assert(modes.shift == 0);
  modes.PressShift(4999);
  assert(modes.shift == 1);
  modes.LetterCommitted();
  assert(modes.shift == 0);
  modes.LetterCommitted();
  assert(modes.shift == 0);
  modes.PressShift(5000);
  assert(modes.shift == 1);  // A previous committed letter prevents lock.
  modes.PressShift(5399);
  assert(modes.shift == 2);
  modes.PressShift(9000);
  assert(modes.shift == 0);  // Locked shift always toggles off, even slowly.
  modes.PressShift(kMax);
  assert(modes.shift == 1);
  modes.PressShift(0);
  assert(modes.shift == 0);
}

void ChinesePreference() {
  LocalKeyboardModes modes;
  assert(!modes.RememberChinese(0));
  for (int invalid : {-1, 1, 3, std::numeric_limits<int>::min(),
                      std::numeric_limits<int>::max()}) {
    assert(!modes.RememberChinese(invalid));
    assert(modes.preferred_chinese == 0);
  }
  assert(modes.RememberChinese(2));
  assert(!modes.RememberChinese(2));
  assert(!modes.RememberChinese(1) && modes.preferred_chinese == 2);
  assert(modes.RememberChinese(0));
  assert(!modes.RememberChinese(0));
}

void DockedFieldTransition() {
  using Field = LocalKeyboardModes::Field;
  LocalKeyboardModes modes;
  modes.RememberChinese(2);
  int layout = modes.BeginField(Field::kWebText, false, 1), page = 0;
  assert(layout == 2);
  std::string raw = "64", fixed;
  modes.Switch(layout, page, raw, fixed, 1);
  modes.PressShift(1500);
  assert(modes.HasParked() && modes.shift == 1);
  assert(modes.BeginField(Field::kWebText, true, layout) == 1);
  assert(!modes.HasParked() && modes.shift == 0 && modes.preferred_chinese == 2);
  for (auto boundary : {Field::kDefault, Field::kForceLatin}) {
    assert(modes.BeginField(boundary, true, 1) == (boundary == Field::kForceLatin ? 1 : 2));
    assert(modes.BeginField(Field::kWebText, true, 1) == 2);
  }
  assert(modes.BeginField(Field::kWebText, false, 1) == 2);
  modes.ResetSession();
  assert(modes.BeginField(Field::kWebText, true, 1) == 2);
}

void Punctuation() {
  const char* keys[] = {",", ".", "?", "!", ":", ";", "(", ")", "[", "]"};
  const char* chinese[] = {
      "\xEF\xBC\x8C", "\xE3\x80\x82", "\xEF\xBC\x9F", "\xEF\xBC\x81",
      "\xEF\xBC\x9A", "\xEF\xBC\x9B", "\xEF\xBC\x88", "\xEF\xBC\x89",
      "\xE3\x80\x90", "\xE3\x80\x91"};
  for (int i = 0; i < 10; ++i) {
    assert(LocalKeyboardModes::Punctuation(keys[i], true) == chinese[i]);
    assert(LocalKeyboardModes::Punctuation(keys[i], false) == keys[i]);
    assert(LocalKeyboardModes::Punctuation(chinese[i], true) == chinese[i]);
  }
  // All other ASCII keys, including quotes/braces, must pass through unchanged.
  for (int c = 0; c < 128; ++c) {
    const std::string key(1, static_cast<char>(c));
    if (std::string(",.?!:;()[]").find(key) == std::string::npos)
      assert(LocalKeyboardModes::Punctuation(key, true) == key);
    assert(LocalKeyboardModes::Punctuation(key, false) == key);
  }
  for (const std::string& key : {std::string(), std::string("a,b"),
                               std::string(".."), std::string("\0,", 2),
                               std::string("\xE4\xBD\xA0")}) {
    assert(LocalKeyboardModes::Punctuation(key, true) == key);
    assert(LocalKeyboardModes::Punctuation(key, false) == key);
  }
}
}  // namespace

int main() {
  GlobeThresholds();
  GlobeClockRollback();
  ExplicitSwitchAndInputBreakChain();
  ParkingAndRestoration();
  SessionAndPasswordReset();
  ShiftThresholds();
  ChinesePreference();
  DockedFieldTransition();
  Punctuation();
  std::cout << "LocalKeyboardModes: globe, clocks, parking, reset, shift, "
               "preference and punctuation passed\n";
}
