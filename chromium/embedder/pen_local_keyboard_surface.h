// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_LOCAL_KEYBOARD_SURFACE_H_
#define PEN_BROWSER_LOCAL_KEYBOARD_SURFACE_H_
#include <algorithm>
#include <array>

namespace pen {
struct LocalKeyboardSurface {
  int width, height;
  bool rotated;
  // gfx::Transform::Affine(a, b, c, d, e, f), local view -> physical host.
  std::array<double, 6> affine;
};
inline LocalKeyboardSurface LocalKeyboardPresentation(int width, int height,
                                                     bool landscape_in_portrait) {
  width = std::max(0, width);
  height = std::max(0, height);
  if (landscape_in_portrait && width > 0 && height > width)
    return {height, width, true, {0, 1, -1, 0, static_cast<double>(width), 0}};
  return {width, height, false, {1, 0, 0, 1, 0, 0}};
}
}  // namespace pen
#endif
