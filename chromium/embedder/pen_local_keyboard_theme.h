// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
//
// Portions adapted from PenChat native/lvgl-app/src/theme.hpp and
// keyboard_design.hpp (Apache-2.0); see chromium/licenses/PenChat-UI-NOTICE.
#ifndef PEN_BROWSER_LOCAL_KEYBOARD_THEME_H_
#define PEN_BROWSER_LOCAL_KEYBOARD_THEME_H_
#include <cstdint>

namespace pen {
enum class KeyboardVisualState { kNormal, kHovered, kPressed, kDisabled, kFocused };

// PenChat semantic colors, opaque ARGB. Names follow theme.hpp.
struct PenChatColors {
  uint32_t keyboard_background, keyboard_canvas, background, primary_text;
  uint32_t surface, text, muted, border, accent, caret;
  uint32_t popup, popup_highlight, disabled_background, disabled_text;
};
constexpr PenChatColors PenChatPalette(bool dark) {
  return dark ? PenChatColors{0xff111111,0xff212121,0xff000000,0xff212121,
                              0xff303030,0xffececec,0xffb4b4b4,0xff424242,
                              0xff3464ef,0xff4ade80,0xff171717,0xff303030,
                              0xff242424,0xff777777}
              : PenChatColors{0xffe6e9ef,0xfff1f3f6,0xffffffff,0xffffffff,
                              0xffeef1f5,0xff20242d,0xff626b78,0xffd4dae3,
                              0xff3464ef,0xff2457c5,0xfff7f8fa,0xffe4ebf7,
                              0xffe4e7ec,0xff757d89};
}

// LVGL draws translucent PenChat caps over the keyboard background. Views
// keys are opaque, so the same result is precomposited once here.
constexpr uint32_t KeyboardBlend(uint32_t under, uint32_t over, int alpha) {
  const auto mix=[](uint32_t a,uint32_t b,int shift,int value) -> uint32_t {
    const int x=static_cast<int>((a>>shift)&255),y=static_cast<int>((b>>shift)&255);
    return static_cast<uint32_t>((x*(255-value)+y*value+127)/255)<<shift;
  };
  return alpha>=255 ? (over|0xff000000u) : alpha<=0 ? (under|0xff000000u)
      : 0xff000000u|mix(under,over,16,alpha)|mix(under,over,8,alpha)|mix(under,over,0,alpha);
}

// Browser chrome (panels, menu, internal pages). Same semantic colors as the
// keyboard so the whole device reads as one system; card surfaces sit on a
// slightly darker page so grouped rows need no borders.
struct ChromeColors {
  uint32_t page, card, text, muted, hairline, pressed, accent, accent_text;
  uint32_t accent_soft, on_accent, danger, danger_soft, disabled_text;
};
constexpr ChromeColors ChromePalette(bool dark) {
  const auto c=PenChatPalette(dark);
  const uint32_t page=dark ? c.keyboard_background : c.keyboard_canvas;
  const uint32_t card=dark ? c.keyboard_canvas : c.background;
  const uint32_t danger=dark ? 0xfff28b82 : 0xffc5221f;
  return {page,card,c.text,c.muted,KeyboardBlend(card,c.border,dark ? 160 : 200),
          c.border,c.accent,dark ? 0xff8aa6ff : 0xff2457c5,
          KeyboardBlend(card,c.accent,dark ? 56 : 30),0xffffffff,danger,
          KeyboardBlend(card,danger,dark ? 40 : 26),c.disabled_text};
}

// PenChat KeyboardDesign values in browser pixels (fixed device scale 1).
struct KeyboardDesignTokens {
  int key_radius=9, primary_radius=10, input_radius=8, candidate_radius=6;
  int key_opacity=153, key_pressed_opacity=153, input_opacity_dark=51;
  int character_font=23, function_font=17, candidate_font=20, composition_font=16;
  int filter_font=17, menu_font=20, editor_font=20, minimum_font=8;
  int candidate_height=44, candidate_row_gap=4, candidate_minimum=44;
  int candidate_natural_minimum=52, candidate_padding=24, candidate_correction_padding=38;
  int candidate_caption_inset=8, candidate_corrected_caption_inset=22;
  int candidate_separator_inset=9, candidate_separator_height=26;
  int correction_size=5, correction_right=13, correction_top=7;
  int popup_radius=12, menu_radius=16, portrait_menu_radius=24, popup_border=1;
  int lens_width=180, lens_height=58, lens_radius=12, lens_offset=96;
  int portrait_lens_offset=58, lens_scale_numerator=448, lens_scale_denominator=256;
  int selection_menu_button_width=88, selection_menu_button_height=44;
  int selection_menu_gap=4, selection_menu_radius=10, selection_menu_clearance=8;
  int handle_minimum=18, handle_maximum=40, handle_touch=44, caret_width=2;
  int caret_blink_ms=500, hold_ms=450, double_tap_ms=350, touch_slop=12;
  int keyboard_slide_ms=120, portrait_keyboard_slide_ms=180;
  int popup_in_ms=150, popup_out_ms=100, popup_shift=6, spring_ms=160;
};
inline constexpr KeyboardDesignTokens kKeyboardDesign{};

struct KeyboardPalette {
  uint32_t canvas, surface, foreground, muted, outline, divider, accent;
  uint32_t selection_background, selection_foreground;
  uint32_t key, key_pressed, key_selected, primary, primary_foreground;
  uint32_t primary_pressed, popup, popup_highlight, caret;
  uint32_t disabled_background, disabled_text;
};
constexpr KeyboardPalette LocalKeyboardPalette(bool dark) {
  const auto c=PenChatPalette(dark);
  const auto& d=kKeyboardDesign;
  // Light caps are opaque white; dark caps are PenChat's 60% surface.
  const uint32_t key=dark ? KeyboardBlend(c.keyboard_background,c.surface,d.key_opacity)
                          : c.background;
  const uint32_t pressed=dark
      ? KeyboardBlend(c.keyboard_background,c.border,d.key_pressed_opacity) : c.border;
  // The editor input role: 20% surface in dark, an opaque page in light.
  const uint32_t input=dark
      ? KeyboardBlend(c.keyboard_background,c.surface,d.input_opacity_dark) : c.background;
  return {c.keyboard_background,input,c.text,c.muted,c.border,c.border,c.accent,
          c.border,c.text,key,pressed,c.border,c.text,c.primary_text,c.muted,
          c.popup,c.popup_highlight,c.caret,c.disabled_background,c.disabled_text};
}
constexpr uint32_t LocalKeyboardEditMenuBackground(bool dark) {
  return PenChatPalette(dark).popup;
}
struct KeyboardKeyColors { uint32_t background, foreground, outline; };
// PenChat keys have no outline and no ink feedback: pressing swaps the cap.
// The outline equals the fill unless a (non-touch) focus ring is required.
constexpr KeyboardKeyColors LocalKeyboardKeyColors(bool dark, bool selected,
    bool primary, KeyboardVisualState state) {
  const auto p=LocalKeyboardPalette(dark);
  const bool pressed=state == KeyboardVisualState::kPressed;
  const auto finish=[&](uint32_t background,uint32_t foreground) {
    return KeyboardKeyColors{background,foreground,
        state == KeyboardVisualState::kFocused ? p.accent : background};
  };
  if (primary) {
    // PenChat styleDisabledButton: neutral disabled fill and caption.
    if (state == KeyboardVisualState::kDisabled)
      return finish(p.disabled_background,p.disabled_text);
    return finish(pressed ? p.primary_pressed : p.primary, p.primary_foreground);
  }
  if (state == KeyboardVisualState::kDisabled)
    return finish(selected ? p.key_selected : p.key, p.muted);
  if (selected) return finish(pressed ? KeyboardBlend(p.key_selected,p.foreground,24)
                                      : p.key_selected, p.foreground);
  return finish(pressed ? p.key_pressed : p.key, p.foreground);
}
// PenChat stylePopupRow: popup fill, highlighted when checked, border while
// pressed. Rows are pills; their radius is derived from the painted height.
constexpr KeyboardKeyColors LocalKeyboardPopupRowColors(bool dark, bool selected,
                                                        KeyboardVisualState state) {
  const auto p=LocalKeyboardPalette(dark);
  const uint32_t background=state == KeyboardVisualState::kPressed ? p.outline
      : selected ? p.popup_highlight : p.popup;
  return {background,state == KeyboardVisualState::kDisabled ? p.disabled_text : p.foreground,
          state == KeyboardVisualState::kFocused ? p.accent : background};
}
}  // namespace pen
#endif
