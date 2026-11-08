// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_PEN_CAMERA_ORIENTATION_H_
#define PEN_BROWSER_PEN_CAMERA_ORIENTATION_H_

#include <optional>
#include <string_view>

namespace pen {
struct CameraOrientationProfile {
  std::optional<int> width, height, direction, touch_direction, touch_x, touch_y;
  std::string_view touch;
};

// A reported-hardware compatibility rule, not an optically measured calibration.
// Use original framework geometry, never the current browser rotation/viewport.
inline const char* CameraStreamMirrorProfile(const CameraOrientationProfile& p) {
  if (p.direction != 270 || p.touch_direction != 270 || p.touch_y != 0) return nullptr;
  if (p.width == 960 && p.height == 266 && p.touch_x == 113 &&
      p.touch == "/dev/input/by-path/hyn_ts") return "orange";
  if (p.width == 936 && p.height == 280 && p.touch_x == 0 &&
      p.touch == "/dev/input/by-path/sitronix_ts_spi") return "y02";
  return nullptr;
}
}  // namespace pen
#endif
