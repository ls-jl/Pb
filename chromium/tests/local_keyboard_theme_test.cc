// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#include "pen_local_keyboard_theme.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>

namespace {
using pen::KeyboardVisualState;
constexpr std::array<KeyboardVisualState, 5> kStates = {
    KeyboardVisualState::kNormal, KeyboardVisualState::kHovered,
    KeyboardVisualState::kPressed, KeyboardVisualState::kDisabled,
    KeyboardVisualState::kFocused};
constexpr std::array<const char*, 5> kNames = {
    "normal", "hover", "press", "disabled", "focus"};
constexpr std::array<const char*, 4> kGroups = {
    "normal", "selected", "primary", "selected_primary"};

using PaletteValues = std::array<uint32_t, 21>;
PaletteValues Values(pen::KeyboardPalette p) {
  return {p.canvas, p.surface, p.foreground, p.muted, p.outline, p.divider,
          p.accent, p.selection_background, p.selection_foreground, p.key,
          p.key_pressed, p.key_selected, p.primary, p.primary_foreground,
          p.primary_pressed, p.popup, p.popup_highlight, p.caret,
          p.disabled_background, p.disabled_text, 0};
}
std::array<uint32_t, 3> Values(pen::KeyboardKeyColors c) {
  return {c.background, c.foreground, c.outline};
}
double Linear(unsigned channel) {
  const double c = channel / 255.0;
  return c <= 0.04045 ? c / 12.92 : std::pow((c + 0.055) / 1.055, 2.4);
}
double Luminance(uint32_t c) {
  return 0.2126 * Linear((c >> 16) & 255) +
         0.7152 * Linear((c >> 8) & 255) + 0.0722 * Linear(c & 255);
}
double Contrast(uint32_t a, uint32_t b) {
  const double x = Luminance(a), y = Luminance(b);
  return (std::max(x, y) + 0.05) / (std::min(x, y) + 0.05);
}
struct Check {
  std::string name;
  bool passed;
  double ratio = 0, minimum = 0;
};
std::vector<Check> checks;
void Require(std::string name, bool passed) {
  checks.push_back({std::move(name), passed});
}
void Ratio(std::string name, uint32_t foreground, uint32_t background,
           double minimum) {
  const double ratio = Contrast(foreground, background);
  checks.push_back({std::move(name), (foreground >> 24) == 255 &&
      (background >> 24) == 255 && ratio >= minimum, ratio, minimum});
}
void Test() {
  Require("contrast.black_white", std::abs(Contrast(0xff000000, 0xffffffff) - 21) < 1e-12);
  Require("contrast.identical", Contrast(0xff202124, 0xff202124) == 1);
  Require("blend.endpoints", pen::KeyboardBlend(0xff111111, 0xff303030, 0) == 0xff111111 &&
      pen::KeyboardBlend(0xff111111, 0xff303030, 255) == 0xff303030 &&
      pen::KeyboardBlend(0x00111111, 0x00303030, 300) == 0xff303030);
  Require("blend.penchat_dark_cap", pen::KeyboardBlend(0xff111111, 0xff303030, 153) == 0xff242424);
  const auto light = pen::LocalKeyboardPalette(false);
  const auto dark = pen::LocalKeyboardPalette(true);
  const auto lc = pen::PenChatPalette(false), dc = pen::PenChatPalette(true);
  Require("light.penchat_semantics", light.canvas == 0xffe6e9ef && light.key == 0xffffffff &&
      light.foreground == 0xff20242d && light.muted == 0xff626b78 &&
      light.outline == 0xffd4dae3 && light.accent == 0xff3464ef &&
      light.caret == 0xff2457c5 && light.popup == 0xfff7f8fa &&
      light.popup_highlight == 0xffe4ebf7 && light.primary == 0xff20242d &&
      light.primary_foreground == 0xffffffff && light.key_pressed == lc.border);
  Require("dark.penchat_semantics", dark.canvas == 0xff111111 && dark.key == 0xff242424 &&
      dark.foreground == 0xffececec && dark.muted == 0xffb4b4b4 &&
      dark.outline == 0xff424242 && dark.accent == 0xff3464ef &&
      dark.caret == 0xff4ade80 && dark.popup == 0xff171717 &&
      dark.popup_highlight == 0xff303030 && dark.primary == 0xffececec &&
      dark.primary_foreground == 0xff212121 &&
      dark.key_pressed == pen::KeyboardBlend(dc.keyboard_background, dc.border, 153));
  Require("palette.opaque", [&] {
    for (const auto& p : {light, dark})
      for (const auto value : Values(p)) if (value && (value >> 24) != 255) return false;
    return true;
  }());
  Require("menu.background_is_popup", pen::LocalKeyboardEditMenuBackground(false) == lc.popup &&
      pen::LocalKeyboardEditMenuBackground(true) == dc.popup);
  for (const bool is_dark : {false, true}) {
    const auto& p = is_dark ? dark : light;
    const std::string theme = is_dark ? "dark." : "light.";
    Ratio(theme + "preview", p.foreground, p.surface, 4.5);
    Ratio(theme + "canvas_text", p.foreground, p.canvas, 4.5);
    // PenChat's light muted hint is 4.43:1 on the keyboard background. Keep
    // the reference value for secondary status/composition text only.
    Ratio(theme + "canvas_muted_secondary", p.muted, p.canvas, 3);
    Ratio(theme + "surface_muted", p.muted, p.surface, 4.5);
    Ratio(theme + "popup_text", p.foreground, p.popup, 4.5);
    Ratio(theme + "popup_highlight_text", p.foreground, p.popup_highlight, 4.5);
    Ratio(theme + "selection", p.selection_foreground, p.selection_background, 4.5);
    Ratio(theme + "caret", p.caret, p.surface, 3);
    Ratio(theme + "accent_mark", p.accent, p.canvas, 3);
    for (size_t group = 0; group < kGroups.size(); ++group) {
      const bool selected = group & 1, primary = group & 2;
      for (size_t state = 0; state < kStates.size(); ++state) {
        const std::string id = theme + kGroups[group] + "." + kNames[state];
        const auto c = pen::LocalKeyboardKeyColors(is_dark, selected, primary, kStates[state]);
        const bool disabled = kStates[state] == KeyboardVisualState::kDisabled;
        if (!disabled) Ratio(id + ".text", c.foreground, c.background, 4.5);
        Require(id + ".opaque", (c.background >> 24) == 255 && (c.foreground >> 24) == 255);
        Require(id + ".no_outline_unless_focus",
            kStates[state] == KeyboardVisualState::kFocused
                ? c.outline == p.accent : c.outline == c.background);
        if (kStates[state] == KeyboardVisualState::kPressed)
          Require(id + ".press_changes_cap", c.background !=
              pen::LocalKeyboardKeyColors(is_dark, selected, primary,
                                          KeyboardVisualState::kNormal).background);
        if (kStates[state] == KeyboardVisualState::kHovered)
          Require(id + ".no_hover_feedback", Values(c) == Values(
              pen::LocalKeyboardKeyColors(is_dark, selected, primary,
                                          KeyboardVisualState::kNormal)));
        Require(id + ".roundtrip", Values(c) ==
            Values(pen::LocalKeyboardKeyColors(is_dark, selected, primary, kStates[state])));
      }
    }
  }
  Require("roundtrip.palette.light_dark_light", Values(light) == Values(pen::LocalKeyboardPalette(false)));
  Require("roundtrip.palette.dark_light_dark", Values(dark) == Values(pen::LocalKeyboardPalette(true)));
  constexpr auto& d = pen::kKeyboardDesign;
  Require("design.penchat_tokens", d.key_radius == 9 && d.primary_radius == 10 &&
      d.candidate_radius == 6 && d.character_font == 23 && d.function_font == 17 &&
      d.candidate_font == 20 && d.composition_font == 16 && d.candidate_height == 44 &&
      d.candidate_padding == 24 && d.candidate_correction_padding == 38 &&
      d.lens_width == 180 && d.lens_height == 58 && d.hold_ms == 450 &&
      d.double_tap_ms == 350 && d.touch_slop == 12 && d.caret_blink_ms == 500);
}
void Color(uint32_t color) {
  std::cout << '"' << '#' << std::hex << std::setfill('0') << std::setw(6)
            << (color & 0xffffff) << std::dec;
  if ((color >> 24) != 255)
    std::cout << std::hex << std::setw(2) << (color >> 24) << std::dec;
  std::cout << '"';
}
void Dump() {
  constexpr std::array<const char*, 21> names = {"canvas", "surface", "foreground",
      "muted", "outline", "divider", "accent", "selection_background", "selection_foreground",
      "key", "key_pressed", "key_selected", "primary", "primary_foreground",
      "primary_pressed", "popup", "popup_highlight", "caret", "disabled_background",
      "disabled_text", "reserved"};
  std::cout << "{\"themes\":{";
  for (int dark = 0; dark <= 1; ++dark) {
    if (dark) std::cout << ',';
    std::cout << (dark ? "\"dark\":" : "\"light\":") << "{\"palette\":{";
    const auto palette = Values(pen::LocalKeyboardPalette(dark));
    for (size_t i = 0; i < names.size(); ++i) {
      if (i) std::cout << ',';
      std::cout << std::quoted(names[i]) << ':'; Color(palette[i]);
    }
    std::cout << "},\"keys\":{";
    for (size_t group = 0; group < kGroups.size(); ++group) {
      if (group) std::cout << ',';
      std::cout << std::quoted(kGroups[group]) << ":{";
      for (size_t state = 0; state < kStates.size(); ++state) {
        if (state) std::cout << ',';
        const auto c = pen::LocalKeyboardKeyColors(dark, group & 1, group & 2, kStates[state]);
        std::cout << std::quoted(kNames[state]) << ":{\"background\":"; Color(c.background);
        std::cout << ",\"foreground\":"; Color(c.foreground);
        std::cout << ",\"outline\":"; Color(c.outline); std::cout << '}';
      }
      std::cout << '}';
    }
    std::cout << "}}";
  }
  std::cout << "},\"checks\":[" << std::setprecision(12);
  for (size_t i = 0; i < checks.size(); ++i) {
    if (i) std::cout << ',';
    const auto& c = checks[i];
    std::cout << "{\"name\":" << std::quoted(c.name) << ",\"passed\":"
              << (c.passed ? "true" : "false");
    if (c.minimum) std::cout << ",\"ratio\":" << c.ratio << ",\"minimum\":" << c.minimum;
    std::cout << '}';
  }
  std::cout << "]}\n";
}
}  // namespace

int main(int argc, char** argv) {
  if (argc > 2 || (argc == 2 && std::string(argv[1]) != "--dump")) return 2;
  Test();
  const auto failures = std::count_if(checks.begin(), checks.end(),
                                    [](const Check& c) { return !c.passed; });
  if (argc == 2) Dump();
  else {
    for (const auto& c : checks) if (!c.passed)
      std::cerr << "FAIL " << c.name << " ratio=" << c.ratio << " minimum=" << c.minimum << '\n';
    std::cout << checks.size() << " checks, " << failures << " failures; dark native feedback not simulated\n";
  }
  return failures ? 1 : 0;
}
