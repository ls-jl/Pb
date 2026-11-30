// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_LOCAL_KEYBOARD_THEME_H_
#define PEN_BROWSER_LOCAL_KEYBOARD_THEME_H_
#include <cstdint>

namespace pen {
enum class KeyboardVisualState { kNormal, kHovered, kPressed, kDisabled, kFocused };
struct KeyboardPalette {
  uint32_t canvas, surface, foreground, muted, outline, divider, accent;
  uint32_t selection_background, selection_foreground;
};
constexpr KeyboardPalette LocalKeyboardPalette(bool dark) {
  // Existing dark surfaces and native button feedback remain unchanged.
  return dark ? KeyboardPalette{0xff111111,0xff303030,0xffe8eaed,0xff9aa0a6,
      0x00000000,0x00000000,0xff8ab4f8,0xff8ab4f8,0xff202124}
    : KeyboardPalette{0xfff1f3f4,0xffffffff,0xff202124,0xff5f6368,
      0xff80868b,0xffdadce0,0xff1a73e8,0xff1a73e8,0xffffffff};
}
constexpr uint32_t LocalKeyboardEditMenuBackground(bool dark) {
  return dark ? 0xff3c4043 : 0xffe8f0fe;
}
struct KeyboardKeyColors { uint32_t background, foreground, outline; };
constexpr KeyboardKeyColors LocalKeyboardKeyColors(bool dark, bool selected,
    bool primary, KeyboardVisualState state) {
  const auto p=LocalKeyboardPalette(dark);
  // These are legacy dark base colors, not a simulation of native ink drops.
  if (dark) return selected || primary
      ? KeyboardKeyColors{0xffebebeb,0xff202124,0x00000000}
      : KeyboardKeyColors{p.surface,p.foreground,0x00000000};
  if (state == KeyboardVisualState::kDisabled)
    return {0xffe8eaed,p.muted,p.divider};
  if (primary) return {
      state == KeyboardVisualState::kPressed ? 0xff174ea6u :
      state == KeyboardVisualState::kHovered ? 0xff185abcu : p.accent,
      0xffffffff,p.accent};
  if (selected) return {
      state == KeyboardVisualState::kPressed ? 0xffaecbfau :
      state == KeyboardVisualState::kHovered ? 0xffc6dafcu : 0xffd2e3fcu,
      0xff174ea6,0xff174ea6};
  return {state == KeyboardVisualState::kPressed ? 0xffe8f0feu :
          state == KeyboardVisualState::kHovered ? p.canvas : p.surface,
          p.foreground, state == KeyboardVisualState::kFocused ? p.accent : p.outline};
}
}  // namespace pen
#endif
