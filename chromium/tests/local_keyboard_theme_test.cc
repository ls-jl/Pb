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

using PaletteValues = std::array<uint32_t, 9>;
PaletteValues Values(pen::KeyboardPalette p) {
  return {p.canvas, p.surface, p.foreground, p.muted, p.outline, p.divider,
          p.accent, p.selection_background, p.selection_foreground};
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
  const auto light = pen::LocalKeyboardPalette(false);
  const auto dark = pen::LocalKeyboardPalette(true);
  Require("light.reference_browser_palette", light.canvas == 0xfff1f3f4 &&
      light.surface == 0xffffffff && light.foreground == 0xff202124 &&
      light.accent == 0xff1a73e8);
  Require("dark.fixed_palette", Values(dark) == PaletteValues{
      0xff111111, 0xff303030, 0xffe8eaed, 0xff9aa0a6, 0, 0,
      0xff8ab4f8, 0xff8ab4f8, 0xff202124});
  auto dark_copy = dark;
  dark_copy.canvas = dark_copy.surface = dark_copy.foreground = 0;
  dark_copy.selection_background = 0;
  Require("dark.readonly_palette_copy_isolated", Values(dark_copy) != Values(dark) &&
      Values(pen::LocalKeyboardPalette(true)) == Values(dark));
  Ratio("light.preview", light.foreground, light.surface, 4.5);
  Ratio("light.candidate", light.foreground, light.surface, 4.5);
  Ratio("light.candidate_muted", light.muted, light.surface, 4.5);
  Ratio("light.canvas_text", light.foreground, light.canvas, 4.5);
  Ratio("light.canvas_muted", light.muted, light.canvas, 4.5);
  Ratio("light.selection", light.selection_foreground, light.selection_background, 4.5);
  Ratio("light.surface_outline.surface", light.outline, light.surface, 3);
  Ratio("light.surface_outline.canvas", light.outline, light.canvas, 3);
  Ratio("light.focus.surface", light.accent, light.surface, 3);
  Ratio("light.focus.canvas", light.accent, light.canvas, 3);
  Ratio("dark.base_text", dark.foreground, dark.surface, 4.5);
  Ratio("dark.selection", dark.selection_foreground, dark.selection_background, 4.5);
  for (size_t group = 0; group < kGroups.size(); ++group) {
    const bool selected = group & 1, primary = group & 2;
    for (size_t state = 0; state < kStates.size(); ++state) {
      const std::string id = std::string(kGroups[group]) + "." + kNames[state];
      const auto c = pen::LocalKeyboardKeyColors(false, selected, primary, kStates[state]);
      Ratio("light." + id + ".text", c.foreground, c.background, 4.5);
      if (kStates[state] != KeyboardVisualState::kDisabled) {
        // A filled primary's boundary is its fill, not its same-color outline.
        Ratio("light." + id + ".boundary_canvas",
              primary ? c.background : c.outline, light.canvas, 3);
        if (primary) Ratio("light." + id + ".outline_canvas", c.outline, light.canvas, 3);
        if (!primary) Ratio("light." + id + ".outline_fill", c.outline, c.background, 3);
      }
      const auto d = pen::LocalKeyboardKeyColors(true, selected, primary, kStates[state]);
      const auto expected = selected || primary
          ? pen::KeyboardKeyColors{0xffebebeb, 0xff202124, 0}
          : pen::KeyboardKeyColors{0xff303030, 0xffe8eaed, 0};
      Require("dark." + id + ".legacy_base_only", Values(d) == Values(expected));
      const auto light_again = pen::LocalKeyboardKeyColors(false, selected, primary, kStates[state]);
      Require("roundtrip." + id + ".light_dark_light", Values(c) == Values(light_again));
      Require("roundtrip." + id + ".dark_light_dark", Values(d) ==
          Values(pen::LocalKeyboardKeyColors(true, selected, primary, kStates[state])));
    }
  }
  Require("roundtrip.palette.light_dark_light", Values(light) == Values(pen::LocalKeyboardPalette(false)));
  Require("roundtrip.palette.dark_light_dark", Values(dark) == Values(pen::LocalKeyboardPalette(true)));
  Require("dark.readonly_base_after_light_interleaving", Values(dark) == PaletteValues{
      0xff111111, 0xff303030, 0xffe8eaed, 0xff9aa0a6, 0, 0,
      0xff8ab4f8, 0xff8ab4f8, 0xff202124});
}
void Color(uint32_t color) {
  std::cout << '"' << '#' << std::hex << std::setfill('0') << std::setw(6)
            << (color & 0xffffff) << std::dec;
  if ((color >> 24) != 255)
    std::cout << std::hex << std::setw(2) << (color >> 24) << std::dec;
  std::cout << '"';
}
void Dump() {
  constexpr std::array<const char*, 9> names = {"canvas", "surface", "foreground",
      "muted", "outline", "divider", "accent", "selection_background", "selection_foreground"};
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
